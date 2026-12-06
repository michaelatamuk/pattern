import pytest

from pattern.application import approvals, planning, practice, profile, report, review
from pattern.application.context import open_context
from pattern.domain.errors import Forbidden, StateError


@pytest.fixture()
def ready_ctx(tmp_path):
    ctx = open_context(home=tmp_path)
    profile.update(ctx, {"target_role": "backend", "timeline_weeks": 6, "weekly_hours": 8, "language": "python"})
    planning.generate_plan(ctx)
    return ctx


def _solve(ctx, problem_id="prob_pair_sum_sorted", hints=0, explanation=True):
    problem = ctx.problems.get(problem_id)
    data = practice.start_session(ctx, problem_id=problem_id)
    sid = data["session"]["id"]
    for _ in range(hints):
        practice.request_hint(ctx, sid)
    result = practice.run_tests(ctx, sid, problem["reference_solution"])
    assert result["ok"], result
    if explanation:
        practice.record_explanation(
            ctx,
            sid,
            "Two pointers close a window. The invariant is that the answer is never outside it. "
            "O(n) time and O(1) space. Edge cases: empty input, duplicates, negative values. "
            "Alternative: a hash map uses O(n) space.",
        )
    return sid, practice.finish_session(ctx, sid, complexity="O(n) time, O(1) space")


def test_seeded_catalogue_and_licenses(ctx):
    assert ctx.patterns.count() == 18
    assert ctx.problems.count() == 11
    assert ctx.variants.count() == 11
    for problem in ctx.problems.list():
        assert problem["license"], problem["id"]
        assert problem["attribution"], problem["id"]


def test_curated_problem_references_pass_their_tests(ctx):
    for problem in ctx.problems.list():
        report_ = ctx.judge.run_tests(problem["reference_solution"], problem["tests"])
        assert report_.ok, problem["id"]


def test_curated_variants_are_discriminative(ctx):
    for pattern_id in ["two-pointers"]:
        for variant in ctx.variants.list_for_pattern(pattern_id):
            assert variant["verified_at"]
            assert ctx.judge.run_tests(variant["reference_solution"], variant["tests"]).ok


def test_plan_and_today(ready_ctx):
    brief = planning.brief(ready_ctx)
    assert brief["plan"]["items"]
    assert brief["mission"]["steps"]
    assert brief["mission"]["steps"][0]["owner"] in {"agent", "tool", "human"}


def test_next_pattern_moves_to_an_unpractised_topic(ready_ctx):
    from pattern.application import progress
    from pattern.application.planning import next_pattern

    assert next_pattern(ready_ctx) == "two-pointers"
    _solve(ready_ctx)
    # Sliding window is the hard continuation of two pointers and must win over an
    # unrelated ready topic such as binary search.
    assert next_pattern(ready_ctx) == "sliding-window"
    assert progress.levels(ready_ctx)["sliding-window"] == "untested"


def test_plan_requires_profile(ctx):
    from pattern.domain.errors import Validation

    with pytest.raises(Validation):
        planning.generate_plan(ctx)


def test_session_hint_policy_is_server_side(ready_ctx):
    data = practice.start_session(ready_ctx, problem_id="prob_pair_sum_sorted")
    sid = data["session"]["id"]
    first = practice.request_hint(ready_ctx, sid)
    assert first["allowed"]
    second = practice.request_hint(ready_ctx, sid)
    assert not second["allowed"]  # no attempt yet


def test_solution_gate_requires_outline_and_attempt(ready_ctx):
    data = practice.start_session(ready_ctx, problem_id="prob_pair_sum_sorted")
    sid = data["session"]["id"]
    assert not practice.reveal_solution(ready_ctx, sid)["allowed"]
    practice.request_hint(ready_ctx, sid)
    practice.run_tests(ready_ctx, sid, "def pair_sum_sorted(p, t):\n    return []\n")
    practice.request_hint(ready_ctx, sid)
    practice.request_hint(ready_ctx, sid)
    revealed = practice.reveal_solution(ready_ctx, sid)
    assert revealed["allowed"]
    finish = practice.finish_session(ready_ctx, sid)
    assert finish["evidence"] == []


def test_independent_solution_only_without_hints(ready_ctx):
    _, finished = _solve(ready_ctx)
    kinds = [item["kind"] for item in finished["evidence"]]
    assert "independent_solution" in kinds
    assert "verified_explanation" in kinds
    assert finished["mastery"]["score"] > 0


def test_hinted_solution_is_assisted(ready_ctx):
    _, finished = _solve(ready_ctx, hints=1)
    kinds = [item["kind"] for item in finished["evidence"]]
    assert "assisted_solution" in kinds
    assert "independent_solution" not in kinds


def test_failed_tests_create_no_solution_evidence(ready_ctx):
    data = practice.start_session(ready_ctx, problem_id="prob_pair_sum_sorted")
    sid = data["session"]["id"]
    practice.run_tests(ready_ctx, sid, "def pair_sum_sorted(p, t):\n    return []\n")
    finished = practice.finish_session(ready_ctx, sid)
    assert finished["evidence"] == []
    assert finished["mastery"]["level"] == "untested"


def test_review_scheduled_and_completed(ready_ctx):
    _, finished = _solve(ready_ctx)
    review_id = finished["review"]["id"]
    stored = ready_ctx.reviews.get(review_id)
    assert stored["due_at"] > stored["created_at"]  # scheduled, not immediate
    variant = ready_ctx.variants.get(finished["review"]["variant_id"])
    result = review.complete(ready_ctx, review_id, variant["reference_solution"])
    assert result["tests"]["ok"]
    assert result["next_review"]["interval_days"] == 3


def test_review_due_queue_interleaves(ready_ctx):
    _, finished = _solve(ready_ctx)
    ready_ctx.db.execute(
        "UPDATE review SET due_at = '2000-01-01T00:00:00+00:00' WHERE id = ?",
        (finished["review"]["id"],),
    )
    due = review.due(ready_ctx)
    assert any(item["id"] == finished["review"]["id"] for item in due)
    assert due[0]["pattern_name"]


def test_review_lapse_resets(ready_ctx):
    _, finished = _solve(ready_ctx)
    result = review.complete(ready_ctx, finished["review"]["id"], "def broken():\n    return None\n")
    assert not result["tests"]["ok"]
    assert result["next_review"]["interval_days"] == 1


def test_variant_session_creates_transfer_evidence(ready_ctx):
    variant = ready_ctx.variants.first_verified("two-pointers")
    data = practice.start_session(ready_ctx, variant_id=variant["id"])
    sid = data["session"]["id"]
    practice.run_tests(ready_ctx, sid, variant["reference_solution"])
    finished = practice.finish_session(ready_ctx, sid)
    kinds = [item["kind"] for item in finished["evidence"]]
    assert "variant_transfer" in kinds


def test_report_claims_and_approval_flow(ready_ctx):
    _solve(ready_ctx)
    draft = report.draft(ready_ctx)
    assert draft["claims"]
    assert any(claim["validation"] in {"grounded", "needs_review"} for claim in draft["claims"])
    approval = report.request_export(ready_ctx, draft["id"], "report.md")
    idempotent = report.request_export(ready_ctx, draft["id"], "report.md")
    assert approval["id"] == idempotent["id"]
    with pytest.raises(Forbidden):
        approvals.decide(ready_ctx, approval["id"], "approved", "agent")
    with pytest.raises(StateError):
        approvals.execute(ready_ctx, approval["id"], "human")
    approvals.decide(ready_ctx, approval["id"], "approved", "human")
    executed = approvals.execute(ready_ctx, approval["id"], "human")
    from pathlib import Path

    assert Path(executed["executed"]).is_file()
    again = approvals.execute(ready_ctx, approval["id"], "human")
    assert again["idempotent"]


def test_approval_rejects_path_traversal(ready_ctx):
    report.draft(ready_ctx)
    from pattern.domain.approvals import safe_export_path

    with pytest.raises(StateError):
        safe_export_path(ready_ctx.settings.exports_dir, "../escape.md")
    with pytest.raises(StateError):
        safe_export_path(ready_ctx.settings.exports_dir, "C:/windows/system32/x.md")


def test_changed_report_invalidates_approval(ready_ctx):
    draft = report.draft(ready_ctx)
    approval = report.request_export(ready_ctx, draft["id"], "report.md")
    approvals.decide(ready_ctx, approval["id"], "approved", "human")
    ready_ctx.db.execute("UPDATE report SET payload_json = '{\"changed\": true}' WHERE id = ?", (draft["id"],))
    with pytest.raises(StateError):
        approvals.execute(ready_ctx, approval["id"], "human")


def test_mock_rubric_reads_the_transcript(ready_ctx):
    from pattern.application import mock

    created = mock.create(ready_ctx, company="Fictional", role="backend")
    mock_id = created["id"]
    mock.answer(
        ready_ctx,
        mock_id,
        "The input is a sorted list and I return two indices. The invariant is that the window "
        "contains the answer. O(n) time and O(1) space. Edge cases: empty input and duplicates. "
        "Alternative: a hash map with O(n) memory.",
    )
    finished = mock.finish(ready_ctx, mock_id, pattern_id="two-pointers")
    assert finished["evidence"]["kind"] == "mock_competency"
    assert finished["evidence"]["quality"] >= 0.9
    assert not finished["missing"]


def test_mock_rubric_does_not_reward_a_thin_answer(ready_ctx):
    from pattern.application import mock

    created = mock.create(ready_ctx, company="Fictional", role="backend")
    mock_id = created["id"]
    mock.answer(ready_ctx, mock_id, "I would just try it.")
    finished = mock.finish(ready_ctx, mock_id)
    assert finished["evidence"]["quality"] <= 0.3
    assert len(finished["missing"]) >= 4


def test_journal(ready_ctx):
    from pattern.application import journal

    entry = journal.add(ready_ctx, {"assumption": "sorted implies unique", "next_time": "check duplicates first"})
    assert entry["id"].startswith("jrn_")
    assert journal.list_entries(ready_ctx)


def test_progress_levels_and_readiness(ready_ctx):
    from pattern.application import progress

    _solve(ready_ctx)
    levels = progress.levels(ready_ctx)
    assert levels["two-pointers"] in {"practiced", "transferred", "learning"}
    result = progress.readiness_for_profile(ready_ctx)
    assert result["heuristic"]


def test_mission_advance(ready_ctx):
    from pattern.application import missions

    mission = missions.ensure_today(ready_ctx)
    step = mission["steps"][0]
    advanced = missions.advance(ready_ctx, mission["id"], step["id"])
    assert advanced["steps"][0]["status"] == "done"


def test_worker_tick(ready_ctx):
    from pattern.worker.runtime import WorkerRuntime

    result = WorkerRuntime(ready_ctx).run_once()
    assert result["ok"]
    assert result["mission_id"]
    second = WorkerRuntime(ready_ctx).run_once()
    assert second["ok"]


def test_data_backup_and_export(ready_ctx):
    from pattern.application import data

    backup = data.backup(ready_ctx)
    assert backup.is_file()
    exported = data.export_all(ready_ctx)
    assert exported["path"].endswith(".json")


def test_delete_requires_scope_validation(ready_ctx):
    from pattern.application import data
    from pattern.domain.errors import Validation

    with pytest.raises(Validation):
        data.delete_all(ready_ctx, ["everything"])
