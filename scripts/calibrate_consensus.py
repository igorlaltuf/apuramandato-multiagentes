"""Não cria pareceres humanos: exige arquivo preenchido e proveniência dos votos."""

import argparse
import json
from pathlib import Path

from mapa_fornecedores.evaluation.calibration import HumanPriority, calibrate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("reviews", type=Path)
    parser.add_argument("--output", type=Path, default=Path("entregaveis/pesos-calibrados.json"))
    parser.add_argument("--synthetic-test", action="store_true")
    args = parser.parse_args()
    reviews = [HumanPriority.model_validate(row) for row in json.loads(args.reviews.read_text())]
    artifact = calibrate(reviews, synthetic_test=args.synthetic_test)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(artifact.model_dump_json(indent=2))
    print({"status": artifact.status, "cases": len(artifact.case_ids), "weights": artifact.weights})


if __name__ == "__main__":
    main()
