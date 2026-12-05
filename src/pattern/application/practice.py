"""Practice loop: session, judge, hint policy, explanation, evidence and review."""

from __future__ import annotations

import re
from typing import Any

from ..domain.clock import parse_time, utc_now
from ..domain.errors import NotFound, Validation
from ..domain.evidence import validate_evidence
from ..domain.hints import HintState, next_hint, solution_gate
from ..domain.scheduler import schedule
from . import progress
from .context import Context

_COMPLEXITY = re.compile(r"o\(|complexity|constant|linear|logarithmic|quadratic", re.IGNORECASE)
_EDGE = re.compile(r"edge|empty|duplicate|boundary|overflow|negative|single", re.IGNORECASE)
_WHY = re.compile(r"invariant|because|why|maintain|never|always|proof", re.IGNORECASE)
_ALTERNATIVE = re.compile(r"alternative|instead|could also|trade-?off|brute force|hash", re.IGNORECASE)


def _problem_for(ctx: Context, session: dict[str, Any]) -> dict[str, Any] | None:
    if session.get("problem_id"):
        return ctx.problems.get(str(session["problem_id"]))
    return None


def _variant_for(ctx: Context, session: dict[str, Any]) -> dict[str, Any] | None:
    if session.get("variant_id"):
        return ctx.variants.get(str(session["variant_id"]))
    return None


def _tests_for(ctx: Context, session: dict[str, Any]) -> dict[str, Any]:
    variant = _variant_for(ctx, session)
    if variant:
        return variant["tests"]
    problem = _problem_for(ctx, session)
    if problem:
        return problem["tests"]
    raise NotFound("Tests for this session")


def start_session(
    ctx: Context,
    *,
    problem_id: str = "",
    variant_id: str = "",
    language: str = "",
) -> dict[str, Any]:
    profile = ctx.profile.get() or {}
    chosen_language = language or str(profile.get("language") or "python")
    if variant_id:
        variant = ctx.variants.get(variant_id)
        if variant is None:
            raise NotFound("Variant")
        session = ctx.sessions.create(
            {
                "problem_id": variant.get("parent_problem_id"),
                "variant_id": variant_id,
                "pattern_id": variant["pattern_id"],
                "language": chosen_language,
            }
        )
    elif problem_id:
        problem = ctx.problems.get(problem_id)
        if problem is None:
            raise NotFound("Problem")
        session = ctx.sessions.create(
            {
                "problem_id": problem_id,
                "pattern_id": problem["primary_pattern"],
                "language": chosen_language,
            }
        )
    else:
        from .planning import next_pattern

        pattern_id = next_pattern(ctx)
        problems = ctx.problems.list(pattern_id=pattern_id)
        if not problems:
            raise NotFound(f"Problems for {pattern_id}")
        solved = {
            str(item.get("problem_id"))
            for item in ctx.evidence.for_pattern(pattern_id)
            if item.get("problem_id")
        }
        problem = next((item for item in problems if item["id"] not in solved), problems[0])
        session = ctx.sessions.create(
            {
                "problem_id": problem["id"],
                "pattern_id": pattern_id,
                "language": chosen_language,
            }
        )
    ctx.audit("session.started", "session", str(session["id"]), {"pattern": session["pattern_id"]})
    return view(ctx, str(session["id"]))


def view(ctx: Context, session_id: str) -> dict[str, Any]:
    session = ctx.sessions.get(session_id)
    if session is None:
        raise NotFound("Session")
    problem = _problem_for(ctx, session)
    variant = _variant_for(ctx, session)
    hints = ctx.hints.for_session(session_id)
    tests = _tests_for(ctx, session)
    return {
        "session": session,
        "problem": {
            key: problem.get(key)
            for key in (
                "id",
                "title",
                "statement",
                "difficulty",
                "examples",
                "constraints",
                "starter_code",
                "attribution",
                "license",
            )
        }
        if problem
        else None,
        "variant": {
            key: variant.get(key)
            for key in ("id", "statement", "surface", "difficulty", "source")
        }
        if variant
        else None,
        "hints": hints,
        "hint_state": _hint_view(ctx, session, hints),
        "tests": {
            "kind": tests.get("kind"),
            "entry": tests.get("entry"),
            "cases": [
                {"name": case.get("name")} for case in tests.get("cases", [])
            ],
        },
    }


def run_tests(
    ctx: Context,
    session_id: str,
    code: str,
    *,
    pasted: bool = False,
    custom_cases: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    session = ctx.sessions.get(session_id)
    if session is None:
        raise NotFound("Session")
    tests = dict(_tests_for(ctx, session))
    if custom_cases:
        tests = {**tests, "cases": list(tests.get("cases", [])) + list(custom_cases)}
    report = ctx.judge.run_tests(code, tests, language=str(session.get("language") or "python"))
    fields: dict[str, Any] = {
        "code": code,
        "tests_passed": report.passed,
        "tests_total": report.total,
    }
    if pasted:
        fields["pasted"] = True
    ctx.sessions.update(session_id, fields)
    ctx.audit(
        "session.tests",
        "session",
        session_id,
        {"passed": report.passed, "total": report.total},
    )
    return report.as_dict()


def _hint_view(ctx: Context, session: dict[str, Any], hints: list[dict[str, Any]]) -> dict[str, Any]:
    state = HintState(
        used_levels=[int(item["level"]) for item in hints],
        has_code=bool(str(session.get("code") or "").strip()),
        has_explanation=bool(str(session.get("explanation") or "").strip()),
        solution_revealed=bool(session.get("solution_revealed")),
    )
    return {
        "next": next_hint(state),
        "solution": solution_gate(state),
        "used": state.used_levels,
    }


def request_hint(ctx: Context, session_id: str) -> dict[str, Any]:
    session = ctx.sessions.get(session_id)
    if session is None:
        raise NotFound("Session")
    hints = ctx.hints.for_session(session_id)
    state = HintState(
        used_levels=[int(item["level"]) for item in hints],
        has_code=bool(str(session.get("code") or "").strip()),
        has_explanation=bool(str(session.get("explanation") or "").strip()),
        solution_revealed=bool(session.get("solution_revealed")),
    )
    decision = next_hint(state)
    if not decision["allowed"]:
        return {"allowed": False, "reason": decision["reason"], "hint": None}
    level = int(decision["level"])
    problem = _problem_for(ctx, session)
    hints_text = list(problem.get("hints", [])) if problem else []
    text = (
        hints_text[level - 1]
        if len(hints_text) >= level
        else f"Hint level {level}: focus on the invariant and the smallest failing input."
    )
    hint = ctx.hints.add(session_id, level, text, str(decision.get("reason", "")))
    ctx.sessions.update(
        session_id,
        {"hints_used": len(hints) + 1},
    )
    return {"allowed": True, "level": level, "label": decision.get("label"), "hint": hint}


def reveal_solution(ctx: Context, session_id: str) -> dict[str, Any]:
    session = ctx.sessions.get(session_id)
    if session is None:
        raise NotFound("Session")
    hints = ctx.hints.for_session(session_id)
    state = HintState(
        used_levels=[int(item["level"]) for item in hints],
        has_code=bool(str(session.get("code") or "").strip()),
        has_explanation=bool(str(session.get("explanation") or "").strip()),
        solution_revealed=bool(session.get("solution_revealed")),
    )
    gate = solution_gate(state)
    if not gate["allowed"]:
        return {"allowed": False, "reason": gate["reason"], "solution": ""}
    problem = _problem_for(ctx, session)
    solution = str(problem.get("reference_solution", "")) if problem else ""
    ctx.sessions.update(session_id, {"solution_revealed": True})
    ctx.audit("session.solution_revealed", "session", session_id)
    return {
        "allowed": True,
        "solution": solution,
        "note": "This session can no longer earn independent or explanation credit.",
    }


def record_explanation(
    ctx: Context,
    session_id: str,
    explanation: str,
    *,
    counterfactual: str = "",
) -> dict[str, Any]:
    session = ctx.sessions.get(session_id)
    if session is None:
        raise NotFound("Session")
    text = (explanation or "").strip()
    if len(text) < 20:
        raise Validation("Write at least a sentence explaining your approach.")
    combined = text + " " + (counterfactual or "")
    checks = {
        "invariant_or_why": bool(_WHY.search(combined)),
        "complexity": bool(_COMPLEXITY.search(combined)),
        "edge_cases": bool(_EDGE.search(combined)),
        "alternative_considered": bool(_ALTERNATIVE.search(combined)),
        "specific_enough": len(combined) >= 120,
    }
    score = sum(1 for passed in checks.values() if passed)
    feedback = []
    if not checks["invariant_or_why"]:
        feedback.append("Say what stays true each step (the invariant) and why.")
    if not checks["complexity"]:
        feedback.append("State the time and space complexity.")
    if not checks["edge_cases"]:
        feedback.append("Name an edge case and how you handle it.")
    if not checks["alternative_considered"]:
        feedback.append("Name one alternative you rejected and why.")
    if not checks["specific_enough"]:
        feedback.append("Be more specific: tie the explanation to your code.")
    if str(session.get("solution_revealed")):
        feedback.append("The solution was revealed, so this explanation cannot earn mastery credit.")
    rubric = {
        "score": score,
        "max": 5,
        "checks": checks,
        "feedback": feedback,
        "counterfactual": counterfactual,
    }
    ctx.sessions.update(session_id, {"explanation": text, "explanation_rubric": rubric})
    return rubric


def _evidence_payload(
    ctx: Context,
    session: dict[str, Any],
    *,
    tests_passed: int,
    tests_total: int,
    hints: int,
    complexity: str,
    explanation_score: int,
) -> dict[str, Any]:
    started = parse_time(session.get("started_at"))
    now = parse_time(utc_now())
    seconds = int((now - started).total_seconds()) if started and now else 0
    return {
        "problem_id": session.get("problem_id"),
        "variant_id": session.get("variant_id"),
        "session_id": session.get("id"),
        "tests_passed": tests_passed,
        "tests_total": tests_total,
        "hints": hints,
        "complexity": complexity,
        "explanation_score": explanation_score,
        "time_spent_seconds": max(0, seconds),
        "pasted": bool(session.get("pasted")),
        "solution_revealed": bool(session.get("solution_revealed")),
    }


def finish_session(ctx: Context, session_id: str, *, complexity: str = "") -> dict[str, Any]:
    session = ctx.sessions.get(session_id)
    if session is None:
        raise NotFound("Session")
    if session.get("status") == "done":
        return {
            "session": session,
            "mastery": progress.pattern_mastery(ctx, str(session["pattern_id"])),
            "created": [],
        }
    total = int(session.get("tests_total") or 0)
    passed = int(session.get("tests_passed") or 0)
    hints = int(session.get("hints_used") or 0)
    rubric = session.get("explanation_rubric") or {}
    explanation_score = int(rubric.get("score") or 0)
    pattern_id = str(session["pattern_id"])
    created: list[dict[str, Any]] = []
    payload = _evidence_payload(
        ctx,
        session,
        tests_passed=passed,
        tests_total=total,
        hints=hints,
        complexity=complexity,
        explanation_score=explanation_score,
    )
    solved = total > 0 and passed == total and not session.get("solution_revealed")
    if solved:
        kind = "independent_solution" if hints == 0 and not session.get("pasted") else "assisted_solution"
        quality = 1.0 if kind == "independent_solution" else max(0.2, 1.0 - 0.2 * hints)
        validate_evidence(kind, payload)
        created.append(
            ctx.evidence.add(
                {
                    "pattern_id": pattern_id,
                    "problem_id": session.get("problem_id"),
                    "variant_id": session.get("variant_id"),
                    "session_id": session_id,
                    "kind": kind,
                    "quality": quality,
                    "payload": payload,
                }
            )
        )
        if session.get("variant_id"):
            created.append(
                ctx.evidence.add(
                    {
                        "pattern_id": pattern_id,
                        "problem_id": session.get("problem_id"),
                        "variant_id": session.get("variant_id"),
                        "session_id": session_id,
                        "kind": "variant_transfer",
                        "quality": max(0.5, 1.0 - 0.2 * hints),
                        "payload": payload,
                    }
                )
            )
    if explanation_score >= 3 and not session.get("solution_revealed"):
        created.append(
            ctx.evidence.add(
                {
                    "pattern_id": pattern_id,
                    "problem_id": session.get("problem_id"),
                    "variant_id": session.get("variant_id"),
                    "session_id": session_id,
                    "kind": "verified_explanation",
                    "quality": explanation_score / 5,
                    "payload": {**payload, "rubric": rubric},
                }
            )
        )
    ctx.sessions.update(
        session_id,
        {
            "status": "done",
            "ended_at": utc_now(),
            "complexity": complexity,
        },
    )
    latest = ctx.reviews.latest_for_pattern(pattern_id)
    profile = ctx.profile.get() or {}
    if latest is None:
        from ..domain.scheduler import due_at

        scheduled = {"interval_days": 1, "due_at": due_at(utc_now(), 1)}
    else:
        scheduled = schedule(
            now=utc_now(),
            pattern_id=pattern_id,
            current_interval=int(latest["interval_days"]),
            success=solved,
            interview_date=profile.get("interview_date"),
        )
    variant = ctx.variants.first_verified(pattern_id, exclude_problem=str(session.get("problem_id") or ""))
    review = ctx.reviews.create(
        {
            "pattern_id": pattern_id,
            "evidence_id": created[0]["id"] if created else None,
            "variant_id": variant["id"] if variant else None,
            "interval_days": scheduled["interval_days"],
            "due_at": scheduled["due_at"],
            "recall_prompt": f"Explain the invariant for {pattern_id} and re-solve a variant without notes.",
        }
    )
    ctx.audit(
        "session.finished",
        "session",
        session_id,
        {"evidence": len(created), "solved": solved, "review": review["id"]},
    )
    return {
        "session": ctx.sessions.get(session_id),
        "evidence": created,
        "mastery": progress.pattern_mastery(ctx, pattern_id),
        "review": review,
    }


def add_journal(ctx: Context, item: dict[str, Any]) -> dict[str, Any]:
    entry = ctx.journal.add(item)
    ctx.audit("journal.added", "journal", str(entry["id"]))
    return entry
