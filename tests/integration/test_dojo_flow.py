from pathlib import Path

from fastapi.testclient import TestClient

from pattern.config import load_settings
from pattern.interfaces.api.app import create_app

CODE = """def pair_sum_sorted(prices, target):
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


def _client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(load_settings(tmp_path)))


def test_dojo_flow_over_http(tmp_path):
    client = _client(tmp_path)
    headers = {"X-Pattern-Client": "web"}
    session = client.post(
        "/api/sessions", headers=headers, json={"problem_id": "prob_pair_sum_sorted"}
    ).json()
    sid = session["session"]["id"]

    state = client.get(f"/api/dojo/{sid}", headers=headers).json()
    assert state["dojo"]["next"] == "goal"
    assert state["dojo"]["visual"]["values"] == [2, 7, 11, 15]
    assert state["dojo"]["total"] == 4

    goal = client.post(
        f"/api/dojo/{sid}/answer",
        headers=headers,
        json={"step": "goal", "answer": "Find the two prices whose sum is the budget."},
    ).json()
    assert goal["result"]["passed"]
    assert goal["state"]["dojo"]["next"] == "invariant"

    wrong = client.post(
        f"/api/dojo/{sid}/answer",
        headers=headers,
        json={"step": "invariant", "answer": 1},
    ).json()
    assert not wrong["result"]["passed"]
    assert wrong["result"]["feedback"]

    right = client.post(
        f"/api/dojo/{sid}/answer",
        headers=headers,
        json={"step": "invariant", "answer": 0},
    ).json()
    assert right["result"]["passed"]

    move = client.post(
        f"/api/dojo/{sid}/answer", headers=headers, json={"step": "move", "answer": "right"}
    ).json()
    assert move["result"]["passed"]
    assert move["state"]["dojo"]["next"] == "explain"

    explain = client.post(
        f"/api/dojo/{sid}/answer",
        headers=headers,
        json={
            "step": "explain",
            "answer": [
                "The sum is too large so the right price cannot pair with anything smaller.",
                "O(n) time and O(1) space.",
                "empty input",
            ],
        },
    ).json()
    assert explain["result"]["passed"]
    assert explain["state"]["dojo"]["done"]

    tests = client.post(f"/api/sessions/{sid}/tests", headers=headers, json={"code": CODE}).json()
    assert tests["ok"]

    rubric = client.post(
        f"/api/sessions/{sid}/explanation",
        headers=headers,
        json={
            "explanation": (
                "The invariant is that the window always contains the answer; the sorted order "
                "makes each discard safe. O(n) time, O(1) space. Edge case: an empty list."
            ),
            "counterfactual": "If the list is empty the loop never runs.",
        },
    ).json()
    assert rubric["score"] >= 3

    finished = client.post(
        f"/api/sessions/{sid}/finish", headers=headers, json={"complexity": "O(n)"}
    ).json()
    kinds = {item["kind"] for item in finished["evidence"]}
    assert "independent_solution" in kinds
    assert "verified_explanation" in kinds
    assert finished["review"]["pattern_id"] == "two-pointers"


def test_dojo_answer_is_idempotent_per_step(tmp_path):
    client = _client(tmp_path)
    headers = {"X-Pattern-Client": "web"}
    sid = client.post(
        "/api/sessions", headers=headers, json={"problem_id": "prob_pair_sum_sorted"}
    ).json()["session"]["id"]
    client.post(f"/api/dojo/{sid}/answer", headers=headers, json={"step": "goal", "answer": "Find a pair of prices that sums to the budget."})
    client.post(f"/api/dojo/{sid}/answer", headers=headers, json={"step": "goal", "answer": "Find a pair of prices that sums to the budget."})
    state = client.get(f"/api/dojo/{sid}", headers=headers).json()
    assert state["dojo"]["passed"] == 1


def test_dojo_refuses_unknown_step(tmp_path):
    client = _client(tmp_path)
    headers = {"X-Pattern-Client": "web"}
    sid = client.post(
        "/api/sessions", headers=headers, json={"problem_id": "prob_pair_sum_sorted"}
    ).json()["session"]["id"]
    response = client.post(f"/api/dojo/{sid}/answer", headers=headers, json={"step": "nope", "answer": 1})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
