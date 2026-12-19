from math import inf, nan

import pytest

from mapa_fornecedores.contracts import Vote
from mapa_fornecedores.evaluation.calibration import HumanPriority, calibrate, resolve_weights
from mapa_fornecedores.graphs.consensus import aggregate


def reviews():
    return [
        HumanPriority(
            case_id=f"test-{i}",
            split="development",
            vote_mode="synthetic_test",
            reviewer="Pessoa fictícia de teste",
            reviewed_at="2026-12-17",
            priority=2,
            votes=[
                Vote(agent=a, score=s, rationale="Fixture explícita de teste", evidence_ids=["test-evidence"])
                for a, s in [("analyst", 2), ("researcher", 3), ("editor", 4)]
            ],
        )
        for i in range(6)
    ]


def test_calibration_uses_error_against_labels_and_tags_test_data():
    artifact = calibrate(reviews(), synthetic_test=True)
    assert artifact.status == "synthetic_test_only"
    assert artifact.weights["analyst"] > artifact.weights["researcher"] > artifact.weights["editor"]
    assert sum(artifact.weights.values()) == pytest.approx(1)
    assert artifact.errors == {"analyst": 0, "researcher": 1, "editor": 2}


def test_holdout_and_repeated_cases_cannot_calibrate():
    rows = reviews()
    rows[0].split = "test"
    with pytest.raises(ValueError, match="reservados"):
        calibrate(rows, synthetic_test=True)
    rows = reviews()
    rows[0].case_id = rows[1].case_id
    with pytest.raises(ValueError, match="repetido"):
        calibrate(rows, synthetic_test=True)


def test_synthetic_weights_cannot_be_loaded_in_integrated_mode(tmp_path):
    artifact = calibrate(reviews(), synthetic_test=True)
    path = tmp_path / "weights.json"
    path.write_text(artifact.model_dump_json())
    with pytest.raises(ValueError, match="sintético"):
        resolve_weights(str(path), mode="integrated")
    weights, provenance = resolve_weights(str(path), mode="dummy")
    assert weights == artifact.weights
    assert not provenance["calibrated"]
    with pytest.raises(ValueError, match="Modo"):
        calibrate(reviews())


@pytest.mark.parametrize("weight", [nan, inf, -1, 0])
def test_nonfinite_or_nonpositive_weights_never_reach_consensus(weight):
    votes = [Vote(agent="analyst", score=2, rationale="teste", evidence_ids=[])]
    with pytest.raises(ValueError):
        aggregate(votes, {"analyst": weight})
