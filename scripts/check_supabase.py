"""Confere carga e busca reais sem imprimir credenciais ou usar fallback sintético."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

from supabase import create_client

from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.adapters.research import Research
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import stable_id
from mapa_fornecedores.settings import Settings

load_config()
settings = Settings(mode="integrated")
client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
corpus = json.loads(Path("data/corpus/normas.json").read_text())
expected = {stable_id([d["source"], d["version"], d["text"]]): d for d in corpus}
loaded = client.table("mapa_documents").select("id,content,metadata").in_("id", list(expected)).execute().data
consistent = len(loaded) == len(expected) and all(
    row["content"] == expected[row["id"]]["text"]
    and row["metadata"].get("approved") is True
    and row["metadata"].get("source") == expected[row["id"]]["source"]
    and row["metadata"].get("version") == expected[row["id"]]["version"]
    and row["metadata"].get("source_sha256") == expected[row["id"]].get("source_sha256")
    for row in loaded
)
research = Research(settings, Store(settings.database))
queries = [
    "Quais despesas podem ser ressarcidas pela cota parlamentar?",
    "Quais são as regras para despesas de combustíveis e lubrificantes?",
    "Quais documentos fiscais comprovam as despesas da cota parlamentar?",
]
results = []
for query in queries:
    response = research.documents(query)
    rows = response.get("documents", [])
    valid = (
        response["status"] == "validated"
        and bool(rows)
        and all(
            row["id"] in expected
            and row["metadata"].get("approved") is True
            and row["content"] == expected[row["id"]]["text"]
            for row in rows
        )
    )
    results.append(
        {"query": query, "status": response["status"], "valid_references": valid, "documents": rows}
    )
record = {
    "checked_at": datetime.now(UTC).isoformat(),
    "backend": "supabase_pgvector",
    "mode": "integrated",
    "expected_documents": len(expected),
    "verified_documents": len(loaded),
    "contents_and_provenance_match": consistent,
    "queries": results,
    "passed": consistent and all(r["valid_references"] for r in results),
    "limitation": "Verifica integração e proveniência; não mede relevância semântica nem vigência histórica.",
}
Path("entregaveis/supabase-validacao.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
print({k: v for k, v in record.items() if k != "queries"})
print(
    {
        "queries": [
            {"query": r["query"], "status": r["status"], "results": len(r["documents"])} for r in results
        ]
    }
)
if not record["passed"]:
    raise SystemExit(1)
