"""Learner repositories: profile, plan and missions."""

from __future__ import annotations

from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from ..database import Database
from .base import dumps, hydrate


class ProfileRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM profile ORDER BY created_at LIMIT 1")
        return hydrate(row, "companies") if row else None

    def upsert(self, data: dict[str, Any]) -> dict[str, Any]:
        current = self.get()
        now = utc_now()
        if current is None:
            profile_id = new_id("prof")
            self.db.execute(
                "INSERT INTO profile(id, target_role, seniority, companies_json, timeline_weeks, "
                "weekly_hours, language, interview_date, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    profile_id,
                    data.get("target_role", ""),
                    data.get("seniority", ""),
                    dumps(data.get("companies", [])),
                    int(data.get("timeline_weeks", 6)),
                    int(data.get("weekly_hours", 8)),
                    data.get("language", "python"),
                    data.get("interview_date"),
                    now,
                    now,
                ),
            )
        else:
            merged = {**current, **data}
            self.db.execute(
                "UPDATE profile SET target_role=?, seniority=?, companies_json=?, "
                "timeline_weeks=?, weekly_hours=?, language=?, interview_date=?, updated_at=? "
                "WHERE id=?",
                (
                    merged.get("target_role", ""),
                    merged.get("seniority", ""),
                    dumps(merged.get("companies", [])),
                    int(merged.get("timeline_weeks", 6)),
                    int(merged.get("weekly_hours", 8)),
                    merged.get("language", "python"),
                    merged.get("interview_date"),
                    now,
                    current["id"],
                ),
            )
        return self.get() or {}


class PlanRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(
        self,
        *,
        profile_id: str,
        weeks: int,
        focus: list[str],
        items: list[dict[str, Any]],
        created_by: str = "agent",
    ) -> dict[str, Any]:
        plan_id = new_id("plan")
        now = utc_now()
        with self.db.transaction() as conn:
            conn.execute("UPDATE plan SET status = 'archived' WHERE status = 'active'")
            conn.execute(
                "INSERT INTO plan(id, profile_id, version, weeks, focus_json, status, created_by, created_at) "
                "VALUES (?, ?, ?, ?, ?, 'active', ?, ?)",
                (
                    plan_id,
                    profile_id,
                    self._next_version(conn),
                    weeks,
                    dumps(focus),
                    created_by,
                    now,
                ),
            )
            for item in items:
                conn.execute(
                    "INSERT INTO plan_item(id, plan_id, week, pattern_id, target_minutes, status) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        new_id("pitem"),
                        plan_id,
                        int(item["week"]),
                        item["pattern_id"],
                        int(item["target_minutes"]),
                        item.get("status", "planned"),
                    ),
                )
        return self.get(plan_id) or {}

    @staticmethod
    def _next_version(conn: Any) -> int:
        row = conn.execute("SELECT COALESCE(MAX(version), 0) + 1 AS v FROM plan").fetchone()
        return int(row["v"])

    def get(self, plan_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM plan WHERE id = ?", (plan_id,))
        if not row:
            return None
        row = hydrate(row, "focus")
        row["items"] = self.db.query(
            "SELECT * FROM plan_item WHERE plan_id = ? ORDER BY week, pattern_id", (plan_id,)
        )
        return row

    def current(self) -> dict[str, Any] | None:
        row = self.db.query_one(
            "SELECT * FROM plan WHERE status = 'active' ORDER BY created_at DESC LIMIT 1"
        )
        return self.get(str(row["id"])) if row else None

    def update_item(self, item_id: str, status: str) -> None:
        self.db.execute("UPDATE plan_item SET status = ? WHERE id = ?", (status, item_id))


class MissionRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(
        self,
        *,
        type: str,
        title: str,
        goal: str,
        due_at: str | None = None,
        steps: list[dict[str, Any]] | None = None,
        plan: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        mission_id = new_id("mis")
        now = utc_now()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO mission(id, type, title, goal, status, due_at, plan_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, 'proposed', ?, ?, ?, ?)",
                (mission_id, type, title, goal, due_at, dumps(plan or []), now, now),
            )
            for index, step in enumerate(steps or [], start=1):
                conn.execute(
                    "INSERT INTO mission_step(id, mission_id, seq, title, owner, status, due_at, "
                    "output_json, agent_run_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        new_id("step"),
                        mission_id,
                        index,
                        step["title"],
                        step.get("owner", "agent"),
                        step.get("status", "pending"),
                        step.get("due_at"),
                        dumps(step.get("output", {})),
                        step.get("agent_run_id"),
                    ),
                )
        self.add_event(mission_id, "mission.created", title)
        return self.get(mission_id) or {}

    def get(self, mission_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM mission WHERE id = ?", (mission_id,))
        if not row:
            return None
        row = hydrate(row, "plan")
        row["steps"] = self.db.query(
            "SELECT * FROM mission_step WHERE mission_id = ? ORDER BY seq", (mission_id,)
        )
        for step in row["steps"]:
            step.update(hydrate(step, "output"))
        row["events"] = self.db.query(
            "SELECT * FROM mission_event WHERE mission_id = ? ORDER BY created_at DESC LIMIT 30",
            (mission_id,),
        )
        return row

    def list(self, status: str = "", limit: int = 50) -> list[dict[str, Any]]:
        if status:
            rows = self.db.query(
                "SELECT * FROM mission WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                (status, limit),
            )
        else:
            rows = self.db.query(
                "SELECT * FROM mission ORDER BY created_at DESC LIMIT ?", (limit,)
            )
        return [hydrate(row, "plan") for row in rows]

    def active_for_today(self) -> dict[str, Any] | None:
        row = self.db.query_one(
            "SELECT * FROM mission WHERE status IN ('proposed','active','waiting') "
            "ORDER BY created_at DESC LIMIT 1"
        )
        return self.get(str(row["id"])) if row else None

    def update(self, mission_id: str, fields: dict[str, Any]) -> None:
        allowed = {"status", "title", "goal", "due_at"}
        values = {key: value for key, value in fields.items() if key in allowed}
        if not values:
            return
        assignments = ", ".join(f"{key} = ?" for key in values)
        self.db.execute(
            f"UPDATE mission SET {assignments}, updated_at = ? WHERE id = ?",
            (*values.values(), utc_now(), mission_id),
        )

    def update_step(self, step_id: str, fields: dict[str, Any]) -> None:
        allowed = {"status", "output", "agent_run_id", "due_at"}
        values = {key: value for key, value in fields.items() if key in allowed}
        if not values:
            return
        if "output" in values:
            values["output_json"] = dumps(values.pop("output"))
        assignments = ", ".join(f"{key} = ?" for key in values)
        self.db.execute(f"UPDATE mission_step SET {assignments} WHERE id = ?", (*values.values(), step_id))

    def add_event(self, mission_id: str, kind: str, summary: str, data: dict[str, Any] | None = None) -> None:
        self.db.execute(
            "INSERT INTO mission_event(id, mission_id, kind, summary, data_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (new_id("mev"), mission_id, kind, summary, dumps(data or {}), utc_now()),
        )

    def counts(self) -> dict[str, int]:
        rows = self.db.query("SELECT status, COUNT(*) AS n FROM mission GROUP BY status")
        return {str(row["status"]): int(row["n"]) for row in rows}
