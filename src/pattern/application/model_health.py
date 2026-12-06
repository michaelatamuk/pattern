"""A minimal live check that the configured model answers tool-less chat.

Uses the same provider path as a real run, so a passing check means the key, base
URL, model name and network all work. No tools are sent; nothing is logged but the
outcome and latency.
"""

from __future__ import annotations

import time
from typing import Any

from ..agent.providers import provider_from_settings
from ..domain.errors import ConfigError
from .context import Context


def test_connection(ctx: Context) -> dict[str, Any]:
    overrides = ctx.model_overrides()
    try:
        provider = provider_from_settings(
            ctx.settings,
            key=ctx.model_key(),
            base_url=overrides.get("base_url") or None,
            model=overrides.get("model") or None,
        )
    except ConfigError as exc:
        return {"ok": False, "error": str(exc), "model": overrides.get("model") or ctx.settings.ai_model}
    started = time.perf_counter()
    try:
        turn = provider.complete(
            [
                {
                    "role": "user",
                    "content": "Reply with the single word: ready",
                }
            ],
            [],
        )
    except Exception as exc:  # provider errors are data for the UI, not a crash
        return {
            "ok": False,
            "error": str(exc)[:400],
            "model": getattr(provider, "model", ""),
            "latency_ms": int((time.perf_counter() - started) * 1000),
        }
    latency = int((time.perf_counter() - started) * 1000)
    ctx.audit("settings.model_tested", "settings", "model", {"ok": True, "latency_ms": latency})
    return {
        "ok": True,
        "model": getattr(provider, "model", ""),
        "reply": (turn.content or "").strip()[:120],
        "latency_ms": latency,
    }
