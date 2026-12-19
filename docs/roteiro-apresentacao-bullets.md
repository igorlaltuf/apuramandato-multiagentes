# ApuraMandato — roteiro para explicar o projeto

Roteiro de fala em bullets · 12 passos · cerca de 10–12 minutos, ajustando o tempo da demonstração.

Use os bullets de **Fale** como apoio para sua narração. Em **Mostre**, siga as ações na interface. Os conceitos aparecem no ponto em que são usados.

- Aplicação: http://localhost:8501/
- Demonstração sintética: `devbox run demo`
- Configuração existente: `devbox run app`
- Repositório: https://github.com/igorlaltuf/apuramandato-multiagentes

## 1. Apresente o problema e o objetivo

**Fale**

- Meu projeto se chama ApuraMandato — Mapa de Fornecedores da Câmara.
- Ele ajuda a investigar fornecedores pagos pela cota parlamentar, reunindo gastos, cadastro empresarial e registros públicos em uma apuração com fontes.
- O resultado é um mapa de relações e um dossiê que uma pessoa pode revisar.

**Mostre**

- Abra o Streamlit e mostre a caixa de pergunta.

**Conceitos:** Domínio, Objetivo comum dos agentes.

## 2. Faça uma pergunta e explique o recorte

**Fale**

- Vou perguntar: Os cinco maiores fornecedores da Tabata Amaral em 2025 têm dívida com a União?
- O sistema identifica o parlamentar no catálogo e organiza o período, a quantidade de fornecedores e as fontes pedidas.
- Se o nome for ambíguo ou o recorte entrar em conflito, ele pede esclarecimento.

**Mostre**

- Para mostrar a execução, envie a pergunta e acompanhe a atividade dos especialistas.
- Para ensaiar com dados sintéticos, use devbox run demo e identifique o modo de demonstração. No exemplo real salvo, abra Histórico de pesquisas anteriores → Abrir resultado.

**Conceitos:** Router, Escopo estruturado, Guardrails.

## 3. Explique quem coordena a equipe

**Fale**

- O supervisor coordena especialistas com responsabilidades diferentes.
- Ele delega a tarefa, recebe o resultado e escolhe a próxima etapa elegível. As dependências impedem pular etapas obrigatórias.
- O LangGraph mantém o estado: pedido, recorte, resultados, evidências e pareceres. Multiagente não exige que todos trabalhem ao mesmo tempo.

**Mostre**

- Mostre o especialista ativo durante a busca e a pipeline no Histórico da busca.

**Conceitos:** Supervisor, Delegação hierárquica, StateGraph, Estado compartilhado.

## 4. Mostre o que o analista encontrou

**Fale**

- O analista consulta os pagamentos CEAP, calcula o ranking e identifica valores e categorias de despesa.
- Os cálculos são executados por ferramentas e código, em centavos. O modelo escolhe ações dentro das ferramentas disponíveis.
- No exemplo salvo: Os 5 CNPJs mapeados receberam, juntos, R$ 311.161,45 de Tabata Amaral no recorte de 2025.

**Mostre**

- Abra Achados dos agentes → Analista e a tabela Valores por fornecedor.

**Conceitos:** Especialização, ReAct, Uso de ferramentas, Cálculo determinístico.

## 5. Explique a pesquisa e o uso de fontes

**Fale**

- O pesquisador usa os CNPJs para consultar cadastro e sócios, CEIS/CNEP, Ibama, ICMBio e dívida ativa da União.
- Também recupera referências normativas no Supabase/PGVector. Essa recuperação de trechos é o RAG.
- Cada retorno preserva fonte, referência, cobertura e evidência. As datas da base podem ser diferentes do ano do pagamento.

**Mostre**

- Mostre os achados do Pesquisador e abra Bases consultadas por fornecedor para ver as referências.

**Conceitos:** RAG, Proveniência, Identificação por CNPJ, Evidências.

## 6. Mostre como o editor organiza a apuração

**Fale**

- O editor reúne pagamentos, cadastros e registros em um dossiê, com ressalvas e perguntas para aprofundamento.
- As relações factuais são montadas pelo código a partir das evidências. O modelo ajuda a elaborar as perguntas editoriais.
- Os contratos estruturados definem o formato dos resultados trocados entre os agentes.

**Mostre**

- Mostre os achados do Editor e abra Perfil, ressalvas e perguntas.

**Conceitos:** Composição, Contratos Pydantic, Comunicação estruturada.

## 7. Explique a auditoria e o ciclo de correção

**Fale**

- O auditor faz uma checagem estrutural de números, recorte e relações, e uma avaliação semântica por modelo.
- Ele verifica se o dossiê responde ao pedido e se as afirmações e perguntas têm suporte nas evidências.
- Quando encontra uma falha corrigível, pode devolver o dossiê ao editor. Existem limites de rodadas e encaminhamento para revisão humana.

**Mostre**

- Abra Auditoria e consenso de prioridade e identifique os pareceres estrutural e semântico.
- Para demonstrar um erro já diagnosticado, use o INC-008: o pedido citava Tabata, mas o filtro não havia sido aplicado; o resolvedor e o veto determinístico foram corrigidos e o caso foi reexecutado.

**Conceitos:** Auditor de fidelidade, LLM-as-a-judge, Reflexão, Ciclos de correção.

## 8. Explique Blackboard e consenso

**Fale**

- Além do estado do fluxo, a V3 usa um Blackboard: um quadro de fatos e lacunas que orienta quais informações precisam ser complementadas.
- Na etapa de consenso, analista, pesquisador e editor avaliam a prioridade de aprofundamento de zero a quatro.
- A política pode abrir novas rodadas quando há divergência. Os pesos são escolhas de design; a nota mede prioridade de apuração.
- No exemplo salvo, os agentes chegaram a uma prioridade de 3,0/4.

**Mostre**

- Mostre o resultado do Consenso de prioridade e seus votos registrados.

**Conceitos:** Blackboard, Lacunas, Consenso ponderado, Debate entre agentes.

## 9. Mostre a revisão humana e a persistência

**Fale**

- O grafo pausa para que uma pessoa aprove, rejeite ou edite o dossiê.
- A decisão fica vinculada à versão do conteúdo por hash. Uma edição precisa passar pela revisão correspondente.
- Os checkpoints permitem retomar a execução. Neste exemplo, as revisões automáticas passaram e a revisão humana desta versão está pendente.

**Mostre**

- Abra Revisão editorial humana e mostre as opções e o estado atual, sem precisar registrar uma decisão para explicar.
- Se quiser mostrar uma aprovação já exercitada, abra separadamente a evidência do dossiê principal em entregaveis/piloto-auditor-acionavel/revisao-humana.json.

**Conceitos:** Human-in-the-loop, Checkpoint, Retomada, Governança por versão.

## 10. Navegue no mapa e explique o exemplo

**Fale**

- Há dois grafos: o de execução organiza o trabalho; este mapa de relações mostra os dados encontrados.
- No exemplo, existem cinco CNPJs. Dois têm o nome Ashlley e aparecem em um cartão visual com duas setas de pagamento, preservando os CNPJs e as raízes separadamente.
- O CNPJ 32.731.094/0001-65 tem cinco inscrições PGFN na referência de 30/09/2026. Essa informação não determina irregularidade dos pagamentos de 2025.
- Os sócios aparecem à direita, como Sócio/administrador no cadastro consultado. O cadastro consultado não é um histórico societário.

**Mostre**

- Arraste o mapa, use + e −, pressione Ajustar e abra uma ligação em Explorar ligações e evidências.

**Conceitos:** Grafo de relações, Identidade, Rastreabilidade, Escopo temporal.

## 11. Mostre o resumo, a avaliação e a reprodução

**Fale**

- Os achados por agente mostram resultados positivos; a cobertura completa das fontes continua disponível nos detalhes.
- O Resumo consolida os resultados e informa a situação da revisão. O histórico reabre a pesquisa salva sem executar novamente os agentes.
- A suíte atual registra 151 testes. A avaliação também observa resposta, protocolo de cada passo e trajetória de delegações, com traces no LangSmith.
- O Devbox fornece Python, uv e Graphviz. A instalação limpa e o Streamlit foram verificados localmente; o serviço LangServe local tem evidências de HTTP, autenticação, streaming e reinício.

**Mostre**

- Mostre o Resumo e o botão Histórico de pesquisas anteriores.
- Abra um trace com etapas e ferramentas ou uma evidência arquivada. Mostre devbox.json e os comandos devbox run setup e devbox run app.

**Conceitos:** Observabilidade, Avaliação em múltiplas granularidades, Reprodução, Serving local.

## 12. Compare com o Apura Cota e feche a apresentação

**Fale**

- O Apura Cota já usa ferramentas, recuperação de referências e verificações, com uma conversa mais flexível para perguntas avulsas.
- A evolução multiagente organiza uma cadeia explícita de especialistas, amplia o cruzamento deste fluxo com fontes ambientais e PGFN e acrescenta controle editorial por versão.
- O ganho principal é estrutura e rastreabilidade da apuração. Os experimentos realizados têm amostra limitada e não demonstram superioridade universal de qualidade ou velocidade.
- O projeto entrega uma apuração com fontes, relações verificáveis e decisões que podem ser revisadas por uma pessoa.

**Mostre**

- Finalize com o mapa e o repositório público, onde estão código, relatório e evidências.

**Conceitos:** Evolução arquitetural, Limites da avaliação, Responsabilidade editorial.

Baseado no código e nas evidências arquivadas do projeto. Roteiro elaborado com auxílio de OpenAI ChatGPT/Codex; não executa novas consultas ou modelos.
