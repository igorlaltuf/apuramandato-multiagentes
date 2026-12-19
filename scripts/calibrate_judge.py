"""Avalia rótulos humanos fornecidos; nenhum rótulo ou aprovação é gerado aqui."""

import argparse
import json
from pathlib import Path

from mapa_fornecedores.evaluation.judge_calibration import EditorialReview, assess_calibration


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("reviews", type=Path)
    parser.add_argument("--output", type=Path, default=Path("entregaveis/calibracao-juiz.json"))
    parser.add_argument("--synthetic-test", action="store_true")
    args = parser.parse_args()
    reviews = [EditorialReview.model_validate(row) for row in json.loads(args.reviews.read_text())]
    result = assess_calibration(reviews, synthetic_test=args.synthetic_test)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(result.model_dump_json(indent=2))
    print(
        {
            "status": result.status,
            "agreement": result.agreement,
            "false_passes": result.false_passes,
            "cases": result.cases,
        }
    )
    if result.status == "needs_revision":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
