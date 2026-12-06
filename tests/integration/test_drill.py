import random

from pattern.application import drill
from pattern.domain.errors import NotFound


def test_build_has_three_options_and_hides_the_answer(ctx):
    data = drill.build(ctx, count=3, rng=random.Random(7))
    assert len(data["questions"]) == 3
    problems = {problem["id"]: problem for problem in ctx.problems.list()}
    for question in data["questions"]:
        problem = problems[question["problem_id"]]
        assert problem["primary_pattern"] in question["options"]
        assert 1 <= len(question["options"]) <= 3
        assert "correct" not in question
        assert len(question["prompt"]) <= 300


def test_build_is_bounded_by_catalogue(ctx):
    data = drill.build(ctx, count=50, rng=random.Random(1))
    assert len(data["questions"]) == ctx.problems.count()


def test_answer_reports_correct_and_wrong(ctx):
    problem = ctx.problems.list()[0]
    correct = problem["primary_pattern"]
    other = next(
        pattern["id"] for pattern in ctx.patterns.all_patterns() if pattern["id"] != correct
    )
    right = drill.answer(ctx, problem["id"], correct)
    assert right["correct"]
    assert right["pattern_id"] == correct
    wrong = drill.answer(ctx, problem["id"], other)
    assert not wrong["correct"]
    assert wrong["pattern_id"] == correct
    assert wrong["pattern_name"]


def test_unknown_problem_is_refused(ctx):
    import pytest

    with pytest.raises(NotFound):
        drill.answer(ctx, "prob_missing", "arrays")
