"""Catalogue use cases: import a user-pasted problem page and add user problems."""

from __future__ import annotations

from typing import Any

from ..adapters.fetcher import Fetcher
from ..domain.errors import Validation
from ..domain.judge import validate_tests
from .context import Context


def import_url(url: str, fetcher: Fetcher | None = None) -> dict[str, Any]:
    """Fetch exactly one page the user pasted. Never crawls, never stores silently."""
    page = (fetcher or Fetcher()).fetch(url)
    return page.as_dict()


def create_problem(ctx: Context, data: dict[str, Any]) -> dict[str, Any]:
    title = str(data.get("title") or "").strip()
    statement = str(data.get("statement") or "").strip()
    if not title or not statement:
        raise Validation("A title and statement are required.")
    pattern_id = str(data.get("primary_pattern") or "arrays")
    if ctx.patterns.get(pattern_id) is None:
        raise Validation(f"Unknown pattern: {pattern_id}")
    tests = data.get("tests") or {}
    validate_tests(tests)
    problem = ctx.problems.create(
        {
            "title": title,
            "statement": statement,
            "source_kind": str(data.get("source_kind") or "user"),
            "source_url": str(data.get("source_url") or ""),
            "difficulty": str(data.get("difficulty") or "medium"),
            "primary_pattern": pattern_id,
            "patterns": data.get("patterns") or [pattern_id],
            "examples": data.get("examples") or [],
            "constraints": data.get("constraints") or [],
            "starter_code": data.get("starter_code") or {},
            "tests": tests,
            "hints": data.get("hints") or [],
            "reference_solution": str(data.get("reference_solution") or ""),
            "attribution": str(data.get("attribution") or "User-provided"),
            "license": str(data.get("license") or "user-provided"),
        }
    )
    ctx.audit("problem.created", "problem", str(problem["id"]), {"source": problem["source_kind"]})
    return problem
