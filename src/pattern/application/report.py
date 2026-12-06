"""Mastery report: evidence-linked claims and the export approval request."""

from __future__ import annotations

from typing import Any

from ..domain.clock import utc_now
from ..domain.errors import NotFound
from ..domain.evidence import evidence_hash, validate_claim
from . import approvals, progress
from .context import Context


def draft(ctx: Context) -> dict[str, Any]:
    profile = ctx.profile.get() or {}
    cards = []
    for pattern in ctx.patterns.all_patterns():
        pattern_id = str(pattern["id"])
        card = progress.pattern_mastery(ctx, pattern_id)
        if card["level"] == "untested":
            continue
        evidence_rows = ctx.evidence.for_ids(card["evidence_ids"])
        text = (
            f"{pattern['name']}: {card['level']} with score {card['score']} "
            f"from {card['evidence_count']} evidence item(s)."
        )
        validation = validate_claim(text, str(card["level"]), card, evidence_rows)
        cards.append(
            {
                "pattern_id": pattern_id,
                "name": pattern["name"],
                "level": card["level"],
                "score": card["score"],
                "evidence_count": card["evidence_count"],
                "evidence_ids": card["evidence_ids"],
                "claim": text,
                "validation": validation["validation"],
                "reasons": validation["reasons"],
                "next_review_at": card.get("next_review_at"),
            }
        )
    cards.sort(key=lambda item: item["score"])
    payload = {
        "generated_at": utc_now(),
        "profile": {
            "target_role": profile.get("target_role", ""),
            "seniority": profile.get("seniority", ""),
            "timeline_weeks": profile.get("timeline_weeks"),
            "weekly_hours": profile.get("weekly_hours"),
            "language": profile.get("language", "python"),
        },
        "readiness": progress.readiness_for_profile(ctx),
        "metrics": progress.metrics(ctx),
        "patterns": cards,
        "weak_patterns": [card["name"] for card in cards[:5]],
        "heuristic": True,
        "note": "Your level is projected from local evidence. It is not an interview guarantee.",
    }
    digest = evidence_hash(payload)
    report = ctx.reports.create(payload, digest)
    ctx.claims.add_many(
        str(report["id"]),
        [
            {
                "text": card["claim"],
                "claimed_level": card["level"],
                "evidence_ids": card["evidence_ids"],
                "validation": card["validation"],
                "reasons": card["reasons"],
            }
            for card in cards
        ],
    )
    ctx.audit("report.generated", "report", str(report["id"]), {"patterns": len(cards)})
    return {**report, "claims": ctx.claims.for_report(str(report["id"]))}


def latest(ctx: Context) -> dict[str, Any] | None:
    report = ctx.reports.latest()
    if report is None:
        return None
    return {**report, "claims": ctx.claims.for_report(str(report["id"]))}


def request_export(ctx: Context, report_id: str, filename: str) -> dict[str, Any]:
    report = ctx.reports.get(report_id)
    if report is None:
        raise NotFound("Report")
    if not filename.endswith((".md", ".json", ".txt")):
        filename = filename + ".md"
    payload = {
        "report_id": report_id,
        "report_hash": report["payload_hash"],
        "filename": filename,
    }
    approval = approvals.request(
        ctx,
        action="report.export",
        entity_type="report",
        entity_id=report_id,
        payload=payload,
        requested_by="agent",
    )
    ctx.reports.attach_approval(report_id, str(approval["id"]))
    return approval
