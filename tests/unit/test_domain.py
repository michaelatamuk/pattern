from datetime import UTC, datetime, timedelta

import pytest

from pattern.domain.approvals import payload_hash, require_executable, require_human
from pattern.domain.errors import Forbidden, StateError, Validation
from pattern.domain.evidence import validate_claim
from pattern.domain.hints import HintState, next_hint, solution_gate
from pattern.domain.judge import validate_tests
from pattern.domain.mastery import project, readiness
from pattern.domain.patterns import PatternGraph
from pattern.domain.scheduler import interleave, next_interval, schedule
from pattern.domain.urls import validate_url


def ev(kind, quality=1.0, problem="p1", hints=0, created="2026-12-01T00:00:00+00:00", **extra):
    return {"id": f"ev_{kind}_{problem}", "kind": kind, "quality": quality, "problem_id": problem,
            "hints": hints, "created_at": created, **extra}


NOW = datetime(2026, 12, 5, tzinfo=UTC)


# -- mastery ---------------------------------------------------------------
def test_no_evidence_is_untested():
    result = project([], now=NOW)
    assert result["level"] == "untested"
    assert result["score"] == 0


def test_one_solve_is_not_mastered():
    result = project([ev("independent_solution")], now=NOW)
    assert result["level"] == "practiced"
    assert not result["gates"]["variant_transfer"]


def test_mastered_requires_all_gates():
    evidence = [
        ev("independent_solution"),
        ev("variant_transfer", problem="p2"),
        ev("verified_explanation", problem="p3"),
        ev("review_recall", problem="p4", created="2026-12-04T00:00:00+00:00"),
    ]
    result = project(evidence, now=NOW)
    assert result["level"] == "mastered"
    assert all(result["gates"].values())


def test_stale_recall_blocks_mastered():
    evidence = [
        ev("independent_solution"),
        ev("variant_transfer", problem="p2"),
        ev("verified_explanation", problem="p3"),
        ev("review_recall", problem="p4", created="2026-10-01T00:00:00+00:00"),
    ]
    result = project(evidence, now=NOW)
    assert result["level"] == "transferred"
    assert "recent recall" in " ".join(result["reasons"]).lower()


def test_more_than_two_hints_caps_at_practiced():
    evidence = [
        ev("independent_solution", hints=3),
        ev("variant_transfer", problem="p2"),
        ev("verified_explanation", problem="p3"),
        ev("review_recall", problem="p4", created="2026-12-04T00:00:00+00:00"),
    ]
    result = project(evidence, now=NOW)
    assert result["level"] == "practiced"


def test_projection_is_order_independent():
    evidence = [
        ev("independent_solution"),
        ev("variant_transfer", problem="p2"),
        ev("verified_explanation", problem="p3"),
    ]
    assert project(evidence, now=NOW)["score"] == project(list(reversed(evidence)), now=NOW)["score"]


def test_per_problem_cap():
    evidence = [ev("independent_solution", problem="same"), ev("variant_transfer", problem="same"), ev("review_recall", problem="same")]
    result = project(evidence, now=NOW)
    assert result["evidence_count"] == 2


def test_readiness_is_labelled_heuristic():
    result = readiness({"two-pointers": "practiced"}, {"two-pointers": 1})
    assert result["heuristic"] is True
    assert "guarantee" in result["note"]


# -- pattern graph ---------------------------------------------------------
def _graph():
    return PatternGraph.from_records(
        [{"id": "arrays"}, {"id": "two-pointers"}, {"id": "sliding-window"}],
        [
            {"source": "arrays", "target": "two-pointers"},
            {"source": "two-pointers", "target": "sliding-window"},
        ],
    )


def test_graph_readiness_and_order():
    graph = _graph()
    levels = {"arrays": "practiced"}
    assert graph.readiness("two-pointers", levels)["ready"]
    assert not graph.readiness("sliding-window", levels)["ready"]
    order = graph.learning_order(levels)
    assert order.index("arrays") < order.index("two-pointers") < order.index("sliding-window")


def test_graph_rejects_cycle_and_unknown_edge():
    with pytest.raises(Validation):
        PatternGraph.from_records(
            [{"id": "a"}, {"id": "b"}],
            [{"source": "a", "target": "b"}, {"source": "b", "target": "a"}],
        )
    with pytest.raises(Validation):
        PatternGraph.from_records([{"id": "a"}], [{"source": "a", "target": "missing"}])


# -- hints -----------------------------------------------------------------
def test_hint_ladder_order_and_attempt_gate():
    state = HintState()
    assert next_hint(state)["level"] == 1
    state.used_levels = [1]
    blocked = next_hint(state)
    assert not blocked["allowed"] and blocked["level"] == 2
    state.has_code = True
    assert next_hint(state)["level"] == 2
    state.used_levels = [1, 2]
    assert next_hint(state)["level"] == 3


def test_solution_gate():
    state = HintState(used_levels=[1, 2, 3], has_code=True)
    assert solution_gate(state)["allowed"]
    assert not solution_gate(HintState(used_levels=[1, 2, 3]))["allowed"]
    assert not solution_gate(HintState(used_levels=[1, 2], has_code=True))["allowed"]


# -- approvals -------------------------------------------------------------
def test_approval_hash_is_canonical_and_bound():
    first = payload_hash("report.export", "report", "rep_1", {"b": 1, "a": 2})
    second = payload_hash("report.export", "report", "rep_1", {"a": 2, "b": 1})
    assert first == second
    assert first != payload_hash("report.export", "report", "rep_1", {"a": 2, "b": 2})
    assert first != payload_hash("report.export", "report", "rep_2", {"a": 2, "b": 1})


def test_agent_cannot_decide():
    require_human("web-user")
    with pytest.raises(Forbidden):
        require_human("agent")
    with pytest.raises(Forbidden):
        require_human("")


def test_stale_hash_and_expiry_refused():
    digest = payload_hash("report.export", "report", "rep_1", {"a": 1})
    require_executable("approved", None, digest, digest)
    with pytest.raises(StateError):
        require_executable("approved", None, digest, "sha256:other")
    past = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    with pytest.raises(StateError):
        require_executable("approved", past, digest, digest)
    with pytest.raises(StateError):
        require_executable("pending", None, digest, digest)


# -- evidence claims -------------------------------------------------------
def test_claim_rejects_invented_numbers():
    mastery = {"level": "practiced", "reasons": []}
    rows = [{"id": "ev_1", "kind": "independent_solution", "payload": {"tests_passed": 6, "tests_total": 6}}]
    ok = validate_claim("Solved 6 of 6 tests.", "practiced", mastery, rows)
    assert ok["validation"] == "grounded"
    bad = validate_claim("Solved 9 of 9 tests.", "practiced", mastery, rows)
    assert bad["validation"] == "rejected"
    assert "9" in bad["reasons"][0]


def test_claim_cannot_exceed_projection():
    mastery = {"level": "learning", "reasons": []}
    rows = [{"id": "ev_1", "kind": "assisted_solution", "payload": {"tests_passed": 6, "tests_total": 6}}]
    result = validate_claim("This pattern is mastered.", "mastered", mastery, rows)
    assert result["validation"] == "rejected"


def test_claim_without_evidence_is_rejected():
    result = validate_claim("Mastered.", "mastered", {"level": "mastered"}, [])
    assert result["validation"] == "rejected"


# -- scheduler -------------------------------------------------------------
def test_interval_expands_and_lapses():
    assert next_interval(1, True) == 3
    assert next_interval(21, True) == 42
    assert next_interval(7, False) == 1


def test_review_capped_to_interview_date():
    result = schedule(now="2026-12-01T00:00:00+00:00", pattern_id="two-pointers", current_interval=21, success=True, interview_date="2026-12-10T00:00:00+00:00")
    assert result["due_at"] < "2026-12-10"


def test_interleave_round_robin():
    items = [{"pattern_id": "a"}, {"pattern_id": "a"}, {"pattern_id": "b"}]
    mixed = interleave(items)
    assert [item["pattern_id"] for item in mixed] == ["a", "b", "a"]


# -- URL safety ------------------------------------------------------------
@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/admin",
        "http://localhost:8000/",
        "http://169.254.169.254/latest/meta-data",
        "http://[::1]/",
        "file:///etc/passwd",
        "http://user:pass@example.com/",
        "http://10.0.0.5/",
        "javascript:alert(1)",
    ],
)
def test_unsafe_urls_rejected(url):
    with pytest.raises(Validation):
        validate_url(url)


def test_safe_url_normalized():
    assert validate_url("https://example.com/a#frag") == "https://example.com/a"


# -- judge contract --------------------------------------------------------
def test_validate_tests_rejects_bad_specs():
    with pytest.raises(Validation):
        validate_tests({})
    with pytest.raises(Validation):
        validate_tests({"kind": "function", "entry": "f", "cases": []})
    with pytest.raises(Validation):
        validate_tests({"kind": "function", "entry": "f", "cases": [{"name": "a", "args": []}]})
    validate_tests({"kind": "function", "entry": "f", "cases": [{"name": "a", "args": [1], "expected": 1}]})
