"""Data control: backup, export, retention and approved deletion."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from ..domain.clock import utc_now
from ..domain.errors import Validation
from .context import Context

_USER_TABLES = (
    "claim",
    "report",
    "approval",
    "agent_interrupt",
    "agent_tool_call",
    "agent_message",
    "agent_run",
    "evidence",
    "hint",
    "session",
    "review",
    "mastery_note",
    "journal",
    "mock",
    "mission_event",
    "mission_step",
    "mission",
    "plan_item",
    "plan",
    "profile",
)


def backup(ctx: Context) -> Path:
    target = ctx.settings.backups_dir / f"pattern-{utc_now().replace(':', '-')}.db"
    ctx.db.backup(target)
    ctx.audit("data.backup", "backup", str(target))
    return target


def export_all(ctx: Context) -> dict[str, Any]:
    payload = {
        "exported_at": utc_now(),
        "profile": ctx.profile.get(),
        "plans": [ctx.plans.current()] if ctx.plans.current() else [],
        "missions": ctx.missions.list(limit=200),
        "sessions": ctx.sessions.list(limit=500),
        "evidence": ctx.evidence.all(limit=2000),
        "reviews": ctx.reviews.list(limit=500),
        "reports": ctx.reports.latest(),
        "approvals": ctx.approvals.list(limit=200),
    }
    target = ctx.settings.exports_dir / f"pattern-data-{utc_now().replace(':', '-')}.json"
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    ctx.audit("data.exported", "export", str(target))
    return {"path": str(target), "counts": {key: len(value) if isinstance(value, list) else 1 for key, value in payload.items()}}


def apply_retention(ctx: Context) -> dict[str, Any]:
    days = max(1, ctx.settings.trace_retention_days)
    deleted = ctx.db.execute(
        "DELETE FROM agent_run WHERE ended_at IS NOT NULL AND ended_at < datetime('now', ?)",
        (f"-{days} days",),
    )
    return {"deleted_runs": deleted, "retention_days": days}


def delete_all(ctx: Context, scopes: list[str]) -> str:
    allowed = {"database", "exports", "logs", "backups"}
    unknown = set(scopes) - allowed
    if unknown:
        raise Validation(f"Unknown delete scope: {', '.join(sorted(unknown))}")
    with ctx.db.transaction() as conn:
        for table in _USER_TABLES:
            conn.execute(f"DELETE FROM {table}")
        conn.execute("DELETE FROM worker_lease")
        conn.execute("DELETE FROM ops_run")
        conn.execute("DELETE FROM setting")
    ctx.db.execute("VACUUM")
    for scope in scopes:
        directory = {
            "exports": ctx.settings.exports_dir,
            "logs": ctx.settings.logs_dir,
            "backups": ctx.settings.backups_dir,
        }.get(scope)
        if directory is not None and directory.exists():
            for child in directory.iterdir():
                if child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)
                else:
                    child.unlink(missing_ok=True)
    ctx.ops.audit("user", "data.deleted", "data", "all", {"scopes": scopes})
    return f"Deleted user data for scopes: {', '.join(scopes)}"
