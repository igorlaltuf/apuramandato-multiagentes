"""Concordância e falsos PASS do juiz contra rótulos fornecidos por uma pessoa."""

from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from mapa_fornecedores.contracts import Contract, now, stable_id

Outcome = Literal["PASS", "CORRECT", "HUMAN_REVIEW"]


class EditorialReview(Contract):
    case_id: str = Field(min_length=1)
    dossier_hash: str = Field(min_length=64, max_length=64)
    split: Literal["development", "test"]
    review_mode: Literal["integrated", "synthetic_test"]
    reviewer: str = Field(min_length=2)
    reviewed_at: str = Field(min_length=1)
    human_outcome: Outcome
    judge_outcome: Outcome
    judge_model: str = Field(min_length=1)
    judge_prompt_hash: str = Field(min_length=64, max_length=64)


class JudgeCalibration(Contract):
    status: Literal["validated", "needs_revision", "synthetic_test_only"]
    agreement: float = Field(ge=0, le=1, allow_inf_nan=False)
    false_passes: int = Field(ge=0)
    cases: int = Field(ge=6)
    case_ids: list[str] = Field(min_length=6)
    model_id: str
    prompt_hash: str = Field(min_length=64, max_length=64)
    input_hash: str = Field(min_length=64, max_length=64)
    reviewers: list[str] = Field(min_length=1)
    calibrated_at: str

    @model_validator(mode="after")
    def coherent(self):
        if self.cases != len(self.case_ids) or len(set(self.case_ids)) != self.cases:
            raise ValueError("Contagem de casos não corresponde aos rótulos distintos")
        if self.false_passes > self.cases:
            raise ValueError("Falsos PASS excedem o número de casos")
        return self


def assess_calibration(reviews: list[EditorialReview], *, synthetic_test=False) -> JudgeCalibration:
    if len(reviews) < 6:
        raise ValueError("Requer ao menos seis pareceres humanos distintos")
    ids = [r.case_id for r in reviews]
    if len(set(ids)) != len(ids):
        raise ValueError("Caso repetido na calibração do juiz")
    if any(r.split != "development" for r in reviews):
        raise ValueError("Casos de teste devem permanecer reservados")
    mode = "synthetic_test" if synthetic_test else "integrated"
    if any(r.review_mode != mode for r in reviews):
        raise ValueError("Modo da revisão não corresponde à calibração declarada")
    models = {r.judge_model for r in reviews}
    prompts = {r.judge_prompt_hash for r in reviews}
    if len(models) != 1 or len(prompts) != 1:
        raise ValueError("Não misture modelos ou versões do juiz na mesma calibração")
    agreement = sum(r.human_outcome == r.judge_outcome for r in reviews) / len(reviews)
    false_passes = sum(r.judge_outcome == "PASS" and r.human_outcome != "PASS" for r in reviews)
    has_critical = any(r.human_outcome != "PASS" for r in reviews)
    has_pass = any(r.human_outcome == "PASS" for r in reviews)
    passed = agreement >= 0.8 and false_passes == 0 and has_critical and has_pass
    status = "synthetic_test_only" if synthetic_test else "validated" if passed else "needs_revision"
    return JudgeCalibration(
        status=status,
        agreement=agreement,
        false_passes=false_passes,
        cases=len(reviews),
        case_ids=ids,
        model_id=next(iter(models)),
        prompt_hash=next(iter(prompts)),
        input_hash=stable_id([r.model_dump() for r in reviews]),
        reviewers=sorted({r.reviewer for r in reviews}),
        calibrated_at=now(),
    )


def load_calibration(path: str, *, model_id: str, prompt_hash: str) -> JudgeCalibration:
    result = JudgeCalibration.model_validate_json(Path(path).read_text())
    if result.status != "validated":
        raise ValueError("Juiz não possui calibração humana validada")
    if result.model_id != model_id or result.prompt_hash != prompt_hash:
        raise ValueError("Calibração pertence a outro modelo ou versão de prompt")
    if result.false_passes or result.agreement < 0.8:
        raise ValueError("Métricas do juiz não satisfazem o critério de aprovação")
    return result
