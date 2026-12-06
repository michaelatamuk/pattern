"""Mastery: a pure projection over the immutable evidence ledger.

The score is a v0 heuristic, not a psychometric measurement. Levels are structural
gates, not just thresholds; recency affects readiness and review priority, never a
demotion. Every claim must be reproducible from the evidence rows.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .clock import days_between, parse_time, utc_now

WEIGHTS: dict[str, float] = {
    "independent_solution": 0.35,
    "assisted_solution": 0.10,
    "verified_explanation": 0.20,
    "variant_transfer": 0.20,
    "review_recall": 0.10,
    "mock_competency": 0.05,
    "mistake_insight": 0.0,
}

LEVELS = ("untested", "learning", "practiced", "transferred", "mastered")
RANK = {name: index for index, name in enumerate(LEVELS)}
MAX_EVIDENCE_PER_PROBLEM = 2
RECALL_WINDOW_DAYS = 21


def _quality(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


def _dedupe(evidence: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """Keep the best row per (kind, problem) and at most two rows per problem."""
    reasons: list[str] = []
    best: dict[tuple[str, str], dict[str, Any]] = {}
    for row in evidence:
        kind = str(row.get("kind", ""))
        problem = str(row.get("problem_id") or row.get("variant_id") or "")
        key = (kind, problem)
        scored = WEIGHTS.get(kind, 0.0) * _quality(row.get("quality"))
        current = best.get(key)
        if current is None or scored > WEIGHTS.get(str(current.get("kind")), 0) * _quality(
            current.get("quality")
        ):
            best[key] = row
    per_problem: dict[str, int] = {}
    kept: list[dict[str, Any]] = []
    for row in sorted(best.values(), key=lambda item: str(item.get("created_at", ""))):
        problem = str(row.get("problem_id") or row.get("variant_id") or "")
        if per_problem.get(problem, 0) >= MAX_EVIDENCE_PER_PROBLEM:
            reasons.append(f"Per-problem evidence cap reached for {problem}.")
            continue
        per_problem[problem] = per_problem.get(problem, 0) + 1
        kept.append(row)
    return kept, reasons


def project(evidence: list[dict[str, Any]], now: datetime | None = None) -> dict[str, Any]:
    """Project mastery for one pattern from its evidence rows."""
    moment = now or datetime.now(tz=parse_time(utc_now()).tzinfo)  # type: ignore[union-attr]
    kept, reasons = _dedupe(evidence)
    components = []
    score = 0.0
    for row in kept:
        kind = str(row.get("kind", ""))
        weight = WEIGHTS.get(kind, 0.0)
        quality = _quality(row.get("quality"))
        contribution = weight * quality
        score += contribution
        components.append(
            {
                "evidence_id": row.get("id"),
                "kind": kind,
                "weight": weight,
                "quality": quality,
                "contribution": round(contribution, 4),
            }
        )
    score = round(min(1.0, score), 4)

    kinds = {str(row.get("kind")) for row in kept}
    has_independent = "independent_solution" in kinds
    has_variant = "variant_transfer" in kinds
    has_explanation = "verified_explanation" in kinds
    recent_recall = any(
        str(row.get("kind")) == "review_recall"
        and 0 <= days_between(row.get("created_at"), moment) <= RECALL_WINDOW_DAYS
        for row in kept
    )
    over_hint_cap = any(
        int(row.get("hints") or 0) > 2
        and str(row.get("kind")) in {"independent_solution", "assisted_solution"}
        for row in kept
    )

    if not kept:
        level = "untested"
    elif score < 0.35:
        level = "learning"
    else:
        level = "practiced"
        if score >= 0.55 and has_variant:
            level = "transferred"
        if (
            score >= 0.75
            and has_independent
            and has_variant
            and has_explanation
            and recent_recall
        ):
            level = "mastered"

    if over_hint_cap and RANK[level] > RANK["practiced"]:
        reasons.append("More than two hints in a solved session caps mastery at practiced.")
        level = "practiced"

    gates = {
        "independent_solution": has_independent,
        "variant_transfer": has_variant,
        "verified_explanation": has_explanation,
        "recent_recall": recent_recall,
    }
    missing = [name for name, passed in gates.items() if not passed]
    if level != "mastered" and missing:
        labels = {
            "independent_solution": "an independent solve",
            "variant_transfer": "a passed variant",
            "verified_explanation": "a verified explanation",
            "recent_recall": "a recent recall",
        }
        reasons.append(
            "To reach the highest level, still missing: "
            + ", ".join(labels.get(name, name) for name in missing)
            + "."
        )

    return {
        "score": score,
        "level": level,
        "evidence_ids": [str(row.get("id")) for row in kept],
        "evidence_count": len(kept),
        "components": components,
        "gates": gates,
        "reasons": reasons,
        "heuristic": True,
    }


def readiness(levels: dict[str, str], weights: dict[str, float] | None = None) -> dict[str, Any]:
    """A transparent, labelled readiness heuristic for a role profile."""
    profile = weights or {}
    if not profile:
        return {"score": 0, "label": "no target profile", "patterns": {}}
    total = sum(profile.values()) or 1.0
    earned = 0.0
    detail: dict[str, Any] = {}
    for pattern_id, weight in profile.items():
        level = levels.get(pattern_id, "untested")
        value = RANK.get(level, 0) / RANK["mastered"]
        earned += weight * value
        detail[pattern_id] = {"level": level, "weight": weight, "value": round(value, 3)}
    score = round(100 * earned / total)
    label = "interview-ready" if score >= 75 else "getting there" if score >= 45 else "early"
    return {
        "score": score,
        "label": label,
        "heuristic": True,
        "note": "A heuristic from your evidence, not an interview guarantee.",
        "patterns": detail,
    }
