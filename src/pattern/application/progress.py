"""Mastery projections, pattern levels and role readiness."""

from __future__ import annotations

import json
from typing import Any

from ..domain.mastery import project, readiness
from .context import Context


def _role_profiles(ctx: Context) -> dict[str, dict[str, float]]:
    path = ctx.settings.resources_dir / "roles.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def pattern_evidence(ctx: Context, pattern_id: str) -> list[dict[str, Any]]:
    return ctx.evidence.for_pattern(pattern_id)


def pattern_mastery(ctx: Context, pattern_id: str, now: Any = None) -> dict[str, Any]:
    evidence = pattern_evidence(ctx, pattern_id)
    projected = project(evidence, now=now)
    note = ctx.mastery_notes.get(pattern_id) or {}
    pattern = ctx.patterns.get(pattern_id) or {"id": pattern_id, "name": pattern_id}
    latest_review = ctx.reviews.latest_for_pattern(pattern_id)
    return {
        **projected,
        "pattern": pattern,
        "user_confidence": note.get("user_confidence"),
        "user_override_level": note.get("user_override_level"),
        "note": note.get("note", ""),
        "next_review_at": latest_review.get("due_at") if latest_review else None,
        "review_status": latest_review.get("status") if latest_review else None,
    }


def levels(ctx: Context) -> dict[str, str]:
    result: dict[str, str] = {}
    for pattern in ctx.patterns.all_patterns():
        result[str(pattern["id"])] = str(pattern_mastery(ctx, str(pattern["id"]))["level"])
    return result


def all_mastery(ctx: Context) -> list[dict[str, Any]]:
    return [pattern_mastery(ctx, str(pattern["id"])) for pattern in ctx.patterns.all_patterns()]


def set_note(ctx: Context, pattern_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """The learner's own confidence and override, kept apart from evidence."""
    from ..domain.errors import NotFound, Validation
    from ..domain.mastery import LEVELS

    if ctx.patterns.get(pattern_id) is None:
        raise NotFound("Pattern")
    confidence = data.get("user_confidence")
    if confidence is not None:
        confidence = int(confidence)
        if not 1 <= confidence <= 5:
            raise Validation("Confidence must be between 1 and 5.")
    level = str(data.get("user_override_level") or "")
    if level and level not in LEVELS:
        raise Validation(f"Unknown level: {level}")
    ctx.mastery_notes.upsert(
        pattern_id,
        {
            "user_confidence": confidence,
            "user_override_level": level,
            "note": str(data.get("note") or "")[:2000],
        },
    )
    ctx.audit(
        "mastery.note_updated",
        "pattern",
        pattern_id,
        {"confidence": confidence, "override": level},
    )
    return pattern_mastery(ctx, pattern_id)


def weak_patterns(ctx: Context, limit: int = 5) -> list[dict[str, Any]]:
    cards = [card for card in all_mastery(ctx) if card["level"] != "untested"]
    cards.sort(key=lambda card: (card["score"], card["pattern"]["name"]))
    return cards[:limit]


def readiness_for_profile(ctx: Context) -> dict[str, Any]:
    profile = ctx.profile.get()
    if not profile:
        return readiness({})
    role = str(profile.get("target_role") or "").strip().lower()
    profiles = _role_profiles(ctx)
    weights = profiles.get(role) or profiles.get("backend") or {}
    return readiness(levels(ctx), weights)


def metrics(ctx: Context) -> dict[str, Any]:
    cards = all_mastery(ctx)
    solved = [card for card in cards if card["level"] != "untested"]
    with_variant = [card for card in cards if card["gates"]["variant_transfer"]]
    transfer_rate = round(100 * len(with_variant) / len(solved)) if solved else 0
    sessions = ctx.sessions.list(limit=200)
    hint_sessions = [item for item in sessions if int(item.get("hints_used") or 0) > 0]
    independent = [item for item in sessions if int(item.get("hints_used") or 0) <= 1]
    independence = round(100 * len(independent) / len(sessions)) if sessions else 0
    evidence_count = ctx.evidence.count()
    mastered = [card for card in cards if card["level"] == "mastered"]
    return {
        "transfer_rate": transfer_rate,
        "hint_adjusted_independence": independence,
        "evidence_count": evidence_count,
        "patterns_with_evidence": len(solved),
        "patterns_mastered": len(mastered),
        "hint_sessions": len(hint_sessions),
        "note": "Heuristics from local evidence, not an interview guarantee.",
    }
