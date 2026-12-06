"""Agent use cases: create, run, resume and inspect a ReAct run."""

from __future__ import annotations

import json
import threading
from typing import Any

from ..application.context import Context
from ..domain.errors import Conflict, NotFound, StateError
from .loop import AgentHooks, ReActAgent
from .prompts import SYSTEM_PROMPT, goal_prompt
from .providers import provider_from_settings
from .runtime import AgentRuntime
from .tools import build_tools

KINDS = {"chat", "daily_brief", "mission_step", "hint", "explain", "variant", "mock", "report"}


class AgentService:
    def __init__(self, ctx: Context) -> None:
        self.ctx = ctx
        self.runtime = AgentRuntime(self.run_now)
        self._lock = threading.Lock()
        self._active: set[str] = set()

    # -- lifecycle -------------------------------------------------------
    def create_run(self, *, kind: str, goal: str, mission_id: str = "") -> dict[str, Any]:
        if kind not in KINDS:
            raise Conflict(f"Unknown agent run kind: {kind}")
        settings = self.ctx.settings
        run = self.ctx.agent.create_run(
            kind=kind,
            goal=goal,
            mission_id=mission_id,
            model=settings.ai_model,
            provider=settings.ai_provider,
            prompt_version=settings.prompt_version,
        )
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": goal_prompt(kind, goal)},
        ]
        self.ctx.agent.update_run(
            str(run["id"]), {"state_json": json.dumps({"messages": messages}, ensure_ascii=False)}
        )
        self.ctx.agent.add_message(str(run["id"]), "user", goal)
        return self.ctx.agent.get_run(str(run["id"])) or run

    def start_background(self, run_id: str) -> dict[str, Any]:
        run = self.ctx.agent.get_run(run_id)
        if run is None:
            raise NotFound("Agent run")
        self.runtime.submit(run_id)
        return run

    def run_now(self, run_id: str) -> dict[str, Any]:
        with self._lock:
            if run_id in self._active:
                raise Conflict("This run is already executing.")
            self._active.add(run_id)
        try:
            return self._execute(run_id)
        finally:
            with self._lock:
                self._active.discard(run_id)

    def _execute(self, run_id: str) -> dict[str, Any]:
        run = self.ctx.agent.get_run(run_id)
        if run is None:
            raise NotFound("Agent run")
        if run["status"] == "waiting":
            raise StateError("This run is waiting for an interrupt response; resume it.")
        self.ctx.agent.update_run(run_id, {"status": "running", "started_at": _now(), "error": ""})
        state = _state(run)
        messages = state.get("messages") or []
        overrides = self.ctx.model_overrides()
        try:
            provider = provider_from_settings(
                self.ctx.settings,
                key=self.ctx.model_key(),
                base_url=overrides.get("base_url") or None,
                model=overrides.get("model") or None,
            )
        except Exception as exc:
            self.ctx.agent.update_run(
                run_id,
                {"status": "failed", "ended_at": _now(), "error": str(exc)[:1000]},
            )
            return self.ctx.agent.detail(run_id) or {}

        hooks = AgentHooks(
            on_message=lambda role, content: _absorb(self.ctx.agent.add_message(run_id, role, content)),
            on_tool_start=lambda name, args: str(
                self.ctx.agent.start_tool_call(run_id, name, args)["id"]
            ),
            on_tool_end=lambda call_id, status, result: self.ctx.agent.finish_tool_call(
                call_id,
                status=status,
                result=result,
                citations=result.get("citations", []) if isinstance(result, dict) else [],
                error="" if status == "ok" else str(result.get("error", "")),
            ),
        )
        agent = ReActAgent(
            provider,
            build_tools(self.ctx),
            max_iterations=self.ctx.settings.agent_max_iterations,
            max_tool_calls=self.ctx.settings.agent_max_tool_calls,
            hooks=hooks,
        )
        result = agent.run(messages)
        state["messages"] = result.messages
        tokens = result.usage.get("prompt_tokens", 0) + result.usage.get("completion_tokens", 0)
        fields: dict[str, Any] = {
            "state_json": json.dumps(state, ensure_ascii=False),
            "tokens": tokens,
            "summary": (result.output or result.error)[:2000],
        }
        if result.status == "waiting" and result.interrupt:
            interrupt = self.ctx.agent.add_interrupt(run_id, str(result.interrupt.get("kind")), result.interrupt)
            fields.update({"status": "waiting", "error": ""})
            fields["summary"] = f"Waiting for {result.interrupt.get('kind')}: {interrupt['id']}"
        elif result.status == "succeeded":
            fields.update({"status": "succeeded", "ended_at": _now()})
        else:
            fields.update(
                {
                    "status": "budget_exceeded" if result.status == "budget_exceeded" else "failed",
                    "ended_at": _now(),
                    "error": result.error[:1000],
                }
            )
        self.ctx.agent.update_run(run_id, fields)
        return self.ctx.agent.detail(run_id) or {}

    def resume(self, run_id: str, interrupt_id: str, response: dict[str, Any]) -> dict[str, Any]:
        run = self.ctx.agent.get_run(run_id)
        if run is None:
            raise NotFound("Agent run")
        interrupt = self.ctx.agent.get_interrupt(interrupt_id)
        if interrupt is None or interrupt["status"] != "pending":
            raise StateError("This interrupt is not pending.")
        self.ctx.agent.resolve_interrupt(interrupt_id, response)
        state = _state(run)
        messages = state.get("messages") or []
        kind = str(interrupt["kind"])
        if kind == "question":
            answer = response.get("answer") or json.dumps(response, ensure_ascii=False)
            messages.append({"role": "user", "content": f"User answered: {answer}"})
        elif kind == "approval":
            approved = bool(response.get("approved"))
            messages.append(
                {
                    "role": "user",
                    "content": (
                        f"The human {'approved' if approved else 'rejected'} approval "
                        f"{interrupt['payload'].get('approval_id')}. "
                        "Execution is a separate human step; do not execute it."
                    ),
                }
            )
        else:
            messages.append({"role": "user", "content": json.dumps(response, ensure_ascii=False)})
        state["messages"] = messages
        self.ctx.agent.update_run(
            run_id,
            {"state_json": json.dumps(state, ensure_ascii=False), "status": "queued"},
        )
        return self._execute(run_id)

    def detail(self, run_id: str) -> dict[str, Any]:
        detail = self.ctx.agent.detail(run_id)
        if detail is None:
            raise NotFound("Agent run")
        return detail

    def list_runs(self, limit: int = 30) -> list[dict[str, Any]]:
        return self.ctx.agent.list_runs(limit)

    def chat(self, goal: str) -> dict[str, Any]:
        run = self.create_run(kind="chat", goal=goal)
        return self.start_background(str(run["id"]))

    def daily_brief(self) -> dict[str, Any]:
        run = self.create_run(kind="daily_brief", goal="Prepare today's brief.")
        return self.start_background(str(run["id"]))

    def hint_help(self, session_id: str) -> dict[str, Any]:
        run = self.create_run(
            kind="hint",
            goal=f"Help the user with session {session_id} using get_session_state and request_hint.",
        )
        return self.start_background(str(run["id"]))

    def explain_help(self, session_id: str, explanation: str) -> dict[str, Any]:
        run = self.create_run(
            kind="explain",
            goal=(
                f"Evaluate the explanation for session {session_id} with record_explanation, "
                f"then give specific feedback. Explanation: {explanation}"
            ),
        )
        return self.start_background(str(run["id"]))

    def variant_help(self, pattern_id: str, parent_problem_id: str) -> dict[str, Any]:
        run = self.create_run(
            kind="variant",
            goal=(
                f"Design a transfer variant for pattern {pattern_id} from problem "
                f"{parent_problem_id}. Change the surface, keep the pattern. Provide tests and a "
                "reference solution, then call save_variant."
            ),
        )
        return self.start_background(str(run["id"]))

    def report_narrative(self, report_id: str) -> dict[str, Any]:
        run = self.create_run(
            kind="report",
            goal=(
                f"Read the mastery evidence for report {report_id} and write a short, honest "
                "narrative. Do not invent numbers."
            ),
        )
        return self.start_background(str(run["id"]))


def _state(run: dict[str, Any]) -> dict[str, Any]:
    raw = run.get("state_json") or "{}"
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def _absorb(value: Any) -> None:
    """Adapt a value-returning call to a ``None``-returning hook."""
    return None


def _now() -> str:
    from ..domain.clock import utc_now

    return utc_now()
