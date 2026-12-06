from pattern.agent.providers import ModelTurn
from pattern.application import model_health
from pattern.application.context import open_context
from pattern.config import load_settings


def _ctx(tmp_path):
    return open_context(settings=load_settings(home=tmp_path))


def test_missing_key_reports_cleanly(tmp_path):
    ctx = _ctx(tmp_path)
    result = model_health.test_connection(ctx)
    assert not result["ok"]
    assert "key" in result["error"].lower()


def test_successful_connection(monkeypatch, tmp_path):
    ctx = _ctx(tmp_path)
    ctx.set_model_key("sk-test-1234567890")

    class Fake:
        model = "fake-model"

        def complete(self, messages, tools):
            assert tools == []
            return ModelTurn(content="ready")

    monkeypatch.setattr(
        "pattern.application.model_health.provider_from_settings",
        lambda *args, **kwargs: Fake(),
    )
    result = model_health.test_connection(ctx)
    assert result["ok"]
    assert result["reply"] == "ready"
    assert result["model"] == "fake-model"


def test_provider_error_is_returned_not_raised(monkeypatch, tmp_path):
    ctx = _ctx(tmp_path)
    ctx.set_model_key("sk-test-1234567890")

    class Broken:
        model = "broken"

        def complete(self, messages, tools):
            raise RuntimeError("401 invalid api key")

    monkeypatch.setattr(
        "pattern.application.model_health.provider_from_settings",
        lambda *args, **kwargs: Broken(),
    )
    result = model_health.test_connection(ctx)
    assert not result["ok"]
    assert "401" in result["error"]
