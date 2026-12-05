"""One clock module: UTC storage, local rendering, injectable now for tests."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def today_key(now: datetime | None = None) -> str:
    return (now or datetime.now(UTC)).date().isoformat()


def local_today(tz_name: str = "UTC", now: datetime | None = None) -> str:
    """The user's calendar day for missions, while timestamps stay UTC."""
    from zoneinfo import ZoneInfo

    try:
        zone: Any = ZoneInfo(tz_name or "UTC")
    except Exception:
        zone = UTC
    return (now or datetime.now(UTC)).astimezone(zone).date().isoformat()


def parse_time(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=UTC)
    try:
        text = str(value).replace("Z", "+00:00")
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def is_due(value: Any, now: datetime | None = None) -> bool:
    parsed = parse_time(value)
    return parsed is None or parsed <= (now or datetime.now(UTC))


def add_days(value: Any, days: int) -> str:
    base = parse_time(value) or datetime.now(UTC)
    return (base + timedelta(days=days)).isoformat(timespec="seconds")


def days_between(start: Any, end: Any) -> float:
    first, second = parse_time(start), parse_time(end)
    if first is None or second is None:
        return 0.0
    return (second - first).total_seconds() / 86400
