"""Catalogue repositories: patterns, problems and variants."""

from __future__ import annotations

from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from ..database import Database
from .base import dumps, hydrate


class PatternRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def upsert_many(self, patterns: list[dict[str, Any]], edges: list[dict[str, Any]]) -> None:
        with self.db.transaction() as conn:
            for item in patterns:
                conn.execute(
                    "INSERT INTO pattern(id, name, family, description, difficulty) "
                    "VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET "
                    "name=excluded.name, family=excluded.family, "
                    "description=excluded.description, difficulty=excluded.difficulty",
                    (
                        item["id"],
                        item["name"],
                        item.get("family", "other"),
                        item.get("description", ""),
                        item.get("difficulty", "medium"),
                    ),
                )
            for edge in edges:
                conn.execute(
                    "INSERT INTO pattern_edge(source, target, strength, rationale) "
                    "VALUES (?, ?, ?, ?) ON CONFLICT(source, target) DO UPDATE SET "
                    "strength=excluded.strength, rationale=excluded.rationale",
                    (
                        edge["source"],
                        edge["target"],
                        edge.get("strength", "hard"),
                        edge.get("rationale", ""),
                    ),
                )

    def all_patterns(self) -> list[dict[str, Any]]:
        return self.db.query("SELECT * FROM pattern ORDER BY family, name")

    def get(self, pattern_id: str) -> dict[str, Any] | None:
        return self.db.query_one("SELECT * FROM pattern WHERE id = ?", (pattern_id,))

    def edges(self) -> list[dict[str, Any]]:
        return self.db.query("SELECT * FROM pattern_edge ORDER BY source, target")

    def count(self) -> int:
        row = self.db.query_one("SELECT COUNT(*) AS n FROM pattern")
        return int(row["n"]) if row else 0


class ProblemRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(self, item: dict[str, Any]) -> dict[str, Any]:
        problem_id = item.get("id") or new_id("prob")
        self.db.execute(
            "INSERT INTO problem(id, title, statement, source_kind, source_url, difficulty, "
            "primary_pattern, patterns_json, examples_json, constraints_json, starter_code_json, "
            "tests_json, hints_json, reference_solution, attribution, license, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                problem_id,
                item["title"],
                item["statement"],
                item.get("source_kind", "curated"),
                item.get("source_url", ""),
                item.get("difficulty", "easy"),
                item["primary_pattern"],
                dumps(item.get("patterns", [item["primary_pattern"]])),
                dumps(item.get("examples", [])),
                dumps(item.get("constraints", [])),
                dumps(item.get("starter_code", {})),
                dumps(item.get("tests", {})),
                dumps(item.get("hints", [])),
                item.get("reference_solution", ""),
                item.get("attribution", ""),
                item.get("license", "original"),
                utc_now(),
            ),
        )
        return self.get(problem_id) or {}

    def get(self, problem_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM problem WHERE id = ?", (problem_id,))
        if not row:
            return None
        row = hydrate(
            row,
            "patterns",
            "examples",
            "constraints",
            "starter_code",
            "tests",
            "hints",
        )
        return row

    def list(self, pattern_id: str = "", difficulty: str = "") -> list[dict[str, Any]]:
        sql = "SELECT * FROM problem WHERE 1=1"
        params: list[Any] = []
        if pattern_id:
            sql += " AND (primary_pattern = ? OR patterns_json LIKE ?)"
            params.extend([pattern_id, f'%"{pattern_id}"%'])
        if difficulty:
            sql += " AND difficulty = ?"
            params.append(difficulty)
        sql += " ORDER BY difficulty, title"
        return [
            hydrate(row, "patterns", "examples", "constraints", "starter_code", "tests", "hints")
            for row in self.db.query(sql, tuple(params))
        ]

    def count(self) -> int:
        row = self.db.query_one("SELECT COUNT(*) AS n FROM problem")
        return int(row["n"]) if row else 0


class VariantRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(self, item: dict[str, Any]) -> dict[str, Any]:
        variant_id = item.get("id") or new_id("var")
        self.db.execute(
            "INSERT INTO variant(id, parent_problem_id, pattern_id, statement, tests_json, "
            "reference_solution, surface, difficulty, source, generated_by_run, verified_at, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                variant_id,
                item.get("parent_problem_id"),
                item["pattern_id"],
                item["statement"],
                dumps(item["tests"]),
                item["reference_solution"],
                item.get("surface", ""),
                item.get("difficulty", "medium"),
                item.get("source", "curated"),
                item.get("generated_by_run"),
                item.get("verified_at"),
                utc_now(),
            ),
        )
        return self.get(variant_id) or {}

    def get(self, variant_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM variant WHERE id = ?", (variant_id,))
        return hydrate(row, "tests") if row else None

    def list_for_pattern(self, pattern_id: str, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM variant WHERE pattern_id = ? ORDER BY created_at DESC LIMIT ?",
            (pattern_id, limit),
        )
        return [hydrate(row, "tests") for row in rows]

    def first_verified(self, pattern_id: str, exclude_problem: str = "") -> dict[str, Any] | None:
        sql = "SELECT * FROM variant WHERE pattern_id = ? AND verified_at IS NOT NULL"
        params: list[Any] = [pattern_id]
        if exclude_problem:
            sql += " AND (parent_problem_id IS NULL OR parent_problem_id != ?)"
            params.append(exclude_problem)
        sql += " ORDER BY created_at LIMIT 1"
        row = self.db.query_one(sql, tuple(params))
        return hydrate(row, "tests") if row else None

    def mark_verified(self, variant_id: str) -> None:
        self.db.execute(
            "UPDATE variant SET verified_at = ? WHERE id = ?", (utc_now(), variant_id)
        )

    def count(self) -> int:
        row = self.db.query_one("SELECT COUNT(*) AS n FROM variant")
        return int(row["n"]) if row else 0
