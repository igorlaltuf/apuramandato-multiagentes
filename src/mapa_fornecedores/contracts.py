from __future__ import annotations

import json
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


def now() -> str:
    return datetime.now(UTC).isoformat()


def stable_id(value: Any) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Scope(Contract):
    years: list[int] = Field(min_length=1, max_length=10)
    deputy_id: int | None = None
    cnpjs: list[str] = Field(default_factory=list, max_length=10)
    category: str | None = None
    limit: int = Field(default=5, ge=1, le=10)
    enrich_limit: int = Field(default=3, ge=1, le=10)
    version: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def normalize(self):
        from mapa_fornecedores.domain.identity import normalize_cnpj

        self.years = sorted(set(self.years))
        if any(y < 2000 or y > datetime.now(UTC).year for y in self.years):
            raise ValueError("Ano fora do intervalo suportado")
        self.cnpjs = list(dict.fromkeys(normalize_cnpj(c) for c in self.cnpjs))
        return self


class Evidence(Contract):
    id: str
    kind: str
    agent: str
    task_id: str
    scope_hash: str
    source: str
    snapshot_hash: str
    collected_at: str
    reference_date: str | None = None
    query: str | None = None
    parameters: list[Any] = Field(default_factory=list)
    payload: dict[str, Any]
    limitations: list[str] = Field(default_factory=list)
    status: Literal["validated", "unavailable", "hypothesis"] = "validated"


class Relation(Contract):
    id: str
    source: str
    target: str
    kind: Literal[
        "payment", "establishment", "qsa_occurrence", "sanction", "environmental_record", "federal_debt"
    ]
    evidence_ids: list[str] = Field(min_length=1)
    amount_cents: int | None = None
    label: str


class Envelope(Contract):
    sender: str
    recipient: str
    task_id: str
    scope_hash: str
    status: Literal["pending", "running", "done", "error", "input_required"]
    payload: dict[str, Any]
    evidence_ids: list[str] = Field(default_factory=list)
    timestamp: str = Field(default_factory=now)


class SourceCheck(Contract):
    base: str
    source: str
    status: Literal["records_found", "no_records", "unavailable", "partial", "not_consulted"]
    reference_dates: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    consulted_at: str | None = None
    record_count: int | None = None
    records: list[dict[str, Any]] = Field(default_factory=list)
    truncated: bool = False
    evidence_ids: list[str] = Field(default_factory=list)
    reason: str | None = None
    limitation: str = ""


class Profile(Contract):
    cnpj: str
    name: str
    total_cents: int
    annual: dict[str, int]
    categories: dict[str, int]
    selected_annual: dict[str, int] | None = None
    selected_categories: dict[str, int] | None = None
    deputy_totals: dict[str, int]
    selected_deputy_cents: int | None = None
    deputy_denominator_cents: int | None = None
    ceap_denominator_cents: int
    evidence_ids: list[str]
    caveats: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)
    source_checks: list[SourceCheck] = Field(default_factory=list)


class Dossier(Contract):
    title: str
    instruction: str
    scope: Scope
    profiles: list[Profile]
    relations: list[Relation]
    nodes: list[dict[str, Any]]
    findings: list[str]
    caveats: list[str]
    status: Literal["draft", "review", "rejected", "approved"] = "draft"
    revision: int = 1
    evidence_ids: list[str]
    truncated: bool = False

    def content_hash(self) -> str:
        data = self.model_dump(exclude={"status"})
        # Preserve hashes of dossiers reviewed before source coverage was introduced.
        for profile in data["profiles"]:
            if not profile["source_checks"]:
                profile.pop("source_checks")
        return stable_id(data)


class Verdict(Contract):
    outcome: Literal["PASS", "CORRECT", "HUMAN_REVIEW"]
    issues: list[str]
    evidence_ids: list[str]


class HumanDecision(Contract):
    action: Literal["approve", "reject", "edit"]
    reviewer: str = Field(min_length=2)
    dossier_hash: str
    comment: str = ""
    edited_findings: list[str] | None = None
    edited_questions: dict[str, list[str]] | None = None
    timestamp: str = Field(default_factory=now)


class Vote(Contract):
    agent: str
    score: float = Field(ge=0, le=4)
    rationale: str
    evidence_ids: list[str]


class Route(Contract):
    action: Literal["investigate", "payments", "clarify"]
    resource: Literal["supplier", "deputy", "unknown"]
    rationale: str
