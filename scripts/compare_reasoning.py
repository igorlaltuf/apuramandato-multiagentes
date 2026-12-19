"""Benchmark de execução ReAct x Plan-and-Execute com as mesmas ferramentas e recortes."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from langchain_core.tools import tool

from mapa_fornecedores.adapters.research import Research
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Scope
from mapa_fornecedores.domain.dossier import compose, verify
from mapa_fornecedores.domain.payments import analyze
from mapa_fornecedores.evaluation.offline import CASES
from mapa_fornecedores.graphs.plan_execute import build_plan_execute
from mapa_fornecedores.graphs.react import build_react, run_agent
from mapa_fornecedores.runtime import setup_sample
from mapa_fornecedores.settings import Settings


def execute(settings, store, case, architecture):
    scope = Scope.model_validate(case["scope"])
    context = {}
    calls = []

    @tool
    def query_payments() -> dict:
        """Calcula pagamentos, recorte e fontes; executar antes da pesquisa cadastral."""
        calls.append("query_payments")
        out = analyze(store, scope)
        context.update(out)
        return out

    @tool
    def research_sources() -> dict:
        """Pesquisa cadastros e documentos dos CNPJs retornados pela análise anterior."""
        if "analysis" not in context:
            raise ValueError("Analise os pagamentos antes de escolher os fornecedores")
        calls.append("research_sources")
        out = Research(settings, store).run(scope, [p["cnpj"] for p in context["analysis"]["profiles"]])
        context["research"] = out["research"]
        context["evidence_ids"] = context["evidence_ids"] + out["evidence_ids"]
        return out

    start = perf_counter()
    if architecture == "react":
        run_agent(build_react(settings, [query_payments, research_sources]), case["question"])
        finish = "completed"
    else:
        executors = {
            name: lambda s, t=t: run_agent(build_react(settings, [t]), s["instruction"])["outputs"][-1]
            for name, t in [("analyze", query_payments), ("research", research_sources)]
        }
        result = build_plan_execute(settings, executors).invoke({"instruction": case["question"]})
        finish = result["finish_reason"]
    dossier = compose(
        store, case["question"], scope, context["analysis"], context["research"], context["evidence_ids"]
    )
    verdict = verify(store, dossier, scope, case["question"])
    return {
        "case": case["id"],
        "architecture": architecture,
        "mode": "dummy",
        "tools": calls,
        "elapsed_seconds": perf_counter() - start,
        "finish_reason": finish,
        "verdict": verdict.model_dump(),
        "totals": {p.cnpj: p.total_cents for p in dossier.profiles},
        "tokens": None,
        "cost": None,
    }


with TemporaryDirectory(prefix="mapa-reasoning-") as tmp:
    settings = Settings(data_dir=Path(tmp), mode="dummy")
    setup_sample(settings)
    store = Store(settings.database)
    records = [
        execute(settings, store, case, architecture)
        for case in CASES
        for architecture in ["react", "plan_execute"]
    ]
Path("entregaveis/comparacao-raciocinio.json").write_text(
    json.dumps(
        {
            "records": records,
            "limitation": "Modelos roteirizados; valida equivalência funcional e não superioridade cognitiva online.",
        },
        ensure_ascii=False,
        indent=2,
    )
)
assert all(r["verdict"]["outcome"] == "PASS" for r in records)
print({"cases": len(CASES), "executions": len(records), "mode": "dummy"})
