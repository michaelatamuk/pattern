
from pattern.agent.providers import OpenAICompatibleProvider


class FakeFunction:
    def __init__(self, name, arguments):
        self.name = name
        self.arguments = arguments


class FakeCall:
    def __init__(self, name, arguments):
        self.id = "call_1"
        self.function = FakeFunction(name, arguments)


class FakeMessage:
    def __init__(self, content, tool_calls):
        self.content = content
        self.tool_calls = tool_calls


class FakeChoice:
    def __init__(self, message):
        self.message = message


class FakeUsage:
    prompt_tokens = 10
    completion_tokens = 5


class FakeResponse:
    def __init__(self, message):
        self.choices = [FakeChoice(message)]
        self.usage = FakeUsage()


class FakeCompletions:
    def __init__(self):
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return FakeResponse(FakeMessage("thinking", [FakeCall("get_today_brief", '{"a": 1}')]))


class FakeClient:
    completions = FakeCompletions()

    def __init__(self, **kwargs):
        self.init = kwargs
        self.chat = type("Chat", (), {"completions": self.completions})()


def test_openai_provider_parses_tool_calls(monkeypatch):
    import openai

    monkeypatch.setattr(openai, "OpenAI", FakeClient)
    provider = OpenAICompatibleProvider(api_key="k", base_url="http://x/v1", model="m")
    turn = provider.complete([{"role": "user", "content": "hi"}], [{"type": "function", "function": {"name": "get_today_brief"}}])
    assert turn.content == "thinking"
    assert turn.tool_calls[0].name == "get_today_brief"
    assert turn.tool_calls[0].arguments == {"a": 1}
    assert turn.usage == {"prompt_tokens": 10, "completion_tokens": 5}


def test_openai_provider_handles_bad_json_arguments(monkeypatch):
    import openai

    class BadCompletions:
        def create(self, **kwargs):
            return FakeResponse(FakeMessage("", [FakeCall("t", "not json")]))

    class BadClient(FakeClient):
        def __init__(self, **kwargs):
            self.chat = type("Chat", (), {"completions": BadCompletions()})()

    monkeypatch.setattr(openai, "OpenAI", BadClient)
    provider = OpenAICompatibleProvider(api_key="k", base_url="http://x", model="m")
    turn = provider.complete([], [])
    assert turn.tool_calls[0].arguments == {"_raw": "not json"}


def test_provider_requires_key(settings):
    import pytest

    from pattern.agent.providers import provider_from_settings
    from pattern.domain.errors import ConfigError

    with pytest.raises(ConfigError):
        provider_from_settings(settings)
