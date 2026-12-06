"""Catalogue seeding from the packaged resources.

Problems are original Pattern content with an explicit license field. Variants are
verified before they are stored: the reference must pass and the parent's accepted
solution must fail unchanged (discriminative transfer, not a renamed problem).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..domain.clock import utc_now
from ..domain.errors import ConfigError
from ..log import get
from .context import Context

log = get("catalog")


def _load(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigError(f"Packaged resource is missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def seed_catalog(ctx: Context) -> None:
    resources = ctx.settings.resources_dir
    if ctx.patterns.count() == 0:
        graph = _load(resources / "patterns.json")
        ctx.patterns.upsert_many(graph["patterns"], graph["edges"])

    if ctx.problems.count() == 0:
        for path in sorted((resources / "problems").glob("*.json")):
            pack = _load(path)
            for item in pack["problems"]:
                item = dict(item)
                item.setdefault("primary_pattern", pack["pattern"])
                item.setdefault("source_kind", "curated")
                item.setdefault("attribution", "Pattern original")
                item.setdefault("license", "original")
                if not item.get("license"):
                    raise ConfigError(f"Problem {item.get('id')} has no license")
                ctx.problems.create(item)

    if ctx.variants.count() == 0:
        bundle = _load(resources / "variants.json")
        for item in bundle["variants"]:
            parent = ctx.problems.get(str(item["parent_problem_id"]))
            if parent is None:
                continue
            reference = str(item["reference_solution"])
            tests = item["tests"]
            report = ctx.judge.verify_reference(reference, tests)
            if not report.ok and ((not report.results and report.error) or report.timed_out):
                # Infrastructure noise (spawn failure or a slow cold start), not a
                # wrong answer. Retry once before deciding.
                report = ctx.judge.verify_reference(reference, tests)
            if not report.ok and not report.results:
                # Still no per-case result: this is an environment problem, not a
                # content problem. Skip the variant rather than block startup.
                log.warning("Skipping variant for %s: judge unavailable (%s)", parent["title"], report.error)
                continue
            if not report.ok:
                raise ConfigError(
                    f"Variant for {parent['title']} is invalid: its reference solution fails its own tests."
                )
            parent_ref = str(parent.get("reference_solution") or "")
            if parent_ref and not ctx.judge.is_discriminative(parent_ref, tests):
                raise ConfigError(
                    f"Variant for {parent['title']} is not discriminative: the parent solution passes it."
                )
            record = dict(item)
            record["source"] = "curated"
            record["verified_at"] = utc_now()
            ctx.variants.create(record)


def seed_demo(ctx: Context) -> None:
    """A clearly fictional demo profile and plan. No real person or company."""
    if ctx.profile.get():
        return
    from . import planning

    ctx.profile.upsert(
        {
            "target_role": "backend",
            "seniority": "mid",
            "companies": ["Fictional Corp", "Example Labs"],
            "timeline_weeks": 6,
            "weekly_hours": 8,
            "language": "python",
        }
    )
    planning.generate_plan(ctx)

