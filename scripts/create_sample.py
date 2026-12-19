"""Gera somente dados sintéticos identificados; nenhum vínculo com empresas reais é afirmado."""

import csv
import json
from pathlib import Path


def cnpj(base):
    for weights in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        rest = sum(int(a) * b for a, b in zip(base, weights, strict=True)) % 11
        base += str(0 if rest < 2 else 11 - rest)
    return base


root = Path("data/sample")
root.mkdir(parents=True, exist_ok=True)
a, b, branch, c = [cnpj(s) for s in ["998887770001", "887776660001", "998887770002", "776665550001"]]
header = [
    "document_key",
    "ideCadastro",
    "txNomeParlamentar",
    "txtCNPJCPF",
    "txtFornecedor",
    "numAno",
    "numMes",
    "txtDescricao",
    "vlrLiquido",
]
rows = [
    ["1", 101, "Deputada Exemplo A", a, "Empresa Sintética Alfa", 2024, 1, "DIVULGAÇÃO", "100.10"],
    ["2", 101, "Deputada Exemplo A", a, "Empresa Sintética Alfa", 2024, 2, "DIVULGAÇÃO", "50.20"],
    ["3", 101, "Deputada Exemplo A", a, "Empresa Sintética Alfa", 2025, 1, "DIVULGAÇÃO", "200.00"],
    ["4", 101, "Deputada Exemplo A", a, "Empresa Sintética Alfa", 2025, 2, "DIVULGAÇÃO", "-20.00"],
    ["5", 202, "Deputado Exemplo B", a, "Empresa Sintética Alfa", 2024, 1, "DIVULGAÇÃO", "80.00"],
    ["6", 202, "Deputado Exemplo B", a, "Empresa Sintética Alfa", 2025, 1, "DIVULGAÇÃO", "120.00"],
    ["7", 101, "Deputada Exemplo A", b, "Empresa Sintética Beta", 2024, 1, "COMBUSTÍVEIS", "75.00"],
    ["8", 101, "Deputada Exemplo A", b, "Empresa Sintética Beta", 2025, 1, "COMBUSTÍVEIS", "125.00"],
    ["9", 101, "Deputada Exemplo A", branch, "Empresa Sintética Alfa Filial", 2025, 1, "DIVULGAÇÃO", "40.00"],
    [
        "10",
        101,
        "Deputada Exemplo A",
        "12345678901",
        "Pessoa Física Sintética",
        2024,
        1,
        "CONSULTORIA",
        "90.00",
    ],
    ["11", 202, "Deputado Exemplo B", c, "Empresa Sintética Gama", 2025, 1, "TELEFONIA", "30.00"],
    # Equal amount is a different event, must not be dropped as a duplicate.
    ["12", 202, "Deputado Exemplo B", c, "Empresa Sintética Gama", 2025, 1, "TELEFONIA", "30.00"],
]
with (root / "payments.csv").open("w", newline="") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(header)
    w.writerows(rows)
(root / "manifest.json").write_text(
    json.dumps(
        {
            "source": "Fixture sintética CEAP — sem correspondência factual",
            "mode": "dummy",
            "reference_date": "2026-12-16",
            "coverage": {"2024": [1, 2], "2025": [1, 2]},
            "expected": {"deputy_101_cents": 66030, "ceap_cents": 92030, "supplier_a_cents": 53030},
            "documents": {"a": a, "b": b, "branch": branch, "c": c},
        },
        ensure_ascii=False,
        indent=2,
    )
)
companies = {}
for doc, name in [
    (a, "Empresa Sintética Alfa"),
    (b, "Empresa Sintética Beta"),
    (branch, "Empresa Sintética Alfa Filial"),
    (c, "Empresa Sintética Gama"),
]:
    companies[doc] = {
        "cnpj": doc,
        "razao_social": name,
        "descricao_situacao_cadastral": "ATIVA (SINTÉTICA)",
        "identificador_matriz_filial": 2 if doc == branch else 1,
        "_demo": True,
        "qsa": None
        if doc == c
        else [
            {
                "nome_socio": "Pessoa Exemplo Homônima",
                "qualificacao_socio": "Sócio — dado sintético",
                "cnpj_cpf_do_socio": "***123456**",
            }
        ],
    }
(root / "companies.json").write_text(json.dumps(companies, ensure_ascii=False, indent=2))
(root / "sanctions.json").write_text(
    json.dumps(
        {
            "source": "CEIS/CNEP sintéticos",
            "reference_date": "2026-12-16",
            "loaded": ["ceis", "cnep"],
            "records": [
                {
                    "id": "SYN-001",
                    "cnpj": b,
                    "cadastro": "ceis",
                    "categoria": "Exemplo didático",
                    "inicio": "2024-01-01",
                    "fim": "2024-06-01",
                    "observacoes": "Registro sintético; não representa sanção real.",
                }
            ],
        },
        ensure_ascii=False,
        indent=2,
    )
)
(root / "documents.json").write_text(
    json.dumps(
        [
            {
                "id": "SYN-NORMA-1",
                "text": "A CEAP é uma cota de despesas parlamentares. A apuração exige documento, período e categoria.",
                "source": "Norma SINTÉTICA para testes, sem validade normativa",
                "version": "demo-v1",
            },
            {
                "id": "SYN-METODO-1",
                "text": "Ausência de dados não é gasto zero. Participação na CEAP não é faturamento empresarial. Cadastro atual não prova o quadro societário no passado.",
                "source": "Metodologia demonstrativa do projeto",
                "version": "demo-v1",
            },
        ],
        ensure_ascii=False,
        indent=2,
    )
)
