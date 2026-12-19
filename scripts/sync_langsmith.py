"""Publica dataset somente com credenciais válidas; falha explícita sem substituição local."""

import json
from pathlib import Path

from langsmith import Client

from mapa_fornecedores.adapters.configuration import load_config

load_config()
client = Client()
name = "mapa-fornecedores-camara"
dataset = (
    client.read_dataset(dataset_name=name)
    if client.has_dataset(dataset_name=name)
    else client.create_dataset(
        dataset_name=name, description="Avaliação multiagente por resposta, passo e trajetória"
    )
)
existing = {e.metadata.get("case_id") for e in client.list_examples(dataset_id=dataset.id)}
for case in json.loads(Path("entregaveis/dataset-multiagent.json").read_text()):
    if case["id"] not in existing:
        client.create_example(
            inputs={"instruction": case["question"], "scope": case["scope"]},
            outputs=case.get("reference", {}),
            metadata={
                "case_id": case["id"],
                "source": "curated-synthetic-evaluation",
                "split": case.get("split"),
            },
            dataset_id=dataset.id,
        )
print({"dataset_id": str(dataset.id), "dataset_name": name})
