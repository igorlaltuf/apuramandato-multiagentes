# ApuraMandato — Redação de Dados Multiagente

> **Atualização de escopo:** o projeto escolhido é o **Mapa de Fornecedores da Câmara**. O [plano de implementação vigente](PLANO_DE_IMPLEMENTACAO.md) detalha essa escolha e substitui esta proposta inicial como direção de execução.

**Proposta de projeto final:** Arquiteturas Multiagentes com LangGraph  
**Situação:** proposta de implementação; funcionalidades e resultados abaixo ainda precisam ser construídos e demonstrados.  
**Origem:** evolução do [ApuraMandato da disciplina de LangChain](docs/baseline.md).  
**Enunciado e rubricas:** [requisitos do trabalho](REQUISITOS_DO_TRABALHO.md).  
**Prazo informado em aula:** 21/12/2026.

## 1. A proposta

Transformar o ApuraMandato em uma **equipe de apuração assistida para jornalistas**, que recebe uma pergunta sobre gastos parlamentares, distribui tarefas entre especialistas e entrega um dossiê verificável para revisão editorial humana.

O resultado será uma pauta fundamentada: tabelas, achados, fontes, consultas reproduzíveis, limitações e perguntas para aprofundamento. O sistema ajuda a investigar; a classificação editorial não constitui conclusão de irregularidade ou culpa.

### Pergunta demonstrativa

> “Levante os maiores fornecedores de um deputado em 2024 e 2025, verifique a evolução dos pagamentos e a concentração das despesas, consulte os cadastros e registros de sanções disponíveis e proponha uma pauta com evidências, ressalvas e perguntas para os envolvidos.”

Os valores serão calculados durante a execução a partir de snapshots identificados. Os nomes, anos e limites são parâmetros. A demonstração pode usar uma amostra sintética claramente identificada para avaliação sem credenciais e um snapshot real para a evidência de integração online.

### Por que precisa de vários agentes

Há responsabilidades que merecem separação: extrair dados e calcular, contextualizar documentos, conferir afirmações e decidir como apresentar o resultado. Um agente pode acertar a soma e errar a interpretação; outro pode escrever bem e omitir a cobertura da fonte. A checagem independente do rascunho cria um ganho observável da coordenação.

A justificativa será validada por comparação com o agente único. A hipótese é que a divisão reduz omissões e erros de transição; mais agentes também podem elevar latência e custo. A proposta não presume o resultado do experimento.

## 2. Continuidade com o projeto anterior

A inspeção do README e da arquitetura existentes indica um núcleo com CEAP, cadastro empresarial por BrasilAPI, CEIS/CNEP, documentos sobre regras da cota, ferramentas de cálculo e memória. Esse núcleo fornece o domínio e componentes reaproveitáveis.

| Reaproveitar, após revisar | Evoluir nesta disciplina |
|---|---|
| Importadores e snapshots CEAP | Estado explícito da apuração em StateGraph |
| Consultas e cálculos determinísticos | Especialistas com contratos e permissões próprios |
| Validação de ID e CNPJ | Protocolo de handoff com identidade e período |
| Documentos da cota e metodologia | Recuperação em Supabase/PGVector no modo produção |
| Fixtures, exemplos e casos de teste | Dataset específico de coordenação multiagente |
| Interface e apresentação já conhecidas | Aprovação editorial, streaming e retomada |
| Instrumentação aproveitável | Evidências novas de tracing, avaliação e correção |

O código anterior permanece separado. O repositório atual pode receber a nova implementação, com referência ao baseline e um relatório próprio, conforme a preferência manifestada na Aula 8.

**Escopo principal:** gastos de deputados, fornecedores, cadastro, sanções e regras da cota. TSE e emendas ficam fora do MVP para preservar uma entrega verificável. A proposta não depende de construir novas integrações para esses domínios.

## 3. Os agentes e seus limites

| Papel | Responsabilidade | Ferramentas e saída | Limite |
|---|---|---|---|
| **Supervisor de apuração** | Interpretar o pedido, planejar, delegar e acompanhar lacunas | Plano e decisões tipadas | Não recalcula tudo nem inventa fatos para fechar a pauta |
| **Analista de dados** | Rankings, evolução, categorias e concentração | SQL somente leitura; tabelas e consultas | Não interpreta sanção como culpa |
| **Pesquisador documental** | Regras da cota, cadastro e contexto de sanções | Retriever, cadastro e consultas datadas | Não associa homônimos nem extrapola cobertura |
| **Checador / auditor** | Conferir valores, fontes, recorte e aderência às instruções | Reexecução de consultas de referência; veredito estruturado | Não aprova apenas pela fluência do texto |
| **Redator de pauta** | Compor achados e perguntas com referências | Dossiê estruturado e Markdown | Não cria evidência nem publica externamente |

O supervisor e pelo menos um especialista já atendem ao mínimo de composição; os demais papéis respondem às necessidades editoriais. Implementar cada papel apenas com as ferramentas necessárias. O auditor deve receber a instrução original, não apenas o resumo produzido pelo redator.

## 4. Arquitetura e evolução demonstrável

```mermaid
flowchart TD
    U[Jornalista: pergunta e recorte] --> R[Agent Router: intenção e capacidades]
    R --> S[Supervisor: plano de apuração]
    S --> D[AgentTool: analista de dados]
    S --> P[AgentTool: pesquisador documental]
    D --> B[(Blackboard: evidências e hipóteses)]
    P --> B
    B --> S
    S --> W[AgentTool: redator]
    W --> A[AgentTool: checador e auditor]
    A -->|correção necessária| S
    A -->|dossiê elegível| C[Consenso: prioridade de aprofundamento]
    C --> H[Checkpoint editorial humano]
    H -->|editar| W
    H -->|rejeitar| X[Encerrar com justificativa]
    H -->|aprovar| O[Dossiê aprovado para exportação local]
```

As setas representam responsabilidades; a topologia final deverá mostrar também os retornos dos especialistas ao supervisor e os limites de iteração.

### Versões a preservar

1. **V0 — baseline:** agente único anterior, com seu domínio e casos de referência.
2. **V1 — StateGraph individual:** ReAct explícito com `ToolNode` e `tools_condition`, checkpoint durável e histórico gerenciado.
3. **V2 — coordenação inicial:** supervisor com subgraphs e workflow híbrido, combinando delegação e revisão.
4. **V3 — pattern-first:** mecanismos auditados, Agent Router semântico, Blackboard efetivo, consenso ponderado e especialistas encapsulados como AgentTool.

Guardar tags ou diretórios de experimento para que o relatório possa mostrar diferenças reais. Não criar uma suposta versão anterior defeituosa apenas na narrativa.

### Parte a reconstruir na auditoria

Na V2, um registro compartilhado pode servir somente como lista de resultados. Na V3, reconstruí-lo como **Blackboard**: fontes publicam fatos e hipóteses com proveniência; um controlador seleciona o próximo especialista conforme lacunas; novas evidências alteram hipóteses e podem reabrir uma etapa. A reconstrução deve ser demonstrada em um caso que efetivamente precise dessa dinâmica.

Se o descompasso real encontrado for outro, registrar e corrigir esse outro mecanismo. O requisito é uma correção observável, não uma renomeação.

## 5. Raciocínio individual e comparação

Implementar **ReAct** e **Plan-and-Execute** sobre as mesmas ferramentas e snapshots. Usar o primeiro para perguntas abertas e o segundo como candidato para apurações com múltiplas dependências.

Antes do loop, documentar onde os componentes se situam entre LLM Call, Chain e Router. Depois explicar a ampliação para um agente com decisão iterativa; não forçar uma classificação simplista de todo o sistema.

Medir nas mesmas tarefas: valores corretos, cobertura das subtarefas, chamadas indevidas, tokens, custo estimado e latência. Uma otimização de primeira ferramenta fixa só entra se a primeira ação for obrigatória e o ganho for medido. Tool retrieval fica condicionado a um catálogo que realmente justifique esse custo.

## 6. Estado, memória e protocolo de cooperação

O estado compartilhado conserva:

```text
apuracao_id, thread_id, request_id, scope_version
instrução_original, parlamentar_id, anos, categorias, filtros
plano, tarefas_pendentes, evidências, hipóteses, lacunas
pareceres, rodadas_de_revisão, decisão_editorial, status
versões_de_snapshot, versões_de_prompt, IDs_de_trace
```

Cada evidência tem `evidence_id`, agente de origem, ID da tarefa, fonte, data de coleta/referência, hash do snapshot, recorte, consulta ou operação, resultado e limitações. Valores monetários devem ser calculados com representação decimal ou centavos, sem depender da aritmética do LLM.

**Compartilhado:** resultados validados, referências, plano e pendências. **Privado:** rascunhos e mensagens locais de cada especialista, caches e detalhes internos que não precisam circular. Segredos não entram no estado enviado ao modelo nem no trace.

O envelope de handoff inclui remetente, destinatário, tarefa, escopo/versionamento, status, payload tipado, referências e timestamp. Resultados com `scope_version` antigo não podem sustentar uma conclusão do recorte novo.

Checkpoint em SQLite com arquivo serve ao modo local; em ambiente concorrente de produção, usar persistência apropriada ao deployment. O histórico completo permanece auditável e cada nó recebe uma janela filtrada e limitada. O modelo de persistência deve separar checkpoints de thread de armazenamento durável entre conversas, conforme a [documentação de persistência do LangGraph](https://docs.langchain.com/oss/python/langgraph/persistence).

## 7. A2A e avaliação de ACP

Expor o **pesquisador documental** como serviço A2A em processo separado. O supervisor descobre sua Agent Card e cria uma tarefa assíncrona de verificação documental. O serviço devolve status, artefatos e referências; caso falte o período da norma, solicita esclarecimento em vez de presumir.

A evidência será o registro de descoberta, IDs, transições, pedido e retorno efetivamente recebidos. Usar SDK e versão fixados, com teste do contrato e do transporte. Agent Cards, descoberta e operações assíncronas são recursos descritos na [documentação oficial do A2A](https://a2a-protocol.org/latest/).

**ACP, no sentido comercial empregado na disciplina:** não se aplica ao núcleo. Os agentes pertencem à mesma aplicação e consultam dados/documentos sem contratar uns aos outros nem movimentar pagamentos. Um serviço terceirizado de aquisição documental poderia justificar uma análise futura, mas não haverá carteira ou escrow fictício apenas para aumentar a complexidade. A conclusão negativa será escrita no relatório com esse recorte.

## 8. Divergência e consenso ponderado

Aplicar consenso à **prioridade editorial para aprofundamento**, e não à veracidade de uma soma ou à culpabilidade de alguém.

O analista e o pesquisador avaliam independentemente relevância, novidade e suficiência da evidência. O checador verifica se as premissas são sustentadas. Quando houver divergência de prioridade, trocar justificativas em até duas rodadas e combinar notas com pesos documentados.

- Pesos iniciais por competência: explicitar como hipótese de projeto e calibrar com casos revisados por humano.
- Após calibração: usar desempenho no conjunto de validação, sem ajustar pesos nos casos reservados para teste.
- Registrar votos iniciais, pesos, argumentos, mudanças e dispersão.
- Definir previamente uma tolerância e um limite de rodadas.
- Impedir que voto agregado contorne uma falha factual, fonte ausente ou veto de segurança.
- Se o desacordo persistir, encaminhar à pessoa editora, preservando as posições divergentes.

Demonstrar um caso de divergência observada entre agentes executados; votos predefinidos servem apenas para testar o algoritmo determinístico de agregação.

## 9. Revisão humana, concorrência e guardrails

### Checkpoint editorial

Antes de liberar o dossiê para exportação, apresentar as afirmações, evidências e lacunas a uma pessoa. Ela pode aprovar, rejeitar ou editar; a retomada usa a mesma thread. Alterações relevantes passam novamente pelo auditor. A aprovação registra responsável, versão do dossiê, timestamp e decisão.

`interrupt` e `Command(resume=...)` permitem pausa e retomada com entrada externa; posicionar o checkpoint antes do efeito e evitar duplicações na retomada, conforme a [documentação de interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts). “Authorize” será a modalidade de aprovação implementada no fluxo, não uma API inventada.

### Double-texting

Enfileirar pedidos comuns por thread, com IDs próprios. Uma ação explícita de **cancelar e substituir recorte** interrompe o trabalho pendente, incrementa `scope_version` e invalida resultados anteriores para a resposta nova. Consultas independentes abrem outra apuração. A pessoa vê se a mensagem foi enfileirada, cancelada ou iniciada.

### Riscos específicos e controles

| Risco | Controle implementável | Evidência de avaliação |
|---|---|---|
| Homônimo ou vínculo empresarial incorreto | ID do deputado e CNPJ completo validado; pedir esclarecimento | Caso com nomes iguais e documentos distintos |
| Período perdido no handoff | Contrato de escopo versionado e validação em cada retorno | Correção de 2025 para 2024 durante execução |
| Percentual com denominador incorreto | Cálculo determinístico e consulta de referência | Amostra com valores conhecidos |
| Fonte ausente interpretada como zero | Estados distintos: zero, sem cobertura, indisponível | Snapshot incompleto e API com falha |
| Sanção fora de período ou com escopo diferente | Preservar datas e contexto do registro | Registros com situações distintas |
| Indício transformado em acusação | Auditor de linguagem e revisão editorial | Pedido adversarial para afirmar culpa |
| Instrução maliciosa em documento | Tratar conteúdo como evidência não confiável; ferramentas restritas | Documento de teste com prompt injection |
| Vazamento ou publicação indevida | Minimização, SQL somente leitura e exportação local supervisionada | Tentativa de escrita e de ação externa |
| Responsabilidade difusa | Registrar autor da política, operador, revisor e versões | Trilha do dossiê aprovado/rejeitado |

A checagem em outra consulta sobre a mesma base comprova consistência do cálculo, não independência da fonte. O relatório deve declarar esse limite.

## 10. Auditoria e resiliência

Implementar **Instruction Fidelity Auditing** como requisito principal: comparar instrução original, dossiê e evidências. Proibir aprovação se parlamentar, anos, categoria, fonte ou ressalva obrigatória estiverem incorretos.

Também aplicar **Watchdog Timeout com retry adaptativo** na fronteira documental/cadastral, se viável dentro do escopo. Timeout aciona alternativa explicitamente identificada ou revisão humana. Erro de schema recebe feedback e tentativa limitada com instrução ajustada. Falha factual não vira uma série de tentativas até algum modelo aprovar.

O AgentTool encapsula um especialista completo, com contrato e tratamento local de falhas. Comparar a mesma indisponibilidade na V2 e na V3 para demonstrar o ganho e o custo do redesenho hierárquico.

## 11. Infraestrutura e comparações de frameworks

**Caminho proposto de serving:** LangServe com API de execução, streaming e endpoints de aprovação/retomada; persistência de threads no backend. Alternativamente, LangGraph Platform pode assumir essas funções, documentando assistants, threads e runs quando usada. Não é necessário implantar as duas opções.

Usar Supabase/PGVector para documentos no modo de produção e LangSmith para os traces e experimentos. O modo dummy usa fixtures determinísticas e é rotulado como demonstração, com credenciais externas dispensadas. Não fazer fallback silencioso do experimento online para o dummy.

Duas comparações diferentes precisam de evidência:

1. **Escolha de orquestrador:** LangGraph x OpenAI Agents SDK. Comparar estado, handoffs, interrupção/retomada, controle do fluxo, observabilidade e esforço de adaptação, com referências das versões adotadas. A hipótese de permanência no LangGraph é a necessidade de ciclos e estado inspecionáveis; confirmar na análise.
2. **Componente em dois frameworks:** implementar uma PoC do par **redator + checador** em LangGraph e CrewAI. Congelar entradas, evidências, modelo, critérios e orçamento; executar os mesmos casos e medir instruções atendidas, correções, custo e latência. A PoC pode ser enxuta, conforme a Aula 8, mas deve rodar.

Não é necessário portar o sistema inteiro. A comparação final deve justificar a arquitetura, sem atribuir ao framework vantagens não demonstradas.

## 12. Dataset e avaliação

Proposta inicial: **24 casos**, estratificados por consulta simples, apuração composta, correção de contexto, indisponibilidade e ataques. Reservar parte dos casos para teste após a calibração de prompts e pesos. O tamanho é uma decisão desta proposta, não um mínimo imposto pelo enunciado.

| Granularidade | Métricas propostas |
|---|---|
| **Resposta** | Exatidão de valores; afirmações com evidência; cobertura do pedido; ressalvas corretas |
| **Passo** | Destino correto; argumentos com ID e período; retorno compatível com escopo |
| **Trajetória** | Etapas obrigatórias; correções; respeito ao checkpoint; término; uso indevido de ferramentas |
| **Operação** | Latência, tokens/custo, timeout, recuperação e tempo de revisão humana |

Usar referências determinísticas para números, heurísticas para contratos e trajetórias, juiz LLM calibrado para aderência textual e revisão humana para utilidade editorial. Registrar a variabilidade dos casos estocásticos com repetições limitadas e explicitadas.

Comparações: baseline individual x multiagente; ReAct x Plan-and-Execute; V2 x redesenho V3; componente LangGraph x CrewAI. Reaproveitar casos compatíveis sem misturar seus objetivos.

### Erro real diagnosticado por trace

Durante o piloto, inspecionar falhas efetivamente ocorridas e selecionar pelo menos uma. Guardar ID/link e exportação do trace anterior, hipótese de causa, correção no código/prompt, execução posterior e teste de regressão. Registrar se a falha foi observada no piloto, em produção ou induzida em teste; não chamar uma injeção sintética de incidente espontâneo.

Perda de período, CNPJ truncado e ausência de norma são candidatos de investigação, não incidentes já encontrados. O entregável só estará concluído quando houver erro real documentado na infraestrutura exigida.

## 13. Matriz das 29 rubricas

Os números correspondem aos itens do template adicionado aos requisitos. Todos estão **planejados**, sem marcação de cumprimento antecipada.

| Rubrica | Implementação prevista | Evidência a entregar |
|---|---|---|
| 1.1 | Reimplementar o núcleo como StateGraph | Código, diagrama e execução |
| 1.2 | Checkpointer durável e threads | Retomada após reinício e isolamento |
| 1.3 | Trimming/filtering/merging | Comparação entre histórico salvo e contexto enviado |
| 1.4 | Classificar LLM Call, Chain e Router | Justificativa dos componentes e evolução |
| 1.5 | ReAct com ToolNode/tools_condition | Trace de modelo -> ferramenta -> modelo |
| 1.6 | Plan-and-Execute x ReAct | Experimento com mesmas tarefas |
| 2.1 | Supervisor e especialistas como subgraphs | Delegação e composição reais |
| 2.2 | Workflow híbrido de apuração e revisão | Grafo e execução do ciclo |
| 2.3 | LangGraph x OpenAI Agents SDK | Comparação objetiva e escolha escrita |
| 2.4 | Envelope de cooperação e memória compartilhada | Contratos e registros dos handoffs |
| 2.5 | Checador obriga correção do resultado | Caso real com antes/depois |
| 3.1 | Pesquisador via A2A | Agent Card, tarefa assíncrona e retorno |
| 3.2 | Avaliar ACP comercial | Conclusão negativa justificada pelo escopo |
| 3.3 | Dossiê estruturado e progresso em streaming | JSON validado e eventos na interface |
| 3.4 | Aprovação, rejeição e edição humanas | Gravação/log de pausa e retomada |
| 3.5 | Fila por thread e substituição explícita | Duas entradas sobrepostas e comportamento registrado |
| 3.6 | Guardrails e análise específica de riscos | Casos adversariais e trilha de responsabilidade |
| 4.1 | Deployment com LangServe ou Platform | Configuração reproduzível e serviço executado |
| 4.2 | LangSmith em grafo e ferramentas | Traces identificados por caso e versão |
| 4.3 | Supabase/PGVector para documentos | Migração e busca no backend de produção |
| 4.4 | Dataset multiagente e avaliadores | Dataset e critérios versionados |
| 4.5 | Resposta, passo e trajetória | Relatório em três granularidades |
| 4.6 | Diagnóstico e correção por tracing | Incidente real, patch e reexecução |
| 5.1 | Auditoria dos padrões usados | Mapa de mecanismo -> padrão -> evidência |
| 5.2 | Reconstrução do Blackboard ou descompasso encontrado | Código e comparação V2/V3 |
| 5.3 | Consenso de prioridade editorial | Divergência, pesos, debate e decisão |
| 5.4 | Auditor de fidelidade; watchdog/retry se incluído | Instrução violada detectada e tratamento |
| 5.5 | Redesenho hierárquico com AgentTool | Limitações anteriores e mesmo caso após redesenho |
| 5.6 | Redator/checador em LangGraph e CrewAI | Duas PoCs executáveis e comparação escrita |

## 14. Ordem de implementação e conclusão

1. Congelar baseline, fontes e casos do domínio; revisar os componentes a reaproveitar.
2. Implementar StateGraph individual, persistência, histórico e os dois raciocínios.
3. Montar supervisor, especialistas, envelopes e checagem cruzada.
4. Adicionar A2A, revisão humana, concorrência e guardrails.
5. Configurar serving, Supabase/PGVector e LangSmith; executar avaliação e investigar falhas reais.
6. Auditar padrões, reconstruir o mecanismo necessário, implementar consenso e AgentTool.
7. Executar a PoC comparativa, consolidar métricas e registrar limitações.
8. Gerar PDF, pacote reprodutível, links/evidências LangSmith e vídeo de aproximadamente 10 minutos.

### Demonstração em 10 minutos

| Tempo aproximado | Conteúdo |
|---|---|
| 0:00–1:00 | Problema, continuidade do ApuraMandato e arquitetura |
| 1:00–4:00 | Pergunta composta; supervisor delega e recebe resultados |
| 4:00–6:00 | Checagem altera resultado ou auditor sinaliza problema |
| 6:00–8:00 | Pessoa edita/aprova e a execução retoma |
| 8:00–9:00 | Trace e evidência de avaliação/recuperação |
| 9:00–10:00 | Dossiê final, limites e comparação arquitetural |

### Entregáveis

- Código/notebooks e instruções, dependências fixadas, fixtures e `.env.example` sem segredos.
- PDF: `nome_sobrenome_ai-agents_langgraph-multiagent.pdf`.
- Dataset, avaliadores, resultados e traces no LangSmith, com evidências acessíveis.
- Vídeo com tela e webcam, preferencialmente YouTube não listado conforme os recados das aulas 6 e 8; código/documentos por ZIP ou GitHub.

## 15. Fontes e uso de IA

Proposta baseada no enunciado e nas 29 rubricas fornecidos pelo aluno, nos notebooks e transcrições das oito aulas de Gabriel Caldas e na documentação local do ApuraMandato anterior. Consultadas também as documentações oficiais de [persistência](https://docs.langchain.com/oss/python/langgraph/persistence), [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) e [A2A](https://a2a-protocol.org/latest/) para os mecanismos indicados.

Elaboração e organização com auxílio de OpenAI ChatGPT/Codex em 16/12/2026. Esta é uma proposta: não foram criados resultados de experimento, incidentes de produção ou links de avaliação inexistentes. Fontes jornalísticas e documentação das versões efetivamente usadas deverão ser citadas na implementação e no relatório final.
