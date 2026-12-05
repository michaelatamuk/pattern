"""Operations repositories: lease, ops runs, audit, settings, journal and mocks."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from ...domain.clock import parse_time, utc_now
from ...domain.ids import new_id
from ..database import Database
from .base import dumps, hydrate


class OpsRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    # -- worker lease ----------------------------------------------------
    def acquire_lease(self, holder: str, ttl_seconds: int = 900) -> bool:
        now = datetime.now(UTC)
        expires = (now + timedelta(seconds=ttl_seconds)).isoformat(timespec="seconds")
        with self.db.transaction() as conn:
            row = conn.execute("SELECT * FROM worker_lease LIMIT 1").fetchone()
            if row is not None:
                current = parse_time(row["expires_at"])
                if current is not None and current > now and row["holder"] != holder:
                    return False
                conn.execute(
                    "UPDATE worker_lease SET holder = ?, acquired_at = ?, expires_at = ?, renewed_at = ? "
                    "WHERE id = ?",
                    (holder, now.isoformat(timespec="seconds"), expires, now.isoformat(timespec="seconds"), row["id"]),
                )
            else:
                conn.execute(
                    "INSERT INTO worker_lease(id, holder, acquired_at, expires_at, renewed_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        new_id("lease"),
                        holder,
                        now.isoformat(timespec="seconds"),
                        expires,
                        now.isoformat(timespec="seconds"),
                    ),
                )
        return True

    def renew_lease(self, holder: str, ttl_seconds: int = 900) -> bool:
        now = datetime.now(UTC)
        expires = (now + timedelta(seconds=ttl_seconds)).isoformat(timespec="seconds")
        updated = self.db.execute(
            "UPDATE worker_lease SET expires_at = ?, renewed_at = ? WHERE holder = ?",
            (expires, now.isoformat(timespec="seconds"), holder),
        )
        return updated > 0

    def release_lease(self, holder: str) -> None:
        self.db.execute("DELETE FROM worker_lease WHERE holder = ?", (holder,))

    def lease_status(self) -> dict[str, Any]:
        row = self.db.query_one("SELECT * FROM worker_lease LIMIT 1")
        if not row:
            return {"held": False}
        expires = parse_time(row["expires_at"])
        return {
            "held": bool(expires and expires > datetime.now(UTC)),
            "holder": row["holder"],
            "expires_at": row["expires_at"],
            "renewed_at": row["renewed_at"],
        }

    # -- ops runs --------------------------------------------------------
    def create_ops_run(self, kind: str) -> str:
        run_id = new_id("ops")
        self.db.execute(
            "INSERT INTO ops_run(id, kind, started_at, status) VALUES (?, ?, ?, 'running')",
            (run_id, kind, utc_now()),
        )
        return run_id

    def finish_ops_run(self, run_id: str, status: str, detail: dict[str, Any] | None = None) -> None:
        self.db.execute(
            "UPDATE ops_run SET status = ?, ended_at = ?, detail_json = ? WHERE id = ?",
            (status, utc_now(), dumps(detail or {}), run_id),
        )

    def list_ops_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT * FROM ops_run ORDER BY started_at DESC LIMIT ?", (limit,))
        return [hydrate(row, "detail") for row in rows]

    # -- audit / settings ------------------------------------------------
    def audit(
        self,
        actor: str,
        action: str,
        entity_type: str,
        entity_id: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        self.db.execute(
            "INSERT INTO audit_event(id, actor, action, entity_type, entity_id, detail_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (new_id("aud"), actor, action, entity_type, entity_id, dumps(detail or {}), utc_now()),
        )

    def audit_events(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT * FROM audit_event ORDER BY created_at DESC LIMIT ?", (limit,))
        return [hydrate(row, "detail") for row in rows]

    def get_setting(self, key: str) -> Any:
        row = self.db.query_one("SELECT value_json FROM setting WHERE key = ?", (key,))
        if not row:
            return None
        import json

        return json.loads(row["value_json"])

    def put_setting(self, key: str, value: Any) -> None:
        self.db.execute(
            "INSERT INTO setting(key, value_json, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at",
            (key, dumps(value), utc_now()),
        )

    def counts(self) -> dict[str, int]:
        tables = {
            "patterns": "pattern",
            "problems": "problem",
            "variants": "variant",
            "sessions": "session",
            "evidence": "evidence",
            "reviews": "review",
            "reports": "report",
            "approvals": "approval",
            "agent_runs": "agent_run",
            "journal": "journal",
            "mocks": "mock",
        }
        result: dict[str, int] = {}
        for label, table in tables.items():
            row = self.db.query_one(f"SELECT COUNT(*) AS n FROM {table}")
            result[label] = int(row["n"]) if row else 0
        return result


class JournalRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add(self, item: dict[str, Any]) -> dict[str, Any]:
        journal_id = new_id("jrn")
        self.db.execute(
            "INSERT INTO journal(id, pattern_id, session_id, assumption, failed_edge_case, "
            "recurring_bug, next_time, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                journal_id,
                item.get("pattern_id"),
                item.get("session_id"),
                item.get("assumption", ""),
                item.get("failed_edge_case", ""),
                item.get("recurring_bug", ""),
                item.get("next_time", ""),
                utc_now(),
            ),
        )
        return self.db.query_one("SELECT * FROM journal WHERE id = ?", (journal_id,)) or {}

    def list(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.db.query("SELECT * FROM journal ORDER BY created_at DESC LIMIT ?", (limit,))


class MockRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(self, item: dict[str, Any]) -> dict[str, Any]:
        mock_id = new_id("mock")
        self.db.execute(
            "INSERT INTO mock(id, company, role, pattern_id, started_at, status, transcript_json, "
            "rubric_json, feedback, agent_run_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, 'active', '[]', '{}', '', ?, ?)",
            (
                mock_id,
                item.get("company", ""),
                item.get("role", ""),
                item.get("pattern_id", "two-pointers"),
                utc_now(),
                item.get("agent_run_id"),
                utc_now(),
            ),
        )
        return self.get(mock_id) or {}

    def get(self, mock_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM mock WHERE id = ?", (mock_id,))
        if not row:
            return None
        row = hydrate(row, "transcript", "rubric")
        return row

    def append(self, mock_id: str, role: str, content: str) -> dict[str, Any]:
        current = self.get(mock_id) or {}
        transcript = list(current.get("transcript", []))
        transcript.append({"role": role, "content": content, "at": utc_now()})
        self.db.execute(
            "UPDATE mock SET transcript_json = ? WHERE id = ?", (dumps(transcript), mock_id)
        )
        return self.get(mock_id) or {}

    def finish(self, mock_id: str, rubric: dict[str, Any], feedback: str) -> dict[str, Any]:
        self.db.execute(
            "UPDATE mock SET status = 'done', ended_at = ?, rubric_json = ?, feedback = ? WHERE id = ?",
            (utc_now(), dumps(rubric), feedback, mock_id),
        )
        return self.get(mock_id) or {}

    def list(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT * FROM mock ORDER BY started_at DESC LIMIT ?", (limit,))
        return [hydrate(row, "transcript", "rubric") for row in rows]
