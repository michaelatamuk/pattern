"""Text mock interview: scripted interviewer with a rubric, optionally agent-assisted."""

from __future__ import annotations

import json
from typing import Any

from ..domain.errors import NotFound, Validation
from . import progress
from .context import Context


def _questions(ctx: Context, pattern_id: str) -> dict[str, Any]:
    path = ctx.settings.resources_dir / "mock_questions.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return data.get(pattern_id) or data.get("arrays") or {
        "opening": "Let's run a mock interview. Explain your approach before coding.",
        "questions": ["What is your approach?", "What is the complexity?", "Which edge case worries you?"],
        "followups": ["How would you test it?"],
        "rubric": ["clarified the problem", "stated an invariant", "analysed complexity", "handled edge cases", "communicated trade-offs"],
    }


def create(ctx: Context, *, company: str = "", role: str = "", pattern_id: str = "two-pointers") -> dict[str, Any]:
    mock = ctx.mocks.create({"company": company, "role": role, "pattern_id": pattern_id})
    bank = _questions(ctx, pattern_id)
    ctx.mocks.append(str(mock["id"]), "interviewer", bank["opening"])
    ctx.audit("mock.started", "mock", str(mock["id"]), {"pattern": pattern_id})
    return {**(ctx.mocks.get(str(mock["id"])) or {}), "bank": bank}


def answer(ctx: Context, mock_id: str, text: str) -> dict[str, Any]:
    mock = ctx.mocks.get(mock_id)
    if mock is None:
        raise NotFound("Mock")
    if not text.strip():
        raise Validation("Write an answer first.")
    updated = ctx.mocks.append(mock_id, "candidate", text.strip())
    [item for item in updated.get("transcript", []) if item.get("role") == "candidate"]
    bank = _questions(ctx, str(mock.get("pattern_id") or "two-pointers"))
    asked = len([item for item in updated.get("transcript", []) if item.get("role") == "interviewer"])
    questions = list(bank.get("questions", []))
    if asked - 1 < len(questions):
        ctx.mocks.append(mock_id, "interviewer", questions[asked - 1])
    elif asked - 1 - len(questions) < len(bank.get("followups", [])):
        index = asked - 1 - len(questions)
        ctx.mocks.append(mock_id, "interviewer", bank["followups"][index])
    else:
        ctx.mocks.append(
            mock_id,
            "interviewer",
            "That's the end of the interview. Give yourself a rubric score, then finish the session.",
        )
    return ctx.mocks.get(mock_id) or {}


def finish(ctx: Context, mock_id: str, rubric: dict[str, int], pattern_id: str = "two-pointers") -> dict[str, Any]:
    mock = ctx.mocks.get(mock_id)
    if mock is None:
        raise NotFound("Mock")
    answers = [item for item in mock.get("transcript", []) if item.get("role") == "candidate"]
    if not answers:
        raise Validation("Answer at least one question before finishing.")
    scores = {key: max(0, min(5, int(value))) for key, value in rubric.items()}
    average = round(sum(scores.values()) / len(scores), 2) if scores else 0
    feedback = (
        f"Rubric average: {average}/5 across {len(scores)} dimensions. "
        f"You answered {len(answers)} question(s). "
        "Focus next on the lowest dimension; this is formative feedback, not a hiring decision."
    )
    finished = ctx.mocks.finish(mock_id, scores, feedback)
    evidence = ctx.evidence.add(
        {
            "pattern_id": pattern_id,
            "problem_id": None,
            "variant_id": None,
            "session_id": None,
            "kind": "mock_competency",
            "quality": min(1.0, average / 5),
            "payload": {
                "mock_id": mock_id,
                "rubric_average": average,
                "dimensions": len(scores),
                "answers": len(answers),
            },
        }
    )
    ctx.audit("mock.finished", "mock", mock_id, {"average": average})
    return {**finished, "evidence": evidence, "mastery": progress.pattern_mastery(ctx, pattern_id)}
