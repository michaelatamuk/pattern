"""Profile use cases."""

from __future__ import annotations

from typing import Any

from .context import Context


def get(ctx: Context) -> dict[str, Any] | None:
    return ctx.profile.get()


def update(ctx: Context, data: dict[str, Any]) -> dict[str, Any]:
    profile = ctx.profile.upsert(data)
    ctx.audit("profile.updated", "profile", str(profile["id"]), {"fields": sorted(data)})
    return profile
