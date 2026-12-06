"""Request/response models for the local API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ProfileIn(BaseModel):
    target_role: str = ""
    seniority: str = ""
    companies: list[str] = []
    timeline_weeks: int = 6
    weekly_hours: int = 8
    language: str = "python"
    interview_date: str | None = None


class SessionStartIn(BaseModel):
    problem_id: str = ""
    variant_id: str = ""
    language: str = ""


class TestsIn(BaseModel):
    code: str
    pasted: bool = False
    custom_cases: list[dict[str, Any]] = []


class ExplanationIn(BaseModel):
    explanation: str
    counterfactual: str = ""


class FinishIn(BaseModel):
    complexity: str = ""


class ReviewCompleteIn(BaseModel):
    code: str


class MockCreateIn(BaseModel):
    company: str = ""
    role: str = ""
    pattern_id: str = "two-pointers"


class MockAnswerIn(BaseModel):
    answer: str


class MockFinishIn(BaseModel):
    rubric: dict[str, int] = Field(default_factory=dict)
    pattern_id: str = "two-pointers"


class JournalIn(BaseModel):
    pattern_id: str = ""
    session_id: str = ""
    assumption: str = ""
    failed_edge_case: str = ""
    recurring_bug: str = ""
    next_time: str = ""


class DecisionIn(BaseModel):
    decision: str
    note: str = ""


class AgentRunIn(BaseModel):
    kind: str = "chat"
    goal: str
    mission_id: str = ""


class ResumeIn(BaseModel):
    interrupt_id: str
    response: dict[str, Any]


class ReportExportIn(BaseModel):
    report_id: str
    filename: str = "pattern-report.md"


class DataDeleteIn(BaseModel):
    scopes: list[str] = ["exports", "logs", "database"]


class SettingsIn(BaseModel):
    values: dict[str, Any]


class ModelSettingsIn(BaseModel):
    api_key: str = ""
    base_url: str = ""
    model: str = ""


class MasteryNoteIn(BaseModel):
    user_confidence: int | None = None
    user_override_level: str = ""
    note: str = ""


class VariantGenerateIn(BaseModel):
    pattern_id: str = "two-pointers"
    parent_problem_id: str = ""


class ImportUrlIn(BaseModel):
    url: str


class ProblemIn(BaseModel):
    title: str
    statement: str
    primary_pattern: str = "arrays"
    patterns: list[str] = []
    difficulty: str = "medium"
    source_kind: str = "user"
    source_url: str = ""
    examples: list[dict[str, Any]] = []
    constraints: list[str] = []
    starter_code: dict[str, str] = {}
    tests: dict[str, Any]
    hints: list[str] = []
    reference_solution: str = ""
    attribution: str = "User-provided"
    license: str = "user-provided"
