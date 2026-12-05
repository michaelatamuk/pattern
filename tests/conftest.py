import pytest

from pattern.application.context import open_context
from pattern.config import load_settings


@pytest.fixture()
def settings(tmp_path):
    return load_settings(home=tmp_path)


@pytest.fixture()
def ctx(settings):
    return open_context(settings=settings, home=settings.home)


@pytest.fixture()
def demo_ctx(ctx):
    from pattern.application.demo import seed_demo

    seed_demo(ctx)
    return ctx


@pytest.fixture()
def api_client(settings):
    from fastapi.testclient import TestClient

    from pattern.interfaces.api.app import create_app

    with TestClient(create_app(settings)) as client:
        yield client


@pytest.fixture()
def client_headers():
    return {"X-Pattern-Client": "web"}


@pytest.fixture()
def no_network(monkeypatch):
    """Fail any real outbound socket unless a test is marked live."""

    def guard(*args, **kwargs):
        raise RuntimeError("Network access is disabled in tests")

    monkeypatch.setattr("socket.socket.connect", guard)
    return guard
