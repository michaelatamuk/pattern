"""Agent trace repositories: runs, messages, tool calls and interrupts."""

from __future__ import annotations

from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from ..database import Database
from .base import dumps, hydrate


class AgentRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create_run(
        self,
        *,
        kind: str,
        goal: str,
        mission_id: str = "",
        model: str = "",
        provider: str = "",
        prompt_version: str = "1",
    ) -> dict[str, Any]:
        run_id = new_id("run")
        self.db.execute(
            "INSERT INTO agent_run(id, kind, mission_id, status, model, provider, prompt_version, goal) "
            "VALUES (?, ?, ?, 'queued', ?, ?, ?, ?)",
            (run_id, kind, mission_id or None, model, provider, prompt_version, goal),
        )
        return self.get_run(run_id) or {}

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        return self.db.query_one("SELECT * FROM agent_run WHERE id = ?", (run_id,))

    def update_run(self, run_id: str, fields: dict[str, Any]) -> None:
        allowed = {
            "status",
            "started_at",
            "ended_at",
            "tokens",
            "cost_usd",
            "error",
            "summary",
            "model",
            "provider",
            "state_json",
        }
        values = {key: value for key, value in fields.items() if key in allowed}
        if not values:
            return
        assignments = ", ".join(f"{key} = ?" for key in values)
        self.db.execute(f"UPDATE agent_run SET {assignments} WHERE id = ?", (*values.values(), run_id))

    def list_runs(self, limit: int = 30) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT * FROM agent_run ORDER BY COALESCE(started_at, '') DESC, id DESC LIMIT ?", (limit,)
        )

    def add_message(self, run_id: str, role: str, content: str) -> dict[str, Any]:
        message_id = new_id("msg")
        self.db.execute(
            "INSERT INTO agent_message(id, run_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)",
            (message_id, run_id, role, content, utc_now()),
        )
        return self.db.query_one("SELECT * FROM agent_message WHERE id = ?", (message_id,)) or {}

    def messages(self, run_id: str) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT * FROM agent_message WHERE run_id = ? ORDER BY created_at, id", (run_id,)
        )

    def start_tool_call(self, run_id: str, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        call_id = new_id("call")
        self.db.execute(
            "INSERT INTO agent_tool_call(id, run_id, name, arguments_json, status, started_at) "
            "VALUES (?, ?, ?, ?, 'running', ?)",
            (call_id, run_id, name, dumps(arguments), utc_now()),
        )
        return self.db.query_one("SELECT * FROM agent_tool_call WHERE id = ?", (call_id,)) or {}

    def finish_tool_call(
        self,
        call_id: str,
        *,
        status: str,
        result: dict[str, Any] | None = None,
        citations: list[dict[str, Any]] | None = None,
        error: str = "",
    ) -> None:
        payload = result if result is not None else {"error": error}
        self.db.execute(
            "UPDATE agent_tool_call SET status = ?, result_json = ?, citations_json = ?, ended_at = ? "
            "WHERE id = ?",
            (status, dumps(payload), dumps(citations or []), utc_now(), call_id),
        )

    def tool_calls(self, run_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM agent_tool_call WHERE run_id = ? ORDER BY started_at, id", (run_id,)
        )
        return [hydrate(row, "arguments", "result", "citations") for row in rows]

    def add_interrupt(self, run_id: str, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        interrupt_id = new_id("int")
        self.db.execute(
            "INSERT INTO agent_interrupt(id, run_id, kind, payload_json, status, created_at) "
            "VALUES (?, ?, ?, ?, 'pending', ?)",
            (interrupt_id, run_id, kind, dumps(payload), utc_now()),
        )
        return self.get_interrupt(interrupt_id) or {}

    def get_interrupt(self, interrupt_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM agent_interrupt WHERE id = ?", (interrupt_id,))
        return hydrate(row, "payload", "response") if row else None

    def pending_interrupt(self, run_id: str) -> dict[str, Any] | None:
        row = self.db.query_one(
            "SELECT * FROM agent_interrupt WHERE run_id = ? AND status = 'pending' "
            "ORDER BY created_at DESC LIMIT 1",
            (run_id,),
        )
        return hydrate(row, "payload", "response") if row else None

    def resolve_interrupt(self, interrupt_id: str, response: dict[str, Any]) -> None:
        self.db.execute(
            "UPDATE agent_interrupt SET status = 'resolved', response_json = ?, resolved_at = ? "
            "WHERE id = ?",
            (dumps(response), utc_now(), interrupt_id),
        )

    def interrupts(self, run_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM agent_interrupt WHERE run_id = ? ORDER BY created_at", (run_id,)
        )
        return [hydrate(row, "payload", "response") for row in rows]

    def detail(self, run_id: str) -> dict[str, Any] | None:
        run = self.get_run(run_id)
        if run is None:
            return None
        return {
            "run": run,
            "messages": self.messages(run_id),
            "tool_calls": self.tool_calls(run_id),
            "interrupts": self.interrupts(run_id),
        }

    def reconcile(self, stale_after_minutes: int = 30) -> int:
        from datetime import UTC, datetime, timedelta

        cutoff = (datetime.now(UTC) - timedelta(minutes=stale_after_minutes)).isoformat(timespec="seconds")
        return self.db.execute(
            "UPDATE agent_run SET status = 'failed', ended_at = ?, "
            "error = 'Reconciled after a crash or timeout' WHERE status IN ('running','queued') "
            "AND COALESCE(started_at, '') < ?",
            (utc_now(), cutoff),
        )

    def counts(self) -> dict[str, int]:
        rows = self.db.query("SELECT status, COUNT(*) AS n FROM agent_run GROUP BY status")
        return {str(row["status"]): int(row["n"]) for row in rows}
