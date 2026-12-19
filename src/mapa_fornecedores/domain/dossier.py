from decimal import Decimal

from mapa_fornecedores.adapters.public_sources import LABELS
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Dossier, Profile, Relation, Scope, SourceCheck, Verdict, stable_id

RESEARCH_CAVEAT = (
    "A ausência de registros de sanções e a situação cadastral atual não comprovam a regularidade "
    "dos fornecedores. Os resultados das consultas, por si só, também não demonstram irregularidade "
    "na despesa parlamentar."
)


def source_checks(data: dict | None, evidence_id: str | None) -> list[SourceCheck]:
    labels = {
        "company": "Cadastro empresarial e QSA",
        "sanctions": "CEIS/CNEP",
        "documents": "Normas CEAP",
        **LABELS,
    }
    if data is None:
        return [
            SourceCheck(
                base=base,
                source=label,
                status="not_consulted",
                reason="Fornecedor fora do limite de enriquecimento",
            )
            for base, label in labels.items()
        ]
    checks = []
    for base in ["company", "sanctions", "documents"]:
        item = data[base]
        valid = item["status"] == "validated"
        records = item.get("records", item.get("documents", []))
        count = (1 if base == "company" else len(records)) if valid else None
        checks.append(
            SourceCheck(
                base=base,
                source=item.get("source", labels[base]),
                status=("records_found" if count else "no_records") if valid else "unavailable",
                record_count=count,
                consulted_at=item.get("consulted_at"),
                reference_dates=[item["reference_date"]] if item.get("reference_date") else [],
                evidence_ids=[evidence_id] if evidence_id else [],
                reason=item.get("reason"),
                limitation=item.get("limitation", ""),
            )
        )
    for base, label in LABELS.items():
        item = data.get("public_sources", {}).get(base)
        if item is None:
            checks.append(
                SourceCheck(
                    base=base,
                    source=label,
                    status="not_consulted",
                    reason="Base não consultada nesta execução",
                )
            )
            continue
        status = item["status"]
        if status == "validated":
            status = "records_found" if item["record_count"] else "no_records"
        checks.append(
            SourceCheck(
                base=base,
                source=item["source"],
                status=status,
                record_count=item["record_count"] if item["snapshots"] else None,
                records=item["records"],
                consulted_at=item["consulted_at"],
                reference_dates=sorted(
                    {s["reference_date"] for s in item["snapshots"] if s["reference_date"]}
                ),
                source_urls=sorted({s["source_url"] for s in item["snapshots"]}),
                evidence_ids=[evidence_id] if evidence_id else [],
                truncated=item.get("truncated", False),
                reason=item.get("reason"),
                limitation=item["limitation"],
            )
        )
    return checks


def compose(
    store: Store,
    instruction: str,
    scope: Scope,
    analysis: dict,
    research: dict,
    evidence_ids: list[str],
    revision=1,
) -> Dossier:
    evidence = store.evidence(evidence_ids)
    research_ids = {e.task_id.removeprefix("research:"): e.id for e in evidence if e.kind == "research"}
    coverage_enabled = any("public_sources" in item for item in research.values())
    nodes, relations, profiles = {}, [], []
    for p in analysis["profiles"]:
        p = Profile.model_validate(p)
        company_id = f"cnpj:{p.cnpj}"
        nodes[company_id] = {"id": company_id, "label": p.name, "kind": "company"}
        if p.cnpj in research_ids:
            p.evidence_ids = sorted(set(p.evidence_ids + [research_ids[p.cnpj]]))
        data = research.get(p.cnpj)
        if coverage_enabled:
            p.source_checks = source_checks(data, research_ids.get(p.cnpj))
        if not data:
            p.caveats.append("Cadastro não enriquecido nesta execução: limite explícito de empresas.")
        else:
            company, sanctions = data["company"], data["sanctions"]
            if company["status"] != "validated":
                p.caveats.append("Cadastro indisponível; relações cadastrais não confirmadas.")
            else:
                p.caveats.append(company["limitation"])
                if not company["qsa_available"]:
                    p.caveats.append("Quadro societário não informado pela fonte.")
                root = f"root:{p.cnpj[:8]}"
                nodes[root] = {"id": root, "label": f"Raiz CNPJ {p.cnpj[:8]}", "kind": "root"}
                relations.append(
                    Relation(
                        id=stable_id([company_id, root]),
                        source=company_id,
                        target=root,
                        kind="establishment",
                        evidence_ids=[research_ids[p.cnpj]],
                        label="Raiz cadastral do CNPJ; não é prova de grupo econômico",
                    )
                )
                for index, person in enumerate(company["qsa"]):
                    # Occurrence ID is scoped to the source document, never merged by name.
                    pid = f"qsa:{research_ids[p.cnpj]}:{index}"
                    nodes[pid] = {"id": pid, "label": person["name"], "kind": "qsa_occurrence"}
                    relations.append(
                        Relation(
                            id=stable_id([pid, company_id]),
                            source=pid,
                            target=company_id,
                            kind="qsa_occurrence",
                            evidence_ids=[research_ids[p.cnpj]],
                            label="Ocorrência QSA atual; identidade entre empresas não confirmada",
                        )
                    )
            if sanctions["status"] != "validated":
                p.caveats.append("CEIS/CNEP indisponíveis; não concluir ausência de registros.")
            else:
                p.caveats.append(sanctions["limitation"])
                for s in sanctions["records"]:
                    sid = f"sanction:{s['cadastro']}:{s['id']}"
                    nodes[sid] = {"id": sid, "label": f"{s['cadastro']} {s['id']}", "kind": "sanction"}
                    relations.append(
                        Relation(
                            id=stable_id([company_id, sid]),
                            source=company_id,
                            target=sid,
                            kind="sanction",
                            evidence_ids=[research_ids[p.cnpj]],
                            label="Registro no snapshot; consultar escopo e datas",
                        )
                    )
            if data["documents"]["status"] != "validated":
                p.caveats.append("Base documental indisponível; interpretação normativa pendente.")
            else:
                p.caveats.append(
                    "Documentos refletem a versão recuperada; conferir redação aplicável ao período da despesa."
                )
            for check in p.source_checks:
                if check.base not in LABELS:
                    continue
                p.caveats.append(check.limitation)
                if check.status in {"unavailable", "partial", "not_consulted"}:
                    p.caveats.append(f"{check.source}: {check.reason}; não concluir ausência de ocorrências.")
                for index, record in enumerate(check.records):
                    kind = "federal_debt" if check.base == "pgfn" else "environmental_record"
                    rid = f"{kind}:{stable_id([research_ids[p.cnpj], check.base, index, record])}"
                    nodes[rid] = {"id": rid, "label": f"{check.source}: {record['record_id']}", "kind": kind}
                    relations.append(
                        Relation(
                            id=stable_id([company_id, rid]),
                            source=company_id,
                            target=rid,
                            kind=kind,
                            evidence_ids=[research_ids[p.cnpj]],
                            label="Registro por CNPJ na exportação consultada; conferir situação e datas",
                        )
                    )
        profiles.append(p)
    for item in analysis["payments"]:
        deputy, company = f"deputy:{item['deputy_id']}", f"cnpj:{item['cnpj']}"
        nodes[deputy] = {"id": deputy, "label": item["deputy_name"], "kind": "deputy"}
        p = next(p for p in profiles if p.cnpj == item["cnpj"])
        relations.append(
            Relation(
                id=stable_id([deputy, company, scope.model_dump()]),
                source=deputy,
                target=company,
                kind="payment",
                amount_cents=item["amount_cents"],
                evidence_ids=[eid for eid in p.evidence_ids if eid not in research_ids.values()],
                label=f"CEAP {','.join(map(str, scope.years))}",
            )
        )
    # Bound the presentation only; all profiles/totals and evidence remain available.
    displayed_ids = set(list(nodes)[:50])
    shown = [r for r in relations if r.source in displayed_ids and r.target in displayed_ids]
    findings = [
        f"{p.name}: R$ {Decimal(p.total_cents) / 100:.2f} na CEAP do recorte; "
        f"{len(p.deputy_totals)} parlamentares identificados."
        for p in profiles
    ]
    from mapa_fornecedores.domain.request_scope import pgfn_answer, requested_sources

    if "pgfn" in requested_sources(instruction):
        findings = pgfn_answer(profiles) + findings
    return Dossier(
        title="Mapa de Fornecedores da Câmara",
        instruction=instruction,
        scope=scope,
        profiles=profiles,
        relations=shown,
        nodes=[nodes[n] for n in nodes if n in displayed_ids],
        findings=findings,
        caveats=list(dict.fromkeys(analysis["caveats"] + ([RESEARCH_CAVEAT] if coverage_enabled else []))),
        revision=revision,
        evidence_ids=sorted(set(evidence_ids)),
        truncated=len(displayed_ids) < len(nodes),
    )


def verify(store: Store, dossier: Dossier, scope: Scope, instruction: str) -> Verdict:
    from mapa_fornecedores.domain.payments import analyze
    from mapa_fornecedores.domain.request_scope import request_issues

    contract_issues = request_issues(store, instruction, scope, dossier.profiles)
    issues = list(contract_issues)
    if dossier.scope != scope or dossier.instruction != instruction:
        issues.append("Escopo ou instrução original diverge da saída")
    expected = analyze(store, scope)["analysis"]
    expected_profiles = {p["cnpj"]: p for p in expected["profiles"]}
    if set(expected_profiles) != {p.cnpj for p in dossier.profiles}:
        issues.append("Fornecedores omitidos ou acrescentados fora do recorte")
    numeric = [
        "total_cents",
        "annual",
        "categories",
        "deputy_totals",
        "selected_deputy_cents",
        "selected_annual",
        "selected_categories",
        "deputy_denominator_cents",
        "ceap_denominator_cents",
    ]
    for p in dossier.profiles:
        if p.cnpj in expected_profiles:
            for field in numeric:
                if getattr(p, field) != expected_profiles[p.cnpj][field]:
                    issues.append(f"{p.cnpj}: cálculo divergente em {field}")
    try:
        evidence = store.evidence(dossier.evidence_ids)
    except ValueError as exc:
        return Verdict(outcome="CORRECT", issues=[str(exc)], evidence_ids=[])
    allowed = {e.id for e in evidence if e.scope_hash == stable_id(scope.model_dump())}
    for r in dossier.relations:
        if not set(r.evidence_ids).issubset(allowed):
            issues.append(f"Ligação {r.id}: evidência fora do recorte")
        if r.kind == "qsa_occurrence" and not r.source.startswith("qsa:"):
            issues.append("Pessoa fundida sem identidade documental")
        if r.kind == "payment":
            cnpj = r.target.removeprefix("cnpj:")
            deputy = r.source.removeprefix("deputy:")
            exp = expected_profiles.get(cnpj, {}).get("deputy_totals", {}).get(deputy)
            if r.amount_cents != exp:
                issues.append("Valor da aresta diverge da fonte")
    # Deterministic editorial text is checked against the canonical projection.
    for profile in expected["profiles"]:
        profile["evidence_ids"] = [
            e.id
            for e in evidence
            if e.kind == "payments"
            and any(p["cnpj"] == profile["cnpj"] for p in e.payload.get("profiles", []))
        ]
    for profile in dossier.profiles:
        if not set(profile.evidence_ids).issubset(allowed):
            issues.append(f"Perfil {profile.cnpj}: referência fora das evidências do dossiê")
    canonical = compose(
        store,
        instruction,
        scope,
        expected,
        {e.task_id.removeprefix("research:"): e.payload for e in evidence if e.kind == "research"},
        dossier.evidence_ids,
        dossier.revision,
    )
    canonical_edges = {r.id: r.model_dump() for r in canonical.relations}
    if not set(canonical.caveats).issubset(dossier.caveats):
        issues.append("Ressalvas gerais obrigatórias das fontes omitidas")
    canonical_profiles = {p.cnpj: p for p in canonical.profiles}
    for profile in dossier.profiles:
        expected_profile = canonical_profiles.get(profile.cnpj)
        if expected_profile and profile.source_checks != expected_profile.source_checks:
            issues.append(f"{profile.cnpj}: cobertura ou registros de fontes sem suporte nas evidências")
        if expected_profile and expected_profile.source_checks:
            if not set(expected_profile.caveats).issubset(profile.caveats):
                issues.append(f"{profile.cnpj}: ressalvas obrigatórias das fontes omitidas")
    for relation in dossier.relations:
        if relation.model_dump() != canonical_edges.get(relation.id):
            issues.append(f"Ligação não sustentada pela projeção canônica: {relation.id}")
    canonical_nodes = {n["id"]: n for n in canonical.nodes}
    if any(n != canonical_nodes.get(n["id"]) for n in dossier.nodes):
        issues.append("Nó alterado sem evidência correspondente")
    if {r.id for r in dossier.relations} != set(canonical_edges):
        issues.append("Ligações omitidas ou acrescentadas no mapa")
    if dossier.findings != canonical.findings:
        issues.append("Afirmações editadas exigem revisão semântica; não aprovar automaticamente")
    return Verdict(
        outcome="HUMAN_REVIEW" if contract_issues else "CORRECT" if issues else "PASS",
        issues=issues,
        evidence_ids=list(allowed),
    )
