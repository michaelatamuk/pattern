"""Configuration: the only module that reads the environment.

Resolution order: defaults < ``config.toml`` < ``PATTERN_*`` environment < explicit
overrides. Secrets are never written to ``config.toml``; only environment variables
are read for the model key.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .domain.errors import ConfigError

APP_NAME = "pattern"
DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default) or default


def _bool(value: str | bool | None, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None or value == "":
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True, slots=True)
class Settings:
    home: Path
    db_path: Path
    database_url: str = ""
    host: str = "127.0.0.1"
    port: int = 8766
    open_browser: bool = True
    api_token: str = ""
    allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost", "::1")
    worker_enabled: bool = True
    timezone: str = "UTC"
    ai_provider: str = "openai-compatible"
    ai_base_url: str = DEFAULT_BASE_URL
    ai_model: str = DEFAULT_MODEL
    ai_key_env: str = "PATTERN_MODEL_API_KEY"
    ai_max_output_tokens: int = 1200
    ai_temperature: float = 0.2
    agent_max_iterations: int = 10
    agent_max_tool_calls: int = 16
    agent_timeout_seconds: int = 180
    prompt_version: str = "1"
    judge_timeout_seconds: int = 10
    judge_memory_mb: int = 512
    judge_output_kb: int = 64
    review_interval_hours: int = 1
    trace_retention_days: int = 30
    log_level: str = "INFO"
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def config_path(self) -> Path:
        return self.home / "config.toml"

    @property
    def exports_dir(self) -> Path:
        return self.home / "exports"

    @property
    def backups_dir(self) -> Path:
        return self.home / "backups"

    @property
    def logs_dir(self) -> Path:
        return self.home / "logs"

    @property
    def static_dir(self) -> Path:
        return Path(__file__).resolve().parent / "interfaces" / "api" / "static" / "dist"

    @property
    def resources_dir(self) -> Path:
        return Path(__file__).resolve().parent / "resources"

    @property
    def remote_bind(self) -> bool:
        return self.host not in {"127.0.0.1", "localhost", "::1"}


def default_home() -> Path:
    raw = _env("PATTERN_HOME")
    return Path(raw).expanduser().resolve() if raw else (Path.home() / ".pattern").resolve()


def _read_toml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Could not parse {path}: {exc}") from exc
    return data if isinstance(data, dict) else {}


def _section(data: dict[str, Any], name: str) -> dict[str, Any]:
    value = data.get(name, {})
    return value if isinstance(value, dict) else {}


def load_settings(home: Path | None = None, **overrides: Any) -> Settings:
    base = (home or default_home()).expanduser().resolve()
    data = _read_toml(base / "config.toml")
    server = _section(data, "server")
    worker = _section(data, "worker")
    ai = _section(data, "ai")
    judge = _section(data, "judge")

    database_url = overrides.get("database_url") or _env("PATTERN_DATABASE_URL") or ""
    db_path = base / "pattern.db"
    if database_url.startswith("sqlite:///"):
        db_path = Path(database_url.removeprefix("sqlite:///")).expanduser().resolve()
        database_url = ""

    host = overrides.get("host") or _env("PATTERN_HOST") or str(server.get("host", "127.0.0.1"))
    port = _int(overrides.get("port") or _env("PATTERN_PORT") or server.get("port", 8766), 8766)
    token = _env("PATTERN_API_TOKEN") or str(server.get("api_token", ""))
    allowed_hosts = [
        str(item)
        for item in server.get("allowed_hosts", ["127.0.0.1", "localhost", "::1", "testserver", host])
    ]
    allowed_hosts.extend(
        item.strip() for item in _env("PATTERN_ALLOWED_HOSTS").split(",") if item.strip()
    )
    if host not in {"127.0.0.1", "localhost", "::1"} and len(token) < 32:
        raise ConfigError(
            "Binding Pattern to a non-loopback host requires PATTERN_API_TOKEN with at least 32 characters"
        )

    settings = Settings(
        home=base,
        db_path=db_path,
        database_url=database_url,
        host=host,
        port=port,
        open_browser=_bool(server.get("open_browser", True), True),
        api_token=token,
        allowed_hosts=tuple(dict.fromkeys(allowed_hosts)),
        worker_enabled=_bool(worker.get("enabled", True), True),
        timezone=str(worker.get("timezone", "UTC")),
        ai_provider=str(_env("PATTERN_AI_PROVIDER") or ai.get("provider", "openai-compatible")),
        ai_base_url=str(_env("PATTERN_LLM_BASE_URL") or ai.get("base_url", DEFAULT_BASE_URL)),
        ai_model=str(_env("PATTERN_LLM_MODEL") or ai.get("model", DEFAULT_MODEL)),
        ai_key_env=str(ai.get("key_env", "PATTERN_MODEL_API_KEY")),
        ai_max_output_tokens=_int(ai.get("max_output_tokens", 1200), 1200),
        ai_temperature=float(ai.get("temperature", 0.2) or 0.2),
        agent_max_iterations=_int(ai.get("max_iterations", 10), 10),
        agent_max_tool_calls=_int(ai.get("max_tool_calls", 16), 16),
        agent_timeout_seconds=_int(ai.get("timeout_seconds", 180), 180),
        prompt_version=str(ai.get("prompt_version", "1")),
        judge_timeout_seconds=_int(judge.get("timeout_seconds", 10), 10),
        judge_memory_mb=_int(judge.get("memory_mb", 512), 512),
        judge_output_kb=_int(judge.get("output_kb", 64), 64),
        review_interval_hours=_int(worker.get("review_interval_hours", 1), 1),
        trace_retention_days=_int(worker.get("trace_retention_days", 30), 30),
        log_level=_env("PATTERN_LOG_LEVEL", "INFO").upper(),
        extra=data,
    )
    for key, value in overrides.items():
        if key in {"home", "database_url", "host", "port"}:
            continue
        if hasattr(settings, key):
            object.__setattr__(settings, key, value)
    return settings


def ensure_layout(settings: Settings) -> None:
    for directory in (
        settings.home,
        settings.exports_dir,
        settings.backups_dir,
        settings.logs_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)
    if not settings.config_path.exists():
        write_default_config(settings)


def write_default_config(settings: Settings) -> None:
    text = f"""# Pattern configuration. Secrets belong in environment variables.
schema_version = 1

[server]
host = "{settings.host}"
port = {settings.port}
open_browser = true

[worker]
enabled = true
timezone = "{settings.timezone}"
review_interval_hours = {settings.review_interval_hours}

[ai]
provider = "{settings.ai_provider}"
base_url = "{settings.ai_base_url}"
model = "{settings.ai_model}"
key_env = "{settings.ai_key_env}"

[judge]
timeout_seconds = {settings.judge_timeout_seconds}
memory_mb = {settings.judge_memory_mb}
output_kb = {settings.judge_output_kb}
"""
    settings.config_path.write_text(text, encoding="utf-8")


def model_api_key(settings: Settings) -> str:
    return _env(settings.ai_key_env) or _env("PATTERN_LLM_API_KEY")


def model_configured(settings: Settings) -> bool:
    return bool(model_api_key(settings))
