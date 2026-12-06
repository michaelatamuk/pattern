from pattern.adapters.judge import Judge
from pattern.domain.judge import JudgeReport


class FlakyJudge(Judge):
    def __init__(self):
        super().__init__(timeout_seconds=5)
        self.calls = 0

    def _run_once(self, code, tests, language):
        self.calls += 1
        if self.calls == 1:
            return JudgeReport(ok=False, total=len(tests["cases"]), error="spawn failed")
        return super()._run_once(code, tests, language)


class AlwaysBroken(Judge):
    def _run_once(self, code, tests, language):
        return JudgeReport(ok=False, total=len(tests["cases"]), error="spawn failed")


SPEC = {"kind": "function", "entry": "f", "cases": [{"name": "a", "args": [1], "expected": 2}]}


def test_infrastructure_failure_retries_once():
    judge = FlakyJudge()
    report = judge.run_tests("def f(x):\n    return x + 1\n", SPEC)
    assert report.ok
    assert judge.calls == 2


def test_real_wrong_answer_does_not_retry():
    judge = Judge(timeout_seconds=5)
    report = judge.run_tests("def f(x):\n    return x\n", SPEC)
    assert not report.ok
    assert len(report.results) == 1


def test_persistent_infrastructure_failure_returns_error():
    judge = AlwaysBroken()
    report = judge.run_tests("def f(x):\n    return x + 1\n", SPEC)
    assert not report.ok
    assert report.error
