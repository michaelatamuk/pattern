"""Domain errors with stable codes and HTTP/CLI mappings."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PatternError(Exception):
    message: str
    code: str = "internal_error"
    status: int = 500
    exit_code: int = 1
    details: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        return self.message


class NotFound(PatternError):
    def __init__(self, what: str, *, code: str = "not_found") -> None:
        super().__init__(f"{what} was not found", code=code, status=404, exit_code=2)


class Validation(PatternError):
    def __init__(self, message: str, **details: Any) -> None:
        super().__init__(message, code="validation_error", status=400, exit_code=2, details=details)


class Conflict(PatternError):
    def __init__(self, message: str, code: str = "conflict", **details: Any) -> None:
        super().__init__(message, code=code, status=409, exit_code=3, details=details)


class StateError(PatternError):
    def __init__(self, message: str, **details: Any) -> None:
        super().__init__(message, code="state_invalid", status=409, exit_code=3, details=details)


class ApprovalRequired(PatternError):
    def __init__(self, message: str = "This action requires an approval") -> None:
        super().__init__(message, code="approval_required", status=428, exit_code=3)


class Forbidden(PatternError):
    def __init__(self, message: str = "Not allowed") -> None:
        super().__init__(message, code="forbidden", status=403, exit_code=3)


class Unauthorized(PatternError):
    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(message, code="unauthorized", status=401, exit_code=3)


class ConfigError(PatternError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="config_error", status=500, exit_code=4)


class Unavailable(PatternError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="unavailable", status=503, exit_code=1)


class MigrationError(ConfigError):
    pass
