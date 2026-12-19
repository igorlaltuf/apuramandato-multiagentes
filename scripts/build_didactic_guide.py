"""Gera um guia didático autônomo usando evidências reais já arquivadas."""

import json
import shutil
import xml.etree.ElementTree as ET
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]

STEPS = [
    {
        "name": "Seu pedido",
        "kicker": "Definir o recorte",
        "title": "Transformar uma pergunta em uma tarefa clara.",
        "summary": "A pergunta orienta a investigação, mas o filtro executado também precisa corresponder a ela.",
        "input": "Pessoa/deputado, período, categoria opcional e quantidade de fornecedores.",
        "action": "Definir o escopo estruturado: por exemplo, Tabata 204534, 2024–2025, ranking 5 e pesquisa 5.",
        "output": "Um pedido identificado dentro de uma conversa. Nome inequívoco é resolvido no catálogo; ambiguidade e conflito com o filtro pedem confirmação.",
    },
    {
        "name": "Supervisor",
        "kicker": "Coordenar",
        "title": "Escolher quem trabalha em seguida.",
        "summary": "O supervisor administra as dependências e recebe os resultados dos especialistas.",
        "input": "Pedido, recorte, fatos já obtidos e tarefas pendentes.",
        "action": "Delegar análise antes da pesquisa; depois edição, auditoria, consenso e revisão humana.",
        "output": "Uma tarefa com destinatário, escopo e referências. Ele não substitui o cálculo nem o juízo humano.",
    },
    {
        "name": "Analista",
        "kicker": "Calcular",
        "title": "Encontrar e medir os pagamentos.",
        "summary": "O agente chama uma ferramenta. O código consulta a CEAP e calcula o ranking em centavos.",
        "input": "Recorte validado e pagamentos carregados.",
        "action": "Agrupar por fornecedor, ano e categoria; identificar pagamentos de outros deputados e denominadores.",
        "output": "Perfis e totais com evidência de consulta. Se o filtro estiver errado, os cálculos podem estar certos para a pergunta errada.",
    },
    {
        "name": "Pesquisador",
        "kicker": "Consultar",
        "title": "Cruzar os CNPJs com as fontes disponíveis.",
        "summary": "A pesquisa parte dos documentos empresariais selecionados pelo ranking, até o limite informado.",
        "input": "CNPJs do ranking e quantidade a enriquecer.",
        "action": "Consultar cadastro/QSA, CEIS/CNEP, normas, Ibama, ICMBio e PGFN; registrar cobertura e falhas.",
        "output": "Evidências de cada fonte, com data/referência e estados como com registros, sem registros, indisponível ou não consultado.",
    },
    {
        "name": "Editor",
        "kicker": "Organizar",
        "title": "Transformar dados em um dossiê legível.",
        "summary": "A composição dos fatos e das relações é determinada pelo código; o modelo ajuda nas perguntas de aprofundamento.",
        "input": "Pagamentos, evidências, resultados das fontes e eventuais críticas do auditor.",
        "action": "Organizar perfis, mapa, achados, ressalvas e perguntas abertas sem presumir culpa.",
        "output": "Um rascunho de dossiê com referências. O texto ainda precisa ser conferido.",
    },
    {
        "name": "Auditor",
        "kicker": "Conferir",
        "title": "Verificar o rascunho e pedir correções.",
        "summary": "Há uma checagem determinística e uma avaliação editorial independente por modelo.",
        "input": "Pedido original, candidato e fatos identificados pelas evidências.",
        "action": "Conferir números, escopo, suporte e linguagem; separar observações de falhas bloqueantes com trecho e ação proposta.",
        "output": "PASS, CORRECT ou HUMAN_REVIEW. Um falso PASS real motivou um novo veto determinístico para pedido, filtro e cobertura; o modelo sozinho também pode falhar.",
    },
    {
        "name": "Consenso",
        "kicker": "Priorizar",
        "title": "Discutir o que merece aprofundamento.",
        "summary": "Analista, pesquisador e editor avaliam prioridade de 0 a 4. As notas não determinam culpa ou veracidade.",
        "input": "Perfis fundamentados, valores formatados e evidências.",
        "action": "Votar primeiro de forma independente; debater divergências relevantes por até três rodadas.",
        "output": "Prioridade ponderada, justificativas e indicação de consenso ou falta dele. Os pesos são de design, não calibração humana comprovada.",
    },
    {
        "name": "Pessoa revisora",
        "kicker": "Decidir",
        "title": "Avaliar a versão exata do dossiê.",
        "summary": "A execução pode parar e ser retomada sem perder os fatos já registrados.",
        "input": "Dossiê, fontes, vereditos e identificador do conteúdo.",
        "action": "Aprovar, rejeitar ou editar. Uma edição volta à auditoria; uma decisão para outro hash é rejeitada.",
        "output": "Decisão registrada sobre aquela versão. Uma nova pergunta tem sua própria execução e não herda a aprovação anterior.",
    },
]


def money(cents):
    value = f"{Decimal(cents) / 100:,.2f}"
    return "R$ " + value.translate(str.maketrans({",": ".", ".": ","}))


def main():
    output = ROOT / "entregaveis/guia-didatico"
    output.mkdir(exist_ok=True)
    dossier = json.loads((ROOT / "entregaveis/piloto-auditor-acionavel/dossier.json").read_text())
    diagnosis = json.loads((ROOT / "entregaveis/diagnostico-ultima-execucao/result.json").read_text())
    correction = json.loads((ROOT / "entregaveis/correcao-inc008/result.json").read_text())
    tests = sum(
        int(s.attrib["tests"]) for s in ET.parse(ROOT / "entregaveis/testes.xml").findall(".//testsuite")
    )
    assert dossier["scope"]["deputy_id"] == 204534 and dossier["scope"]["enrich_limit"] == 5
    data = {
        "steps": STEPS,
        "tests": tests,
        "example": [
            {"name": p["name"], "amount": money(p["selected_deputy_cents"])} for p in dossier["profiles"]
        ],
        "built_at": datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y, %H:%M (São Paulo)"),
        "trace_url": diagnosis["trace_url"],
        "fixed_trace_url": correction["trace_url"],
    }
    template = (ROOT / "scripts/templates/project_guide.html").read_text()
    references = output / "referencias"
    references.mkdir(exist_ok=True)
    for relative, source, target in [
        (
            "../piloto-auditor-acionavel/dossier.md",
            "entregaveis/piloto-auditor-acionavel/dossier.md",
            "dossie-aprovado.md",
        ),
        (
            "../diagnostico-ultima-execucao/result.json",
            "entregaveis/diagnostico-ultima-execucao/result.json",
            "diagnostico-trace.json",
        ),
        ("../../docs/arquitetura.md", "docs/arquitetura.md", "arquitetura.md"),
        ("../../docs/fontes-pesquisador.md", "docs/fontes-pesquisador.md", "fontes-pesquisador.md"),
        ("../../deployment/local-serving.md", "deployment/local-serving.md", "serving-local.md"),
        ("../../docs/incidentes/INC-008.md", "docs/incidentes/INC-008.md", "incidente-ultimo-trace.md"),
        ("../correcao-inc008/dossier.md", "entregaveis/correcao-inc008/dossier.md", "dossie-corrigido.md"),
    ]:
        shutil.copy2(ROOT / source, references / target)
        template = template.replace(relative, "referencias/" + target)
    html = template.replace("__GUIDE_DATA__", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"))
    (output / "como-funciona-o-projeto.html").write_text(html)
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "title": "Como funciona o ApuraMandato",
                "built_at": data["built_at"],
                "real_payment_example": "entregaveis/piloto-auditor-acionavel/dossier.json",
                "latest_trace_diagnosis": "entregaveis/diagnostico-ultima-execucao/result.json",
                "steps": len(STEPS),
                "fictional_execution_claimed": False,
                "known_scope_failure_disclosed": True,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    print(
        {"html": str(output / "como-funciona-o-projeto.html"), "steps": len(STEPS), "tests_recorded": tests}
    )


if __name__ == "__main__":
    main()
