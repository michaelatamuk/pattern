"""Evidence records and claim validation.

Evidence is immutable and hash-addressed. A claim is a sentence in a report that
must link to evidence; numbers in the claim must appear in the linked evidence.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from .errors import Validation
from .mastery import RANK

EVIDENCE_KINDS = {
    "independent_solution",
    "assisted_solution",
    "verified_explanation",
    "variant_transfer",
    "review_recall",
    "mock_competency",
    "mistake_insight",
}

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*%?")


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def evidence_hash(payload: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def validate_evidence(kind: str, payload: dict[str, Any]) -> None:
    if kind not in EVIDENCE_KINDS:
        raise Validation(f"Unknown evidence kind: {kind}")
    if not payload:
        raise Validation("Evidence payload is empty")
    if kind in {"independent_solution", "assisted_solution"}:
        for field in ("tests_passed", "tests_total"):
            if field not in payload:
                raise Validation(f"Solution evidence requires {field}")
        if int(payload["tests_passed"]) > int(payload["tests_total"]):
            raise Validation("Passed tests cannot exceed total tests")
    if kind == "variant_transfer" and not payload.get("variant_id"):
        raise Validation("Variant evidence requires a variant id")


def numbers_in(text: str) -> set[str]:
    found = set()
    for match in _NUMBER.findall(text or ""):
        found.add(match.replace(",", "").rstrip("%"))
    return found


def _evidence_text(row: dict[str, Any]) -> str:
    payload = row.get("payload") or row.get("payload_json") or {}
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            payload = {"raw": payload}
    parts = [str(row.get("kind", "")), canonical_json(payload)]
    return " ".join(parts)


def validate_claim(
    text: str,
    claimed_level: str,
    mastery: dict[str, Any],
    evidence_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Return ``{validation, reasons}`` for a mastery claim in a report."""
    reasons: list[str] = []
    if not evidence_rows:
        return {"validation": "rejected", "reasons": ["No evidence is linked to this claim."]}
    if claimed_level not in RANK:
        return {"validation": "rejected", "reasons": [f"Unknown level: {claimed_level}"]}
    if RANK.get(claimed_level, 0) > RANK.get(str(mastery.get("level")), 0):
        return {
            "validation": "rejected",
            "reasons": [
                f"The evidence projects {mastery.get('level')}, not {claimed_level}."
            ],
        }
    corpus = " ".join(_evidence_text(row) for row in evidence_rows)
    # The projection is derived only from the linked evidence, so its numbers are
    # reproducible facts too (score, evidence count, component contributions).
    from .evidence import canonical_json

    corpus += " " + canonical_json(
        {key: mastery.get(key) for key in ("score", "level", "evidence_count", "components")}
    )
    available = numbers_in(corpus)
    missing = sorted(number for number in numbers_in(text) if number not in available)
    if missing:
        return {
            "validation": "rejected",
            "reasons": [f"Numbers not found in linked evidence: {', '.join(missing)}"],
        }
    if mastery.get("reasons"):
        reasons.extend(str(item) for item in mastery["reasons"])
    return {
        "validation": "grounded" if not reasons else "needs_review",
        "reasons": reasons,
    }
