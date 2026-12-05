from pattern.agent.loop import AgentHooks, ReActAgent, Tool
from pattern.agent.providers import ModelTurn, ScriptedProvider, ToolCall


def echo_tool(calls):
    def fn(text: str):
        calls.append(text)
        return {"ok": True, "data": {"echoed": text}}

    return Tool(
        name="echo",
        description="Echo text",
        parameters={"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
        fn=fn,
    )


def test_loop_runs_tool_then_answers():
    seen = []
    provider = ScriptedProvider(
        [
            ModelTurn(tool_calls=[ToolCall(id="c1", name="echo", arguments={"text": "hi"})]),
            ModelTurn(content="All done."),
        ]
    )
    hooks = AgentHooks(on_tool_start=lambda name, args: "call_1", on_tool_end=lambda cid, status, result: seen.append((cid, status)))
    agent = ReActAgent(provider, [echo_tool([])], hooks=hooks)
    result = agent.run([{"role": "user", "content": "echo hi"}])
    assert result.status == "succeeded"
    assert result.output == "All done."
    assert result.tool_calls == 1
    assert seen == [("call_1", "ok")]
    tool_message = [message for message in result.messages if message["role"] == "tool"][0]
    assert "hi" in tool_message["content"]


def test_loop_budget_is_enforced():
    provider = ScriptedProvider(
        [ModelTurn(tool_calls=[ToolCall(id=f"c{i}", name="echo", arguments={"text": "x"})]) for i in range(5)]
    )
    agent = ReActAgent(provider, [echo_tool([])], max_tool_calls=2)
    result = agent.run([{"role": "user", "content": "go"}])
    assert result.status == "budget_exceeded"


def test_loop_iteration_limit():
    provider = ScriptedProvider(
        [ModelTurn(tool_calls=[ToolCall(id=f"c{i}", name="echo", arguments={"text": "x"})]) for i in range(5)]
    )
    agent = ReActAgent(provider, [echo_tool([])], max_iterations=2, max_tool_calls=10)
    result = agent.run([{"role": "user", "content": "go"}])
    assert result.status == "failed"
    assert "iteration limit" in result.error


def test_loop_unknown_tool_recovers():
    provider = ScriptedProvider(
        [
            ModelTurn(tool_calls=[ToolCall(id="c1", name="missing", arguments={})]),
            ModelTurn(content="Recovered."),
        ]
    )
    agent = ReActAgent(provider, [echo_tool([])])
    result = agent.run([{"role": "user", "content": "go"}])
    assert result.status == "succeeded"
    tool_message = [message for message in result.messages if message["role"] == "tool"][0]
    assert "unknown_tool" in tool_message["content"]


def test_loop_tool_exception_becomes_envelope():
    def boom(text: str):
        raise RuntimeError("kaboom")

    provider = ScriptedProvider(
        [
            ModelTurn(tool_calls=[ToolCall(id="c1", name="echo", arguments={"text": "x"})]),
            ModelTurn(content="ok"),
        ]
    )
    agent = ReActAgent(provider, [Tool(name="echo", description="", parameters={"type": "object"}, fn=boom)])
    result = agent.run([{"role": "user", "content": "go"}])
    tool_message = [message for message in result.messages if message["role"] == "tool"][0]
    assert "kaboom" in tool_message["content"]


def test_loop_stops_on_interrupt():
    def ask(question: str):
        return {"ok": True, "data": {}, "interrupt": {"kind": "question", "question": question}}

    provider = ScriptedProvider([ModelTurn(tool_calls=[ToolCall(id="c1", name="ask", arguments={"question": "which?"})])])
    tool = Tool(name="ask", description="", parameters={"type": "object", "properties": {"question": {"type": "string"}}}, fn=ask, interrupt="question")
    agent = ReActAgent(provider, [tool])
    result = agent.run([{"role": "user", "content": "go"}])
    assert result.status == "waiting"
    assert result.interrupt == {"kind": "question", "question": "which?"}


def test_loop_model_failure_is_reported():
    class Broken:
        name = "broken"
        model = "broken"

        def complete(self, messages, tools):
            raise RuntimeError("provider down")

    agent = ReActAgent(Broken(), [])
    result = agent.run([{"role": "user", "content": "go"}])
    assert result.status == "failed"
    assert "provider down" in result.error
