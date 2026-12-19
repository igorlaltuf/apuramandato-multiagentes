"""Piloto de domínio real sem inferência: não comprova execução de agentes online."""

import json
from pathlib import Path

from mapa_fornecedores.adapters.research import Research
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Scope, now
from mapa_fornecedores.domain.dossier import compose, verify
from mapa_fornecedores.domain.payments import analyze
from mapa_fornecedores.presentation.export import export
from mapa_fornecedores.settings import Settings

settings = Settings(mode="integrated", data_dir=Path("data/integrated"))
store = Store(settings.database)
with store.connect(readonly=True) as c:
    row = c.execute(
        "SELECT DISTINCT deputy_id,deputy_name FROM payments WHERE deputy_name LIKE '%Tabata%' AND deputy_id IS NOT NULL LIMIT 1"
    ).fetchone()
    if not row:
        raise ValueError("Deputada não encontrada; escolha um ID verificado no snapshot")
scope = Scope(years=[2024, 2025], deputy_id=row["deputy_id"], limit=5, enrich_limit=3)
result = analyze(store, scope)
research = Research(settings, store).run(scope, [p["cnpj"] for p in result["analysis"]["profiles"]])
dossier = compose(
    store,
    "Mapear fornecedores e pagamentos no recorte declarado",
    scope,
    result["analysis"],
    research["research"],
    result["evidence_ids"] + research["evidence_ids"],
)
verdict = verify(store, dossier, scope, dossier.instruction)
export(dossier, Path("entregaveis/piloto-dominio"))
record = {
    "at": now(),
    "scope": scope.model_dump(),
    "mode": "real_domain_without_llm",
    "verdict": verdict.model_dump(),
    "profiles": len(dossier.profiles),
    "edges": len(dossier.relations),
    "research_status": {
        doc: {key: value["status"] for key, value in payload.items()}
        for doc, payload in research["research"].items()
    },
    "limitation": "Piloto determinístico, sem aprovação humana ou modelo real; Supabase não configurado.",
}
Path("entregaveis/piloto-dominio/result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
print({k: v for k, v in record.items() if k not in {"scope", "research_status"}})
