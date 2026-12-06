"""Mixed warm-up: name the pattern behind a problem, without its title.

This is discrimination practice, not mastery evidence. It never writes evidence rows,
so it cannot inflate a level; it exists to train choosing the right tool.
"""

from __future__ import annotations

import random
from typing import Any

from ..domain.errors import NotFound, Validation
from .context import Context


def _prompt(statement: str) -> str:
    text = " ".join((statement or "").split())
    if len(text) <= 260:
        return text
    cut = text[:260].rsplit(" ", 1)[0]
    return cut + "…"


def build(ctx: Context, count: int = 5, rng: random.Random | None = None) -> dict[str, Any]:
    problems = ctx.problems.list()
    if not problems:
        return {"questions": [], "topics": []}
    topics = sorted({str(problem["primary_pattern"]) for problem in problems})
    generator = rng or random.Random()
    picks = generator.sample(problems, min(max(1, count), len(problems)))
    questions = []
    for problem in picks:
        correct = str(problem["primary_pattern"])
        others = [topic for topic in topics if topic != correct]
        distractors = generator.sample(others, min(2, len(others)))
        options = [correct, *distractors]
        generator.shuffle(options)
        questions.append(
            {
                "problem_id": problem["id"],
                "prompt": _prompt(str(problem["statement"])),
                "options": options,
            }
        )
    return {"questions": questions, "topics": topics}


def answer(ctx: Context, problem_id: str, pattern_id: str) -> dict[str, Any]:
    problem = ctx.problems.get(problem_id)
    if problem is None:
        raise NotFound("Problem")
    if not pattern_id:
        raise Validation("Choose a pattern.")
    correct = str(problem["primary_pattern"])
    pattern = ctx.patterns.get(correct) or {}
    chosen = ctx.patterns.get(pattern_id) or {}
    ctx.audit(
        "drill.answered",
        "problem",
        problem_id,
        {"chosen": pattern_id, "correct": correct},
    )
    return {
        "correct": pattern_id == correct,
        "pattern_id": correct,
        "pattern_name": pattern.get("name", correct),
        "chosen_name": chosen.get("name", pattern_id),
        "why": pattern.get("description", ""),
        "title": problem["title"],
    }
