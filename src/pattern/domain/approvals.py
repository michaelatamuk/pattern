"""Approval hashing, human-actor policy, expiry and safe execution paths."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .clock import parse_time
from .errors import Forbidden, StateError

AGENT_ACTORS = frozenset(
    {"agent", "model", "worker", "system", "pattern", "ai", "bot", "scheduler", "automation"}
)


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def payload_hash(action: str, entity_type: str, entity_id: str, payload: dict[str, Any]) -> str:
    envelope = {
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "payload": payload,
    }
    return "sha256:" + hashlib.sha256(canonical_json(envelope).encode("utf-8")).hexdigest()


def is_agent(actor: str) -> bool:
    return (actor or "").strip().lower() in AGENT_ACTORS


def require_human(actor: str) -> None:
    if not actor or is_agent(actor):
        raise Forbidden("An agent or service cannot decide an approval; a human action is required.")


def is_expired(expires_at: str | None, now: datetime | None = None) -> bool:
    parsed = parse_time(expires_at)
    if parsed is None:
        return False
    return parsed <= (now or datetime.now(UTC))


def require_executable(
    status: str,
    expires_at: str | None,
    stored_hash: str,
    provided_hash: str,
    *,
    now: datetime | None = None,
) -> None:
    if status != "approved":
        if status == "pending":
            raise StateError("The approval has not been decided yet.")
        raise StateError(f"Cannot execute an approval in status {status!r}.")
    if is_expired(expires_at, now):
        raise StateError("The approval has expired; request a new one.")
    if not stored_hash or stored_hash != provided_hash:
        raise StateError("The approval payload changed; request a new approval.")


def safe_export_path(base: Path, name: str) -> Path:
    """Resolve a file name under the export directory, refusing traversal."""
    clean = (name or "").strip()
    if not clean or clean in {".", ".."}:
        raise StateError("An export file name is required.")
    candidate = Path(clean)
    if candidate.is_absolute() or candidate.name != clean or ".." in candidate.parts:
        raise StateError("Export paths must be a plain file name under the export directory.")
    base = base.resolve()
    target = (base / candidate).resolve()
    if target.parent != base:
        raise StateError("Export path escapes the export directory.")
    return target
