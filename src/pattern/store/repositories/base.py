"""Repository helpers shared by the store modules."""

from __future__ import annotations

import json
from typing import Any


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def loads(value: Any, default: Any = None) -> Any:
    if value in (None, ""):
        return default if default is not None else {}
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(str(value))
    except json.JSONDecodeError:
        return default if default is not None else {}


def hydrate(row: dict[str, Any], *fields: str) -> dict[str, Any]:
    for field in fields:
        key = f"{field}_json"
        if key in row:
            row[field] = loads(row.pop(key))
    return row
