"""Socratic hint policy.

The server decides the level from persisted session state; the agent may phrase a
hint but can never choose or escalate its level.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

LEVELS = {
    1: "nudge",
    2: "structure",
    3: "outline",
}
MAX_LEVEL = 3


@dataclass
class HintState:
    used_levels: list[int] = field(default_factory=list)
    has_code: bool = False
    has_explanation: bool = False
    solution_revealed: bool = False


def next_hint(state: HintState) -> dict[str, Any]:
    """Return the next allowed level, or why it is locked."""
    if state.solution_revealed:
        return {
            "allowed": False,
            "level": None,
            "reason": "The solution was revealed. This session can no longer earn mastery credit.",
            "locked": [1, 2, 3],
        }
    highest = max(state.used_levels) if state.used_levels else 0
    level = min(MAX_LEVEL, highest + 1)
    if level in state.used_levels:
        return {
            "allowed": False,
            "level": None,
            "reason": "All hint levels have been used. Attempt the problem or ask for a solution review.",
            "locked": [1, 2, 3],
        }
    if level == 2 and not (state.has_code or state.has_explanation):
        return {
            "allowed": False,
            "level": 2,
            "reason": "Write an attempt or explain your approach before the structure hint.",
            "locked": [2, 3],
        }
    if level == 3 and not (state.has_code or state.has_explanation):
        return {
            "allowed": False,
            "level": 3,
            "reason": "Write an attempt or explain your approach before the outline hint.",
            "locked": [3],
        }
    return {
        "allowed": True,
        "level": level,
        "label": LEVELS[level],
        "reason": "Next rung in the ladder.",
        "locked": list(range(level + 1, MAX_LEVEL + 1)),
    }


def can_reveal_solution(state: HintState) -> bool:
    return (
        not state.solution_revealed
        and MAX_LEVEL in state.used_levels
        and (state.has_code or state.has_explanation)
    )


def solution_gate(state: HintState) -> dict[str, Any]:
    allowed = can_reveal_solution(state)
    if allowed:
        reason = "You have attempted the problem and used the outline hint."
    elif state.solution_revealed:
        reason = "The solution was already revealed."
    elif MAX_LEVEL not in state.used_levels:
        reason = "Use the outline hint first."
    else:
        reason = "Write code or explain your approach first."
    return {"allowed": allowed, "reason": reason}
