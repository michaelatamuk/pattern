"""Governance repositories: approvals, reports and claims."""

from __future__ import annotations

from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from ..database import Database
from .base import dumps, hydrate


class ApprovalRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(self, item: dict[str, Any]) -> dict[str, Any]:
        approval_id = new_id("appr")
        self.db.execute(
            "INSERT INTO approval(id, action, entity_type, entity_id, payload_json, payload_hash, "
            "status, requested_by, idempotency_key, requested_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?)",
            (
                approval_id,
                item["action"],
                item["entity_type"],
                item["entity_id"],
                dumps(item["payload"]),
                item["payload_hash"],
                item.get("requested_by", ""),
                item["idempotency_key"],
                utc_now(),
                item.get("expires_at"),
            ),
        )
        return self.get(approval_id) or {}

    def get(self, approval_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM approval WHERE id = ?", (approval_id,))
        return hydrate(row, "payload") if row else None

    def by_idempotency(self, key: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM approval WHERE idempotency_key = ?", (key,))
        return hydrate(row, "payload") if row else None

    def list(self, status: str = "", limit: int = 50) -> list[dict[str, Any]]:
        if status:
            rows = self.db.query(
                "SELECT * FROM approval WHERE status = ? ORDER BY requested_at DESC LIMIT ?",
                (status, limit),
            )
        else:
            rows = self.db.query(
                "SELECT * FROM approval ORDER BY requested_at DESC LIMIT ?", (limit,)
            )
        return [hydrate(row, "payload") for row in rows]

    def decide(self, approval_id: str, status: str, actor: str, note: str = "") -> dict[str, Any]:
        self.db.execute(
            "UPDATE approval SET status = ?, actor = ?, note = ?, decided_at = ? WHERE id = ?",
            (status, actor, note, utc_now(), approval_id),
        )
        return self.get(approval_id) or {}

    def mark_executed(self, approval_id: str, ref: str) -> None:
        self.db.execute(
            "UPDATE approval SET status = 'executed', executed_at = ?, executed_ref = ? WHERE id = ?",
            (utc_now(), ref, approval_id),
        )

    def count(self, status: str = "") -> int:
        if status:
            row = self.db.query_one("SELECT COUNT(*) AS n FROM approval WHERE status = ?", (status,))
        else:
            row = self.db.query_one("SELECT COUNT(*) AS n FROM approval")
        return int(row["n"]) if row else 0


class ReportRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(self, payload: dict[str, Any], payload_hash: str) -> dict[str, Any]:
        report_id = new_id("rep")
        self.db.execute(
            "INSERT INTO report(id, generated_at, payload_json, payload_hash, status, created_at) "
            "VALUES (?, ?, ?, ?, 'draft', ?)",
            (report_id, utc_now(), dumps(payload), payload_hash, utc_now()),
        )
        return self.get(report_id) or {}

    def get(self, report_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM report WHERE id = ?", (report_id,))
        return hydrate(row, "payload") if row else None

    def latest(self) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM report ORDER BY created_at DESC LIMIT 1")
        return self.get(str(row["id"])) if row else None

    def attach_approval(self, report_id: str, approval_id: str, status: str = "awaiting_approval") -> None:
        self.db.execute(
            "UPDATE report SET approval_id = ?, status = ? WHERE id = ?",
            (approval_id, status, report_id),
        )

    def mark(self, report_id: str, status: str) -> None:
        self.db.execute("UPDATE report SET status = ? WHERE id = ?", (status, report_id))

    def count(self) -> int:
        row = self.db.query_one("SELECT COUNT(*) AS n FROM report")
        return int(row["n"]) if row else 0


class ClaimRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add_many(self, report_id: str, claims: list[dict[str, Any]]) -> None:
        with self.db.transaction() as conn:
            for claim in claims:
                conn.execute(
                    "INSERT INTO claim(id, report_id, text, claimed_level, evidence_ids_json, "
                    "validation, reasons_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        new_id("claim"),
                        report_id,
                        claim["text"],
                        claim["claimed_level"],
                        dumps(claim.get("evidence_ids", [])),
                        claim["validation"],
                        dumps(claim.get("reasons", [])),
                        utc_now(),
                    ),
                )

    def for_report(self, report_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM claim WHERE report_id = ? ORDER BY created_at", (report_id,)
        )
        return [hydrate(row, "evidence_ids", "reasons") for row in rows]
