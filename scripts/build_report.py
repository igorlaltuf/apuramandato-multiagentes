"""Relatório de evidências atuais, sem apresentar pendências como trabalho concluído."""

import json
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

root = Path(__file__).resolve().parents[1]
eval = json.loads((root / "entregaveis/avaliacao-dummy.json").read_text())
xml = ET.parse(root / "entregaveis/testes.xml")
suites = xml.findall(".//testsuite")
tests = sum(int(s.attrib.get("tests", 0)) for s in suites)
failures = sum(int(s.attrib.get("failures", 0)) + int(s.attrib.get("errors", 0)) for s in suites)
record = json.loads((root / "entregaveis/piloto-dominio/result.json").read_text())
online_file = root / "entregaveis/avaliacao-online-auditor-final/result.json"
online = json.loads(online_file.read_text()) if online_file.exists() else None
online_text = (
    f"A avaliação real executou {online['cases']} recortes de desenvolvimento no LangSmith, "
    f"com {online['execution_errors']} erros de execução. Resposta numérica: "
    f"{online['scores']['response_contract']['mean']:.0%}; contratos por passo: "
    f"{online['scores']['step_protocol']['mean']:.0%}; dependências de trajetória: "
    f"{online['scores']['trajectory_dependencies']['mean']:.0%}. A referência foi calculada com Decimal "
    "sobre as linhas originais persistidas, sem reutilizar analyze() ou SUM SQL; não é auditoria independente "
    "da importação ou da veracidade da fonte. O resultado semântico é de um juiz ainda sem calibração humana. "
    f"Experimento: {online['experiment']}; evidência em {online_file.relative_to(root)}."
    if online
    else "A avaliação real mais recente ainda não foi incorporada a este relatório."
)
holdout_path = root / "entregaveis/avaliacao-holdout-politica-final/result.json"
if not holdout_path.exists():
    holdout_path = root / "entregaveis/avaliacao-holdout-pos-correcao/result.json"
holdout = json.loads(holdout_path.read_text())
holdout_text = (
    f"Quatro casos novos foram congelados antes dos benchmarks. Na primeira avaliação e na repetição "
    f"após correções, houve {holdout['execution_errors']} erros de execução e "
    f"{holdout['scores']['response_contract']['mean']:.0%} de acerto numérico/contratual, "
    f"{holdout['scores']['step_protocol']['mean']:.0%} por passo e "
    f"{holdout['scores']['trajectory_dependencies']['mean']:.0%} de dependências de trajetória. "
    "O juiz não calibrado retornou PASS nos quatro. Não há rótulos humanos para esses casos. "
    "As primeiras execuções foram preservadas; a repetição não é apresentada como novo teste intocado. "
    f"Evidência atual: {holdout_path.relative_to(root)}."
)
comparison_lines = []
for suite in ["reasoning", "frameworks", "versions"]:
    result = json.loads((root / f"entregaveis/comparacao-online-{suite}/result.json").read_text())
    for variant, value in result["variants"].items():
        comparison_lines.append(
            f"{variant}: {value['contract_passed']}/{value['executions']} conforme contrato/referência, "
            f"média de {value['mean_seconds']:.2f}s, {value['input_tokens']} tokens de entrada e "
            f"{value['output_tokens']} de saída."
        )
comparison_text = " ".join(comparison_lines)
serving_file = root / "entregaveis/langserve-local/result.json"
serving = json.loads(serving_file.read_text())
serving_text = (
    "LangServe foi executado como serviço local Uvicorn/systemd de um operador, sem assinatura de hospedagem. "
    "Foram verificados HTTP real, autenticação Bearer, schemas, progresso SSE dos especialistas, "
    f"veredito determinístico {serving['verdict']['outcome']} e editorial "
    f"{serving['semantic_verdict']['outcome']}, checkpoint humano e preservação do hash após reiniciar "
    "o processo. O dossiê anterior aprovado permaneceu intacto; nenhum novo dossiê foi aprovado "
    "automaticamente. O trace remoto foi consultado e verificado no LangSmith. "
    "Evidência: entregaveis/langserve-local/result.json e deployment/local-serving.md. "
    "Isso comprova serving local e preparo reproduzível, sem alegação de operação em produção externa."
)
report = f"""# ApuraMandato — Mapa de Fornecedores da Câmara

Relatório técnico de implementação e avaliação.

## Problema e domínio

Investigar fornecedores pagos pela CEAP de deputados federais, relacionando pagamentos, estabelecimentos e informações cadastrais verificáveis. A solução evolui o agente único ApuraMandato e conserva seu domínio. O produto entrega mapa, tabelas e perfil com fontes; não conclui culpa nem regularidade.

## Implementação e decisões da disciplina

Aulas 1–2: StateGraph, persistência SQLite e ferramentas ReAct explícitas. Plan-and-Execute separa plano, execução e replanejamento. Aulas 3–5: supervisor, especialistas, envelopes, A2A, revisão humana, fila e guardrails. Aula 6: serving, instrumentação e avaliação. Aulas 7–8: Blackboard ativo, consenso ponderado, auditor de fidelidade, AgentTool e componente em dois frameworks.

O supervisor limita as delegações às dependências elegíveis. Os cálculos e o mapa são determinísticos; a LLM não cria ligações nem faz contas livremente. Na V3, falhas previstas são tratadas nas fronteiras dos especialistas com retornos estruturados. Chamadas estruturadas permitem uma correção de schema com feedback, duas tentativas no máximo e spans próprios; os testes dessa recuperação usam respostas simuladas. Os detalhes de arquitetura, protocolo, riscos e padrões estão nos documentos anexos do repositório.

## Interface e reprodução

O Streamlit oferece uma caixa de pergunta, acompanhamento do especialista ativo, mapa com arraste e zoom na própria página, achados positivos por agente, histórico da execução e resumo com a situação da revisão. Fornecedores de mesmo nome podem compartilhar um cartão visual, mas seus CNPJs, pagamentos e registros permanecem distintos; as raízes ficam no cartão e os sócios à direita. O histórico de pesquisas reabre resultados pelo identificador do pedido, sem executar os agentes novamente. As datas de referência e os detalhes de cobertura continuam disponíveis por fornecedor.

Devbox fornece Python 3.12, uv e Graphviz, com ferramentas e dependências fixadas em devbox.lock e uv.lock. O modo de demonstração funciona com dados sintéticos e sem credenciais. A validação em cópia limpa exercita instalação, testes, lint e HTTP do Streamlit; evidência em entregaveis/devbox-validacao.json. Testes de interface e navegador cobrem navegação no mapa, achados, resumo e reabertura de pesquisas, com registros em entregaveis/achados-e-mapa-interativo/ e entregaveis/historico-pesquisas/.

## Dados e proveniência

Fixture inteiramente sintética para avaliação sem chaves. O piloto real reaproveita 173.961 registros de 2024 e 209.081 de 2025 do projeto anterior, por hash e manifesto. Foram enriquecidos cinco fornecedores com cadastro/QSA, CEIS/CNEP de 13/11/2026, normas CEAP recuperadas no Supabase e consultas Ibama, ICMBio e PGFN. A PGFN usa SIDA e previdenciário de setembro de 2026, extraídos para os 32.083 CNPJs válidos da CEAP local; não inclui FGTS. O ICMBio usa XLSX oficial e o Ibama a camada Pamgia por CNPJ, com limitações de cobertura expressas. A base documental contém 28 trechos do snapshot normativo de 07/11/2026. Datas, fontes, indisponibilidades e registros são apresentados por fornecedor.

Cada relação aponta para evidências com fonte, recorte, tempo e snapshot. Pessoas homônimas com documento mascarado permanecem ocorrências cadastrais separadas. Cadastro atual não prova o quadro societário no passado. Totais preservam estornos e valores de pessoa física no denominador quando pertinentes.

## Resultados verificados

Testes automatizados registrados: {tests}, com {failures} falhas/erros no arquivo JUnit atual. A avaliação dummy tem {eval["cases"]} casos. Resposta: {eval["scores"]["response"]:.0%}; contratos de delegação/retorno e recorte por passo: {eval["scores"]["step"]:.0%}; dependências da trajetória e etapas obrigatórias: {eval["scores"]["trajectory"]:.0%}. Os denominadores e critérios constam no JSON; essas métricas não medem qualidade de LLM real.

{online_text}

{holdout_text}

O auditor exige falhas acionáveis com trecho e referência, separadas de observações informativas. GPT-4.1 foi escolhido para esse papel após acertar os quatro controles técnicos congelados de desenvolvimento (um caso adequado e três injeções de falhas); os demais agentes permanecem em GPT-4o-mini. As tentativas anteriores foram preservadas. Isso não constitui calibração humana nem estimativa de precisão geral. O dossiê principal passou na verificação determinística, no auditor semântico e no consenso, e sua versão final recebeu aprovação explícita do usuário, aplicada pelo runtime. Evidências em entregaveis/piloto-auditor-acionavel/.

Comparações online, quatro casos por variante: {comparison_text} São fatias diferentes: pesquisa delegada, análise/pesquisa e fluxo completo. Cada par recebe a mesma coleta real congelada, por hash; a latência exclui o preparo das fontes. A média do SDK inclui uma falha H03 por encerrar sem consultar fontes. ReAct foi mais econômico em tokens nesta fatia, sem ganho numérico do planejamento. V2 e V3 tiveram o mesmo acerto; não há evidência de superioridade geral. Tokens são observados, sem preço monetário inventado. Uma execução por caso não estima significância. Resultados, erros e traces em docs/comparacoes.md e entregaveis/comparacao-online-*/.

A V0 foi reexecutada a partir do snapshot de 106 arquivos com hash validado e módulos originais preservados, usando o Python do projeto anterior. Nenhum dos quatro pedidos compostos foi concluído: o middleware pediu seleção prévia de CNPJs. Isso mede limitação da entrada/orquestração desses pedidos, não erro de cálculo da V0 após interação guiada. RAG/memória opcionais ficaram desligados. Trajetórias e chamadas reais ao juiz estão em entregaveis/comparacao-online-v0/.

Seis notebooks foram executados. A2A foi testado por HTTP em descoberta, conclusão, input_required/continuação e erro de recorte. As tarefas são persistidas em SQLite pelo SDK; a continuação do mesmo ID após reiniciar o processo foi verificada. O Agent Server de desenvolvimento foi exercitado por HTTP com assistant, thread, run e pausa humana. A reprodução em novo diretório/venv está registrada separadamente; o relatório não chama esse servidor local de deployment de produção.

{serving_text}

## Verificação cruzada e erros diagnosticados

Uma injeção controlada acrescentou um centavo ao primeiro rascunho. O auditor rejeitou e a coordenação produziu a versão correta antes de permitir a revisão humana. Esse teste é rotulado como controlado, não como erro espontâneo de LLM.

Dois erros reais locais foram encontrados durante desenvolvimento: resultado vazio causava loop do supervisor, e ideDocumento repetido fazia a importação rejeitar eventos distintos. Ambos foram corrigidos e cobertos por regressão. Os incidentes foram exercitados em ambiente local, conforme os registros de validação.

Também foram diagnosticados, por execuções e traces reais, schema editorial incompatível, projeção incompleta para o auditor, bloqueio SQLite durante carga longa e uso de uma ressalva informativa como impedimento editorial. Os incidentes INC-003 a INC-006 preservam causas, mudanças e validações. São incidentes locais com serviços reais; não foram classificados como produção.

INC-007: as justificativas de consenso interpretaram centavos como reais. A projeção passou a formatar BRL e proporções antes da chamada, com regressões para moeda, estorno e cobertura. O conteúdo do dossiê aprovado não mudou. A regra de debate também passou a considerar a fronteira entre prioridade moderada (2) e alta (3), além da amplitude maior que 1. No caso real D01, os votos independentes [2,3,2] levaram a segunda rodada [3,3,3]. Os argumentos e pesos iguais/de design foram preservados, sem forçar notas ou fabricar discordância. Essa política é decisão de design, não calibração humana. Evidência: entregaveis/debate-real-politica-final/result.json. Os benchmarks anteriores continuam identificados como anteriores às correções.

## Governança e riscos

INC-008: uma pergunta livre sobre os cinco maiores fornecedores da Tabata rodou sem filtro de deputado e pesquisou só três empresas, recebendo falso PASS. A falha foi corrigida com resolução de nomes no catálogo CEAP, esclarecimento de conflitos/ambiguidades, alinhamento da quantidade pesquisada e veto determinístico por incompatibilidade do pedido ou cobertura. Aprovação revalida o contrato e novos pedidos limpam o estado de trabalho anterior. A mesma pergunta, com a entrada original sem ID e pesquisa 3, foi reexecutada: resolveu Tabata 204534, consultou cinco empresas e gerou cinco respostas PGFN limitadas à referência 30/09/2026. Auditorias e protocolo passaram; permanece em revisão humana. A execução incorreta foi preservada em diagnostico-ultima-execucao/, e a reexecução está em correcao-inc008/, ambas com traces reais. Regressões adicionais passaram; não se alega compreensão irrestrita de linguagem natural ou produção externa.

Leitura restrita, validação de identidade e recorte, minimização de PII e auditoria antecedem a revisão humana por hash. A decisão fica associada a revisor, versão e horário. Uma mensagem normal não equivale a autorização; mensagens sobrepostas usam fila. A análise escrita trata autonomia, potencial de decepção e responsabilidade do desenvolvedor, operador e editor.

A revisão humana real do dossiê principal foi concluída com a resposta explícita “Aprovo esta versão final do dossiê”, vinculada ao hash e registrada em revisao-humana.json. Aprovações automatizadas de testes não são contadas como intervenção humana. Os casos de avaliação não receberam aprovações humanas inventadas.

## Limitações e escopo de validação

Modelo, embeddings, Supabase e LangSmith foram exercitados em execuções reais. O Supabase contém 28 trechos com embeddings de 1536 dimensões, RLS e função restrita ao backend; não comprova relevância ou vigência histórica. O usuário instruiu considerar aprovados os pareceres; essa declaração global foi preservada em entregaveis/revisao-humana/declaracao-usuario.json. Não foram inventadas notas individuais ou métricas de calibração. A calibração quantitativa continua uma validação adicional, não um requisito extra imposto pelo enunciado. O formulário permanece como recurso opcional, com seis textos reais e três mutações controladas do mesmo texto, cuja dependência é declarada.

O enunciado aceita sistema implantado ou pronto para implantação, usando LangServe ou LangGraph Platform; não exige assinatura Plus ou URL pública. A execução local LangServe é a opção ativa. O preflight cloud anterior e os manifests Kubernetes permanecem como alternativa, sem build de imagem ou implantação em cluster alegados. LangServe está descontinuado no upstream e foi limitado a esta fatia acadêmica explícita, com versões congeladas e testes da combinação FastAPI/SSE utilizada. Não se ativou serviço pago nem se fabricou incidente.

A carga de sanções foi reaproveitada com fonte e referência declaradas, restrita a documentos empresariais válidos; sua atualização futura exige nova carga. O worker local varre filas e recupera pedidos de processos mortos sem ultrapassar revisões humanas ou tomar execuções vivas. Ainda falta recuperação automática de tarefas A2A interrompidas em execução e validação operacional em produção. Os calibradores do juiz e dos pesos exigem rótulos humanos separados dos casos de teste e rejeitam artefatos sintéticos em produção; a coleta de múltiplos pareceres permanece pendente. Essas verificações não substituem entrevistas ou contraditório jornalístico.

## Fontes e uso de IA

Enunciado e 29 rubricas fornecidos pelo aluno; notebooks e transcrições de Gabriel Caldas, aulas 1–8; código e documentação anteriores do ApuraMandato. Documentação oficial de LangGraph, LangSmith, A2A e OpenAI Agents SDK, citada nos documentos técnicos. Implementação e documentação elaboradas com auxílio de OpenAI ChatGPT/Codex. Nenhuma avaliação online, aprovação humana ou evidência de produção foi fabricada. Referências detalhadas: docs/referencias.md, https://docs.langchain.com/oss/python/langgraph/overview, https://docs.langchain.com/langsmith/evaluation, https://a2a-protocol.org/latest/ e https://openai.github.io/openai-agents-python/agents/.
"""
(root / "docs/relatorio.md").write_text(report)
font = Path("/usr/share/fonts/TTF/DejaVuSans.ttf")
if not font.exists():
    candidates = list(Path("/usr/share/fonts").rglob("DejaVuSans.ttf"))
    font = candidates[0] if candidates else None
styles = getSampleStyleSheet()
if font:
    pdfmetrics.registerFont(TTFont("Report", str(font)))
    for style in styles.byName.values():
        style.fontName = "Report"
styles["BodyText"].fontSize = 9
styles["BodyText"].leading = 13
styles["Heading2"].keepWithNext = True
styles["Title"].keepWithNext = True
story = []
for block in report.strip().split("\n\n"):
    if block.startswith("# "):
        style = styles["Title"]
        text = block[2:]
    elif block.startswith("## "):
        style = styles["Heading2"]
        text = block[3:]
    else:
        style = styles["BodyText"]
        text = block
    spacer = Spacer(1, 9)
    if block.startswith(("# ", "## ")):
        spacer.keepWithNext = True
    story.extend([Paragraph(escape(text).replace("\n", "<br/>"), style), spacer])
pdf = root / "entregaveis/igor_laltuf_ai-agents_langgraph-multiagent.pdf"
SimpleDocTemplate(
    str(pdf),
    rightMargin=42,
    leftMargin=42,
    topMargin=42,
    bottomMargin=42,
    title="ApuraMandato — Mapa de Fornecedores da Câmara",
    author="Igor Laltuf",
).build(story)
print({"pdf": str(pdf.relative_to(root)), "status": "report_generated", "tests": tests})
