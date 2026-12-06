"""Mixed-drill routes: name the pattern behind a problem."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel

from ...application import drill as drill_service


class DrillAnswerIn(BaseModel):
    problem_id: str
    pattern_id: str


router = APIRouter(prefix="/api/drill", tags=["drill"])


@router.get("")
def drill(request: Request, count: int = Query(default=5, ge=1, le=20)) -> dict[str, Any]:
    return drill_service.build(request.app.state.ctx, count=count)


@router.post("/answer")
def drill_answer(body: DrillAnswerIn, request: Request) -> dict[str, Any]:
    return drill_service.answer(request.app.state.ctx, body.problem_id, body.pattern_id)
