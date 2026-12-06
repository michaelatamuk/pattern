"""Mission use cases: a durable goal with steps and an event log."""

from __future__ import annotations

from typing import Any

from ..domain.clock import local_today, utc_now
from ..domain.errors import NotFound
from . import progress
from .context import Context


def _today_mission(ctx: Context) -> dict[str, Any] | None:
    mission = ctx.missions.active_for_today()
    day = local_today(ctx.settings.timezone)
    if mission and str(mission.get("created_at", "")).startswith(day):
        return mission
    return None


def ensure_today(ctx: Context) -> dict[str, Any]:
    from .planning import next_pattern

    existing = _today_mission(ctx)
    if existing:
        return existing
    pattern_id = next_pattern(ctx)
    due = ctx.reviews.due(limit=20)
    card = progress.pattern_mastery(ctx, pattern_id)
    steps: list[dict[str, Any]] = []
    if due:
        steps.append({"title": f"Warm-up review: {len(due)} due pattern(s)", "owner": "agent"})
    steps.append(
        {
            "title": f"Practice {card['pattern']['name']}: one problem, hints only when stuck",
            "owner": "agent",
        }
    )
    steps.append({"title": "Explain the approach in your own words", "owner": "human"})
    if card["level"] in {"practiced", "transferred"}:
        steps.append({"title": "Transfer check: solve a variant with a different surface", "owner": "agent"})
    steps.append({"title": "Update mastery and schedule the next review", "owner": "tool"})
    gate_labels = {
        "independent_solution": "an independent solve",
        "variant_transfer": "a passed variant",
        "verified_explanation": "a verified explanation",
        "recent_recall": "a recent recall",
    }
    missing = [gate_labels.get(key, key) for key, passed in card["gates"].items() if not passed]
    next_gate = ""
    if card["level"] != "mastered" and missing:
        tail = (
            missing[0]
            if len(missing) == 1
            else ", ".join(missing[:-1]) + " and " + missing[-1]
        )
        next_gate = f" Next evidence to collect: {tail}."
    mission = ctx.missions.create(
        type="daily",
        title=f"Today: {card['pattern']['name']}",
        goal=(
            f"Build evidence for {card['pattern']['name']}. Current level: {card['level']} "
            f"(score {card['score']}).{next_gate}"
        ),
        due_at=utc_now(),
        steps=steps,
        plan=[{"pattern_id": pattern_id, "level": card["level"]}],
    )
    ctx.missions.update(str(mission["id"]), {"status": "active"})
    return ctx.missions.get(str(mission["id"])) or mission


def get(ctx: Context, mission_id: str) -> dict[str, Any]:
    mission = ctx.missions.get(mission_id)
    if mission is None:
        raise NotFound("Mission")
    return mission


def list_missions(ctx: Context, status: str = "", limit: int = 50) -> list[dict[str, Any]]:
    return ctx.missions.list(status=status, limit=limit)


def advance(ctx: Context, mission_id: str, step_id: str, status: str = "done") -> dict[str, Any]:
    mission = get(ctx, mission_id)
    step = next((item for item in mission["steps"] if item["id"] == step_id), None)
    if step is None:
        raise NotFound("Mission step")
    ctx.missions.update_step(step_id, {"status": status})
    ctx.missions.add_event(mission_id, f"step.{status}", str(step["title"]))
    remaining = [
        item for item in mission["steps"] if item["id"] != step_id and item["status"] not in {"done", "skipped"}
    ]
    if not remaining:
        ctx.missions.update(mission_id, {"status": "done"})
        ctx.missions.add_event(mission_id, "mission.done", "Mission complete")
    return get(ctx, mission_id)
