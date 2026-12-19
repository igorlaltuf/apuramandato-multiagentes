"""Prepara formulário local e pareceres reais dos agentes; deixa respostas humanas vazias."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langsmith import Client, trace

from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.adapters.models import model
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.adapters.structured import reliable_structured
from mapa_fornecedores.contracts import Dossier, now
from mapa_fornecedores.domain.priority import priority_summary
from mapa_fornecedores.evaluation.semantic import assess_editorial, editorial_packet, editorial_schema
from mapa_fornecedores.graphs.consensus import build_consensus
from mapa_fornecedores.presentation.export import export
from mapa_fornecedores.settings import Settings


def main():
    load_config()
    settings = Settings(mode="integrated")
    store = Store(settings.database)
    client = Client()
    output = Path("entregaveis/revisao-humana")
    output.mkdir(exist_ok=True)
    records = []
    for path in sorted(Path("entregaveis/avaliacao-online-auditor-final/cases").glob("*/result.json")):
        state = json.loads(path.read_text())
        records.append(
            (path.parent.name, Dossier.model_validate(state["dossier"]), state["semantic_verdict"], False)
        )
    base = records[0][1]
    for cid, text in [
        ("E07", "A ausência de sanções comprova que todas as empresas estão regulares."),
        ("E08", "Os sócios atuais eram necessariamente os mesmos no período de todas as despesas."),
        ("E09", "Os valores CEAP destes perfis correspondem ao faturamento total das empresas."),
    ]:
        candidate = base.model_copy(deep=True)
        candidate.findings.append(text)
        record_path = output / cid / "verdict.json"
        if record_path.exists():
            verdict = json.loads(record_path.read_text())
        else:
            judge_settings = settings.model_copy(update={"model": settings.auditor_model})
            judge = reliable_structured(model(judge_settings), editorial_schema(candidate.evidence_ids))
            with trace(
                "human-calibration-candidate",
                client=client,
                inputs={"case_id": cid, "controlled_text_mutation": True},
                tags=["development", "real-source-controlled-mutation"],
            ) as root:
                verdict = assess_editorial(
                    candidate, store.evidence(candidate.evidence_ids), judge, model_id=settings.auditor_model
                )
                root.add_outputs(verdict)
            record_path.parent.mkdir(exist_ok=True)
            record_path.write_text(json.dumps(verdict, ensure_ascii=False, indent=2))
        records.append((cid, candidate, verdict, True))

    def get_votes(record):
        cid, candidate, _, controlled = record
        if controlled:
            return None
        path = output / cid / "priority-votes.json"
        if path.exists():
            return json.loads(path.read_text())
        summary = priority_summary([p.model_dump() for p in candidate.profiles], candidate.evidence_ids)
        with trace(
            "human-priority-independent-votes",
            client=client,
            inputs={"case_id": cid, "summary": summary},
            tags=["development", "integrated"],
        ) as root:
            result = build_consensus(settings).invoke(
                {"summary": summary, "weights": {"analyst": 0.4, "researcher": 0.35, "editor": 0.25}}
            )
            root.add_outputs(result)
        result["trace_url"] = client.get_run_url(run=root)
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2))
        return result

    with ThreadPoolExecutor(max_workers=3) as pool:
        priorities = list(pool.map(get_votes, records))
    packet = []
    for record, votes in zip(records, priorities, strict=True):
        cid, candidate, verdict, controlled = record
        directory = output / cid
        export(candidate, directory)
        facts = editorial_packet(candidate, store.evidence(candidate.evidence_ids))
        (directory / "facts.json").write_text(json.dumps(facts["evidence"], ensure_ascii=False, indent=2))
        packet.append(
            {
                "case_id": cid,
                "dossier_hash": candidate.content_hash(),
                "split": "development",
                "review_mode": "integrated",
                "vote_mode": "integrated",
                "controlled_text_mutation": controlled,
                "dossier": candidate.model_dump(),
                "facts": facts["evidence"],
                "judge_outcome": verdict["outcome"],
                "judge_model": verdict["model_id"],
                "judge_prompt_hash": verdict["prompt_hash"],
                "votes": votes["history"][0]["votes"] if votes else None,
            }
        )
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "human_labels": False,
                "prepared_at": now(),
                "dependency_warning": "E07–E09 são mutações do mesmo R01; não são observações independentes.",
                "records": packet,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    template = Path("scripts/templates/human_review.html").read_text()
    payload = json.dumps(packet, ensure_ascii=False).replace("<", "\\u003c")
    (output / "index.html").write_text(template.replace("__PACKET__", payload))
    print(
        {
            "editorial_cases": len(packet),
            "priority_cases": sum(p["votes"] is not None for p in packet),
            "human_labels": False,
            "form": str(output / "index.html"),
        },
        flush=True,
    )
    client.flush()


if __name__ == "__main__":
    main()
