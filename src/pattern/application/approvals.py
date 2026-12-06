"""Approval use cases: request, human decision, and idempotent execution."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from ..domain.approvals import (
    is_expired,
    payload_hash,
    require_executable,
    require_human,
    safe_export_path,
)
from ..domain.errors import NotFound, StateError, Validation
from .context import Context


def request(
    ctx: Context,
    *,
    action: str,
    entity_type: str,
    entity_id: str,
    payload: dict[str, Any],
    requested_by: str = "agent",
    ttl_hours: int = 24,
) -> dict[str, Any]:
    digest = payload_hash(action, entity_type, entity_id, payload)
    idempotency_key = f"{action}:{digest}"
    existing = ctx.approvals.by_idempotency(idempotency_key)
    if existing:
        return existing
    expires = (datetime.now(UTC) + timedelta(hours=ttl_hours)).isoformat(timespec="seconds")
    approval = ctx.approvals.create(
        {
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "payload": payload,
            "payload_hash": digest,
            "requested_by": requested_by,
            "idempotency_key": idempotency_key,
            "expires_at": expires,
        }
    )
    ctx.audit("approval.requested", "approval", str(approval["id"]), {"action": action})
    return approval


def list_approvals(ctx: Context, status: str = "", limit: int = 50) -> list[dict[str, Any]]:
    return ctx.approvals.list(status=status, limit=limit)


def get(ctx: Context, approval_id: str) -> dict[str, Any]:
    approval = ctx.approvals.get(approval_id)
    if approval is None:
        raise NotFound("Approval")
    return approval


def decide(ctx: Context, approval_id: str, decision: str, actor: str, note: str = "") -> dict[str, Any]:
    require_human(actor)
    if decision not in {"approved", "rejected"}:
        raise Validation("Decision must be approved or rejected")
    approval = get(ctx, approval_id)
    if approval["status"] != "pending":
        raise StateError(f"This approval is already {approval['status']}.")
    if is_expired(approval.get("expires_at")):
        raise StateError("This approval has expired; request a new one.")
    result = ctx.approvals.decide(approval_id, decision, actor, note)
    ctx.audit(f"approval.{decision}", "approval", approval_id, {"actor": actor, "note": note})
    return result


def execute(ctx: Context, approval_id: str, actor: str) -> dict[str, Any]:
    require_human(actor)
    approval = get(ctx, approval_id)
    if approval.get("executed_ref"):
        return {"approval": approval, "executed": approval["executed_ref"], "idempotent": True}
    require_executable(
        str(approval["status"]),
        approval.get("expires_at"),
        str(approval["payload_hash"]),
        str(approval["payload_hash"]),
    )
    action = str(approval["action"])
    payload = approval.get("payload") or {}
    if action == "report.export":
        result = _execute_report_export(ctx, approval, payload, actor)
    elif action == "data.delete":
        from .data import delete_all

        result = delete_all(ctx, scopes=payload.get("scopes") or ["exports", "logs", "database"])
    else:
        raise StateError(f"No executor is registered for {action}.")
    ctx.approvals.mark_executed(approval_id, str(result))
    ctx.audit("approval.executed", "approval", approval_id, {"action": action, "ref": str(result)})
    return {
        "approval": ctx.approvals.get(approval_id),
        "executed": str(result),
        "idempotent": False,
    }


def _execute_report_export(
    ctx: Context,
    approval: dict[str, Any],
    payload: dict[str, Any],
    actor: str,
) -> str:
    report = ctx.reports.get(str(payload.get("report_id") or ""))
    if report is None:
        raise NotFound("Report")
    from ..domain.evidence import evidence_hash

    actual = evidence_hash(report["payload"])
    if actual != payload.get("report_hash") or actual != report["payload_hash"]:
        raise StateError("The report changed since approval; request a new approval.")
    filename = str(payload.get("filename") or "pattern-report.md")
    target = safe_export_path(ctx.settings.exports_dir, filename)
    target.parent.mkdir(parents=True, exist_ok=True)
    body = _report_markdown(report)
    target.write_text(body, encoding="utf-8")
    ctx.reports.mark(str(report["id"]), "exported")
    ctx.audit("report.exported", "report", str(report["id"]), {"path": str(target), "actor": actor})
    return str(target)


def _report_markdown(report: dict[str, Any]) -> str:
    payload = report.get("payload") or {}
    lines = [
        "# Pattern progress report",
        "",
        f"Generated: {payload.get('generated_at', report.get('generated_at', ''))}",
        f"Target role: {(payload.get('profile') or {}).get('target_role', 'not set')}",
        f"Readiness heuristic: {(payload.get('readiness') or {}).get('score', 0)}/100 "
        f"({(payload.get('readiness') or {}).get('label', '')})",
        "",
        "> This is a heuristic from your local evidence, not an interview guarantee.",
        "",
        "## Patterns",
        "",
        "| Pattern | Level | Score | Evidence |",
        "|---|---|---|---|",
    ]
    for card in payload.get("patterns", []):
        lines.append(
            f"| {card.get('name')} | {card.get('level')} | {card.get('score')} | {card.get('evidence_count')} |"
        )
    lines.extend(["", "## Metrics", ""])
    for key, value in (payload.get("metrics") or {}).items():
        if key != "note":
            lines.append(f"- {key.replace('_', ' ')}: {value}")
    lines.extend(
        [
            "",
            "## Evidence",
            "",
            "Every level above is projected from the local evidence ledger. "
            "Claims that could not be grounded are marked needs_review or rejected.",
            "",
        ]
    )
    return "\n".join(lines)
