"""Persistence for Socratic Dojo answers."""

from __future__ import annotations

from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from ..database import Database
from .base import dumps, hydrate


class DojoRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def answers(self, session_id: str) -> dict[str, dict[str, Any]]:
        rows = self.db.query("SELECT * FROM dojo_answer WHERE session_id = ?", (session_id,))
        return {str(row["step"]): hydrate(row, "answer") for row in rows}

    def record(
        self,
        session_id: str,
        step: str,
        answer: Any,
        passed: bool,
        score: float,
        feedback: str,
    ) -> dict[str, Any]:
        existing = self.db.query_one(
            "SELECT * FROM dojo_answer WHERE session_id = ? AND step = ?", (session_id, step)
        )
        if existing:
            self.db.execute(
                "UPDATE dojo_answer SET answer_json = ?, passed = ?, score = ?, feedback = ?, "
                "created_at = ? WHERE id = ?",
                (dumps(answer), 1 if passed else 0, float(score), feedback, utc_now(), existing["id"]),
            )
            row = self.db.query_one("SELECT * FROM dojo_answer WHERE id = ?", (existing["id"],))
        else:
            answer_id = new_id("dojo")
            self.db.execute(
                "INSERT INTO dojo_answer(id, session_id, step, answer_json, passed, score, feedback, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    answer_id,
                    session_id,
                    step,
                    dumps(answer),
                    1 if passed else 0,
                    float(score),
                    feedback,
                    utc_now(),
                ),
            )
            row = self.db.query_one("SELECT * FROM dojo_answer WHERE id = ?", (answer_id,))
        return hydrate(row or {}, "answer")
