"""Calibração de pesos por erro frente a revisão humana explicitamente fornecida."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from mapa_fornecedores.contracts import Contract, Vote, now, stable_id

AGENTS = {"analyst", "researcher", "editor"}
DESIGN_WEIGHTS = {"analyst": 0.40, "researcher": 0.35, "editor": 0.25}


class HumanPriority(Contract):
    case_id: str = Field(min_length=1)
    split: Literal["development", "test"]
    vote_mode: Literal["integrated", "synthetic_test"]
    reviewer: str = Field(min_length=2)
    reviewed_at: str = Field(min_length=1)
    priority: float = Field(ge=0, le=4, allow_inf_nan=False)
    votes: list[Vote] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def check_agents(self):
        if {v.agent for v in self.votes} != AGENTS:
            raise ValueError("Requer um parecer de cada agente, sem duplicação")
        return self


class CalibratedWeights(Contract):
    status: Literal["calibrated", "synthetic_test_only"]
    method: Literal["inverse_mae_plus_0.25"] = "inverse_mae_plus_0.25"
    weights: dict[str, float]
    errors: dict[str, float]
    case_ids: list[str] = Field(min_length=6)
    reviewers: list[str] = Field(min_length=1)
    input_hash: str = Field(min_length=64, max_length=64)
    calibrated_at: str

    @model_validator(mode="after")
    def check_weights(self):
        validate_weights(self.weights)
        if len(set(self.case_ids)) != len(self.case_ids):
            raise ValueError("IDs de caso repetidos no artefato de pesos")
        if set(self.errors) != AGENTS or any(not math.isfinite(v) or v < 0 for v in self.errors.values()):
            raise ValueError("Erros de calibração inválidos")
        return self


def validate_weights(weights: dict[str, float]):
    if set(weights) != AGENTS:
        raise ValueError("Pesos precisam cobrir exatamente os três papéis")
    if any(not math.isfinite(v) or v <= 0 for v in weights.values()):
        raise ValueError("Pesos devem ser positivos e finitos")
    if not math.isclose(sum(weights.values()), 1.0, abs_tol=1e-8):
        raise ValueError("Pesos devem somar um")


def calibrate(reviews: list[HumanPriority], *, synthetic_test=False, min_cases=6) -> CalibratedWeights:
    if len(reviews) < min_cases:
        raise ValueError(f"Requer ao menos {min_cases} pareceres distintos")
    ids = [r.case_id for r in reviews]
    if len(set(ids)) != len(ids):
        raise ValueError("Caso repetido na calibração")
    if any(r.split != "development" for r in reviews):
        raise ValueError("Casos reservados para teste não podem calibrar pesos")
    allowed_mode = "synthetic_test" if synthetic_test else "integrated"
    if any(r.vote_mode != allowed_mode for r in reviews):
        raise ValueError("Modo dos pareceres não corresponde ao uso declarado")
    errors = {
        agent: sum(abs(next(v.score for v in r.votes if v.agent == agent) - r.priority) for r in reviews)
        / len(reviews)
        for agent in sorted(AGENTS)
    }
    raw = {agent: 1 / (error + 0.25) for agent, error in errors.items()}
    total = sum(raw.values())
    return CalibratedWeights(
        status="synthetic_test_only" if synthetic_test else "calibrated",
        weights={a: value / total for a, value in raw.items()},
        errors=errors,
        case_ids=ids,
        reviewers=sorted({r.reviewer for r in reviews}),
        input_hash=stable_id([r.model_dump() for r in reviews]),
        calibrated_at=now(),
    )


def resolve_weights(path: str, *, mode: str) -> tuple[dict[str, float], dict]:
    if not path:
        return DESIGN_WEIGHTS.copy(), {"basis": "design_prior", "calibrated": False}
    artifact = CalibratedWeights.model_validate_json(Path(path).read_text())
    if mode == "integrated" and artifact.status != "calibrated":
        raise ValueError("Pesos de teste sintético não são calibração de produção")
    return artifact.weights, {
        "basis": artifact.status,
        "input_hash": artifact.input_hash,
        "case_ids": artifact.case_ids,
        "calibrated": artifact.status == "calibrated",
    }
