"""Socratic Dojo use cases: load a spec, answer one step, read progress."""

from __future__ import annotations

import json
from typing import Any

from ..domain import dojo as dojo_domain
from ..domain.clock import parse_time, utc_now
from ..domain.errors import NotFound, Validation
from ..store.repositories.dojo import DojoRepo
from .context import Context


def _catalogue(ctx: Context) -> dict[str, Any]:
    folder = ctx.settings.resources_dir / "dojo"
    merged: dict[str, Any] = {}
    if not folder.is_dir():
        return merged
    for path in sorted(folder.glob("*.json")):
        merged.update(json.loads(path.read_text(encoding="utf-8")))
    return merged


def spec_for(ctx: Context, problem_id: str) -> dict[str, Any] | None:
    if not problem_id:
        return None
    return _catalogue(ctx).get(problem_id)


def _problem_id(ctx: Context, session: dict[str, Any]) -> str:
    if session.get("problem_id"):
        return str(session["problem_id"])
    if session.get("variant_id"):
        variant = ctx.variants.get(str(session["variant_id"]))
        if variant and variant.get("parent_problem_id"):
            return str(variant["parent_problem_id"])
    return ""


def state(ctx: Context, session_id: str) -> dict[str, Any]:
    session = ctx.sessions.get(session_id)
    if session is None:
        raise NotFound("Session")
    problem_id = _problem_id(ctx, session)
    spec = spec_for(ctx, problem_id)
    repo = DojoRepo(ctx.db)
    answers = repo.answers(session_id)
    problem = ctx.problems.get(problem_id) if problem_id else None
    variant = ctx.variants.get(str(session["variant_id"])) if session.get("variant_id") else None
    if spec is None:
        return {
            "session": session,
            "problem": _problem_view(problem),
            "variant": _variant_view(variant),
            "dojo": None,
            "tests": _tests_view(ctx, session),
            "hint_state": _hint_view(ctx, session_id),
            "hints": ctx.hints.for_session(session_id),
            "elapsed_seconds": _elapsed(session),
        }
    progress = dojo_domain.progress(spec, answers)
    return {
        "session": session,
        "problem": _problem_view(problem),
        "variant": _variant_view(variant),
        "dojo": progress,
        "tests": _tests_view(ctx, session),
        "hint_state": _hint_view(ctx, session_id),
        "hints": ctx.hints.for_session(session_id),
        "elapsed_seconds": _elapsed(session),
    }


def answer(ctx: Context, session_id: str, step_id: str, value: Any) -> dict[str, Any]:
    session = ctx.sessions.get(session_id)
    if session is None:
        raise NotFound("Session")
    problem_id = _problem_id(ctx, session)
    spec = spec_for(ctx, problem_id)
    if spec is None:
        raise Validation("This problem has no dojo yet; use the free-form practice view.")
    if step_id not in (spec.get("steps") or {}):
        raise Validation(f"Unknown dojo step: {step_id}")
    result = dojo_domain.evaluate(spec, step_id, value)
    DojoRepo(ctx.db).record(
        session_id,
        step_id,
        value,
        result.passed,
        result.score,
        result.feedback,
    )
    ctx.audit(
        "dojo.answered",
        "session",
        session_id,
        {"step": step_id, "passed": result.passed},
    )
    return {
        "result": result.as_dict(),
        "state": state(ctx, session_id),
    }


def summary(ctx: Context, session_id: str) -> dict[str, Any]:
    """Dojo performance folded into a plain dict for evidence and reports."""
    data = state(ctx, session_id)
    dojo = data.get("dojo") or {}
    return {
        "passed": dojo.get("passed", 0),
        "total": dojo.get("total", 0),
        "score": dojo.get("score", 0),
        "steps": [
            {"id": step["id"], "passed": step["passed"]}
            for step in dojo.get("steps", [])
        ],
    }


def _elapsed(session: dict[str, Any]) -> int:
    started = parse_time(session.get("started_at"))
    now = parse_time(utc_now())
    if not started or not now:
        return 0
    return max(0, int((now - started).total_seconds()))


def _problem_view(problem: dict[str, Any] | None) -> dict[str, Any] | None:
    if not problem:
        return None
    return {
        key: problem.get(key)
        for key in (
            "id",
            "title",
            "difficulty",
            "attribution",
            "license",
            "statement",
            "starter_code",
            "examples",
            "constraints",
        )
    }


def _variant_view(variant: dict[str, Any] | None) -> dict[str, Any] | None:
    if not variant:
        return None
    return {
        "id": variant.get("id"),
        "statement": variant.get("statement"),
        "surface": variant.get("surface"),
    }


def _tests_view(ctx: Context, session: dict[str, Any]) -> dict[str, Any]:
    from .practice import _tests_for  # reuse the single source of test specs

    tests = _tests_for(ctx, session)
    return {
        "kind": tests.get("kind"),
        "entry": tests.get("entry"),
        "cases": [{"name": case.get("name")} for case in tests.get("cases", [])],
    }


def _hint_view(ctx: Context, session_id: str) -> dict[str, Any]:
    from .practice import _hint_view as practice_hint_view

    session = ctx.sessions.get(session_id) or {}
    hints = ctx.hints.for_session(session_id)
    return practice_hint_view(ctx, session, hints)
