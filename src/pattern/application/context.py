"""Composition root shared by the web API, CLI and worker."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..adapters.judge import Judge
from ..config import Settings, ensure_layout, load_settings
from ..store.database import Database
from ..store.migrate import ensure_schema
from ..store.repositories import (
    AgentRepo,
    ApprovalRepo,
    ClaimRepo,
    EvidenceRepo,
    HintRepo,
    JournalRepo,
    MasteryNoteRepo,
    MissionRepo,
    MockRepo,
    OpsRepo,
    PatternRepo,
    PlanRepo,
    ProblemRepo,
    ProfileRepo,
    ReportRepo,
    ReviewRepo,
    SessionRepo,
    VariantRepo,
)


@dataclass
class Context:
    settings: Settings
    db: Database
    profile: ProfileRepo
    patterns: PatternRepo
    problems: ProblemRepo
    variants: VariantRepo
    plans: PlanRepo
    missions: MissionRepo
    sessions: SessionRepo
    hints: HintRepo
    evidence: EvidenceRepo
    reviews: ReviewRepo
    mastery_notes: MasteryNoteRepo
    approvals: ApprovalRepo
    reports: ReportRepo
    claims: ClaimRepo
    agent: AgentRepo
    ops: OpsRepo
    journal: JournalRepo
    mocks: MockRepo
    judge: Judge
    actor: str = "web-user"
    extra: dict[str, Any] = field(default_factory=dict)

    def audit(
        self,
        action: str,
        entity_type: str,
        entity_id: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        self.ops.audit(self.actor, action, entity_type, entity_id, detail or {})

    def model_configured(self) -> bool:
        from ..config import model_configured

        return model_configured(self.settings) or bool(self.model_key())

    # -- model secret ----------------------------------------------------
    def set_model_key(self, value: str) -> dict[str, Any]:
        from ..domain.clock import utc_now
        from ..store.secrets import encrypt

        clean = (value or "").strip()
        if len(clean) < 8:
            from ..domain.errors import Validation

            raise Validation("That does not look like an API key.")
        token = encrypt(self.settings.home, clean)
        hint = clean[-4:] if len(clean) >= 12 else ""
        self.ops.put_setting(
            "secret:model_api_key",
            {"ciphertext": token, "hint": hint, "updated_at": utc_now()},
        )
        self.audit("secret.updated", "secret", "model_api_key", {"hint": hint})
        return self.model_secret_meta()

    def model_key(self) -> str:
        from ..config import model_api_key
        from ..store.secrets import decrypt

        env = model_api_key(self.settings)
        if env:
            return env
        row = self.ops.get_setting("secret:model_api_key") or {}
        token = row.get("ciphertext") if isinstance(row, dict) else None
        if not token:
            return ""
        return decrypt(self.settings.home, str(token))

    def model_secret_meta(self) -> dict[str, Any]:
        from ..config import model_api_key

        if model_api_key(self.settings):
            return {"configured": True, "source": "environment", "hint": ""}
        row = self.ops.get_setting("secret:model_api_key") or {}
        if isinstance(row, dict) and row.get("ciphertext"):
            return {
                "configured": True,
                "source": "local",
                "hint": row.get("hint", ""),
                "updated_at": row.get("updated_at", ""),
            }
        return {"configured": False, "source": "", "hint": ""}

    def clear_model_key(self) -> None:
        self.ops.put_setting("secret:model_api_key", {})
        self.audit("secret.deleted", "secret", "model_api_key")

    def model_overrides(self) -> dict[str, str]:
        row = self.ops.get_setting("ai_overrides") or {}
        return row if isinstance(row, dict) else {}

    def set_model_overrides(self, base_url: str, model: str) -> dict[str, str]:
        clean = {"base_url": (base_url or "").strip(), "model": (model or "").strip()}
        self.ops.put_setting("ai_overrides", clean)
        return clean


def open_context(
    home: Path | None = None,
    settings: Settings | None = None,
    actor: str = "web-user",
) -> Context:
    cfg = settings or load_settings(home)
    ensure_layout(cfg)
    db = Database(cfg)
    ensure_schema(db)
    ctx = Context(
        settings=cfg,
        db=db,
        profile=ProfileRepo(db),
        patterns=PatternRepo(db),
        problems=ProblemRepo(db),
        variants=VariantRepo(db),
        plans=PlanRepo(db),
        missions=MissionRepo(db),
        sessions=SessionRepo(db),
        hints=HintRepo(db),
        evidence=EvidenceRepo(db),
        reviews=ReviewRepo(db),
        mastery_notes=MasteryNoteRepo(db),
        approvals=ApprovalRepo(db),
        reports=ReportRepo(db),
        claims=ClaimRepo(db),
        agent=AgentRepo(db),
        ops=OpsRepo(db),
        journal=JournalRepo(db),
        mocks=MockRepo(db),
        judge=Judge(
            timeout_seconds=cfg.judge_timeout_seconds,
            memory_mb=cfg.judge_memory_mb,
            output_kb=cfg.judge_output_kb,
        ),
        actor=actor,
    )
    from .demo import seed_catalog

    seed_catalog(ctx)
    return ctx
