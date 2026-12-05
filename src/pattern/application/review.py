"""Spaced review use cases: recall, a new variant, and the next interval."""

from __future__ import annotations

from typing import Any

from ..domain.clock import utc_now
from ..domain.errors import NotFound
from ..domain.scheduler import interleave, schedule
from . import progress
from .context import Context


def due(ctx: Context, limit: int = 50) -> list[dict[str, Any]]:
    items = ctx.reviews.due(limit=limit)
    for item in items:
        pattern = ctx.patterns.get(str(item["pattern_id"])) or {}
        item["pattern_name"] = pattern.get("name", item["pattern_id"])
    return interleave(items)


def list_reviews(ctx: Context, status: str = "", limit: int = 50) -> list[dict[str, Any]]:
    return ctx.reviews.list(status=status, limit=limit)


def complete(ctx: Context, review_id: str, code: str) -> dict[str, Any]:
    review = ctx.reviews.get(review_id)
    if review is None:
        raise NotFound("Review")
    if review.get("status") != "due":
        raise NotFound("Due review")
    pattern_id = str(review["pattern_id"])
    variant = ctx.variants.get(str(review["variant_id"])) if review.get("variant_id") else None
    if variant is None:
        variant = ctx.variants.first_verified(pattern_id)
    if variant is None:
        problems = ctx.problems.list(pattern_id=pattern_id)
        if not problems:
            raise NotFound(f"A review problem for {pattern_id}")
        problem = problems[0]
        tests = problem["tests"]
        language = (ctx.profile.get() or {}).get("language", "python")
        title = problem["title"]
    else:
        tests = variant["tests"]
        language = (ctx.profile.get() or {}).get("language", "python")
        title = f"Variant: {variant['surface'] or pattern_id}"
    report = ctx.judge.run_tests(code, tests, language=str(language))
    success = report.ok
    quality = 1.0 if success else 0.25
    payload = {
        "review_id": review_id,
        "variant_id": variant.get("id") if variant else None,
        "tests_passed": report.passed,
        "tests_total": report.total,
        "code_length": len(code),
    }
    evidence = ctx.evidence.add(
        {
            "pattern_id": pattern_id,
            "variant_id": variant.get("id") if variant else None,
            "session_id": None,
            "kind": "review_recall",
            "quality": quality,
            "payload": payload,
        }
    )
    ctx.reviews.complete(
        review_id,
        {"success": success, "passed": report.passed, "total": report.total, "evidence_id": evidence["id"]},
    )
    profile = ctx.profile.get() or {}
    next_schedule = schedule(
        now=utc_now(),
        pattern_id=pattern_id,
        current_interval=int(review.get("interval_days") or 1),
        success=success,
        interview_date=profile.get("interview_date"),
    )
    next_variant = ctx.variants.first_verified(pattern_id)
    next_review = ctx.reviews.create(
        {
            "pattern_id": pattern_id,
            "evidence_id": evidence["id"],
            "variant_id": next_variant["id"] if next_variant else None,
            "interval_days": next_schedule["interval_days"],
            "due_at": next_schedule["due_at"],
            "recall_prompt": f"Recall {pattern_id}: state the invariant, then solve a fresh variant.",
        }
    )
    ctx.audit(
        "review.completed",
        "review",
        review_id,
        {"success": success, "next": next_review["id"]},
    )
    return {
        "review": ctx.reviews.get(review_id),
        "tests": report.as_dict(),
        "mastery": progress.pattern_mastery(ctx, pattern_id),
        "next_review": next_review,
        "title": title,
    }
