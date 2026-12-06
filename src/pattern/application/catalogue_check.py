"""Catalogue verification: every reference passes, every variant is fair.

Run by contributors and by `pattern verify-content`. It is deliberately strict:
a variant whose parent solution still passes is not a transfer test.
"""

from __future__ import annotations

import json
from typing import Any

from .context import Context


def verify(ctx: Context) -> dict[str, Any]:
    issues: list[dict[str, str]] = []
    checked = 0
    for problem in ctx.problems.list():
        checked += 1
        if not problem.get("license"):
            issues.append({"kind": "license", "id": str(problem["id"]), "detail": "no license"})
        report = ctx.judge.run_tests(problem["reference_solution"], problem["tests"])
        if not report.ok:
            failed = ", ".join(result.name for result in report.results if not result.passed) or report.error
            issues.append(
                {
                    "kind": "reference",
                    "id": str(problem["id"]),
                    "detail": failed[:300] or "reference fails its tests",
                }
            )
    variants = ctx.db.query("SELECT * FROM variant ORDER BY created_at")
    for variant in variants:
        parent = ctx.problems.get(str(variant.get("parent_problem_id") or ""))
        if parent is None:
            issues.append({"kind": "variant_parent", "id": str(variant["id"]), "detail": "missing parent"})
            continue
        tests = json.loads(str(variant["tests_json"]))
        reference = str(variant["reference_solution"])
        if not ctx.judge.run_tests(reference, tests).ok:
            issues.append(
                {"kind": "variant_reference", "id": str(variant["id"]), "detail": "reference fails variant tests"}
            )
            continue
        parent_reference = str(parent.get("reference_solution") or "")
        if parent_reference and ctx.judge.is_discriminative(parent_reference, tests):
            continue
        if parent_reference:
            issues.append(
                {
                    "kind": "not_discriminative",
                    "id": str(variant["id"]),
                    "detail": "parent solution passes unchanged",
                }
            )
    return {
        "ok": not issues,
        "problems_checked": checked,
        "variants_checked": len(variants),
        "issues": issues,
    }
