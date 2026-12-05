import pytest

from pattern.adapters.judge import Judge
from pattern.domain.errors import Validation

KEYWORDS = {"kind": "stdio", "cases": [{"name": "echo", "input": "hello\n", "expected_output": "hello"}]}


def test_judge_passes_and_reports():
    judge = Judge(timeout_seconds=5)
    report = judge.run_tests("def add(a, b):\n    return a + b\n", {"kind": "function", "entry": "add", "cases": [{"name": "one", "args": [1, 2], "expected": 3}]})
    assert report.ok and report.passed == 1


def test_judge_reports_failing_case_with_values():
    judge = Judge(timeout_seconds=5)
    report = judge.run_tests("def add(a, b):\n    return a - b\n", {"kind": "function", "entry": "add", "cases": [{"name": "one", "args": [1, 2], "expected": 3}]})
    assert not report.ok
    assert report.results[0].expected == 3
    assert report.results[0].actual == -1


def test_judge_times_out():
    judge = Judge(timeout_seconds=1)
    report = judge.run_tests("def f():\n    while True:\n        pass\n", {"kind": "function", "entry": "f", "cases": [{"name": "loop", "args": [], "expected": None}]})
    assert report.timed_out
    assert not report.ok


def test_judge_captures_exceptions():
    judge = Judge(timeout_seconds=5)
    report = judge.run_tests("def f():\n    raise ValueError('boom')\n", {"kind": "function", "entry": "f", "cases": [{"name": "raises", "args": [], "expected": 1}]})
    assert not report.ok
    assert "ValueError" in report.results[0].error


def test_judge_output_bomb_is_bounded():
    judge = Judge(timeout_seconds=5, output_kb=4)
    code = "def f():\n    print('x' * 1000000)\n    return 1\n"
    report = judge.run_tests(code, {"kind": "function", "entry": "f", "cases": [{"name": "noisy", "args": [], "expected": 1}]})
    assert not report.timed_out
    assert report.ok  # user stdout is capped and discarded; the judge stays bounded
    assert len(report.error) < 5000


def test_judge_stdio_python():
    judge = Judge(timeout_seconds=5)
    code = "import sys\nprint(sys.stdin.read().strip())\n"
    report = judge.run_tests(code, KEYWORDS)
    assert report.ok


def test_judge_no_shell_interpolation():
    judge = Judge(timeout_seconds=5)
    code = "def f(name):\n    return name\n"
    report = judge.run_tests(code, {"kind": "function", "entry": "f", "cases": [{"name": "inject", "args": ["; rm -rf /"], "expected": "; rm -rf /"}]})
    assert report.ok


def test_judge_unknown_language():
    judge = Judge()
    with pytest.raises(Validation):
        judge.run_tests("x", {"kind": "stdio", "cases": [{"name": "a", "input": "", "expected_output": ""}]}, language="brainfuck")


def test_judge_missing_runtime_is_reported(monkeypatch):
    judge = Judge()
    monkeypatch.setitem(
        Judge._COMMANDS,
        "go",
        ("solution.go", ["pattern-runtime-that-does-not-exist", "solution.go"]),
    )
    report = judge.run_tests(
        "print(1)",
        {"kind": "stdio", "cases": [{"name": "a", "input": "", "expected_output": "1"}]},
        language="go",
    )
    assert not report.ok
    assert "runtime" in report.error.lower()


def test_discriminative_check():
    judge = Judge(timeout_seconds=5)
    parent = "def f(xs):\n    return len(xs)\n"
    tests = {"kind": "function", "entry": "f", "cases": [{"name": "sum", "args": [[1, 2]], "expected": 3}]}
    assert judge.is_discriminative(parent, tests)
