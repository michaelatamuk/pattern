"""Background worker: lease, catch-up, daily mission, review preparation, retention."""

from __future__ import annotations

import threading
import time
import uuid
from typing import Any

from ..application import data as data_service
from ..application.context import Context
from ..application.missions import ensure_today
from ..domain.clock import today_key, utc_now
from ..log import get

log = get("worker")


class WorkerRuntime:
    def __init__(self, ctx: Context, holder: str | None = None) -> None:
        self.ctx = ctx
        self.holder = holder or f"worker-{uuid.uuid4().hex[:10]}"
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run_once(self) -> dict[str, Any]:
        if not self.ctx.ops.acquire_lease(self.holder, ttl_seconds=1800):
            return {"ok": False, "reason": "lease_held"}
        ops_id = self.ctx.ops.create_ops_run("worker_tick")
        results: dict[str, Any] = {"date": today_key()}
        try:
            results["reconciled_runs"] = self.ctx.agent.reconcile()
            if not self.ctx.profile.get():
                results["skipped"] = "no profile yet"
                self.ctx.ops.renew_lease(self.holder, ttl_seconds=1800)
                self.ctx.ops.finish_ops_run(ops_id, "ok", results)
                return {"ok": True, **results}
            mission = ensure_today(self.ctx)
            results["mission_id"] = mission["id"]
            due = self.ctx.reviews.due(limit=50)
            results["due_reviews"] = len(due)
            prepared = 0
            for review in due:
                if review.get("variant_id"):
                    continue
                variant = self.ctx.variants.first_verified(str(review["pattern_id"]))
                if variant:
                    self.ctx.db.execute(
                        "UPDATE review SET variant_id = ? WHERE id = ?",
                        (variant["id"], review["id"]),
                    )
                    prepared += 1
            results["reviews_prepared"] = prepared
            results["retention"] = data_service.apply_retention(self.ctx)
            self.ctx.ops.renew_lease(self.holder, ttl_seconds=1800)
            self.ctx.ops.finish_ops_run(ops_id, "ok", results)
            return {"ok": True, **results}
        except Exception as exc:
            self.ctx.ops.finish_ops_run(ops_id, "failed", {"error": str(exc)[:1000]})
            log.exception("worker tick failed")
            return {"ok": False, "error": str(exc)[:1000]}
        finally:
            self.ctx.ops.release_lease(self.holder)

    def run_forever(self, interval_seconds: int = 60) -> None:
        while not self._stop.is_set():
            started = time.time()
            result = self.run_once()
            log.info("worker tick: %s", result)
            elapsed = time.time() - started
            wait = max(1.0, interval_seconds - elapsed)
            self._stop.wait(wait)
        log.info("worker stopped at %s", utc_now())


def status(ctx: Context) -> dict[str, Any]:
    return {"lease": ctx.ops.lease_status(), "runs": ctx.ops.list_ops_runs(limit=10)}
