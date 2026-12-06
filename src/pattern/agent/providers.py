"""Model providers: one OpenAI-compatible adapter plus a scripted test provider."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Protocol

from ..config import Settings, model_api_key
from ..domain.errors import ConfigError


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelTurn:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)


class ModelProvider(Protocol):
    name: str
    model: str

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelTurn: ...


class OpenAICompatibleProvider:
    """Any OpenAI-compatible chat endpoint with function calling."""

    name = "openai-compatible"

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelTurn:
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        response = client.chat.completions.create(**kwargs)
        message = response.choices[0].message
        calls: list[ToolCall] = []
        for call in message.tool_calls or []:
            try:
                arguments = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                arguments = {"_raw": call.function.arguments}
            calls.append(ToolCall(id=call.id, name=call.function.name, arguments=arguments))
        usage = {}
        if response.usage:
            usage = {
                "prompt_tokens": int(response.usage.prompt_tokens or 0),
                "completion_tokens": int(response.usage.completion_tokens or 0),
            }
        return ModelTurn(content=message.content or "", tool_calls=calls, usage=usage)


class ScriptedProvider:
    """Replays turns for tests. No network, no model key."""

    name = "scripted"

    def __init__(self, turns: list[ModelTurn], model: str = "scripted") -> None:
        self.turns = list(turns)
        self.model = model
        self.calls: list[dict[str, Any]] = []

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelTurn:
        self.calls.append({"messages": [dict(item) for item in messages], "tools": tools})
        if not self.turns:
            return ModelTurn(content="Done.")
        return self.turns.pop(0)


def provider_from_settings(
    settings: Settings,
    *,
    key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
) -> ModelProvider:
    resolved = key if key is not None else model_api_key(settings)
    if not resolved:
        raise ConfigError(
            f"No model API key configured. Add one in Settings, or set {settings.ai_key_env}."
        )
    return OpenAICompatibleProvider(
        api_key=resolved,
        base_url=base_url or settings.ai_base_url,
        model=model or settings.ai_model,
        temperature=settings.ai_temperature,
        max_tokens=settings.ai_max_output_tokens,
    )
