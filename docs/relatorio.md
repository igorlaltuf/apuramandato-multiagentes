# ApuraMandato — Mapa de Fornecedores da Câmara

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

Testes automatizados registrados: 151, com 0 falhas/erros no arquivo JUnit atual. A avaliação dummy tem 30 casos. Resposta: 100%; contratos de delegação/retorno e recorte por passo: 100%; dependências da trajetória e etapas obrigatórias: 100%. Os denominadores e critérios constam no JSON; essas métricas não medem qualidade de LLM real.

A avaliação real executou 6 recortes de desenvolvimento no LangSmith, com 0 erros de execução. Resposta numérica: 100%; contratos por passo: 100%; dependências de trajetória: 100%. A referência foi calculada com Decimal sobre as linhas originais persistidas, sem reutilizar analyze() ou SUM SQL; não é auditoria independente da importação ou da veracidade da fonte. O resultado semântico é de um juiz ainda sem calibração humana. Experimento: mapa-online-12008234; evidência em entregaveis/avaliacao-online-auditor-final/result.json.

Quatro casos novos foram congelados antes dos benchmarks. Na primeira avaliação e na repetição após correções, houve 0 erros de execução e 100% de acerto numérico/contratual, 100% por passo e 100% de dependências de trajetória. O juiz não calibrado retornou PASS nos quatro. Não há rótulos humanos para esses casos. As primeiras execuções foram preservadas; a repetição não é apresentada como novo teste intocado. Evidência atual: entregaveis/avaliacao-holdout-politica-final/result.json.

O auditor exige falhas acionáveis com trecho e referência, separadas de observações informativas. GPT-4.1 foi escolhido para esse papel após acertar os quatro controles técnicos congelados de desenvolvimento (um caso adequado e três injeções de falhas); os demais agentes permanecem em GPT-4o-mini. As tentativas anteriores foram preservadas. Isso não constitui calibração humana nem estimativa de precisão geral. O dossiê principal passou na verificação determinística, no auditor semântico e no consenso, e sua versão final recebeu aprovação explícita do usuário, aplicada pelo runtime. Evidências em entregaveis/piloto-auditor-acionavel/.

Comparações online, quatro casos por variante: react: 4/4 conforme contrato/referência, média de 13.39s, 15144 tokens de entrada e 2793 de saída. plan_execute: 4/4 conforme contrato/referência, média de 22.43s, 72000 tokens de entrada e 5887 de saída. langgraph: 4/4 conforme contrato/referência, média de 4.59s, 2280 tokens de entrada e 1103 de saída. openai_agents_sdk: 3/4 conforme contrato/referência, média de 4.21s, 2012 tokens de entrada e 363 de saída. v2: 4/4 conforme contrato/referência, média de 44.95s, 154627 tokens de entrada e 11849 de saída. v3: 4/4 conforme contrato/referência, média de 42.99s, 156358 tokens de entrada e 11767 de saída. São fatias diferentes: pesquisa delegada, análise/pesquisa e fluxo completo. Cada par recebe a mesma coleta real congelada, por hash; a latência exclui o preparo das fontes. A média do SDK inclui uma falha H03 por encerrar sem consultar fontes. ReAct foi mais econômico em tokens nesta fatia, sem ganho numérico do planejamento. V2 e V3 tiveram o mesmo acerto; não há evidência de superioridade geral. Tokens são observados, sem preço monetário inventado. Uma execução por caso não estima significância. Resultados, erros e traces em docs/comparacoes.md e entregaveis/comparacao-online-*/.

A V0 foi reexecutada a partir do snapshot de 106 arquivos com hash validado e módulos originais preservados, usando o Python do projeto anterior. Nenhum dos quatro pedidos compostos foi concluído: o middleware pediu seleção prévia de CNPJs. Isso mede limitação da entrada/orquestração desses pedidos, não erro de cálculo da V0 após interação guiada. RAG/memória opcionais ficaram desligados. Trajetórias e chamadas reais ao juiz estão em entregaveis/comparacao-online-v0/.

Seis notebooks foram executados. A2A foi testado por HTTP em descoberta, conclusão, input_required/continuação e erro de recorte. As tarefas são persistidas em SQLite pelo SDK; a continuação do mesmo ID após reiniciar o processo foi verificada. O Agent Server de desenvolvimento foi exercitado por HTTP com assistant, thread, run e pausa humana. A reprodução em novo diretório/venv está registrada separadamente; o relatório não chama esse servidor local de deployment de produção.

LangServe foi executado como serviço local Uvicorn/systemd de um operador, sem assinatura de hospedagem. Foram verificados HTTP real, autenticação Bearer, schemas, progresso SSE dos especialistas, veredito determinístico PASS e editorial PASS, checkpoint humano e preservação do hash após reiniciar o processo. O dossiê anterior aprovado permaneceu intacto; nenhum novo dossiê foi aprovado automaticamente. O trace remoto foi consultado e verificado no LangSmith. Evidência: entregaveis/langserve-local/result.json e deployment/local-serving.md. Isso comprova serving local e preparo reproduzível, sem alegação de operação em produção externa.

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
