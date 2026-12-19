"""Fatias comparáveis com modelo real e snapshots reais comuns a cada par."""

from copy import deepcopy

from langchain_core.tools import tool

from mapa_fornecedores.contracts import Dossier, Scope, stable_id
from mapa_fornecedores.domain.dossier import compose, verify
from mapa_fornecedores.domain.payments import analyze
from mapa_fornecedores.graphs.plan_execute import build_plan_execute
from mapa_fornecedores.graphs.react import build_react, run_agent
from mapa_fornecedores.graphs.workflow import build_workflow


class RecordedResearch:
    def __init__(self, record, store):
        self.record, self.store = record, store

    def run(self, scope, docs):
        if stable_id(scope.model_dump()) != self.record["scope_hash"]:
            raise ValueError("Snapshot de pesquisa pertence a outro recorte")
        requested = docs[: scope.enrich_limit]
        if requested != self.record["documents"][: scope.enrich_limit]:
            raise ValueError("CNPJs escolhidos divergem da coleta congelada")
        evidence = self.store.evidence(self.record["result"]["evidence_ids"])
        if any(e.scope_hash != self.record["scope_hash"] for e in evidence):
            raise ValueError("Evidência da coleta fora do recorte")
        return deepcopy(self.record["result"])


def signature(output):
    return {
        doc: {
            "company": {
                k: item["company"].get(k) for k in ["status", "cnpj", "name", "qsa", "qsa_available"]
            },
            "sanctions": {k: item["sanctions"].get(k) for k in ["status", "reference_date", "records"]},
            "documents_status": item["documents"]["status"],
            "public_sources": {
                base: {k: source.get(k) for k in ["status", "record_count", "records"]}
                for base, source in item.get("public_sources", {}).items()
            },
        }
        for doc, item in output["research"].items()
    }


def check_reference(values, reference):
    if not values.get("dossier"):
        return False
    dossier = Dossier.model_validate(values["dossier"])
    if {p.cnpj: p.total_cents for p in dossier.profiles} != reference["companies"]:
        return False
    for profile in dossier.profiles:
        expected = reference.get("profiles", {}).get(profile.cnpj, {})
        if any(getattr(profile, k) != value for k, value in expected.items()):
            return False
        if profile.ceap_denominator_cents != reference["ceap_total_cents"]:
            return False
        if profile.deputy_denominator_cents != reference["deputy_total_cents"]:
            return False
    return True


def reasoning(settings, store, case, architecture, service, meter):
    scope = Scope.model_validate(case["scope"])
    context = {}

    @tool
    def query_payments() -> dict:
        """Calcula pagamentos e ranking no recorte autorizado; executar antes de pesquisar fontes."""
        out = analyze(store, scope)
        context.update(out)
        return out

    @tool
    def research_sources() -> dict:
        """Consulta cadastro, sanções e documentos dos CNPJs escolhidos pela análise anterior."""
        if not context.get("analysis"):
            raise ValueError("Consultar pagamentos antes das fontes")
        out = service.run(scope, [p["cnpj"] for p in context["analysis"]["profiles"]])
        context["research"] = out["research"]
        context["evidence_ids"] = sorted(set(context["evidence_ids"] + out["evidence_ids"]))
        return out

    cfg = {"callbacks": [meter], "recursion_limit": 32}
    if architecture == "react":
        run_agent(build_react(settings, [query_payments, research_sources]), case["question"], config=cfg)
        finish = "completed"
    else:
        executors = {
            name: (
                lambda s, t=t: run_agent(build_react(settings, [t]), s["instruction"], config=cfg)["outputs"][
                    -1
                ]
            )
            for name, t in [("analyze", query_payments), ("research", research_sources)]
        }
        result = build_plan_execute(settings, executors).invoke({"instruction": case["question"]}, cfg)
        finish = result["finish_reason"]
    if not context.get("analysis") or context.get("research") is None:
        raise ValueError("Arquitetura encerrou sem completar análise e pesquisa")
    dossier = compose(
        store, case["question"], scope, context["analysis"], context["research"], context["evidence_ids"]
    )
    return {
        "dossier": dossier.model_dump(),
        "finish_reason": finish,
        "verdict": verify(store, dossier, scope, case["question"]).model_dump(),
    }


def workflow_version(settings, store, case, version, service, meter):
    scope = Scope.model_validate(case["scope"])
    out = build_workflow(settings, store, version=version, research_service=service).invoke(
        {"instruction": case["question"], "scope": scope.model_dump()},
        {"callbacks": [meter], "recursion_limit": 80, "tags": ["online-architecture-comparison", version]},
    )
    return {k: v for k, v in out.items() if k != "__interrupt__"}
