"""Pattern CLI: the fastest way to exercise the application services."""

from __future__ import annotations

import argparse
import json
import sys
import threading
import webbrowser
from pathlib import Path
from typing import Any

from ... import __version__
from ...application import approvals as approval_service
from ...application import data as data_service
from ...application import mock as mock_service
from ...application import planning, practice
from ...application import report as report_service
from ...application import review as review_service
from ...application.context import Context, open_context
from ...config import load_settings
from ...domain.errors import PatternError
from ...log import configure
from ...store.migrate import migration_status
from ...worker.runtime import WorkerRuntime


def main(argv: list[str] | None = None) -> int:
    import contextlib

    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = build_parser()
    args = parser.parse_args(argv)
    configure("INFO")
    try:
        if args.command == "init":
            return _cmd_init(args)
        if args.command == "serve":
            return _cmd_serve(args)
        if args.command == "doctor":
            return _cmd_doctor(args)
        ctx = open_context(home=Path(args.home).expanduser() if getattr(args, "home", None) else None)
        if args.command == "worker":
            return _cmd_worker(ctx, args)
        if args.command == "today":
            return _cmd_today(ctx)
        if args.command == "plan":
            return _cmd_plan(ctx, args)
        if args.command == "practice":
            return _cmd_practice(ctx, args)
        if args.command == "review":
            return _cmd_review(ctx, args)
        if args.command == "report":
            return _cmd_report(ctx, args)
        if args.command == "mock":
            return _cmd_mock(ctx, args)
        if args.command == "ask":
            return _cmd_ask(ctx, args)
        if args.command == "approvals":
            return _cmd_approvals(ctx, args)
        if args.command == "backup":
            print(data_service.backup(ctx))
            return 0
        if args.command == "export":
            print(json.dumps(data_service.export_all(ctx), indent=2))
            return 0
        if args.command == "verify-content":
            from ...application.catalogue_check import verify

            result = verify(ctx)
            print(
                f"checked {result['problems_checked']} problems and "
                f"{result['variants_checked']} variants"
            )
            for issue in result["issues"]:
                print(f"  {issue['kind']}: {issue['id']} — {issue['detail']}")
            print("ok" if result["ok"] else "issues found")
            return 0 if result["ok"] else 1
        parser.print_help()
        return 2
    except PatternError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        return 130


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pattern", description="An agentic coding-interview coach.")
    parser.add_argument("--version", action="version", version=f"pattern {__version__}")
    parser.add_argument("--home", default=None, help="Pattern data home (default: ~/.pattern)")
    sub = parser.add_subparsers(dest="command")

    init = sub.add_parser("init", help="Create the local database and seed the catalogue")
    init.add_argument("--demo", action="store_true", help="Seed a fictional demo profile and plan")

    serve = sub.add_parser("serve", help="Run the local web app")
    serve.add_argument("--host", default=None)
    serve.add_argument("--port", type=int, default=None)
    serve.add_argument("--no-open", action="store_true")
    serve.add_argument("--no-worker", action="store_true")

    sub.add_parser("doctor", help="Check runtime, model, database, judge and web build").add_argument(
        "--test-model",
        action="store_true",
        help="Send one tiny prompt to the configured model and report the result",
    )
    worker = sub.add_parser("worker", help="Run scheduled reviews and missions")
    worker.add_argument("--once", action="store_true")
    worker.add_argument("--interval", type=int, default=60)

    sub.add_parser("today", help="Show today's brief")

    plan = sub.add_parser("plan", help="Show or generate the study plan")
    plan.add_argument("--generate", action="store_true")

    practice = sub.add_parser("practice", help="Practice a problem or manage a session")
    practice_sub = practice.add_subparsers(dest="practice_command")
    start = practice_sub.add_parser("start")
    start.add_argument("--problem", default="")
    start.add_argument("--variant", default="")
    start.add_argument("--language", default="")
    show = practice_sub.add_parser("show")
    show.add_argument("session_id")
    tests = practice_sub.add_parser("test")
    tests.add_argument("session_id")
    tests.add_argument("--file", required=True)
    tests.add_argument("--pasted", action="store_true")
    hint = practice_sub.add_parser("hint")
    hint.add_argument("session_id")
    reveal = practice_sub.add_parser("reveal")
    reveal.add_argument("session_id")
    explain = practice_sub.add_parser("explain")
    explain.add_argument("session_id")
    explain.add_argument("--text", required=True)
    explain.add_argument("--counterfactual", default="")
    finish = practice_sub.add_parser("finish")
    finish.add_argument("session_id")
    finish.add_argument("--complexity", default="")
    dojo_show = practice_sub.add_parser("dojo", help="Show the current dojo step")
    dojo_show.add_argument("session_id")
    dojo_answer = practice_sub.add_parser("answer", help="Answer a dojo step")
    dojo_answer.add_argument("session_id")
    dojo_answer.add_argument("--step", required=True, choices=["goal", "invariant", "move", "explain"])
    dojo_answer.add_argument("--text", default=None)
    dojo_answer.add_argument("--choice", type=int, default=None)
    dojo_answer.add_argument("--move", default=None, choices=["left", "right", "both"])
    dojo_answer.add_argument("--lines", default=None, help="For explain: three answers separated by |")

    review = sub.add_parser("review", help="Show or complete due reviews")
    review_sub = review.add_subparsers(dest="review_command")
    review_sub.add_parser("due")
    complete = review_sub.add_parser("complete")
    complete.add_argument("review_id")
    complete.add_argument("--file", required=True)

    report = sub.add_parser("report", help="Show, draft or export the mastery report")
    report.add_argument("--draft", action="store_true")
    report.add_argument("--export", default="", help="Request export with this file name")

    mock = sub.add_parser("mock", help="Run a text mock interview")
    mock_sub = mock.add_subparsers(dest="mock_command")
    start_mock = mock_sub.add_parser("start")
    start_mock.add_argument("--company", default="")
    start_mock.add_argument("--role", default="")
    start_mock.add_argument("--pattern", default="two-pointers")
    answer_mock = mock_sub.add_parser("answer")
    answer_mock.add_argument("mock_id")
    answer_mock.add_argument("text")
    finish_mock = mock_sub.add_parser("finish")
    finish_mock.add_argument("mock_id")
    finish_mock.add_argument("--rubric", default="", help="clarity=4,complexity=3,...")
    finish_mock.add_argument("--pattern", default="two-pointers")

    ask = sub.add_parser("ask", help="Ask the coach to run an open-ended goal")
    ask.add_argument("goal")

    approvals = sub.add_parser("approvals", help="Inspect and decide approvals")
    approvals_sub = approvals.add_subparsers(dest="approvals_command")
    approvals_sub.add_parser("list")
    decide = approvals_sub.add_parser("decide")
    decide.add_argument("approval_id")
    decide.add_argument("decision", choices=["approved", "rejected"])
    decide.add_argument("--note", default="")
    execute = approvals_sub.add_parser("execute")
    execute.add_argument("approval_id")

    sub.add_parser("backup", help="Back up the SQLite database")
    sub.add_parser("export", help="Export local data as JSON")
    sub.add_parser(
        "verify-content",
        help="Check that every problem reference passes and every variant is discriminative",
    )
    return parser


def _cmd_init(args: argparse.Namespace) -> int:
    ctx = open_context(home=Path(args.home).expanduser() if args.home else None)
    if args.demo:
        from ...application.demo import seed_demo

        seed_demo(ctx)
    print(f"Pattern initialized at {ctx.settings.home}")
    print(f"Patterns: {ctx.patterns.count()}  Problems: {ctx.problems.count()}  Variants: {ctx.variants.count()}")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from ..api.app import create_app

    settings = load_settings(Path(args.home).expanduser() if args.home else None)
    if args.host:
        object.__setattr__(settings, "host", args.host)
    if args.port:
        object.__setattr__(settings, "port", args.port)
    app = create_app(settings)
    worker_thread = None
    if settings.worker_enabled and not args.no_worker:
        ctx: Context = app.state.ctx
        runtime = WorkerRuntime(ctx)

        def loop() -> None:
            runtime.run_forever(settings.review_interval_hours * 3600)

        worker_thread = threading.Thread(target=loop, name="pattern-worker", daemon=True)
        worker_thread.start()
    if settings.open_browser and not args.no_open:
        threading.Timer(1.2, lambda: webbrowser.open(f"http://{settings.host}:{settings.port}")).start()
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="info")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    settings = load_settings(Path(args.home).expanduser() if args.home else None)
    ctx = open_context(settings=settings)
    from ...config import model_api_key

    print("Pattern doctor")
    print(f"  version:   {__version__}")
    print(f"  python:    {sys.version.split()[0]} ({sys.executable})")
    print(f"  home:      {settings.home}")
    print(f"  database:  {ctx.db.health()}")
    print(f"  schema:    {migration_status(ctx.db)}")
    print(f"  web build: {settings.static_dir} ({'present' if settings.static_dir.is_dir() else 'missing'})")
    print(f"  model:     {settings.ai_provider} / {settings.ai_model} @ {settings.ai_base_url}")
    print(f"  key:       {'configured' if model_api_key(settings) else 'missing (' + settings.ai_key_env + ')'}")
    print(f"  judge:     timeout={settings.judge_timeout_seconds}s memory={settings.judge_memory_mb}MB")
    print(f"  patterns:  {ctx.patterns.count()}  problems: {ctx.problems.count()}  variants: {ctx.variants.count()}")
    if getattr(args, "test_model", False):
        from ...application.model_health import test_connection

        result = test_connection(ctx)
        if result["ok"]:
            print(f"  live model: ok in {result['latency_ms']} ms ({result['model']}): {result.get('reply', '')!r}")
        else:
            print(f"  live model: failed — {result['error']}")
    return 0


def _cmd_worker(ctx: Context, args: argparse.Namespace) -> int:
    runtime = WorkerRuntime(ctx)
    if args.once:
        print(json.dumps(runtime.run_once(), indent=2))
        return 0
    runtime.run_forever(args.interval)
    return 0


def _cmd_today(ctx: Context) -> int:
    data = planning.brief(ctx)
    mission = data["mission"]
    print(f"Today ({data['date']})")
    print(f"  mission: {mission['title']} [{mission['status']}]")
    for step in mission["steps"]:
        print(f"    - [{step['status']}] {step['title']} ({step['owner']})")
    print(f"  due reviews: {len(data['due_reviews'])}")
    print(f"  readiness: {data['readiness'].get('score', 0)}/100 ({data['readiness'].get('label', '')})")
    weak = ", ".join(card["pattern"]["name"] for card in data["weak_patterns"]) or "none yet"
    print(f"  weak patterns: {weak}")
    print(f"  model: {'configured' if data['model_configured'] else 'not configured (offline hints still work)'}")
    return 0


def _cmd_plan(ctx: Context, args: argparse.Namespace) -> int:
    plan = planning.generate_plan(ctx) if args.generate else ctx.plans.current()
    if not plan:
        print("No plan yet. Set a profile and run `pattern plan --generate`.")
        return 0
    print(f"Plan {plan['id']} (v{plan['version']}, {plan['weeks']} weeks, {plan['status']})")
    for item in plan["items"]:
        print(f"  week {item['week']}: {item['pattern_id']} ({item['target_minutes']} min) [{item['status']}]")
    return 0


def _cmd_practice(ctx: Context, args: argparse.Namespace) -> int:
    command = args.practice_command or "start"
    if command == "start":
        data = practice.start_session(
            ctx, problem_id=args.problem, variant_id=args.variant, language=args.language
        )
        problem = data.get("problem") or {}
        print(f"Session {data['session']['id']} - {problem.get('title') or data['session']['pattern_id']}")
        print(problem.get("statement") or (data.get("variant") or {}).get("statement", ""))
        print(f"Language: {data['session']['language']}  Tests: {len(data['tests']['cases'])}")
        return 0
    if command == "show":
        print(json.dumps(practice.view(ctx, args.session_id), indent=2))
        return 0
    if command == "test":
        code = Path(args.file).read_text(encoding="utf-8")
        print(json.dumps(practice.run_tests(ctx, args.session_id, code, pasted=args.pasted), indent=2))
        return 0
    if command == "hint":
        print(json.dumps(practice.request_hint(ctx, args.session_id), indent=2))
        return 0
    if command == "reveal":
        print(json.dumps(practice.reveal_solution(ctx, args.session_id), indent=2))
        return 0
    if command == "explain":
        print(
            json.dumps(
                practice.record_explanation(
                    ctx, args.session_id, args.text, counterfactual=args.counterfactual
                ),
                indent=2,
            )
        )
        return 0
    if command == "finish":
        print(json.dumps(practice.finish_session(ctx, args.session_id, complexity=args.complexity), indent=2))
        return 0
    if command in {"dojo", "answer"}:
        from ...application import dojo

        if command == "dojo":
            print(json.dumps(dojo.state(ctx, args.session_id)["dojo"], indent=2))
            return 0
        if args.text is not None:
            value: Any = args.text
        elif args.choice is not None:
            value = args.choice
        elif args.move is not None:
            value = args.move
        elif args.lines is not None:
            value = [part.strip() for part in args.lines.split("|")]
        else:
            print("error: pass --text, --choice, --move or --lines", file=sys.stderr)
            return 2
        print(json.dumps(dojo.answer(ctx, args.session_id, args.step, value), indent=2))
        return 0
    return 2


def _cmd_review(ctx: Context, args: argparse.Namespace) -> int:
    command = args.review_command or "due"
    if command == "due":
        items = review_service.due(ctx)
        if not items:
            print("No reviews due.")
        for item in items:
            print(f"  {item['id']}  {item['pattern_name']}  due {item['due_at']}  every {item['interval_days']}d")
        return 0
    if command == "complete":
        code = Path(args.file).read_text(encoding="utf-8")
        print(json.dumps(review_service.complete(ctx, args.review_id, code), indent=2))
        return 0
    return 2


def _cmd_report(ctx: Context, args: argparse.Namespace) -> int:
    report = report_service.draft(ctx) if args.draft else report_service.latest(ctx)
    if not report:
        print("No report yet. Run `pattern report --draft`.")
        return 0
    if args.export:
        approval = report_service.request_export(ctx, str(report["id"]), args.export)
        print(json.dumps(approval, indent=2))
        return 0
    payload = report.get("payload") or {}
    print(f"Report {report['id']} [{report['status']}]")
    print(f"  readiness: {(payload.get('readiness') or {}).get('score', 0)}/100")
    for card in payload.get("patterns", []):
        print(f"  {card['name']}: {card['level']} ({card['score']}) - {card['validation']}")
    return 0


def _cmd_mock(ctx: Context, args: argparse.Namespace) -> int:
    command = args.mock_command or "start"
    if command == "start":
        data = mock_service.create(
            ctx, company=args.company, role=args.role, pattern_id=args.pattern
        )
        print(f"Mock {data['id']}")
        for item in data.get("transcript", []):
            print(f"  {item['role']}: {item['content']}")
        return 0
    if command == "answer":
        data = mock_service.answer(ctx, args.mock_id, args.text)
        transcript = data.get("transcript", [])
        print(f"  {transcript[-1]['role']}: {transcript[-1]['content']}" if transcript else "")
        return 0
    if command == "finish":
        rubric = {}
        for pair in args.rubric.split(","):
            if "=" in pair:
                key, value = pair.split("=", 1)
                rubric[key.strip()] = int(value)
        print(json.dumps(mock_service.finish(ctx, args.mock_id, rubric, pattern_id=args.pattern), indent=2))
        return 0
    return 2


def _cmd_ask(ctx: Context, args: argparse.Namespace) -> int:
    from ...agent.service import AgentService

    service = AgentService(ctx)
    run = service.create_run(kind="chat", goal=args.goal)
    detail = service.run_now(str(run["id"]))
    run_row = detail.get("run", {})
    print(f"run {run_row.get('id')} [{run_row.get('status')}]")
    if run_row.get("error"):
        print(f"error: {run_row['error']}")
    for message in detail.get("messages", []):
        if message["role"] == "assistant" and message["content"]:
            print(message["content"])
    return 0


def _cmd_approvals(ctx: Context, args: argparse.Namespace) -> int:
    command = args.approvals_command or "list"
    if command == "list":
        for item in approval_service.list_approvals(ctx):
            print(f"  {item['id']}  {item['action']}  {item['status']}  {item['payload_hash'][:18]}")
        return 0
    if command == "decide":
        print(
            json.dumps(
                approval_service.decide(ctx, args.approval_id, args.decision, "cli-user", args.note),
                indent=2,
            )
        )
        return 0
    if command == "execute":
        print(json.dumps(approval_service.execute(ctx, args.approval_id, "cli-user"), indent=2))
        return 0
    return 2
