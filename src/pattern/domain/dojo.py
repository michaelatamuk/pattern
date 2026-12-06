"""Socratic Dojo: a deterministic, short-answer step machine.

The learner answers one small question at a time. This module owns whether an answer
is right and what to say when it is wrong; the agent may rephrase, never decide. The
spec lives with the problem content, so a new problem can add a dojo without code.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

STEP_ORDER = ("goal", "invariant", "move", "explain")
STEP_LABELS = {
    "goal": "What are we looking for?",
    "invariant": "Check the example",
    "move": "Make a move",
    "explain": "Explain it",
}

_WORD = re.compile(r"[a-zа-я0-9]+", re.IGNORECASE)


def _words(text: str) -> list[str]:
    return _WORD.findall((text or "").lower())


def _hits(text: str, group: list[str]) -> bool:
    lowered = (text or "").lower()
    return any(token.lower() in lowered for token in group)


@dataclass
class StepResult:
    step: str
    passed: bool
    score: float
    feedback: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "passed": self.passed,
            "score": round(self.score, 3),
            "feedback": self.feedback,
        }


def _goal(step: dict[str, Any], answer: Any) -> StepResult:
    text = str(answer or "").strip()
    words = _words(text)
    if set(words) & {"pointer", "pointers", "marker", "markers", "lo", "hi", "move", "moves"}:
        return StepResult(
            "goal",
            False,
            0.1,
            "That describes how the markers move. What should the function return?",
        )
    groups = step.get("groups") or []
    missing = [group for group in groups if not _hits(text, group)]
    example = step.get("example")
    hint = f" For example: \u201c{example}\u201d" if example else ""
    if len(words) < int(step.get("min_words", 3)):
        return StepResult("goal", False, 0.0, f"One clear sentence, naming the result.{hint}")
    if missing:
        return StepResult(
            "goal",
            False,
            0.2,
            f"Close. Name both what comes back and what it must match.{hint}",
        )
    return StepResult("goal", True, 1.0, str(step.get("ok", "That is the goal.")))


def _choice(step: dict[str, Any], answer: Any) -> StepResult:
    try:
        index = int(answer)
    except (TypeError, ValueError):
        return StepResult("choice", False, 0.0, "Pick one option.")
    correct = int(step.get("correct", 0))
    if index == correct:
        return StepResult("choice", True, 1.0, str(step.get("ok", "Correct.")))
    feedback = (step.get("feedback") or {}).get(str(index))
    return StepResult("choice", False, 0.0, feedback or "Not this one. Re-read the example.")


def _pointer(step: dict[str, Any], answer: Any) -> StepResult:
    choice = str(answer or "").strip().lower()
    if choice not in {"left", "right", "both", "none"}:
        return StepResult("pointer", False, 0.0, "Choose a marker to move.")
    correct = str(step.get("correct", "left")).lower()
    if choice == correct:
        return StepResult("pointer", True, 1.0, str(step.get("ok", "Yes — that keeps the invariant.")))
    feedback = (step.get("wrong") or {}).get(choice)
    return StepResult("pointer", False, 0.0, feedback or "That would skip the answer. Look at the sum again.")


def _texts(step: dict[str, Any], answer: Any) -> StepResult:
    answers = answer if isinstance(answer, list) else [answer]
    prompts = step.get("prompts") or []
    passed_count = 0
    notes = []
    for index, prompt in enumerate(prompts):
        text = str(answers[index] if index < len(answers) else "")
        keywords = prompt.get("keywords") or []
        if keywords and _hits(text, keywords):
            passed_count += 1
        else:
            notes.append(str(prompt.get("hint", "Say more about this one.")))
    required = int(step.get("required", max(1, len(prompts) - 1)))
    if passed_count >= required:
        return StepResult("explain", True, 1.0, str(step.get("ok", "That is the understanding.")))
    return StepResult(
        "explain",
        False,
        passed_count / max(1, len(prompts)),
        " ".join(notes[:2]) or "Be specific: tie it to your code.",
    )


_EVALUATORS = {
    "text": _goal,
    "choice": _choice,
    "pointer": _pointer,
    "texts": _texts,
}


def evaluate(spec: dict[str, Any], step_id: str, answer: Any) -> StepResult:
    step = (spec.get("steps") or {}).get(step_id)
    if step is None:
        return StepResult(step_id, False, 0.0, "Unknown step.")
    evaluator = _EVALUATORS.get(str(step.get("type", "text")))
    if evaluator is None:
        return StepResult(step_id, False, 0.0, "This step cannot be checked.")
    result = evaluator(step, answer)
    result.step = step_id
    return result


def progress(spec: dict[str, Any], answers: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Return the step list, which passed, and the next unanswered step."""
    steps = []
    next_step = None
    passed_count = 0
    for step_id in STEP_ORDER:
        step = (spec.get("steps") or {}).get(step_id)
        if step is None:
            continue
        record = answers.get(step_id)
        passed = bool(record and record.get("passed"))
        passed_count += 1 if passed else 0
        steps.append(
            {
                "id": step_id,
                "label": STEP_LABELS.get(step_id, step_id),
                "type": step.get("type"),
                "prompt": step.get("prompt", ""),
                "passed": passed,
                "feedback": (record or {}).get("feedback", ""),
                "answer": (record or {}).get("answer"),
                "spec": {
                    key: value
                    for key, value in step.items()
                    if key in {"options", "prompts", "wrong", "ok", "groups", "required", "why", "example"}
                },
            }
        )
        if next_step is None and not passed:
            next_step = step_id
    total = len(steps) or 1
    return {
        "steps": steps,
        "next": next_step,
        "done": next_step is None,
        "passed": passed_count,
        "total": total,
        "score": round(passed_count / total, 3),
        "visual": spec.get("visual") or {},
        "hook": spec.get("hook", ""),
        "full_problem": spec.get("full_problem", ""),
    }
