from pathlib import Path


def test_health_and_ready(api_client):
    health = api_client.get("/api/health").json()
    assert health["ok"]
    ready = api_client.get("/api/ready").json()
    assert ready["ok"]
    assert health["schema_version"] == ready["schema"]["current"]
    assert health["schema_version"] >= 1
    assert health["coverage"]


def test_mutation_requires_client_header(api_client):
    response = api_client.put("/api/profile", json={"target_role": "backend"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_error_shape_for_not_found(api_client, client_headers):
    response = api_client.get("/api/problems/missing", headers=client_headers)
    assert response.status_code == 404
    body = response.json()
    assert set(body["error"]) >= {"code", "message"}
    assert body["error"]["code"] == "not_found"


def test_deep_route_serves_spa(api_client):
    response = api_client.get("/practice/whatever")
    assert response.status_code == 200
    assert "<div id=\"root\">" in response.text


def test_profile_and_plan(api_client, client_headers):
    profile = api_client.put("/api/profile", headers=client_headers, json={"target_role": "backend", "timeline_weeks": 4}).json()
    assert profile["profile"]["target_role"] == "backend"
    plan = api_client.post("/api/plan/generate", headers=client_headers).json()
    assert plan["plan"]["items"]


def test_practice_mission_over_http(api_client, client_headers):
    api_client.put("/api/profile", headers=client_headers, json={"target_role": "backend"})
    api_client.post("/api/plan/generate", headers=client_headers)
    session = api_client.post("/api/sessions", headers=client_headers, json={"problem_id": "prob_pair_sum_sorted"}).json()
    sid = session["session"]["id"]
    code = """def pair_sum_sorted(prices, target):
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
"""
    tests = api_client.post(f"/api/sessions/{sid}/tests", headers=client_headers, json={"code": code}).json()
    assert tests["ok"], tests
    custom = api_client.post(
        f"/api/sessions/{sid}/tests",
        headers=client_headers,
        json={"code": code, "custom_cases": [{"name": "mine", "args": [[1, 2], 3], "expected": [0, 1]}]},
    ).json()
    assert custom["total"] == tests["total"] + 1
    hint = api_client.post(f"/api/sessions/{sid}/hints", headers=client_headers).json()
    assert hint["allowed"]
    rubric = api_client.post(
        f"/api/sessions/{sid}/explanation",
        headers=client_headers,
        json={"explanation": "The invariant keeps the answer inside the window. O(n) time, O(1) space. Edge cases: empty, duplicates. Alternative: hash map."},
    ).json()
    assert rubric["score"] >= 3
    finished = api_client.post(f"/api/sessions/{sid}/finish", headers=client_headers, json={"complexity": "O(n)"}).json()
    assert finished["mastery"]["level"] in {"learning", "practiced", "transferred"}


def test_report_export_over_http(api_client, client_headers):
    report = api_client.post("/api/report/draft", headers=client_headers).json()
    approval = api_client.post("/api/report/export", headers=client_headers, json={"report_id": report["id"], "filename": "http.md"}).json()
    assert approval["status"] == "pending"
    decided = api_client.post(f"/api/approvals/{approval['id']}/decide", headers=client_headers, json={"decision": "approved"}).json()
    assert decided["status"] == "approved"
    executed = api_client.post(f"/api/approvals/{approval['id']}/execute", headers=client_headers).json()
    assert Path(executed["executed"]).is_file()


def test_host_header_guard(api_client):
    response = api_client.get("/api/health", headers={"Host": "evil.example.com"})
    assert response.status_code == 403


def test_agent_run_without_model_fails_cleanly(api_client, client_headers):
    run = api_client.post("/api/agent/chat?sync=true", headers=client_headers, json={"goal": "hello"}).json()
    assert run["run"]["status"] == "failed"
    assert "API key" in run["run"]["error"]
    detail = api_client.get(f"/api/agent/runs/{run['run']['id']}", headers=client_headers).json()
    assert detail["run"]["status"] == "failed"


def test_agent_run_with_scripted_provider(api_client, client_headers):
    from pattern.agent.providers import ModelTurn, ScriptedProvider

    app = api_client.app
    provider = ScriptedProvider(
        [
            ModelTurn(tool_calls=[__import__("pattern.agent.providers", fromlist=["ToolCall"]).ToolCall(id="c1", name="get_today_brief", arguments={})]),
            ModelTurn(content="You have one mission today."),
        ]
    )
    import pattern.agent.service as service_module

    original = service_module.provider_from_settings
    service_module.provider_from_settings = lambda *args, **kwargs: provider
    try:
        run = api_client.post("/api/agent/chat?sync=true", headers=client_headers, json={"goal": "What is today?"}).json()
    finally:
        service_module.provider_from_settings = original
    assert run["run"]["status"] == "succeeded", run["run"]
    assert any(call["name"] == "get_today_brief" for call in run["tool_calls"])
    assert app.state.ctx.agent.counts()


def test_question_interrupt_and_resume(api_client, client_headers):
    import pattern.agent.service as service_module
    from pattern.agent.providers import ModelTurn, ScriptedProvider, ToolCall

    provider = ScriptedProvider(
        [
            ModelTurn(tool_calls=[ToolCall(id="c1", name="ask_user", arguments={"question": "Which pattern?"})]),
            ModelTurn(content="You chose two pointers."),
        ]
    )
    original = service_module.provider_from_settings
    service_module.provider_from_settings = lambda *args, **kwargs: provider
    try:
        run = api_client.post("/api/agent/chat?sync=true", headers=client_headers, json={"goal": "Help me choose"}).json()
        assert run["run"]["status"] == "waiting"
        interrupt = run["interrupts"][-1]
        assert interrupt["kind"] == "question"
        resumed = api_client.post(
            f"/api/agent/runs/{run['run']['id']}/resume?sync=true",
            headers=client_headers,
            json={"interrupt_id": interrupt["id"], "response": {"answer": "two pointers"}},
        ).json()
    finally:
        service_module.provider_from_settings = original
    assert resumed["run"]["status"] == "succeeded"
    assert any(message["content"] == "You chose two pointers." for message in resumed["messages"])


def test_approval_interrupt_does_not_execute(api_client, client_headers):
    import pattern.agent.service as service_module
    from pattern.agent.providers import ModelTurn, ScriptedProvider, ToolCall

    report = api_client.post("/api/report/draft", headers=client_headers).json()
    provider = ScriptedProvider(
        [
            ModelTurn(tool_calls=[ToolCall(id="c1", name="request_report_export", arguments={"report_id": report["id"], "filename": "agent.md"})]),
            ModelTurn(content="Approval requested."),
        ]
    )
    original = service_module.provider_from_settings
    service_module.provider_from_settings = lambda *args, **kwargs: provider
    try:
        run = api_client.post("/api/agent/chat?sync=true", headers=client_headers, json={"goal": "export"}).json()
        assert run["run"]["status"] == "waiting"
        interrupt = run["interrupts"][-1]
        assert interrupt["kind"] == "approval"
        approval_id = interrupt["payload"]["approval_id"]
        approval = api_client.get(f"/api/approvals/{approval_id}", headers=client_headers).json()
        assert approval["status"] == "pending"
        assert not (Path(api_client.app.state.ctx.settings.exports_dir) / "agent.md").exists()
        api_client.post(
            f"/api/agent/runs/{run['run']['id']}/resume?sync=true",
            headers=client_headers,
            json={"interrupt_id": interrupt["id"], "response": {"approved": True}},
        )
        approval = api_client.get(f"/api/approvals/{approval_id}", headers=client_headers).json()
        assert approval["status"] == "pending"  # approval is not execution
        assert not (Path(api_client.app.state.ctx.settings.exports_dir) / "agent.md").exists()
    finally:
        service_module.provider_from_settings = original


def test_brief_without_profile_has_no_mission(api_client, client_headers):
    brief = api_client.get("/api/brief/today", headers=client_headers).json()
    assert brief["profile"] is None
    assert brief["mission"] is None
    assert brief["plan"] is None


def test_worker_skips_until_a_goal_exists(ctx):
    from pattern.worker.runtime import WorkerRuntime

    result = WorkerRuntime(ctx).run_once()
    assert result["ok"]
    assert result.get("skipped") == "no profile yet"
    assert ctx.missions.list() == []


def test_model_key_is_write_only_and_encrypted(api_client, client_headers):
    saved = api_client.put(
        "/api/settings/model",
        headers=client_headers,
        json={"api_key": "sk-live-abcdef123456", "base_url": "https://api.example.com/v1", "model": "demo-model"},
    ).json()
    assert saved["model"]["key_configured"]
    assert saved["model"]["secret"]["source"] == "local"

    body = api_client.get("/api/settings", headers=client_headers).text
    assert "sk-live" not in body
    assert "ciphertext" not in body

    ctx = api_client.app.state.ctx
    row = ctx.ops.get_setting("secret:model_api_key")
    assert row and row.get("ciphertext")
    assert "sk-live" not in row["ciphertext"]
    assert ctx.model_key() == "sk-live-abcdef123456"

    removed = api_client.delete("/api/settings/model", headers=client_headers).json()
    assert not removed["model"]["key_configured"]
    assert ctx.model_key() == ""


def test_drill_over_http(api_client, client_headers):
    data = api_client.get("/api/drill?count=3", headers=client_headers).json()
    assert len(data["questions"]) == 3
    question = data["questions"][0]
    assert question["options"]
    assert "correct" not in question
    answer = api_client.post(
        "/api/drill/answer",
        headers=client_headers,
        json={"problem_id": question["problem_id"], "pattern_id": question["options"][0]},
    ).json()
    assert "correct" in answer
    assert answer["pattern_id"]


def test_fetcher_ssrf_guard_unit():
    import pytest

    from pattern.adapters.fetcher import Fetcher
    from pattern.domain.errors import Validation

    with pytest.raises(Validation):
        Fetcher().validate_target("http://127.0.0.1:8080/x")

