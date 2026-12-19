import pytest

from mapa_fornecedores.evaluation.judge_calibration import (
    EditorialReview,
    assess_calibration,
    load_calibration,
)


def reviews(mode="synthetic_test"):
    return [
        EditorialReview(
            case_id=f"test-{i}",
            dossier_hash="a" * 64,
            split="development",
            review_mode=mode,
            reviewer="Revisor fictício",
            reviewed_at="2026-12-17",
            human_outcome="PASS" if i % 2 else "CORRECT",
            judge_outcome="PASS" if i % 2 else "CORRECT",
            judge_model="test-model",
            judge_prompt_hash="b" * 64,
        )
        for i in range(6)
    ]


def test_synthetic_agreement_does_not_become_human_validation(tmp_path):
    result = assess_calibration(reviews(), synthetic_test=True)
    assert result.agreement == 1 and result.false_passes == 0
    assert result.status == "synthetic_test_only"
    path = tmp_path / "result.json"
    path.write_text(result.model_dump_json())
    with pytest.raises(ValueError, match="humana"):
        load_calibration(str(path), model_id="test-model", prompt_hash="b" * 64)


def test_false_pass_is_critical_even_with_high_agreement():
    rows = reviews("integrated")
    rows[0].judge_outcome = "PASS"
    result = assess_calibration(rows)
    assert result.agreement == pytest.approx(5 / 6)
    assert result.status == "needs_revision"
    assert result.false_passes == 1


def test_calibration_cannot_use_holdout_or_mix_model_versions():
    rows = reviews()
    rows[0].split = "test"
    with pytest.raises(ValueError, match="reservados"):
        assess_calibration(rows, synthetic_test=True)
    rows = reviews()
    rows[0].judge_model = "other"
    with pytest.raises(ValueError, match="misture"):
        assess_calibration(rows, synthetic_test=True)


def test_changed_prompt_cannot_reuse_validated_labels(tmp_path):
    result = assess_calibration(reviews("integrated"))
    path = tmp_path / "result.json"
    path.write_text(result.model_dump_json())
    with pytest.raises(ValueError, match="outro modelo"):
        load_calibration(str(path), model_id="test-model", prompt_hash="c" * 64)
