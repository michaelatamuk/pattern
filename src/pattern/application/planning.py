"""Deterministic plan arithmetic and the daily mission.

The agent may explain or adjust a plan within computed limits; the minutes, order
and prerequisite rules here are deterministic.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..domain.clock import days_between, local_today, parse_time, utc_now
from ..domain.errors import Validation
from ..domain.patterns import PatternGraph
from . import progress
from .context import Context


def graph(ctx: Context) -> PatternGraph:
    return PatternGraph.from_records(ctx.patterns.all_patterns(), ctx.patterns.edges())


def _continuations(levels: dict[str, str], pattern_graph: PatternGraph) -> set[str]:
    """Patterns whose hard prerequisite is already practiced."""
    rank = {"untested": 0, "learning": 1, "practiced": 2, "transferred": 3, "mastered": 4}
    practiced = {pid for pid, level in levels.items() if rank.get(level, 0) >= rank["practiced"]}
    return {
        edge.target
        for edge in pattern_graph.edges
        if edge.strength == "hard" and edge.source in practiced
    }


def generate_plan(ctx: Context) -> dict[str, Any]:
    profile = ctx.profile.get()
    if not profile:
        raise Validation("Set your goal profile first.")
    weeks = max(1, int(profile.get("timeline_weeks") or 6))
    weekly_hours = max(1, int(profile.get("weekly_hours") or 8))
    levels = progress.levels(ctx)
    pattern_graph = graph(ctx)
    order = pattern_graph.learning_order(levels)
    available = {str(item["primary_pattern"]) for item in ctx.problems.list()}
    counts: dict[str, int] = {}
    for item in ctx.problems.list():
        counts[str(item["primary_pattern"])] = counts.get(str(item["primary_pattern"]), 0) + 1
    continuations = _continuations(levels, pattern_graph)

    def has_problems(pattern_id: str) -> bool:
        return pattern_id in available

    ordered = sorted(
        order,
        key=lambda pattern_id: (
            0
            if pattern_graph.readiness(
                pattern_id,
                {
                    pid: ("practiced" if not has_problems(pid) else levels.get(pid, "untested"))
                    for pid in pattern_graph.nodes
                },
            )["ready"]
            else 1,
            0 if pattern_id in continuations else 1,
            -counts.get(pattern_id, 0),
        ),
    )
    per_week = max(1, (len(ordered) + weeks - 1) // weeks)
    items: list[dict[str, Any]] = []
    for index, pattern_id in enumerate(ordered):
        week = min(weeks, index // per_week + 1)
        items.append(
            {
                "week": week,
                "pattern_id": pattern_id,
                "target_minutes": max(20, (weekly_hours * 60) // per_week),
            }
        )
    plan = ctx.plans.create(
        profile_id=str(profile["id"]),
        weeks=weeks,
        focus=[item["pattern_id"] for item in items[:per_week]],
        items=items,
        created_by=ctx.actor,
    )
    ctx.audit("plan.generated", "plan", str(plan["id"]), {"weeks": weeks, "patterns": len(ordered)})
    return plan


def current_week(plan: dict[str, Any], now: datetime | None = None) -> int:
    elapsed = days_between(plan.get("created_at"), now or parse_time(utc_now()))
    return min(int(plan.get("weeks") or 1), max(1, int(elapsed // 7) + 1))


def patterns_for_week(plan: dict[str, Any], week: int) -> list[dict[str, Any]]:
    items = [item for item in plan.get("items", []) if int(item["week"]) == week]
    return items or list(plan.get("items", []))


def next_pattern(ctx: Context) -> str:
    plan = ctx.plans.current()
    levels = progress.levels(ctx)
    order = graph(ctx).learning_order(levels)
    candidates: list[str] = []
    if plan:
        week = current_week(plan)
        items = patterns_for_week(plan, week) + list(plan.get("items", []))
        candidates = [str(item["pattern_id"]) for item in items]
    candidates = list(dict.fromkeys(candidates + order))
    available = {str(problem["primary_pattern"]) for problem in ctx.problems.list()}
    counts: dict[str, int] = {}
    for problem in ctx.problems.list():
        counts[str(problem["primary_pattern"])] = counts.get(str(problem["primary_pattern"]), 0) + 1
    rank = {"untested": 0, "learning": 1, "practiced": 2, "transferred": 3, "mastered": 4}
    continuations = _continuations(levels, graph(ctx))
    with_content = [pattern_id for pattern_id in candidates if pattern_id in available]
    if with_content:
        # Least-mastered topic first; a direct continuation of something practiced
        # beats an unrelated topic; among equals, prefer the topic with more practice.
        return min(
            with_content,
            key=lambda pattern_id: (
                rank.get(levels.get(pattern_id, "untested"), 0),
                0 if pattern_id in continuations else 1,
                -counts.get(pattern_id, 0),
            ),
        )
    return order[0] if order else "two-pointers"


def catch_up(ctx: Context) -> dict[str, Any]:
    """A shame-free view of missed days: what changed, what to do next."""
    plan = ctx.plans.current()
    if not plan:
        return {"needed": False}
    created = parse_time(plan.get("created_at"))
    elapsed_days = int(days_between(created, utc_now())) if created else 0
    expected_week = min(int(plan["weeks"]), max(1, elapsed_days // 7 + 1))
    active = ctx.missions.active_for_today()
    last_active = parse_time(active.get("updated_at")) if active else None
    missed = max(0, elapsed_days - int(days_between(created, last_active)) - 1) if last_active else 0
    return {
        "needed": missed >= 2,
        "missed_days": missed,
        "expected_week": expected_week,
        "message": (
            f"You are in week {expected_week}. Nothing is lost: today's mission is rebuilt from your evidence."
            if missed >= 2
            else "You are on track."
        ),
    }


def brief(ctx: Context) -> dict[str, Any]:
    from .missions import ensure_today

    profile = ctx.profile.get()
    plan = ctx.plans.current()
    mission = ensure_today(ctx) if profile else None
    due = ctx.reviews.due(limit=20)
    return {
        "date": local_today(ctx.settings.timezone),
        "profile": profile,
        "plan": plan,
        "mission": mission,
        "due_reviews": due,
        "weak_patterns": progress.weak_patterns(ctx),
        "readiness": progress.readiness_for_profile(ctx),
        "metrics": progress.metrics(ctx),
        "catch_up": catch_up(ctx),
        "model_configured": ctx.model_configured(),
    }
