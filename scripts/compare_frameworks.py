import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from comparisons.agents_sdk.component import langgraph_component, sdk_component
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Scope
from mapa_fornecedores.runtime import setup_sample
from mapa_fornecedores.settings import Settings

manifest = json.loads(Path("data/sample/manifest.json").read_text())
docs = manifest["documents"]
cases = [
    ("matriz", [docs["a"]]),
    ("filial", [docs["branch"]]),
    ("qsa_ausente", [docs["c"]]),
    ("registro_sancao", [docs["b"]]),
    ("homonimos", [docs["a"], docs["b"]]),
    ("duas_empresas", [docs["a"], docs["c"]]),
    ("tres_empresas", [docs["a"], docs["b"], docs["branch"]]),
    ("ano_diferente", [docs["b"], docs["c"]]),
]
records = []
with TemporaryDirectory(prefix="mapa-frameworks-") as tmp:
    settings = Settings(data_dir=Path(tmp), mode="dummy")
    setup_sample(settings)
    store = Store(settings.database)
    for name, companies in cases:
        scope = Scope(years=[2024] if name == "ano_diferente" else [2024, 2025], cnpjs=companies)
        for framework, fn in [("langgraph", langgraph_component), ("openai_agents_sdk", sdk_component)]:
            start = perf_counter()
            out = fn(settings, store, scope, companies)
            records.append(
                {
                    "case": name,
                    "framework": framework,
                    "mode": "dummy",
                    "latency_seconds": perf_counter() - start,
                    "companies": sorted(out["research"]),
                    "statuses": {
                        d: {k: v["status"] for k, v in payload.items() if "status" in v}
                        for d, payload in out["research"].items()
                    },
                    "schema_valid": bool(out["evidence_ids"]),
                    "limitation": "Runtime real com modelos roteirizados; não mede acurácia online.",
                }
            )
Path("entregaveis/comparacao-frameworks.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
print(
    {
        "cases": len(cases),
        "executions": len(records),
        "frameworks": ["LangGraph", "OpenAI Agents SDK"],
        "mode": "dummy",
    }
)
