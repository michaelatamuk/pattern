"""The OpenAI-compatible path over real HTTP, without a real provider.

A tiny local server answers two requests: a tool call, then a final message. This
exercises the SDK, the wire format, the ReAct loop and the trace together.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from pattern.agent.service import AgentService
from pattern.application.context import open_context
from pattern.config import load_settings


class FakeOpenAI(BaseHTTPRequestHandler):
    calls: list[dict] = []

    def do_POST(self) -> None:  # noqa: N802 - http.server API
        length = int(self.headers.get("content-length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        type(self).calls.append(body)
        first = len(type(self).calls) == 1
        if first:
            message = {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {"name": "get_today_brief", "arguments": "{}"},
                    }
                ],
            }
            finish = "tool_calls"
        else:
            message = {"role": "assistant", "content": "You have one mission today."}
            finish = "stop"
        payload = {
            "id": "cmpl_test",
            "object": "chat.completion",
            "created": 0,
            "model": "fake-model",
            "choices": [{"index": 0, "message": message, "finish_reason": finish}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16},
        }
        raw = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args) -> None:  # silence the test output
        return


@pytest.fixture()
def fake_provider():
    FakeOpenAI.calls = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeOpenAI)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1"
    finally:
        server.shutdown()
        server.server_close()


def test_agent_calls_a_tool_over_real_http(tmp_path, fake_provider):
    ctx = open_context(settings=load_settings(home=tmp_path))
    ctx.set_model_key("sk-test-local")
    ctx.set_model_overrides(fake_provider, "fake-model")
    service = AgentService(ctx)
    run = service.create_run(kind="chat", goal="What is today?")
    detail = service.run_now(str(run["id"]))

    assert detail["run"]["status"] == "succeeded", detail["run"]["error"]
    assert detail["run"]["summary"] == "You have one mission today."
    assert any(message["content"] == "You have one mission today." for message in detail["messages"])
    tools = detail["tool_calls"]
    assert tools and tools[0]["name"] == "get_today_brief"
    assert tools[0]["status"] == "ok"
    assert len(FakeOpenAI.calls) == 2
    second = FakeOpenAI.calls[1]["messages"]
    assert any(message.get("role") == "tool" for message in second)
    assert detail["run"]["tokens"] == 32  # two calls, 12 + 4 tokens each


def test_provider_error_is_a_failed_run(tmp_path):
    ctx = open_context(settings=load_settings(home=tmp_path))
    ctx.set_model_key("sk-test-local")
    ctx.set_model_overrides("http://127.0.0.1:9/v1", "fake-model")
    service = AgentService(ctx)
    run = service.create_run(kind="chat", goal="hello")
    detail = service.run_now(str(run["id"]))
    assert detail["run"]["status"] == "failed"
    assert detail["run"]["error"]
