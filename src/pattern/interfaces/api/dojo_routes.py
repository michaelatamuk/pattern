"""Dojo routes kept separate so the main app stays readable."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel

from ...application import dojo as dojo_service


class DojoAnswerIn(BaseModel):
    step: str
    answer: Any


router = APIRouter(prefix="/api/dojo", tags=["dojo"])


@router.get("/{session_id}")
def dojo_state(session_id: str, request: Request) -> dict[str, Any]:
    return dojo_service.state(request.app.state.ctx, session_id)


@router.post("/{session_id}/answer")
def dojo_answer(session_id: str, body: DojoAnswerIn, request: Request) -> dict[str, Any]:
    return dojo_service.answer(request.app.state.ctx, session_id, body.step, body.answer)
