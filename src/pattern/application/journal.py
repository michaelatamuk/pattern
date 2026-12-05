"""Mistake journal use cases."""

from __future__ import annotations

from typing import Any

from .context import Context


def add(ctx: Context, item: dict[str, Any]) -> dict[str, Any]:
    entry = ctx.journal.add(item)
    ctx.audit("journal.added", "journal", str(entry["id"]))
    return entry


def list_entries(ctx: Context, limit: int = 50) -> list[dict[str, Any]]:
    return ctx.journal.list(limit=limit)
