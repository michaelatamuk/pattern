import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "src" / "pattern" / "resources"


def _problems() -> dict[str, dict]:
    merged = {}
    for path in sorted((ROOT / "problems").glob("*.json")):
        pack = json.loads(path.read_text(encoding="utf-8"))
        for item in pack["problems"]:
            item.setdefault("primary_pattern", pack["pattern"])
            item.setdefault("attribution", "Pattern original")
            item.setdefault("license", "original")
            merged[item["id"]] = item
    return merged


def _dojo() -> dict[str, dict]:
    merged = {}
    for path in sorted((ROOT / "dojo").glob("*.json")):
        merged.update(json.loads(path.read_text(encoding="utf-8")))
    return merged


def test_every_problem_has_license_attribution_and_tests():
    problems = _problems()
    assert len(problems) >= 7
    for problem_id, problem in problems.items():
        assert problem.get("license"), problem_id
        assert problem.get("attribution"), problem_id
        tests = problem.get("tests") or {}
        assert tests.get("cases"), problem_id
        assert problem.get("reference_solution"), problem_id
        assert problem.get("hints"), problem_id


def test_every_problem_has_a_dojo_with_the_same_id():
    problems = set(_problems())
    dojo = set(_dojo())
    assert problems == dojo


def test_variants_reference_known_parents_and_patterns():
    variants = json.loads((ROOT / "variants.json").read_text(encoding="utf-8"))["variants"]
    problems = _problems()
    patterns = {
        item["id"] for item in json.loads((ROOT / "patterns.json").read_text(encoding="utf-8"))["patterns"]
    }
    assert len(variants) >= 7
    for variant in variants:
        assert variant["parent_problem_id"] in problems, variant["parent_problem_id"]
        assert variant["pattern_id"] in patterns, variant["pattern_id"]
        assert variant.get("tests", {}).get("cases")
        assert variant.get("reference_solution")
