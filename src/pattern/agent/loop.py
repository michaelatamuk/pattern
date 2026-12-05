"""A small ReAct loop with typed tools, budgets and interrupt/resume.

Pattern owns this loop instead of embedding a large agent framework: the product
needs a scriptable, local-first runtime with durable state. Run state is persisted
after every step, so resume rebuilds the conversation from rows rather than from
an in-memory agent instance.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .providers import ModelProvider, ModelTurn


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    fn: Callable[..., dict[str, Any]]
    interrupt: str | None = None

    def spec(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass
class AgentHooks:
    on_message: Callable[[str, str], None] = lambda role, content: None
    on_tool_start: Callable[[str, dict[str, Any]], str] = lambda name, args: ""
    on_tool_end: Callable[[str, str, dict[str, Any]], None] = lambda call_id, status, result: None


@dataclass
class AgentResult:
    status: str
    output: str = ""
    messages: list[dict[str, Any]] = field(default_factory=list)
    interrupt: dict[str, Any] | None = None
    tool_calls: int = 0
    error: str = ""
    usage: dict[str, int] = field(default_factory=dict)


class ReActAgent:
    def __init__(
        self,
        provider: ModelProvider,
        tools: list[Tool],
        *,
        max_iterations: int = 10,
        max_tool_calls: int = 16,
        hooks: AgentHooks | None = None,
    ) -> None:
        self.provider = provider
        self.tools = {tool.name: tool for tool in tools}
        self.max_iterations = max_iterations
        self.max_tool_calls = max_tool_calls
        self.hooks = hooks or AgentHooks()

    def run(self, messages: list[dict[str, Any]]) -> AgentResult:
        conversation = [dict(item) for item in messages]
        specs = [tool.spec() for tool in self.tools.values()]
        calls = 0
        usage: dict[str, int] = {}
        for _ in range(self.max_iterations):
            try:
                turn: ModelTurn = self.provider.complete(conversation, specs)
            except Exception as exc:
                return AgentResult(
                    status="failed",
                    messages=conversation,
                    error=f"Model call failed: {exc}"[:1000],
                    usage=usage,
                )
            for key, value in turn.usage.items():
                usage[key] = usage.get(key, 0) + int(value)
            assistant: dict[str, Any] = {"role": "assistant", "content": turn.content or ""}
            if turn.tool_calls:
                assistant["tool_calls"] = [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {"name": call.name, "arguments": _json(call.arguments)},
                    }
                    for call in turn.tool_calls
                ]
            conversation.append(assistant)
            if turn.content:
                self.hooks.on_message("assistant", turn.content)
            if not turn.tool_calls:
                return AgentResult(
                    status="succeeded",
                    output=turn.content,
                    messages=conversation,
                    tool_calls=calls,
                    usage=usage,
                )
            for call in turn.tool_calls:
                calls += 1
                if calls > self.max_tool_calls:
                    return AgentResult(
                        status="budget_exceeded",
                        messages=conversation,
                        error="The tool-call budget is exhausted.",
                        tool_calls=calls,
                        usage=usage,
                    )
                tool = self.tools.get(call.name)
                call_id = self.hooks.on_tool_start(call.name, call.arguments)
                if tool is None:
                    result = {
                        "ok": False,
                        "error": {"code": "unknown_tool", "message": f"Unknown tool: {call.name}"},
                    }
                else:
                    try:
                        result = tool.fn(**call.arguments)
                    except Exception as exc:
                        result = {
                            "ok": False,
                            "error": {"code": getattr(exc, "code", "tool_error"), "message": str(exc)[:500]},
                        }
                status = "ok" if result.get("ok") else "error"
                self.hooks.on_tool_end(call_id, status, result)
                conversation.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": _json(result),
                    }
                )
                interrupt = result.get("interrupt")
                if isinstance(interrupt, dict):
                    return AgentResult(
                        status="waiting",
                        messages=conversation,
                        interrupt=interrupt,
                        tool_calls=calls,
                        usage=usage,
                    )
        return AgentResult(
            status="failed",
            messages=conversation,
            error=f"Reached the iteration limit ({self.max_iterations}).",
            tool_calls=calls,
            usage=usage,
        )


def _json(value: Any) -> str:
    import json

    return json.dumps(value, ensure_ascii=False, default=str)
