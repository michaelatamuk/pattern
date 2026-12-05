"""Typed tools injected into the ReAct loop. Tools call application services only."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..application import practice, progress
from ..application import report as report_service
from ..application.context import Context
from ..domain.errors import PatternError
from .loop import Tool

OUTBOUND_TOOLS = {"request_report_export"}


def _ok(data: Any, citations: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {"ok": True, "data": data, "citations": citations or []}


def _err(exc: Exception) -> dict[str, Any]:
    if isinstance(exc, PatternError):
        return {"ok": False, "error": {"code": exc.code, "message": exc.message, "details": exc.details}}
    return {"ok": False, "error": {"code": "tool_error", "message": str(exc)[:500]}}


def _cite(kind: str, entity_id: str, quote: str = "") -> dict[str, Any]:
    return {"type": kind, "id": entity_id, "quote": quote[:300]}


def _make(
    name: str,
    description: str,
    schema: dict[str, Any],
    fn: Callable[..., dict[str, Any]],
    *,
    interrupt: str | None = None,
) -> Tool:
    def wrapper(**kwargs: Any) -> dict[str, Any]:
        try:
            return fn(**kwargs)
        except Exception as exc:
            return _err(exc)

    return Tool(name=name, description=description, parameters=schema, fn=wrapper, interrupt=interrupt)


def _object(properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required or [],
        "additionalProperties": False,
    }


def build_tools(ctx: Context) -> list[Tool]:
    def today() -> dict[str, Any]:
        from ..application.planning import brief

        data = brief(ctx)
        return _ok(
            {
                "date": data["date"],
                "mission": data["mission"],
                "due_reviews": len(data["due_reviews"]),
                "weak_patterns": [card["pattern"]["name"] for card in data["weak_patterns"]],
                "readiness": data["readiness"],
                "catch_up": data["catch_up"],
            }
        )

    def pattern_context(pattern_id: str) -> dict[str, Any]:
        card = progress.pattern_mastery(ctx, pattern_id)
        return _ok(
            {
                "pattern": card["pattern"],
                "level": card["level"],
                "score": card["score"],
                "gates": card["gates"],
                "reasons": card["reasons"],
                "evidence_count": card["evidence_count"],
                "next_review_at": card.get("next_review_at"),
            },
            [_cite("pattern", pattern_id, str(card["pattern"].get("name", "")))],
        )

    def get_problem(problem_id: str = "", pattern_id: str = "") -> dict[str, Any]:
        if problem_id:
            problem = ctx.problems.get(problem_id)
        else:
            items = ctx.problems.list(pattern_id=pattern_id) if pattern_id else []
            problem = items[0] if items else None
        if problem is None:
            return {"ok": False, "error": {"code": "not_found", "message": "No problem found."}}
        return _ok(
            {
                "id": problem["id"],
                "title": problem["title"],
                "statement": problem["statement"],
                "difficulty": problem["difficulty"],
                "examples": problem["examples"],
                "constraints": problem["constraints"],
                "hint_levels_available": len(problem.get("hints", [])),
            },
            [_cite("problem", str(problem["id"]), str(problem["title"]))],
        )

    def get_session_state(session_id: str) -> dict[str, Any]:
        data = practice.view(ctx, session_id)
        return _ok(
            {
                "session": data["session"],
                "problem": data["problem"],
                "variant": data["variant"],
                "hints": data["hints"],
                "hint_state": data["hint_state"],
                "tests": data["tests"],
            },
            [_cite("session", session_id)],
        )

    def start_practice(problem_id: str = "", variant_id: str = "") -> dict[str, Any]:
        data = practice.start_session(ctx, problem_id=problem_id, variant_id=variant_id)
        return _ok(data, [_cite("session", str(data["session"]["id"]))])

    def request_hint(session_id: str) -> dict[str, Any]:
        data = practice.request_hint(ctx, session_id)
        return _ok(data, [_cite("session", session_id)])

    def run_tests(session_id: str, code: str) -> dict[str, Any]:
        data = practice.run_tests(ctx, session_id, code)
        return _ok(data, [_cite("session", session_id)])

    def record_explanation(session_id: str, explanation: str, counterfactual: str = "") -> dict[str, Any]:
        rubric = practice.record_explanation(
            ctx, session_id, explanation, counterfactual=counterfactual
        )
        return _ok(rubric, [_cite("session", session_id)])

    def finish_session(session_id: str, complexity: str = "") -> dict[str, Any]:
        data = practice.finish_session(ctx, session_id, complexity=complexity)
        return _ok(
            {
                "session": data["session"],
                "evidence": [item.get("id") for item in data.get("created", [])],
                "mastery": {
                    key: data["mastery"].get(key)
                    for key in ("level", "score", "gates", "reasons")
                },
                "review": data.get("review"),
            },
            [_cite("session", session_id)],
        )

    def save_variant(
        pattern_id: str,
        parent_problem_id: str,
        statement: str,
        surface: str,
        tests: dict[str, Any],
        reference_solution: str,
    ) -> dict[str, Any]:
        parent = ctx.problems.get(parent_problem_id)
        if parent is None:
            return {"ok": False, "error": {"code": "not_found", "message": "Parent problem not found."}}
        verification = ctx.judge.verify_reference(reference_solution, tests)
        if not verification.ok:
            return {
                "ok": False,
                "error": {
                    "code": "variant_invalid",
                    "message": "The reference solution does not pass the variant tests.",
                    "details": verification.as_dict(),
                },
            }
        if not ctx.judge.is_discriminative(str(parent.get("reference_solution") or ""), tests):
            return {
                "ok": False,
                "error": {
                    "code": "variant_not_discriminative",
                    "message": "The parent's solution passes unchanged; change the surface or tests.",
                },
            }
        variant = ctx.variants.create(
            {
                "parent_problem_id": parent_problem_id,
                "pattern_id": pattern_id,
                "statement": statement,
                "surface": surface,
                "tests": tests,
                "reference_solution": reference_solution,
                "source": "generated",
                "verified_at": None,
            }
        )
        ctx.variants.mark_verified(str(variant["id"]))
        return _ok({"variant_id": variant["id"], "verified": True}, [_cite("variant", str(variant["id"]))])

    def ask_user(question: str, options: list[str] | None = None) -> dict[str, Any]:
        return {
            "ok": True,
            "data": {"asked": question},
            "interrupt": {"kind": "question", "question": question, "options": options or []},
        }

    def request_report_export(report_id: str, filename: str) -> dict[str, Any]:
        approval = report_service.request_export(ctx, report_id, filename)
        return {
            "ok": True,
            "data": {"approval_id": approval["id"], "status": approval["status"]},
            "interrupt": {
                "kind": "approval",
                "approval_id": approval["id"],
                "title": "Export mastery report",
                "payload": approval["payload"],
                "payload_hash": approval["payload_hash"],
            },
        }

    return [
        _make(
            "get_today_brief",
            "Read today's mission, due reviews, weak patterns and readiness. Use this before planning.",
            _object({}),
            today,
        ),
        _make(
            "get_pattern_context",
            "Read a pattern's mastery projection, gates and evidence count.",
            _object({"pattern_id": {"type": "string"}}, ["pattern_id"]),
            pattern_context,
        ),
        _make(
            "get_problem",
            "Read a problem statement and examples. Never read or reveal its solution.",
            _object({"problem_id": {"type": "string"}, "pattern_id": {"type": "string"}}),
            get_problem,
        ),
        _make(
            "get_session_state",
            "Read the current practice session, hints and test summary.",
            _object({"session_id": {"type": "string"}}, ["session_id"]),
            get_session_state,
        ),
        _make(
            "start_practice",
            "Start a practice session for a problem or variant and return its state.",
            _object({"problem_id": {"type": "string"}, "variant_id": {"type": "string"}}),
            start_practice,
        ),
        _make(
            "request_hint",
            "Request the next Socratic hint. The server decides the level; never ask for a specific level.",
            _object({"session_id": {"type": "string"}}, ["session_id"]),
            request_hint,
        ),
        _make(
            "run_tests",
            "Run the deterministic judge on the user's code and return per-case results.",
            _object({"session_id": {"type": "string"}, "code": {"type": "string"}}, ["session_id", "code"]),
            run_tests,
        ),
        _make(
            "record_explanation",
            "Score the user's explanation with the anchored rubric and store the draft.",
            _object(
                {
                    "session_id": {"type": "string"},
                    "explanation": {"type": "string"},
                    "counterfactual": {"type": "string"},
                },
                ["session_id", "explanation"],
            ),
            record_explanation,
        ),
        _make(
            "finish_session",
            "Create evidence from the session, update mastery and schedule the next review.",
            _object({"session_id": {"type": "string"}, "complexity": {"type": "string"}}, ["session_id"]),
            finish_session,
        ),
        _make(
            "save_variant",
            "Verify and store a transfer variant. The reference must pass and the parent solution must fail.",
            _object(
                {
                    "pattern_id": {"type": "string"},
                    "parent_problem_id": {"type": "string"},
                    "statement": {"type": "string"},
                    "surface": {"type": "string"},
                    "tests": {"type": "object"},
                    "reference_solution": {"type": "string"},
                },
                ["pattern_id", "parent_problem_id", "statement", "surface", "tests", "reference_solution"],
            ),
            save_variant,
        ),
        _make(
            "ask_user",
            "Ask the user for missing information and pause the run.",
            _object({"question": {"type": "string"}, "options": {"type": "array", "items": {"type": "string"}}}, ["question"]),
            ask_user,
            interrupt="question",
        ),
        _make(
            "request_report_export",
            "Propose exporting a report. This pauses for human approval; it never executes the export.",
            _object({"report_id": {"type": "string"}, "filename": {"type": "string"}}, ["report_id", "filename"]),
            request_report_export,
            interrupt="approval",
        ),
    ]
