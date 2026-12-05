"""Practice repositories: sessions, hints, evidence, reviews and mastery notes."""

from __future__ import annotations

from typing import Any

from ...domain.clock import utc_now
from ...domain.evidence import evidence_hash
from ...domain.ids import new_id
from ..database import Database
from .base import dumps, hydrate


class SessionRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(self, item: dict[str, Any]) -> dict[str, Any]:
        session_id = new_id("ses")
        now = utc_now()
        self.db.execute(
            "INSERT INTO session(id, problem_id, variant_id, pattern_id, language, code, status, "
            "started_at, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?, ?)",
            (
                session_id,
                item.get("problem_id"),
                item.get("variant_id"),
                item["pattern_id"],
                item.get("language", "python"),
                item.get("code", ""),
                now,
                now,
                now,
            ),
        )
        return self.get(session_id) or {}

    def get(self, session_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM session WHERE id = ?", (session_id,))
        if not row:
            return None
        row["solution_revealed"] = bool(row.get("solution_revealed"))
        row["pasted"] = bool(row.get("pasted"))
        return hydrate(row, "explanation_rubric")

    def update(self, session_id: str, fields: dict[str, Any]) -> None:
        allowed = {
            "code",
            "status",
            "ended_at",
            "hints_used",
            "tests_passed",
            "tests_total",
            "complexity",
            "explanation",
            "explanation_rubric",
            "time_spent_seconds",
            "solution_revealed",
            "pasted",
            "language",
        }
        values = {key: value for key, value in fields.items() if key in allowed}
        if not values:
            return
        if "explanation_rubric" in values:
            values["explanation_rubric_json"] = dumps(values.pop("explanation_rubric"))
        if "solution_revealed" in values:
            values["solution_revealed"] = 1 if values["solution_revealed"] else 0
        if "pasted" in values:
            values["pasted"] = 1 if values["pasted"] else 0
        assignments = ", ".join(f"{key} = ?" for key in values)
        self.db.execute(
            f"UPDATE session SET {assignments}, updated_at = ? WHERE id = ?",
            (*values.values(), utc_now(), session_id),
        )

    def list(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT * FROM session ORDER BY created_at DESC LIMIT ?", (limit,))
        return [hydrate(row, "explanation_rubric") for row in rows]

    def count_for_pattern(self, pattern_id: str) -> int:
        row = self.db.query_one("SELECT COUNT(*) AS n FROM session WHERE pattern_id = ?", (pattern_id,))
        return int(row["n"]) if row else 0


class HintRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add(self, session_id: str, level: int, text: str, reason: str) -> dict[str, Any]:
        hint_id = new_id("hint")
        self.db.execute(
            "INSERT INTO hint(id, session_id, level, text, requested_at, policy_reason) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (hint_id, session_id, level, text, utc_now(), reason),
        )
        return self.get(hint_id) or {}

    def get(self, hint_id: str) -> dict[str, Any] | None:
        return self.db.query_one("SELECT * FROM hint WHERE id = ?", (hint_id,))

    def for_session(self, session_id: str) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT * FROM hint WHERE session_id = ? ORDER BY requested_at", (session_id,)
        )

    def levels_for_pattern(self, pattern_id: str) -> list[int]:
        rows = self.db.query(
            "SELECT h.level FROM hint h JOIN session s ON s.id = h.session_id WHERE s.pattern_id = ?",
            (pattern_id,),
        )
        return [int(row["level"]) for row in rows]


class EvidenceRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add(self, item: dict[str, Any]) -> dict[str, Any]:
        payload = item["payload"]
        digest = evidence_hash({"kind": item["kind"], "payload": payload})
        existing = self.db.query_one("SELECT * FROM evidence WHERE payload_hash = ?", (digest,))
        if existing:
            return hydrate(existing, "payload")
        evidence_id = new_id("ev")
        self.db.execute(
            "INSERT INTO evidence(id, pattern_id, problem_id, variant_id, session_id, kind, quality, "
            "payload_json, payload_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                evidence_id,
                item["pattern_id"],
                item.get("problem_id"),
                item.get("variant_id"),
                item.get("session_id"),
                item["kind"],
                float(item.get("quality", 1.0)),
                dumps(payload),
                digest,
                utc_now(),
            ),
        )
        return self.get(evidence_id) or {}

    def get(self, evidence_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM evidence WHERE id = ?", (evidence_id,))
        return hydrate(row, "payload") if row else None

    def for_pattern(self, pattern_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM evidence WHERE pattern_id = ? ORDER BY created_at", (pattern_id,)
        )
        return [hydrate(row, "payload") for row in rows]

    def for_ids(self, ids: list[str]) -> list[dict[str, Any]]:
        if not ids:
            return []
        marks = ",".join("?" for _ in ids)
        rows = self.db.query(f"SELECT * FROM evidence WHERE id IN ({marks})", tuple(ids))
        return [hydrate(row, "payload") for row in rows]

    def all(self, limit: int = 500) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT * FROM evidence ORDER BY created_at DESC LIMIT ?", (limit,))
        return [hydrate(row, "payload") for row in rows]

    def count(self) -> int:
        row = self.db.query_one("SELECT COUNT(*) AS n FROM evidence")
        return int(row["n"]) if row else 0


class ReviewRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(self, item: dict[str, Any]) -> dict[str, Any]:
        review_id = new_id("rev")
        self.db.execute(
            "INSERT INTO review(id, pattern_id, evidence_id, variant_id, interval_days, due_at, "
            "status, recall_prompt, created_at) VALUES (?, ?, ?, ?, ?, ?, 'due', ?, ?)",
            (
                review_id,
                item["pattern_id"],
                item.get("evidence_id"),
                item.get("variant_id"),
                int(item.get("interval_days", 1)),
                item["due_at"],
                item.get("recall_prompt", ""),
                utc_now(),
            ),
        )
        return self.get(review_id) or {}

    def get(self, review_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM review WHERE id = ?", (review_id,))
        return hydrate(row, "result") if row else None

    def due(self, now: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM review WHERE status = 'due' AND due_at <= ? ORDER BY due_at LIMIT ?",
            (now or utc_now(), limit),
        )
        return [hydrate(row, "result") for row in rows]

    def list(self, status: str = "", limit: int = 50) -> list[dict[str, Any]]:
        if status:
            rows = self.db.query(
                "SELECT * FROM review WHERE status = ? ORDER BY due_at LIMIT ?", (status, limit)
            )
        else:
            rows = self.db.query("SELECT * FROM review ORDER BY due_at LIMIT ?", (limit,))
        return [hydrate(row, "result") for row in rows]

    def complete(self, review_id: str, result: dict[str, Any]) -> None:
        self.db.execute(
            "UPDATE review SET status = 'done', completed_at = ?, result_json = ? WHERE id = ?",
            (utc_now(), dumps(result), review_id),
        )

    def latest_for_pattern(self, pattern_id: str) -> dict[str, Any] | None:
        row = self.db.query_one(
            "SELECT * FROM review WHERE pattern_id = ? ORDER BY created_at DESC LIMIT 1",
            (pattern_id,),
        )
        return hydrate(row, "result") if row else None

    def counts(self) -> dict[str, int]:
        rows = self.db.query("SELECT status, COUNT(*) AS n FROM review GROUP BY status")
        return {str(row["status"]): int(row["n"]) for row in rows}


class MasteryNoteRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self, pattern_id: str) -> dict[str, Any] | None:
        return self.db.query_one("SELECT * FROM mastery_note WHERE pattern_id = ?", (pattern_id,))

    def all(self) -> dict[str, dict[str, Any]]:
        return {str(row["pattern_id"]): row for row in self.db.query("SELECT * FROM mastery_note")}

    def upsert(self, pattern_id: str, data: dict[str, Any]) -> dict[str, Any]:
        current = self.get(pattern_id) or {}
        merged = {**current, **data}
        self.db.execute(
            "INSERT INTO mastery_note(pattern_id, user_confidence, user_override_level, note, updated_at) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(pattern_id) DO UPDATE SET "
            "user_confidence=excluded.user_confidence, user_override_level=excluded.user_override_level, "
            "note=excluded.note, updated_at=excluded.updated_at",
            (
                pattern_id,
                merged.get("user_confidence"),
                merged.get("user_override_level"),
                merged.get("note", ""),
                utc_now(),
            ),
        )
        return self.get(pattern_id) or {}
