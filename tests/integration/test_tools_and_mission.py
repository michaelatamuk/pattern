from pattern.agent.loop import ReActAgent
from pattern.agent.providers import ModelTurn, ScriptedProvider, ToolCall
from pattern.agent.tools import build_tools
from pattern.application import planning, profile

COACH_SOLUTION = '''def pair_sum_sorted(prices, target):
    lo, hi = 0, len(prices) - 1
    while lo < hi:
        total = prices[lo] + prices[hi]
        if total == target:
            return [lo, hi]
        if total < target:
            lo += 1
        else:
            hi -= 1
    return []
'''

EXPLANATION = (
    "Two pointers start at the ends. The invariant: any pair outside the window "
    "can only sum further from the target. O(n) time, O(1) space. Edge cases: "
    "empty list, duplicates, negative values. Alternative: a hash map, O(n) space."
)


def _call(name, **arguments):
    return ToolCall(id=f"call_{name}", name=name, arguments=arguments)


def test_tool_contract_success_and_validation(ctx):
    from pattern.application import profile

    profile.update(ctx, {"target_role": "backend"})
    tools = {tool.name: tool for tool in build_tools(ctx)}
    brief = tools["get_today_brief"].fn()
    assert brief["ok"] and brief["data"]["mission"]
    problem = tools["get_problem"].fn(pattern_id="two-pointers")
    assert problem["ok"]
    assert "solution" not in problem["data"]
    missing = tools["get_session_state"].fn(session_id="ses_missing")
    assert not missing["ok"]
    assert missing["error"]["code"] == "not_found"
    invalid = tools["request_hint"].fn(session_id="ses_missing")
    assert not invalid["ok"]


def test_tool_save_variant_verifies_or_rejects(ctx):
    tools = {tool.name: tool for tool in build_tools(ctx)}
    tests = {"kind": "function", "entry": "first_positive", "cases": [{"name": "one", "args": [[-2, 3, 4]], "expected": 3}]}
    bad_reference = tools["save_variant"].fn(
        pattern_id="two-pointers", parent_problem_id="prob_pair_sum_sorted", statement="Find the first positive.",
        surface="different task", tests=tests, reference_solution="def first_positive(xs):\n    return xs[0]\n",
    )
    assert not bad_reference["ok"]
    assert bad_reference["error"]["code"] == "variant_invalid"
    not_discriminative = tools["save_variant"].fn(
        pattern_id="two-pointers", parent_problem_id="prob_pair_sum_sorted", statement="Sum the first two.",
        surface="trivial", tests={"kind": "function", "entry": "pair_sum_values", "cases": [{"name": "a", "args": [[2, 7], 9], "expected": [2, 7]}]},
        reference_solution="def pair_sum_values(prices, target):\n    return [2, 7]\n",
    )
    # The curated parent solution for pair_sum_sorted answers indices, not values, so this
    # variant is allowed only if the parent's exact solution fails it.
    parent = ctx.problems.get("prob_pair_sum_sorted")["reference_solution"]
    parent_fails = not ctx.judge.run_tests(parent, {"kind": "function", "entry": "pair_sum_values", "cases": [{"name": "a", "args": [[2, 7], 9], "expected": [2, 7]}]}).ok
    assert not_discriminative["ok"] == parent_fails
    good = tools["save_variant"].fn(
        pattern_id="two-pointers",
        parent_problem_id="prob_pair_sum_sorted",
        statement="Return the pair product instead of indices.",
        surface="product",
        tests={"kind": "function", "entry": "pair_product", "cases": [{"name": "a", "args": [[2, 3, 7], 9], "expected": 14}]},
        reference_solution="def pair_product(prices, target):\n    lo, hi = 0, len(prices) - 1\n    while lo < hi:\n        total = prices[lo] + prices[hi]\n        if total == target:\n            return prices[lo] * prices[hi]\n        if total < target:\n            lo += 1\n        else:\n            hi -= 1\n    return None\n",
    )
    assert good["ok"], good
    assert good["data"]["verified"]


def test_tool_export_requests_interrupt_not_execution(ctx):
    from pattern.application import report

    draft = report.draft(ctx)
    tools = {tool.name: tool for tool in build_tools(ctx)}
    result = tools["request_report_export"].fn(report_id=draft["id"], filename="tool.md")
    assert result["ok"]
    assert result["interrupt"]["kind"] == "approval"
    assert ctx.approvals.get(result["interrupt"]["approval_id"])["status"] == "pending"
    assert not (ctx.settings.exports_dir / "tool.md").exists()


def test_full_mission_with_scripted_agent(tmp_path):
    from pattern.application.context import open_context

    ctx = open_context(home=tmp_path)
    profile.update(ctx, {"target_role": "backend", "language": "python"})
    planning.generate_plan(ctx)
    turns = [
        ModelTurn(tool_calls=[_call("get_today_brief")]),
        ModelTurn(tool_calls=[_call("start_practice", problem_id="prob_pair_sum_sorted")]),
        # The session id is not known to the script; a second start is harmless for the
        # test because the tools are exercised through real application services below.
        ModelTurn(content="I have read the brief and started a session."),
    ]
    provider = ScriptedProvider(turns)
    agent = ReActAgent(provider, build_tools(ctx))
    result = agent.run([{"role": "user", "content": "Run today's mission."}])
    assert result.status == "succeeded"
    assert result.tool_calls == 2
    assert ctx.sessions.list()

    # Finish the loop deterministically through the application services.
    from pattern.application import practice

    session = ctx.sessions.list()[0]
    sid = session["id"]
    tests = practice.run_tests(ctx, sid, COACH_SOLUTION)
    assert tests["ok"]
    practice.record_explanation(ctx, sid, EXPLANATION)
    finished = practice.finish_session(ctx, sid, complexity="O(n)")
    kinds = {item["kind"] for item in finished["evidence"]}
    assert "independent_solution" in kinds
    assert "verified_explanation" in kinds
    assert finished["mastery"]["level"] in {"practiced", "transferred", "mastered"}
    assert finished["review"]["pattern_id"] == "two-pointers"
