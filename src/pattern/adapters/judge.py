"""Deterministic code judge.

This is a reliability boundary, not a security sandbox. It uses a temp directory,
an environment allowlist, closed stdin, a wall-clock timeout, an output cap and,
on Windows, a Job Object with a memory limit and kill-on-close; on POSIX it uses
setrlimit and a new session. Python is the first-class language in v0.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from ..domain.errors import Validation
from ..domain.judge import JudgeReport, TestResult, validate_tests

_MB = 1024 * 1024

_HARNESS = r'''
import contextlib, json, sys

class CappedWriter:
    def __init__(self, limit=8192):
        self.limit = limit
        self.written = 0
    def write(self, text):
        if self.written < self.limit:
            sys.stderr.write(str(text)[: self.limit - self.written])
            self.written += len(str(text))
        return len(str(text))
    def flush(self):
        sys.stderr.flush()

spec = json.loads(open("spec.json", encoding="utf-8").read())
sys.path.insert(0, ".")
import solution

entry = getattr(solution, spec["entry"])
results = []
for case in spec["cases"]:
    name = case.get("name", "case")
    try:
        with contextlib.redirect_stdout(CappedWriter()):
            actual = entry(*case.get("args", []))
        expected = case.get("expected")
        results.append({
            "name": name,
            "passed": actual == expected,
            "expected": expected,
            "actual": actual,
            "error": "",
        })
    except Exception as exc:
        results.append({
            "name": name,
            "passed": False,
            "expected": case.get("expected"),
            "actual": None,
            "error": (type(exc).__name__ + ": " + str(exc))[:500],
        })
with open("results.json", "w", encoding="utf-8") as handle:
    json.dump(results, handle)
'''


def _allowed_env(workdir: Path) -> dict[str, str]:
    keep = {"SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "COMSPEC", "TEMP", "TMP"}
    env = {key: value for key, value in os.environ.items() if key in keep}
    env.update(
        {
            "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "HOME": str(workdir),
            "TMPDIR": str(workdir),
        }
    )
    return env


def _preexec(memory_mb: int, output_kb: int):
    def apply() -> None:
        try:
            import resource

            limits: Any = resource
            cpu = 5
            limits.setrlimit(limits.RLIMIT_CPU, (cpu, cpu))
            memory = memory_mb * _MB
            limits.setrlimit(limits.RLIMIT_AS, (memory, memory))
            file_size = output_kb * 1024
            limits.setrlimit(limits.RLIMIT_FSIZE, (file_size, file_size))
            limits.setrlimit(limits.RLIMIT_NOFILE, (64, 64))
            limits.setrlimit(limits.RLIMIT_NPROC, (32, 32))
            getattr(os, "setsid", lambda: None)()
        except Exception:
            pass

    return apply


class _WindowsJob:
    """A Job Object that kills the whole process tree and caps memory."""

    def __init__(self, memory_mb: int) -> None:
        self.handle = None
        if sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_ulonglong),
                ("WriteOperationCount", ctypes.c_ulonglong),
                ("OtherOperationCount", ctypes.c_ulonglong),
                ("ReadTransferCount", ctypes.c_ulonglong),
                ("WriteTransferCount", ctypes.c_ulonglong),
                ("OtherTransferCount", ctypes.c_ulonglong),
            ]

        class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_longlong),
                ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32 = kernel32
        self._terminate = kernel32.TerminateJobObject
        self._close = kernel32.CloseHandle
        self.handle = kernel32.CreateJobObjectW(None, None)
        if not self.handle:
            return
        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = 0x2000 | 0x100  # KILL_ON_JOB_CLOSE | PROCESS_MEMORY
        info.ProcessMemoryLimit = memory_mb * _MB
        kernel32.SetInformationJobObject(
            self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)
        )

    def assign(self, process: subprocess.Popen[Any]) -> None:
        if self.handle is None:
            return
        with contextlib.suppress(Exception):
            self._kernel32.AssignProcessToJobObject(self.handle, int(getattr(process, "_handle", 0)))

    def kill(self) -> None:
        if self.handle is not None:
            with contextlib.suppress(Exception):
                self._terminate(self.handle, 1)

    def close(self) -> None:
        if self.handle is not None:
            with contextlib.suppress(Exception):
                self._close(self.handle)
            self.handle = None


def _read_capped(pipe: Any, cap: int, chunks: list[bytes], overflow: threading.Event) -> None:
    total = 0
    try:
        while True:
            data = pipe.read(4096)
            if not data:
                break
            if total < cap:
                keep = data[: cap - total]
                chunks.append(keep)
            total += len(data)
            if total > cap:
                overflow.set()
                break
    except Exception:
        pass
    finally:
        with contextlib.suppress(Exception):
            pipe.close()


def _run_process(
    command: list[str],
    workdir: Path,
    *,
    timeout: int,
    memory_mb: int,
    output_kb: int,
) -> tuple[int, str, str, bool]:
    job = _WindowsJob(memory_mb)
    process = subprocess.Popen(
        command,
        cwd=workdir,
        env=_allowed_env(workdir),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        preexec_fn=_preexec(memory_mb, output_kb) if os.name != "nt" else None,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
    )
    job.assign(process)
    cap = output_kb * 1024
    out_chunks: list[bytes] = []
    err_chunks: list[bytes] = []
    overflow = threading.Event()
    threads = [
        threading.Thread(target=_read_capped, args=(process.stdout, cap, out_chunks, overflow), daemon=True),
        threading.Thread(target=_read_capped, args=(process.stderr, cap, err_chunks, overflow), daemon=True),
    ]
    for thread in threads:
        thread.start()
    timed_out = False
    try:
        code = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        job.kill()
        with contextlib.suppress(Exception):
            process.kill()
        code = -9
    if overflow.is_set():
        job.kill()
        with contextlib.suppress(Exception):
            process.kill()
    for thread in threads:
        thread.join(timeout=2)
    job.close()
    return (
        code,
        b"".join(out_chunks).decode("utf-8", "replace"),
        b"".join(err_chunks).decode("utf-8", "replace"),
        timed_out,
    )


class Judge:
    def __init__(
        self,
        *,
        timeout_seconds: int = 5,
        memory_mb: int = 512,
        output_kb: int = 64,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.memory_mb = memory_mb
        self.output_kb = output_kb

    def run_tests(
        self,
        code: str,
        tests: dict[str, Any],
        *,
        language: str = "python",
    ) -> JudgeReport:
        validate_tests(tests)
        report = self._run_once(code, tests, language)
        if not report.ok and not report.results and not report.timed_out:
            # The harness produced no per-case result: a spawn or infrastructure
            # failure, not a wrong answer. One retry keeps runs honest and stable.
            report = self._run_once(code, tests, language)
        return report

    def _run_once(self, code: str, tests: dict[str, Any], language: str) -> JudgeReport:
        if language != "python":
            return self._run_stdio_other(code, tests, language)
        if tests.get("kind") == "stdio":
            return self._run_python_stdio(code, tests)
        return self._run_python_function(code, tests)

    # -- python function tests ------------------------------------------
    def _run_python_function(self, code: str, tests: dict[str, Any]) -> JudgeReport:
        started = time.perf_counter()
        workdir = Path(tempfile.mkdtemp(prefix="pattern-judge-"))
        try:
            (workdir / "solution.py").write_text(code, encoding="utf-8")
            (workdir / "harness.py").write_text(_HARNESS, encoding="utf-8")
            spec = {"entry": tests["entry"], "cases": tests["cases"]}
            (workdir / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
            code_exit, stdout, stderr, timed_out = _run_process(
                [sys.executable, "-I", "harness.py"],
                workdir,
                timeout=self.timeout_seconds,
                memory_mb=self.memory_mb,
                output_kb=self.output_kb,
            )
            duration = int((time.perf_counter() - started) * 1000)
            if timed_out:
                return JudgeReport(
                    ok=False,
                    total=len(tests["cases"]),
                    error=f"Timed out after {self.timeout_seconds}s",
                    duration_ms=duration,
                    timed_out=True,
                )
            results_path = workdir / "results.json"
            if not results_path.is_file():
                return JudgeReport(
                    ok=False,
                    total=len(tests["cases"]),
                    error=(stderr or stdout or f"Judge exited with {code_exit}")[:2000],
                    duration_ms=duration,
                )
            try:
                raw = json.loads(results_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return JudgeReport(
                    ok=False,
                    total=len(tests["cases"]),
                    error=(stderr or "The judge wrote unreadable results.")[:2000],
                    duration_ms=duration,
                )
            results = [
                TestResult(
                    name=str(item.get("name")),
                    passed=bool(item.get("passed")),
                    expected=item.get("expected"),
                    actual=item.get("actual"),
                    error=str(item.get("error") or ""),
                )
                for item in raw
            ]
            passed = sum(1 for result in results if result.passed)
            return JudgeReport(
                ok=passed == len(results) and len(results) == len(tests["cases"]),
                passed=passed,
                total=len(tests["cases"]),
                results=results,
                duration_ms=duration,
            )
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    # -- python stdin/stdout tests --------------------------------------
    def _run_python_stdio(self, code: str, tests: dict[str, Any]) -> JudgeReport:
        started = time.perf_counter()
        results: list[TestResult] = []
        for case in tests["cases"]:
            workdir = Path(tempfile.mkdtemp(prefix="pattern-judge-"))
            try:
                (workdir / "solution.py").write_text(code, encoding="utf-8")
                process = subprocess.run(
                    [sys.executable, "-I", "solution.py"],
                    cwd=workdir,
                    input=str(case.get("input", "")),
                    capture_output=True,
                    text=True,
                    timeout=self.timeout_seconds,
                    env=_allowed_env(workdir),
                )
                actual = process.stdout.strip()
                expected = str(case.get("expected_output", "")).strip()
                results.append(
                    TestResult(
                        name=str(case.get("name")),
                        passed=actual == expected,
                        expected=expected,
                        actual=actual,
                        error=process.stderr[:500],
                    )
                )
            except subprocess.TimeoutExpired:
                results.append(
                    TestResult(name=str(case.get("name")), passed=False, error="timed out")
                )
            finally:
                shutil.rmtree(workdir, ignore_errors=True)
        passed = sum(1 for result in results if result.passed)
        return JudgeReport(
            ok=passed == len(results),
            passed=passed,
            total=len(results),
            results=results,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    # -- other languages: stdio only ------------------------------------
    _COMMANDS = {
        "javascript": ("solution.js", ["node", "solution.js"]),
        "typescript": ("solution.ts", ["node", "solution.ts"]),
        "go": ("solution.go", ["go", "run", "solution.go"]),
        "java": ("Solution.java", ["java", "Solution.java"]),
        "cpp": ("solution.cpp", ["g++", "-O2", "-o", "solution", "solution.cpp"]),
        "rust": ("solution.rs", ["rustc", "-O", "solution.rs", "-o", "solution"]),
    }

    def _run_stdio_other(self, code: str, tests: dict[str, Any], language: str) -> JudgeReport:
        if tests.get("kind") != "stdio":
            raise Validation(f"{language} supports stdin/stdout tests only in v0")
        if language not in self._COMMANDS:
            raise Validation(f"Unsupported language: {language}")
        filename, command = self._COMMANDS[language]
        results: list[TestResult] = []
        for case in tests["cases"]:
            workdir = Path(tempfile.mkdtemp(prefix="pattern-judge-"))
            try:
                (workdir / filename).write_text(code, encoding="utf-8")
                process = subprocess.run(
                    command,
                    cwd=workdir,
                    input=str(case.get("input", "")),
                    capture_output=True,
                    text=True,
                    timeout=self.timeout_seconds,
                    env=_allowed_env(workdir),
                )
                actual = process.stdout.strip()
                expected = str(case.get("expected_output", "")).strip()
                results.append(
                    TestResult(
                        name=str(case.get("name")),
                        passed=actual == expected,
                        expected=expected,
                        actual=actual,
                        error=(process.stderr or "")[:500],
                    )
                )
            except FileNotFoundError:
                return JudgeReport(
                    ok=False,
                    total=len(tests["cases"]),
                    error=f"The {language} runtime is not installed on this machine.",
                )
            except subprocess.TimeoutExpired:
                results.append(
                    TestResult(name=str(case.get("name")), passed=False, error="timed out")
                )
            finally:
                shutil.rmtree(workdir, ignore_errors=True)
        passed = sum(1 for result in results if result.passed)
        return JudgeReport(ok=passed == len(results), passed=passed, total=len(results), results=results)

    # -- variant verification -------------------------------------------
    def verify_reference(self, reference: str, tests: dict[str, Any]) -> JudgeReport:
        return self.run_tests(reference, tests, language="python")

    def is_discriminative(self, parent_reference: str, tests: dict[str, Any]) -> bool:
        report = self.run_tests(parent_reference, tests, language="python")
        return not report.ok
