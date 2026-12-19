import shlex
import shutil
import subprocess

import pytest

from mapa_fornecedores.contracts import Dossier, Relation, Scope
from mapa_fornecedores.presentation.graph import QSA_LABEL, graphviz_source, relation_caption


def example():
    ids = ["cnpj:62570543000100", "cnpj:32731094000165"]
    nodes = [{"id": c, "kind": "company", "label": "Fornecedor sintético com mesmo nome"} for c in ids]
    nodes += [
        {"id": "deputy:101", "kind": "deputy", "label": "Parlamentar sintético"},
        {"id": "qsa:1", "kind": "qsa_occurrence", "label": "Nome igual"},
        {"id": "qsa:2", "kind": "qsa_occurrence", "label": "Nome igual"},
        {"id": "debt:1", "kind": "federal_debt", "label": "Inscrição sintética"},
    ]
    edges = []
    for index, company in enumerate(ids, 1):
        root = f"root:{company[5:13]}"
        nodes.append({"id": root, "kind": "root", "label": root})
        for source, target, kind in [
            ("deputy:101", company, "payment"),
            (company, root, "establishment"),
            (f"qsa:{index}", company, "qsa_occurrence"),
        ]:
            edges.append(
                Relation(
                    id=f"{kind}{index}",
                    source=source,
                    target=target,
                    kind=kind,
                    evidence_ids=["synthetic"],
                    label="Descrição original",
                )
            )
    edges.append(
        Relation(
            id="debt",
            source=ids[1],
            target="debt:1",
            kind="federal_debt",
            evidence_ids=["synthetic"],
            label="Descrição original",
        )
    )
    dossier = Dossier(
        title="Teste sintético",
        instruction="Teste",
        scope=Scope(years=[2025]),
        nodes=nodes,
        relations=edges,
        profiles=[],
        findings=[],
        caveats=[],
        evidence_ids=[],
    )
    return dossier, {"payment1": "R$ 10,00 (DIVULGAÇÃO)", "payment2": "R$ 20,00 (DIVULGAÇÃO)"}


def test_named_card_keeps_two_cnpjs_payment_ports_and_debt_provenance():
    dossier, payments = example()
    before = dossier.model_dump_json()
    dot = graphviz_source(dossier, payments)
    assert sum(line.startswith('"cnpj:') and "[label=<" in line for line in dot.splitlines()) == 1
    assert "62.570.543/0001-00" in dot and "32.731.094/0001-65" in dot
    assert "Raiz cadastral: 62570543" in dot and "Raiz cadastral: 32731094" in dot
    assert '"root:' not in dot
    assert '"deputy:101" -> "cnpj:62570543000100":cnpj_62570543000100:w' in dot
    assert '"deputy:101" -> "cnpj:62570543000100":cnpj_32731094000165:w' in dot
    assert '"cnpj:62570543000100":cnpj_32731094000165:e -> "debt:1"' in dot
    debt_line = next(line for line in dot.splitlines() if 'id="debt"' in line)
    assert "32.731.094/0001-65" in debt_line and "62.570.543/0001-00" not in debt_line
    assert dossier.model_dump_json() == before


def test_qsa_occurrences_are_not_merged_by_name_and_inspector_matches_display_direction():
    dossier, payments = example()
    dot = graphviz_source(dossier, payments)
    assert '"qsa:1" [label=' in dot and '"qsa:2" [label=' in dot
    assert QSA_LABEL in dot and "Ocorrência QSA atual" not in dot
    edge = next(r for r in dossier.relations if r.id == "qsa_occurrence2")
    caption = relation_caption(edge, dossier, payments)
    assert "32.731.094/0001-65] → Nome igual" in caption
    assert caption.endswith(QSA_LABEL)


def test_graphviz_places_qsa_after_supplier_and_public_records():
    if not shutil.which("dot"):
        pytest.skip("Graphviz disponível em devbox run test")
    dossier, payments = example()
    output = subprocess.run(
        ["dot", "-Tplain"],
        input=graphviz_source(dossier, payments),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    positions = {}
    for line in output.splitlines():
        fields = shlex.split(line)
        if fields and fields[0] == "node":
            positions[fields[1]] = float(fields[2])
    assert positions["deputy:101"] < positions["cnpj:62570543000100"] < positions["debt:1"]
    assert positions["debt:1"] < min(positions["qsa:1"], positions["qsa:2"])
