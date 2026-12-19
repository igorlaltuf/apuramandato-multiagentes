from pathlib import Path

from mapa_fornecedores.evaluation.offline import evaluate

if __name__ == "__main__":
    result = evaluate(Path("entregaveis"))
    print({k: v for k, v in result.items() if k != "records"})
    if any(score < 1 for score in result["scores"].values()):
        raise SystemExit(1)
