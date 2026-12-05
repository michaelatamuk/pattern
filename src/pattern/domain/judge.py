"""Judge contract: declarative test specs and result types.

The judge is deterministic. The agent never decides whether a test passed. Variant
tests are data with a reference solution, never model-authored executable code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .errors import Validation


@dataclass
class TestResult:
    name: str
    passed: bool
    expected: Any = None
    actual: Any = None
    error: str = ""
    duration_ms: int = 0


@dataclass
class JudgeReport:
    ok: bool
    passed: int = 0
    total: int = 0
    results: list[TestResult] = field(default_factory=list)
    error: str = ""
    duration_ms: int = 0
    timed_out: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "passed": self.passed,
            "total": self.total,
            "results": [result.__dict__ for result in self.results],
            "error": self.error,
            "duration_ms": self.duration_ms,
            "timed_out": self.timed_out,
        }


def validate_tests(spec: dict[str, Any]) -> None:
    if not isinstance(spec, dict):
        raise Validation("Tests must be an object")
    kind = spec.get("kind")
    if kind not in {"function", "stdio"}:
        raise Validation("Test kind must be 'function' or 'stdio'")
    cases = spec.get("cases")
    if not isinstance(cases, list) or not cases:
        raise Validation("Tests need at least one case")
    if kind == "function" and not str(spec.get("entry") or "").isidentifier():
        raise Validation("Function tests need a valid entry point")
    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            raise Validation(f"Test case {index} must be an object")
        if not case.get("name"):
            raise Validation(f"Test case {index} needs a name")
        if kind == "function":
            if "args" not in case or "expected" not in case:
                raise Validation(f"Test case {index} needs args and expected")
            if not isinstance(case["args"], list):
                raise Validation(f"Test case {index} args must be a list")
        else:
            if "input" not in case or "expected_output" not in case:
                raise Validation(f"Test case {index} needs input and expected_output")
