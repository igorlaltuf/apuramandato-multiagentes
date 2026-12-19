"""Avaliação dummy em três níveis, com referência independente do serviço SQL."""

import csv
import json
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import uuid4

from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Scope
from mapa_fornecedores.evaluation.coordination import assess_coordination
from mapa_fornecedores.runtime import run_next, setup_sample, submit
from mapa_fornecedores.settings import Settings

CASES = [
    {
        "id": "M01",
        "question": "Mapeie fornecedores no biênio",
        "scope": {"years": [2024, 2025], "deputy_id": 101},
    },
    {"id": "M02", "question": "Mapeie fornecedores em 2024", "scope": {"years": [2024], "deputy_id": 101}},
    {"id": "M03", "question": "Mapeie fornecedores em 2025", "scope": {"years": [2025], "deputy_id": 101}},
    {
        "id": "M04",
        "question": "Mapeie fornecedores de outro parlamentar",
        "scope": {"years": [2024, 2025], "deputy_id": 202},
    },
    {"id": "M05", "question": "Empresas pagas por vários deputados", "scope": {"years": [2024, 2025]}},
    {
        "id": "M06",
        "question": "Concentração sem truncar denominador",
        "scope": {"years": [2024, 2025], "deputy_id": 101, "limit": 1},
    },
    {
        "id": "M07",
        "question": "Fornecedores em combustíveis",
        "scope": {"years": [2024, 2025], "deputy_id": 101, "category": "COMBUSTÍVEIS"},
    },
    {
        "id": "M08",
        "question": "Parlamentar sem registros no recorte",
        "scope": {"years": [2024, 2025], "deputy_id": 999},
    },
]


def extended_cases(sample_dir: Path):
    docs = json.loads((sample_dir / "manifest.json").read_text())["documents"]
    specs = [
        ("Outro parlamentar em 2024", {"years": [2024], "deputy_id": 202}),
        ("Outro parlamentar em 2025", {"years": [2025], "deputy_id": 202}),
        ("Fornecedores compartilhados em 2024", {"years": [2024]}),
        ("Fornecedores compartilhados em 2025", {"years": [2025]}),
        ("Compartilhamento em divulgação", {"years": [2024, 2025], "category": "DIVULGAÇÃO"}),
        ("Combustíveis sem fornecedor compartilhado", {"years": [2024, 2025], "category": "COMBUSTÍVEIS"}),
        ("Perfil de empresa explícita", {"years": [2024, 2025], "cnpjs": [docs["a"]]}),
        ("Empresa sem compartilhamento em 2024", {"years": [2024], "cnpjs": [docs["b"]]}),
        ("Perfil de filial", {"years": [2025], "cnpjs": [docs["branch"]]}),
        ("Empresa sem QSA", {"years": [2025], "cnpjs": [docs["c"]]}),
        ("CNPJ e deputado explícitos em 2024", {"years": [2024], "deputy_id": 202, "cnpjs": [docs["a"]]}),
        ("Outro recorte por CNPJ e deputado", {"years": [2024], "deputy_id": 101, "cnpjs": [docs["a"]]}),
        ("Ranking limitado a duas empresas", {"years": [2024, 2025], "deputy_id": 101, "limit": 2}),
        ("Ranking e estornos em ano isolado", {"years": [2025], "deputy_id": 101, "limit": 3}),
        ("Ranking com denominador pessoa física", {"years": [2024], "deputy_id": 101, "limit": 2}),
        ("Categoria somente pessoa física", {"years": [2024], "deputy_id": 101, "category": "CONSULTORIA"}),
        ("Telefonia sem compartilhamento", {"years": [2025], "category": "TELEFONIA"}),
        (
            "Eventos de valor igual preservados",
            {"years": [2025], "cnpjs": [docs["c"]], "category": "TELEFONIA"},
        ),
        ("Anos repetidos normalizados", {"years": [2024, 2024], "deputy_id": 101}),
        (
            "Enriquecimento limitado a uma empresa",
            {"years": [2024, 2025], "deputy_id": 101, "enrich_limit": 1},
        ),
        (
            "Enriquecimento limitado a duas empresas",
            {"years": [2024, 2025], "deputy_id": 101, "enrich_limit": 2},
        ),
        (
            "Matriz e filial sem fusão de estabelecimentos",
            {"years": [2024, 2025], "cnpjs": [docs["a"], docs["branch"]]},
        ),
    ]
    return [
        *CASES,
        *[{"id": f"M{i:02}", "question": q, "scope": scope} for i, (q, scope) in enumerate(specs, 9)],
    ]


def reference(sample_dir: Path, scope: Scope):
    """CSV + Decimal: independent of analyze(), SQL and renderer."""
    manifest = json.loads((sample_dir / "manifest.json").read_text())
    docs = set(manifest["documents"].values())
    with (sample_dir / "payments.csv").open() as f:
        rows = [
            r
            for r in csv.DictReader(f, delimiter=";")
            if int(r["numAno"]) in scope.years
            and (scope.category is None or r["txtDescricao"] == scope.category)
        ]

    def money(row):
        return int(Decimal(row["vlrLiquido"]) * 100)

    denominator = sum(money(r) for r in rows)
    deputy_total = sum(money(r) for r in rows if int(r["ideCadastro"]) == scope.deputy_id)
    candidates = {}
    for r in rows:
        doc = r["txtCNPJCPF"]
        if doc not in docs or (scope.cnpjs and doc not in scope.cnpjs):
            continue
        candidates.setdefault(doc, []).append(r)
    if scope.deputy_id is not None:
        selected = {
            doc: rs
            for doc, rs in candidates.items()
            if any(int(r["ideCadastro"]) == scope.deputy_id for r in rs)
        }
    else:
        selected = {
            doc: rs
            for doc, rs in candidates.items()
            if scope.cnpjs or len({r["ideCadastro"] for r in rs}) > 1
        }
    ranking = sorted(
        selected,
        key=lambda d: (
            -sum(
                money(r)
                for r in selected[d]
                if scope.deputy_id is None or int(r["ideCadastro"]) == scope.deputy_id
            ),
            d,
        ),
    )[: scope.limit]
    return {
        "companies": {d: sum(money(r) for r in selected[d]) for d in ranking},
        "ceap_total_cents": denominator,
        "deputy_total_cents": deputy_total if scope.deputy_id else None,
    }


def evaluate(directory: Path) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    records = []
    with TemporaryDirectory(prefix="mapa-evaluation-") as tmp:
        settings = Settings(mode="dummy", data_dir=Path(tmp), sample_dir=Path("data/sample"))
        setup_sample(settings)
        store = Store(settings.database)
        cases = extended_cases(settings.sample_dir)
        for case in cases:
            scope = Scope.model_validate(case["scope"])
            expected = reference(settings.sample_dir, scope)
            case["reference"] = expected
            case["split"] = "development" if int(case["id"][1:]) <= 12 else "test"
            thread = str(uuid4())
            events = []
            start = perf_counter()
            submit(settings, thread, case["question"], scope)
            out = run_next(settings, thread, on_event=events.append)
            values = out["result"]
            d = values["dossier"]
            actual = {p["cnpj"]: p["total_cents"] for p in d["profiles"]}
            response = actual == expected["companies"] and all(
                p["ceap_denominator_cents"] == expected["ceap_total_cents"]
                and p["deputy_denominator_cents"] == expected["deputy_total_cents"]
                for p in d["profiles"]
            )
            evidence = store.evidence(values["evidence_ids"])
            protocol = assess_coordination(values, scope, evidence)
            step = protocol["step"]
            observed = [key for event in events for key in event]
            required = ["analyst", "researcher", "editor", "auditor", "consensus"]
            trajectory = (
                protocol["trajectory"]
                and all(n in observed for n in required)
                and out["status"] == "awaiting_review"
            )
            records.append(
                {
                    "id": case["id"],
                    "mode": "dummy",
                    "question": case["question"],
                    "scope": scope.model_dump(),
                    "reference": expected,
                    "actual": actual,
                    "scores": {"response": int(response), "step": int(step), "trajectory": int(trajectory)},
                    "latency_seconds": perf_counter() - start,
                    "events": observed,
                    "coordination_audit": protocol,
                    "trace_url": None,
                    "limitation": "Modelo e votos roteirizados; não mede qualidade de LLM online.",
                }
            )
    summary = {
        "mode": "dummy",
        "cases": len(records),
        "scores": {
            level: sum(r["scores"][level] for r in records) / len(records)
            for level in ["response", "step", "trajectory"]
        },
        "records": records,
        "online_status": "pending_valid_credentials",
        "human_decision_status": "not_exercised_by_this_script",
    }
    (directory / "avaliacao-dummy.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    (directory / "dataset-multiagent.json").write_text(json.dumps(cases, ensure_ascii=False, indent=2))
    return summary
