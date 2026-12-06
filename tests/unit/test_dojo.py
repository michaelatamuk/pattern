import json
from pathlib import Path

from pattern.domain import dojo

SPEC = {
    "hook": "Two markers.",
    "visual": {"kind": "array", "values": [2, 7, 11, 15], "lo": 0, "hi": 3, "target": 9},
    "steps": {
        "goal": {
            "type": "text",
            "prompt": "What are we looking for?",
            "groups": [["pair", "indices", "prices", "two"], ["sum", "budget", "target"]],
            "min_words": 4,
        },
        "invariant": {
            "type": "choice",
            "prompt": "What stays true?",
            "options": ["a", "b", "c"],
            "correct": 0,
            "feedback": {"1": "not b", "2": "not c"},
        },
        "move": {
            "type": "pointer",
            "prompt": "Which moves?",
            "correct": "right",
            "wrong": {"left": "wrong way"},
        },
        "explain": {
            "type": "texts",
            "prompt": "Three answers",
            "prompts": [
                {"q": "why", "keywords": ["sorted"]},
                {"q": "complexity", "keywords": ["o(n)"]},
                {"q": "edge", "keywords": ["empty"]},
            ],
            "required": 2,
        },
    },
}


def test_goal_requires_both_ideas():
    short = dojo.evaluate(SPEC, "goal", "find pair")
    assert not short.passed
    vague = dojo.evaluate(SPEC, "goal", "I want to look at the prices carefully")
    assert not vague.passed
    good = dojo.evaluate(SPEC, "goal", "Find the two prices whose sum is the budget")
    assert good.passed


def test_choice_reports_specific_feedback():
    wrong = dojo.evaluate(SPEC, "invariant", 1)
    assert not wrong.passed
    assert wrong.feedback == "not b"
    assert dojo.evaluate(SPEC, "invariant", 0).passed


def test_pointer_move_is_deterministic():
    assert not dojo.evaluate(SPEC, "move", "left").passed
    assert dojo.evaluate(SPEC, "move", "right").passed
    assert not dojo.evaluate(SPEC, "move", "sideways").passed


def test_texts_require_two_of_three():
    one = dojo.evaluate(SPEC, "explain", ["because sorted", "fast", "none"])
    assert not one.passed
    two = dojo.evaluate(SPEC, "explain", ["because sorted", "o(n)", "none"])
    assert two.passed


def test_progress_advances_only_on_pass():
    empty = dojo.progress(SPEC, {})
    assert empty["next"] == "goal"
    partial = dojo.progress(
        SPEC,
        {"goal": {"passed": True, "feedback": "ok", "answer": "x"}},
    )
    assert partial["next"] == "invariant"
    assert partial["passed"] == 1
    done = dojo.progress(
        SPEC,
        {
            "goal": {"passed": True},
            "invariant": {"passed": True},
            "move": {"passed": True},
            "explain": {"passed": True},
        },
    )
    assert done["done"]
    assert done["score"] == 1.0


def test_unknown_step_is_refused():
    assert not dojo.evaluate(SPEC, "nope", 1).passed


def test_packaged_content_is_valid():
    folder = Path(__file__).resolve().parents[2] / "src" / "pattern" / "resources" / "dojo"
    data = {}
    for path in sorted(folder.glob("*.json")):
        data.update(json.loads(path.read_text(encoding="utf-8")))
    assert len(data) == 11
    for problem_id, spec in data.items():
        progress = dojo.progress(spec, {})
        assert progress["next"] == "goal", problem_id
        assert progress["total"] >= 4, problem_id
        for step_id, step in spec["steps"].items():
            assert step["type"] in {"text", "choice", "pointer", "texts"}, (problem_id, step_id)
            if step["type"] == "choice":
                assert 0 <= step["correct"] < len(step["options"]), (problem_id, step_id)
            if step["type"] == "text":
                assert step.get("example"), (problem_id, step_id)
