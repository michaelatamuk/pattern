"""Local FastAPI application: JSON API plus the built SPA."""

from __future__ import annotations

import platform
import secrets
import sys
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from ... import __version__
from ...agent.service import AgentService
from ...application import (
    approvals as approval_service,
)
from ...application import (
    data as data_service,
)
from ...application import (
    journal as journal_service,
)
from ...application import (
    missions as mission_service,
)
from ...application import (
    mock as mock_service,
)
from ...application import (
    planning,
    practice,
)
from ...application import (
    profile as profile_service,
)
from ...application import (
    progress as mastery_service,
)
from ...application import (
    report as report_service,
)
from ...application import (
    review as review_service,
)
from ...application.context import open_context
from ...config import Settings, load_settings, model_api_key
from ...domain.errors import PatternError
from ...store.migrate import migration_status
from ...worker.runtime import status as worker_status
from .dojo_routes import router as dojo_router
from .drill_routes import router as drill_router
from .schemas import (
    AgentRunIn,
    DataDeleteIn,
    DecisionIn,
    ExplanationIn,
    FinishIn,
    ImportUrlIn,
    JournalIn,
    MockAnswerIn,
    MockCreateIn,
    MockFinishIn,
    ModelSettingsIn,
    MasteryNoteIn,
    ProblemIn,
    ProfileIn,
    ReportExportIn,
    ResumeIn,
    ReviewCompleteIn,
    SessionStartIn,
    SettingsIn,
    TestsIn,
    VariantGenerateIn,
)

COVERAGE = [
    {"journey": "onboarding", "agent": True, "label": "Onboarding and goal setting"},
    {"journey": "daily_brief", "agent": True, "label": "Daily brief and mission"},
    {"journey": "planning", "agent": True, "label": "Plan adjustment"},
    {"journey": "practice_hints", "agent": True, "label": "Socratic hints"},
    {"journey": "tests", "agent": True, "label": "Code and tests"},
    {"journey": "explanation", "agent": True, "label": "Explanation capture"},
    {"journey": "variant", "agent": True, "label": "Variant and transfer"},
    {"journey": "review", "agent": True, "label": "Spaced review"},
    {"journey": "mock", "agent": True, "label": "Mock interview"},
    {"journey": "report", "agent": True, "label": "Mastery report"},
    {"journey": "journal", "agent": True, "label": "Mistake journal"},
    {"journey": "approvals", "agent": False, "label": "Approval decisions"},
    {"journey": "data_control", "agent": False, "label": "Data export/delete"},
]


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or load_settings()
    ctx = open_context(settings=cfg, actor="web-user")
    agents = AgentService(ctx)
    app = FastAPI(
        title="Pattern",
        version=__version__,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.state.ctx = ctx
    app.state.agents = agents
    app.include_router(dojo_router)
    app.include_router(drill_router)
    dist = cfg.static_dir

    @app.middleware("http")
    async def guard(request: Request, call_next: Any) -> Any:
        path = request.url.path
        if path.startswith("/api"):
            host = (request.headers.get("host") or "").split(":")[0].lower()
            allowed = set(cfg.allowed_hosts) | {"testserver", "127.0.0.1", "localhost"}
            if host and host not in allowed:
                return JSONResponse(
                    {"error": {"code": "forbidden", "message": "Host is not allowed"}},
                    status_code=403,
                )
            if path not in {"/api/health", "/api/ready"}:
                if cfg.api_token:
                    auth = request.headers.get("authorization", "")
                    if not secrets.compare_digest(auth, f"Bearer {cfg.api_token}"):
                        return JSONResponse(
                            {"error": {"code": "unauthorized", "message": "Authentication required"}},
                            status_code=401,
                        )
                if request.headers.get("x-pattern-client") != "web":
                    return JSONResponse(
                        {"error": {"code": "forbidden", "message": "Missing X-Pattern-Client header"}},
                        status_code=403,
                    )
        response = await call_next(request)
        if (response.headers.get("content-type") or "").startswith("text/html"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
        )
        return response

    @app.exception_handler(PatternError)
    async def pattern_error(_: Request, exc: PatternError) -> JSONResponse:
        return JSONResponse(
            {"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
            status_code=exc.status,
        )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "version": __version__,
            "schema_version": migration_status(ctx.db)["current"],
            "database": ctx.db.health(),
            "worker": worker_status(ctx),
            "ai": {
                "provider": cfg.ai_provider,
                "model": ctx.model_overrides().get("model") or cfg.ai_model,
                "base_url": ctx.model_overrides().get("base_url") or cfg.ai_base_url,
                "configured": ctx.model_configured(),
            },
            "counts": ctx.ops.counts(),
            "coverage": COVERAGE,
        }

    @app.get("/api/ready")
    def ready() -> dict[str, Any]:
        return {
            "ok": True,
            "schema": migration_status(ctx.db),
            "dist": dist.is_dir(),
            "model_configured": ctx.model_configured(),
        }

    @app.get("/api/doctor")
    def doctor() -> dict[str, Any]:
        return {
            "ok": True,
            "version": __version__,
            "python": sys.version,
            "platform": platform.platform(),
            "home": str(cfg.home),
            "database": ctx.db.health(),
            "schema": migration_status(ctx.db),
            "static_build": dist.is_dir(),
            "model": {
                "provider": cfg.ai_provider,
                "model": cfg.ai_model,
                "base_url": cfg.ai_base_url,
                "key_configured": bool(model_api_key(cfg)),
                "key_env": cfg.ai_key_env,
            },
            "judge": {
                "timeout_seconds": cfg.judge_timeout_seconds,
                "memory_mb": cfg.judge_memory_mb,
                "output_kb": cfg.judge_output_kb,
                "python_only_first_class": True,
            },
            "worker": worker_status(ctx),
            "counts": ctx.ops.counts(),
        }

    # -- learner ---------------------------------------------------------
    @app.get("/api/profile")
    def get_profile() -> dict[str, Any]:
        return {"profile": profile_service.get(ctx)}

    @app.put("/api/profile")
    def put_profile(body: ProfileIn) -> dict[str, Any]:
        return {"profile": profile_service.update(ctx, body.model_dump())}

    @app.get("/api/plan")
    def get_plan() -> dict[str, Any]:
        return {"plan": ctx.plans.current()}

    @app.post("/api/plan/generate")
    def generate_plan() -> dict[str, Any]:
        return {"plan": planning.generate_plan(ctx)}

    @app.get("/api/brief/today")
    def today() -> dict[str, Any]:
        return planning.brief(ctx)

    @app.get("/api/missions")
    def list_missions(status: str = "", limit: int = 50) -> dict[str, Any]:
        return {"missions": mission_service.list_missions(ctx, status=status, limit=limit)}

    @app.get("/api/missions/{mission_id}")
    def get_mission(mission_id: str) -> dict[str, Any]:
        return mission_service.get(ctx, mission_id)

    @app.post("/api/missions/{mission_id}/steps/{step_id}/advance")
    def advance_mission(mission_id: str, step_id: str) -> dict[str, Any]:
        return mission_service.advance(ctx, mission_id, step_id)

    # -- catalogue -------------------------------------------------------
    @app.get("/api/patterns")
    def patterns() -> dict[str, Any]:
        return {
            "patterns": mastery_service.all_mastery(ctx),
            "edges": ctx.patterns.edges(),
        }

    @app.get("/api/patterns/{pattern_id}")
    def pattern_detail(pattern_id: str) -> dict[str, Any]:
        card = mastery_service.pattern_mastery(ctx, pattern_id)
        card["problems"] = [
            {"id": item["id"], "title": item["title"], "difficulty": item["difficulty"]}
            for item in ctx.problems.list(pattern_id=pattern_id)
        ]
        card["variants"] = [
            {"id": item["id"], "surface": item["surface"]}
            for item in ctx.variants.list_for_pattern(pattern_id)
        ]
        return card

    @app.put("/api/patterns/{pattern_id}/note")
    def put_pattern_note(pattern_id: str, body: MasteryNoteIn) -> dict[str, Any]:
        return mastery_service.set_note(ctx, pattern_id, body.model_dump())

    @app.get("/api/problems")
    def problems(pattern_id: str = "", difficulty: str = "") -> dict[str, Any]:
        return {
            "problems": [
                {
                    key: item.get(key)
                    for key in ("id", "title", "difficulty", "primary_pattern", "source_kind", "license", "attribution")
                }
                for item in ctx.problems.list(pattern_id=pattern_id, difficulty=difficulty)
            ]
        }

    @app.get("/api/problems/{problem_id}")
    def problem_detail(problem_id: str) -> dict[str, Any]:
        problem = ctx.problems.get(problem_id)
        if problem is None:
            from ...domain.errors import NotFound

            raise NotFound("Problem")
        return {
            key: problem.get(key)
            for key in (
                "id",
                "title",
                "statement",
                "difficulty",
                "examples",
                "constraints",
                "starter_code",
                "attribution",
                "license",
                "source_kind",
                "source_url",
            )
        }

    @app.post("/api/problems/import-url")
    def import_problem_url(body: ImportUrlIn) -> dict[str, Any]:
        from ...application.catalog import import_url

        return import_url(body.url)

    @app.post("/api/problems")
    def create_problem(body: ProblemIn) -> dict[str, Any]:
        from ...application.catalog import create_problem as create

        return create(ctx, body.model_dump())

    # -- practice --------------------------------------------------------
    @app.post("/api/sessions")
    def start_session(body: SessionStartIn) -> dict[str, Any]:
        return practice.start_session(
            ctx,
            problem_id=body.problem_id,
            variant_id=body.variant_id,
            language=body.language,
        )

    @app.get("/api/sessions/{session_id}")
    def session_detail(session_id: str) -> dict[str, Any]:
        return practice.view(ctx, session_id)

    @app.post("/api/sessions/{session_id}/tests")
    def run_tests(session_id: str, body: TestsIn) -> dict[str, Any]:
        return practice.run_tests(
            ctx, session_id, body.code, pasted=body.pasted, custom_cases=body.custom_cases
        )

    @app.post("/api/sessions/{session_id}/hints")
    def request_hint(session_id: str) -> dict[str, Any]:
        return practice.request_hint(ctx, session_id)

    @app.post("/api/sessions/{session_id}/reveal")
    def reveal(session_id: str) -> dict[str, Any]:
        return practice.reveal_solution(ctx, session_id)

    @app.post("/api/sessions/{session_id}/explanation")
    def explain(session_id: str, body: ExplanationIn) -> dict[str, Any]:
        return practice.record_explanation(
            ctx, session_id, body.explanation, counterfactual=body.counterfactual
        )

    @app.post("/api/sessions/{session_id}/finish")
    def finish(session_id: str, body: FinishIn) -> dict[str, Any]:
        return practice.finish_session(ctx, session_id, complexity=body.complexity)

    @app.get("/api/sessions")
    def sessions(limit: int = 20) -> dict[str, Any]:
        return {"sessions": ctx.sessions.list(limit=limit)}

    # -- variants / reviews / mastery -------------------------------------
    @app.post("/api/variants/generate")
    def generate_variant(body: VariantGenerateIn, sync: bool = False) -> dict[str, Any]:
        parent = body.parent_problem_id
        if not parent:
            items = ctx.problems.list(pattern_id=body.pattern_id)
            parent = items[0]["id"] if items else ""
        run = agents.variant_help(body.pattern_id, parent)
        if sync:
            return agents.run_now(str(run["id"]))
        return run

    @app.get("/api/reviews")
    def reviews() -> dict[str, Any]:
        return {"due": review_service.due(ctx), "all": review_service.list_reviews(ctx, limit=50)}

    @app.post("/api/reviews/{review_id}/complete")
    def complete_review(review_id: str, body: ReviewCompleteIn) -> dict[str, Any]:
        return review_service.complete(ctx, review_id, body.code)

    @app.get("/api/mastery")
    def mastery() -> dict[str, Any]:
        return {
            "patterns": mastery_service.all_mastery(ctx),
            "readiness": mastery_service.readiness_for_profile(ctx),
            "metrics": mastery_service.metrics(ctx),
        }

    # -- mock / journal --------------------------------------------------
    @app.post("/api/mock")
    def create_mock(body: MockCreateIn) -> dict[str, Any]:
        return mock_service.create(ctx, company=body.company, role=body.role, pattern_id=body.pattern_id)

    @app.get("/api/mock/{mock_id}")
    def get_mock(mock_id: str) -> dict[str, Any]:
        mock = ctx.mocks.get(mock_id)
        if mock is None:
            from ...domain.errors import NotFound

            raise NotFound("Mock")
        return mock

    @app.post("/api/mock/{mock_id}/answer")
    def answer_mock(mock_id: str, body: MockAnswerIn) -> dict[str, Any]:
        return mock_service.answer(ctx, mock_id, body.answer)

    @app.post("/api/mock/{mock_id}/finish")
    def finish_mock(mock_id: str, body: MockFinishIn) -> dict[str, Any]:
        return mock_service.finish(ctx, mock_id, body.rubric, pattern_id=body.pattern_id)

    @app.get("/api/journal")
    def journal() -> dict[str, Any]:
        return {"entries": ctx.journal.list()}

    @app.post("/api/journal")
    def add_journal(body: JournalIn) -> dict[str, Any]:
        return journal_service.add(ctx, body.model_dump())

    # -- report / approvals ----------------------------------------------
    @app.get("/api/report")
    def latest_report() -> dict[str, Any]:
        return {"report": report_service.latest(ctx)}

    @app.post("/api/report/draft")
    def draft_report() -> dict[str, Any]:
        return report_service.draft(ctx)

    @app.post("/api/report/export")
    def request_export(body: ReportExportIn) -> dict[str, Any]:
        return report_service.request_export(ctx, body.report_id, body.filename)

    @app.get("/api/approvals")
    def approvals(status: str = "", limit: int = 50) -> dict[str, Any]:
        return {"approvals": approval_service.list_approvals(ctx, status=status, limit=limit)}

    @app.get("/api/approvals/{approval_id}")
    def approval_detail(approval_id: str) -> dict[str, Any]:
        return approval_service.get(ctx, approval_id)

    @app.post("/api/approvals/{approval_id}/decide")
    def decide_approval(approval_id: str, body: DecisionIn) -> dict[str, Any]:
        return approval_service.decide(ctx, approval_id, body.decision, "web-user", body.note)

    @app.post("/api/approvals/{approval_id}/execute")
    def execute_approval(approval_id: str) -> dict[str, Any]:
        return approval_service.execute(ctx, approval_id, "web-user")

    # -- agent -----------------------------------------------------------
    @app.post("/api/agent/runs")
    def create_run(body: AgentRunIn, sync: bool = False) -> dict[str, Any]:
        run = agents.create_run(kind=body.kind, goal=body.goal, mission_id=body.mission_id)
        if sync:
            return agents.run_now(str(run["id"]))
        return agents.start_background(str(run["id"]))

    @app.post("/api/agent/chat")
    def chat(body: dict[str, Any], sync: bool = False) -> dict[str, Any]:
        goal = str(body.get("goal") or "").strip()
        if not goal:
            from ...domain.errors import Validation

            raise Validation("A goal is required")
        run = agents.create_run(kind="chat", goal=goal)
        if sync:
            return agents.run_now(str(run["id"]))
        return agents.start_background(str(run["id"]))

    @app.get("/api/agent/runs")
    def runs(limit: int = 30) -> dict[str, Any]:
        return {"runs": agents.list_runs(limit)}

    @app.get("/api/agent/runs/{run_id}")
    def run_detail(run_id: str) -> dict[str, Any]:
        return agents.detail(run_id)

    @app.post("/api/agent/runs/{run_id}/resume")
    def resume(run_id: str, body: ResumeIn, sync: bool = False) -> dict[str, Any]:
        if sync:
            return agents.resume(run_id, body.interrupt_id, body.response)
        agents.resume(run_id, body.interrupt_id, body.response)
        return agents.detail(run_id)

    # -- settings / data -------------------------------------------------
    @app.get("/api/settings")
    def get_settings() -> dict[str, Any]:
        overrides = ctx.model_overrides()
        return {
            "model": {
                "provider": cfg.ai_provider,
                "model": overrides.get("model") or cfg.ai_model,
                "base_url": overrides.get("base_url") or cfg.ai_base_url,
                "key_configured": ctx.model_configured(),
                "key_env": cfg.ai_key_env,
                "secret": ctx.model_secret_meta(),
                "env_hint": f"Set {cfg.ai_key_env} in your shell and restart.",
            },
            "home": str(cfg.home),
            "host": cfg.host,
            "port": cfg.port,
            "timezone": cfg.timezone,
            "retention_days": cfg.trace_retention_days,
            "preferences": ctx.ops.get_setting("preferences") or {},
            "worker": worker_status(ctx),
        }

    @app.put("/api/settings/model")
    def put_model_settings(body: ModelSettingsIn) -> dict[str, Any]:
        if body.api_key.strip():
            ctx.set_model_key(body.api_key)
        if body.base_url.strip() or body.model.strip():
            ctx.set_model_overrides(body.base_url, body.model)
        ctx.audit("settings.model_updated", "settings", "model")
        return {
            "model": {
                "provider": cfg.ai_provider,
                "model": ctx.model_overrides().get("model") or cfg.ai_model,
                "base_url": ctx.model_overrides().get("base_url") or cfg.ai_base_url,
                "key_configured": ctx.model_configured(),
                "secret": ctx.model_secret_meta(),
            }        }

    @app.delete("/api/settings/model")
    def delete_model_settings() -> dict[str, Any]:
        ctx.clear_model_key()
        return {"model": {"key_configured": ctx.model_configured(), "secret": ctx.model_secret_meta()}}

    @app.post("/api/settings/model/test")
    def test_model_settings() -> dict[str, Any]:
        from ...application.model_health import test_connection

        return test_connection(ctx)

    @app.put("/api/settings")
    def put_settings(body: SettingsIn) -> dict[str, Any]:
        current = ctx.ops.get_setting("preferences") or {}
        current.update(body.values)
        ctx.ops.put_setting("preferences", current)
        return {"preferences": current}

    @app.post("/api/data/backup")
    def backup() -> dict[str, Any]:
        return {"path": str(data_service.backup(ctx))}

    @app.post("/api/data/export")
    def export_data() -> dict[str, Any]:
        return data_service.export_all(ctx)

    @app.post("/api/data/delete-request")
    def delete_request(body: DataDeleteIn) -> dict[str, Any]:
        return approval_service.request(
            ctx,
            action="data.delete",
            entity_type="data",
            entity_id="all",
            payload={"scopes": body.scopes},
            requested_by="web-user",
        )

    # -- static SPA ------------------------------------------------------
    @app.get("/", response_class=HTMLResponse)
    def index() -> Any:
        target = dist / "index.html"
        if target.is_file():
            return FileResponse(target)
        return HTMLResponse(_placeholder())

    @app.get("/{path:path}")
    def spa(path: str) -> Any:
        if path.startswith("api/"):
            return JSONResponse(
                {"error": {"code": "not_found", "message": "Route not found"}}, status_code=404
            )
        candidate = (dist / path).resolve()
        if dist.is_dir() and candidate.is_file() and str(candidate).startswith(str(dist.resolve())):
            return FileResponse(candidate)
        target = dist / "index.html"
        if target.is_file():
            return FileResponse(target)
        return HTMLResponse(_placeholder())

    return app


def _placeholder() -> str:
    return """<!doctype html><html><head><meta charset="utf-8"><title>Pattern</title>
<style>body{font-family:system-ui;background:#f7f4ec;color:#1d2a24;display:grid;place-items:center;height:100vh;margin:0}
main{max-width:560px;padding:32px;border:1px solid #ddd4c2;border-radius:16px;background:#fffdf8}
code{background:#eef3ee;padding:2px 6px;border-radius:5px}</style></head>
<body><main><h1>Pattern</h1>
<p>The API is running. The web UI has not been built into this install yet.</p>
<p>Run <code>cd web &amp;&amp; npm install &amp;&amp; npm run build</code>, or use the CLI:
<code>pattern today</code>, <code>pattern practice</code>, <code>pattern report</code>.</p>
</main></body></html>"""
