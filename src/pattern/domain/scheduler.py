"""Spaced review scheduling: expand on success, reset on lapse, interleave."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from .clock import add_days, days_between, parse_time, utc_now

INTERVALS = (1, 3, 7, 21)
MAX_INTERVAL = 60


def next_interval(current: int, success: bool) -> int:
    if not success:
        return INTERVALS[0]
    if current in INTERVALS:
        index = INTERVALS.index(current)
        return INTERVALS[index + 1] if index + 1 < len(INTERVALS) else min(MAX_INTERVAL, current * 2)
    return min(MAX_INTERVAL, max(INTERVALS[0], current * 2))


def due_at(now: str | None, interval_days: int) -> str:
    return add_days(now or utc_now(), interval_days)


def cap_to_interview(due: str, interview_date: str | None) -> str:
    """Never schedule a review after the interview it is meant to prepare for."""
    if not interview_date:
        return due
    due_time, interview_time = parse_time(due), parse_time(interview_date)
    if due_time is None or interview_time is None:
        return due
    if due_time > interview_time:
        return (interview_time - timedelta(days=1)).isoformat(timespec="seconds")
    return due


def schedule(
    *,
    now: str | None,
    pattern_id: str,
    current_interval: int,
    success: bool,
    interview_date: str | None = None,
) -> dict[str, Any]:
    interval = next_interval(current_interval, success)
    due = cap_to_interview(due_at(now, interval), interview_date)
    return {
        "pattern_id": pattern_id,
        "interval_days": interval,
        "due_at": due,
        "lapsed": not success,
    }


def overdue_days(due: str, now: str | None = None) -> int:
    delta = days_between(due, now or utc_now())
    return max(0, int(delta))


def interleave(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Round-robin by pattern so a review queue is not ten of the same thing."""
    buckets: dict[str, list[dict[str, Any]]] = {}
    order: list[str] = []
    for item in items:
        key = str(item.get("pattern_id") or "unknown")
        if key not in buckets:
            buckets[key] = []
            order.append(key)
        buckets[key].append(item)
    mixed: list[dict[str, Any]] = []
    while any(buckets.values()):
        for key in order:
            if buckets[key]:
                mixed.append(buckets[key].pop(0))
    return mixed
