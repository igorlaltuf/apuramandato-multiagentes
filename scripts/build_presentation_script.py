"""Roteiro de fala em bullets, gerado em Markdown e HTML sem consultar modelos."""

import json
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "entregaveis/guia-didatico"
PROOF = json.loads((ROOT / "entregaveis/achados-e-mapa-interativo/validacao.json").read_text())
TESTS = sum(int(s.attrib["tests"]) for s in ET.parse(ROOT / "entregaveis/testes.xml").findall(".//testsuite"))

STEPS = [
    {
        "title": "Apresente o problema e o objetivo",
        "say": [
            "Meu projeto se chama ApuraMandato — Mapa de Fornecedores da Câmara.",
            "Ele ajuda a investigar fornecedores pagos pela cota parlamentar, reunindo gastos, cadastro empresarial e registros públicos em uma apuração com fontes.",
            "O resultado é um mapa de relações e um dossiê que uma pessoa pode revisar.",
        ],
        "show": ["Abra o Streamlit e mostre a caixa de pergunta."],
        "concepts": ["Domínio", "Objetivo comum dos agentes"],
    },
    {
        "title": "Faça uma pergunta e explique o recorte",
        "say": [
            "Vou perguntar: Os cinco maiores fornecedores da Tabata Amaral em 2025 têm dívida com a União?",
            "O sistema identifica o parlamentar no catálogo e organiza o período, a quantidade de fornecedores e as fontes pedidas.",
            "Se o nome for ambíguo ou o recorte entrar em conflito, ele pede esclarecimento.",
        ],
        "show": [
            "Para mostrar a execução, envie a pergunta e acompanhe a atividade dos especialistas.",
            "Para ensaiar com dados sintéticos, use devbox run demo e identifique o modo de demonstração. No exemplo real salvo, abra Histórico de pesquisas anteriores → Abrir resultado.",
        ],
        "concepts": ["Router", "Escopo estruturado", "Guardrails"],
    },
    {
        "title": "Explique quem coordena a equipe",
        "say": [
            "O supervisor coordena especialistas com responsabilidades diferentes.",
            "Ele delega a tarefa, recebe o resultado e escolhe a próxima etapa elegível. As dependências impedem pular etapas obrigatórias.",
            "O LangGraph mantém o estado: pedido, recorte, resultados, evidências e pareceres. Multiagente não exige que todos trabalhem ao mesmo tempo.",
        ],
        "show": ["Mostre o especialista ativo durante a busca e a pipeline no Histórico da busca."],
        "concepts": ["Supervisor", "Delegação hierárquica", "StateGraph", "Estado compartilhado"],
    },
    {
        "title": "Mostre o que o analista encontrou",
        "say": [
            "O analista consulta os pagamentos CEAP, calcula o ranking e identifica valores e categorias de despesa.",
            "Os cálculos são executados por ferramentas e código, em centavos. O modelo escolhe ações dentro das ferramentas disponíveis.",
            "No exemplo salvo: " + PROOF["summary"][0],
        ],
        "show": ["Abra Achados dos agentes → Analista e a tabela Valores por fornecedor."],
        "concepts": ["Especialização", "ReAct", "Uso de ferramentas", "Cálculo determinístico"],
    },
    {
        "title": "Explique a pesquisa e o uso de fontes",
        "say": [
            "O pesquisador usa os CNPJs para consultar cadastro e sócios, CEIS/CNEP, Ibama, ICMBio e dívida ativa da União.",
            "Também recupera referências normativas no Supabase/PGVector. Essa recuperação de trechos é o RAG.",
            "Cada retorno preserva fonte, referência, cobertura e evidência. As datas da base podem ser diferentes do ano do pagamento.",
        ],
        "show": [
            "Mostre os achados do Pesquisador e abra Bases consultadas por fornecedor para ver as referências."
        ],
        "concepts": ["RAG", "Proveniência", "Identificação por CNPJ", "Evidências"],
    },
    {
        "title": "Mostre como o editor organiza a apuração",
        "say": [
            "O editor reúne pagamentos, cadastros e registros em um dossiê, com ressalvas e perguntas para aprofundamento.",
            "As relações factuais são montadas pelo código a partir das evidências. O modelo ajuda a elaborar as perguntas editoriais.",
            "Os contratos estruturados definem o formato dos resultados trocados entre os agentes.",
        ],
        "show": ["Mostre os achados do Editor e abra Perfil, ressalvas e perguntas."],
        "concepts": ["Composição", "Contratos Pydantic", "Comunicação estruturada"],
    },
    {
        "title": "Explique a auditoria e o ciclo de correção",
        "say": [
            "O auditor faz uma checagem estrutural de números, recorte e relações, e uma avaliação semântica por modelo.",
            "Ele verifica se o dossiê responde ao pedido e se as afirmações e perguntas têm suporte nas evidências.",
            "Quando encontra uma falha corrigível, pode devolver o dossiê ao editor. Existem limites de rodadas e encaminhamento para revisão humana.",
        ],
        "show": [
            "Abra Auditoria e consenso de prioridade e identifique os pareceres estrutural e semântico.",
            "Para demonstrar um erro já diagnosticado, use o INC-008: o pedido citava Tabata, mas o filtro não havia sido aplicado; o resolvedor e o veto determinístico foram corrigidos e o caso foi reexecutado.",
        ],
        "concepts": ["Auditor de fidelidade", "LLM-as-a-judge", "Reflexão", "Ciclos de correção"],
    },
    {
        "title": "Explique Blackboard e consenso",
        "say": [
            "Além do estado do fluxo, a V3 usa um Blackboard: um quadro de fatos e lacunas que orienta quais informações precisam ser complementadas.",
            "Na etapa de consenso, analista, pesquisador e editor avaliam a prioridade de aprofundamento de zero a quatro.",
            "A política pode abrir novas rodadas quando há divergência. Os pesos são escolhas de design; a nota mede prioridade de apuração.",
            "No exemplo salvo, os agentes chegaram a uma prioridade de 3,0/4.",
        ],
        "show": ["Mostre o resultado do Consenso de prioridade e seus votos registrados."],
        "concepts": ["Blackboard", "Lacunas", "Consenso ponderado", "Debate entre agentes"],
    },
    {
        "title": "Mostre a revisão humana e a persistência",
        "say": [
            "O grafo pausa para que uma pessoa aprove, rejeite ou edite o dossiê.",
            "A decisão fica vinculada à versão do conteúdo por hash. Uma edição precisa passar pela revisão correspondente.",
            "Os checkpoints permitem retomar a execução. Neste exemplo, as revisões automáticas passaram e a revisão humana desta versão está pendente.",
        ],
        "show": [
            "Abra Revisão editorial humana e mostre as opções e o estado atual, sem precisar registrar uma decisão para explicar.",
            "Se quiser mostrar uma aprovação já exercitada, abra separadamente a evidência do dossiê principal em entregaveis/piloto-auditor-acionavel/revisao-humana.json.",
        ],
        "concepts": ["Human-in-the-loop", "Checkpoint", "Retomada", "Governança por versão"],
    },
    {
        "title": "Navegue no mapa e explique o exemplo",
        "say": [
            "Há dois grafos: o de execução organiza o trabalho; este mapa de relações mostra os dados encontrados.",
            "No exemplo, existem cinco CNPJs. Dois têm o nome Ashlley e aparecem em um cartão visual com duas setas de pagamento, preservando os CNPJs e as raízes separadamente.",
            "O CNPJ 32.731.094/0001-65 tem cinco inscrições PGFN na referência de 30/09/2026. Essa informação não determina irregularidade dos pagamentos de 2025.",
            "Os sócios aparecem à direita, como Sócio/administrador no cadastro consultado. O cadastro consultado não é um histórico societário.",
        ],
        "show": [
            "Arraste o mapa, use + e −, pressione Ajustar e abra uma ligação em Explorar ligações e evidências."
        ],
        "concepts": ["Grafo de relações", "Identidade", "Rastreabilidade", "Escopo temporal"],
    },
    {
        "title": "Mostre o resumo, a avaliação e a reprodução",
        "say": [
            "Os achados por agente mostram resultados positivos; a cobertura completa das fontes continua disponível nos detalhes.",
            "O Resumo consolida os resultados e informa a situação da revisão. O histórico reabre a pesquisa salva sem executar novamente os agentes.",
            f"A suíte atual registra {TESTS} testes. A avaliação também observa resposta, protocolo de cada passo e trajetória de delegações, com traces no LangSmith.",
            "O Devbox fornece Python, uv e Graphviz. A instalação limpa e o Streamlit foram verificados localmente; o serviço LangServe local tem evidências de HTTP, autenticação, streaming e reinício.",
        ],
        "show": [
            "Mostre o Resumo e o botão Histórico de pesquisas anteriores.",
            "Abra um trace com etapas e ferramentas ou uma evidência arquivada. Mostre devbox.json e os comandos devbox run setup e devbox run app.",
        ],
        "concepts": [
            "Observabilidade",
            "Avaliação em múltiplas granularidades",
            "Reprodução",
            "Serving local",
        ],
    },
    {
        "title": "Compare com o Apura Cota e feche a apresentação",
        "say": [
            "O Apura Cota já usa ferramentas, recuperação de referências e verificações, com uma conversa mais flexível para perguntas avulsas.",
            "A evolução multiagente organiza uma cadeia explícita de especialistas, amplia o cruzamento deste fluxo com fontes ambientais e PGFN e acrescenta controle editorial por versão.",
            "O ganho principal é estrutura e rastreabilidade da apuração. Os experimentos realizados têm amostra limitada e não demonstram superioridade universal de qualidade ou velocidade.",
            "O projeto entrega uma apuração com fontes, relações verificáveis e decisões que podem ser revisadas por uma pessoa.",
        ],
        "show": ["Finalize com o mapa e o repositório público, onde estão código, relatório e evidências."],
        "concepts": ["Evolução arquitetural", "Limites da avaliação", "Responsabilidade editorial"],
    },
]


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    markdown = [
        "# ApuraMandato — roteiro para explicar o projeto",
        "Roteiro de fala em bullets · 12 passos · cerca de 10–12 minutos, ajustando o tempo da demonstração.",
        "Use os bullets de **Fale** como apoio para sua narração. Em **Mostre**, siga as ações na interface. Os conceitos aparecem no ponto em que são usados.",
        "- Aplicação: http://localhost:8501/\n- Demonstração sintética: `devbox run demo`\n- Configuração existente: `devbox run app`\n- Repositório: https://github.com/igorlaltuf/apuramandato-multiagentes",
    ]
    cards = []
    for number, step in enumerate(STEPS, 1):
        markdown.extend(
            [
                f"## {number}. {step['title']}",
                "**Fale**",
                "\n".join("- " + s for s in step["say"]),
                "**Mostre**",
                "\n".join("- " + s for s in step["show"]),
                "**Conceitos:** " + ", ".join(step["concepts"]) + ".",
            ]
        )
        spoken = "".join(f"<li>{escape(s)}</li>" for s in step["say"])
        shown = "".join(f"<li>{escape(s)}</li>" for s in step["show"])
        tags = "".join(f"<span>{escape(s)}</span>" for s in step["concepts"])
        cards.append(
            f'<article class="step" id="passo-{number}"><div class="step-title"><b>{number:02d}</b>'
            f'<h2>{escape(step["title"])}</h2></div><h3>Fale</h3><ul class="say">{spoken}</ul>'
            f'<h3>Mostre</h3><ul class="show">{shown}</ul><div class="tags">{tags}</div></article>'
        )
    markdown.append(
        "Baseado no código e nas evidências arquivadas do projeto. Roteiro elaborado com auxílio de OpenAI ChatGPT/Codex; não executa novas consultas ou modelos."
    )
    (ROOT / "docs/roteiro-apresentacao-bullets.md").write_text("\n\n".join(markdown) + "\n")
    template = (ROOT / "scripts/templates/presentation_script.html").read_text()
    (OUT / "roteiro-apresentacao.html").write_text(template.replace("<!-- STEPS -->", "\n".join(cards)))
    print({"steps": len(STEPS), "tests_recorded": TESTS, "html": str(OUT / "roteiro-apresentacao.html")})


if __name__ == "__main__":
    build()
