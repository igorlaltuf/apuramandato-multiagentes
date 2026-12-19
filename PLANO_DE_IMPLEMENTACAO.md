# Plano de implementação — ApuraMandato: Mapa de Fornecedores da Câmara

**Disciplina:** Arquiteturas Multiagentes com LangGraph  
**Estado:** planejamento; nenhuma tarefa abaixo está marcada como implementada.  
**Decisão de domínio:** evolução do ApuraMandato para investigação de fornecedores pagos pela CEAP de deputados federais.  
**Entrega informada pelo professor:** 21/12/2026.  
**Base:** [requisitos e 29 rubricas](REQUISITOS_DO_TRABALHO.md), aulas 1–8 e [projeto anterior](</home/laltuf/Infnet/projeto-agentes-langchain/README.md>).

Este plano substitui, como direção de implementação, a proposta inicial de uma redação de dados mais ampla. Preserva o domínio, limita o produto aos fornecedores da Câmara e define tarefas, dependências, critérios de aceite e evidências para o trabalho final. As metas numéricas são decisões do projeto, não mínimos adicionais definidos pelo professor.

## 1. Produto e recorte da entrega

Construir um assistente de apuração que identifica fornecedores da Câmara, calcula pagamentos e relações com deputados, enriquece cadastros e entrega um mapa acompanhado de perfil verificável e ressalvas. Um supervisor coordena especialistas; um verificador pode exigir correção ou remover vínculos sem suporte; uma pessoa aprova a versão final.

### Perguntas que o MVP deverá responder

1. Quais empresas receberam mais de um deputado no período selecionado?
2. Quais deputados pagaram a determinado CNPJ, em quais categorias e valores?
3. Como os pagamentos ao fornecedor evoluíram no período?
4. Qual a participação do fornecedor nas despesas do parlamentar e no universo CEAP consultado?
5. Quais dados cadastrais, relações de estabelecimento e registros de sanções podem ser documentados?
6. Que lacunas e perguntas justificam aprofundamento jornalístico?

**Recorte inicial:** anos completos de 2024 e 2025, sujeitos à cobertura efetivamente verificada nos snapshots. Outros anos já carregados podem ser habilitados depois. A base pode conter todo o universo desses anos, mas cada apuração enriquecerá no máximo 10 empresas, abrirá até 2 níveis de relações e exibirá até 50 nós. Limites atingidos serão informados; métricas agregadas não serão calculadas apenas sobre a visualização truncada.

**Fora do MVP:** Senado, assembleias, TSE, emendas, participação em licitações, prova de superfaturamento, estimativa de faturamento empresarial e publicação automática. Isso mantém o nome do produto preciso: Mapa de Fornecedores **da Câmara**.

### Saída final

- Grafo de relações com legenda, filtros e evidência consultável por ligação.
- Tabelas de pagamentos, evolução, categorias e participação.
- Perfil cadastral com data de consulta e limitações.
- Contextualização de sanções e regras da cota, quando pertinentes.
- Achados sustentados, hipóteses separadas dos fatos, lacunas e perguntas de apuração.
- Exportações JSON, CSV e Markdown, com versões do recorte e dos snapshots.
- Situação editorial: rascunho, em revisão, rejeitado ou aprovado.

### Caso principal de demonstração

> “Para este deputado, encontre os cinco maiores fornecedores de 2024–2025. Para os três primeiros, mostre evolução anual, categorias e pagamentos de outros deputados. Consulte os cadastros e as bases de sanções disponíveis. Monte o mapa e um perfil de cada empresa, indicando o que está comprovado e o que ainda precisa de apuração.”

O deputado será escolhido após a verificação da cobertura e a execução do piloto. Não se pressupõe que o caso conterá sanção, vínculo societário entre empresas ou suspeita de irregularidade.

## 2. Reaproveitamento confirmado e adaptações necessárias

A inspeção foi de código e documentação; não equivale a reexecutar os testes ou certificar os snapshots existentes.

| Origem no projeto anterior | O que existe | Ação nesta implementação |
|---|---|---|
| `src/investigation_flow.py` | `investigar_fornecedores`: ranking, evolução, categorias, concentração, outros deputados e participação CEAP | Separar cálculos em serviços de domínio e adaptar saídas para contratos tipados |
| `src/data.py` | SQLite, consultas CEAP, cobertura anual e busca de deputados | Reutilizar leitura e importação após validar recortes e representação monetária |
| `src/tools.py` | Cadastro empresarial por CNPJ, cálculos e ferramenta de sanções | Encapsular clientes, preservar fonte/data e distinguir indisponibilidade |
| `src/sanctions.py` | Importação e consulta CEIS/CNEP com informações do snapshot | Reutilizar sem inferir histórico completo ou vigência a partir de uma única data |
| `src/identity.py` | Normalização e validação documental | Reaproveitar o necessário; separar propostas de vínculo de relações confirmadas |
| `src/suppliers.py` | Tratamento conversacional de perguntas sobre sócios | Substituir a dependência da prosa por seleção explícita de empresa e evidência |
| `src/verification.py` | Extração e checagem de afirmações | Reutilizar funções determinísticas; criar um subgrafo verificador com instrução original |
| `src/memory.py` | MemorySaver de sessão e memória episódica SQLite | Trocar checkpoint volátil por durável; separar memória entre threads de estado da apuração |
| `src/agent.py` | `create_agent`, ferramentas e middlewares sobre LangGraph | Preservar como baseline; reconstruir explicitamente o StateGraph e portar os controles úteis |
| `src/data.py` e `src/rag.py` | Recuperação de documentos com FAISS e termos exatos | Reutilizar corpus e preparação; adaptar recuperação de produção para Supabase/PGVector |
| Fixtures, testes e Streamlit | Amostras, interface e verificações anteriores | Portar apenas o núcleo selecionado e acrescentar testes de coordenação |

**Constatação importante:** o agente anterior já usa `create_agent` sobre LangGraph. O salto acadêmico não será alegar que não havia LangGraph: será expor sua topologia, controlar estado e persistência e compor especialistas.

Criar um pacote novo neste repositório, preservando a origem dos módulos portados. Não depender de imports por caminho absoluto do projeto anterior, do banco pessoal do aluno ou de seu `.env`. Congelar dependências no novo lockfile após testar compatibilidade, sem copiar cegamente as faixas antigas.

## 3. Modelo das relações e qualidade dos dados

### Nós e arestas

| Entidade/relação | Chave ou suporte exigido | Limite de interpretação |
|---|---|---|
| Deputado | ID estável da fonte | Nome é rótulo, não chave de junção |
| Estabelecimento fornecedor | CNPJ completo validado | Manter matriz e filial distinguíveis |
| Deputado → estabelecimento | Registros CEAP, período e categoria | Despesa registrada/reembolsada no universo da cota; não receita total da empresa |
| Estabelecimento → empresa-base | Raiz do CNPJ e campos cadastrais compatíveis | Relação cadastral não prova controle entre grupos distintos |
| Pessoa/organização → estabelecimento | Entrada do quadro societário com fonte e data | Nome ou CPF mascarado não identifica univocamente a mesma pessoa entre empresas |
| Estabelecimento → registro de sanção | Documento exato e registro original | Preservar cadastro, órgão, categoria, datas, escopo e observações |

Se o quadro societário trouxer somente nome e documento mascarado, representar uma **ocorrência cadastral local ao documento-fonte**, sem fundir globalmente pessoas com nomes iguais. Vínculos entre empresas por sócio só serão confirmados quando houver identificador suficiente e evidência verificável. Na ausência disso, manter uma hipótese para revisão ou informar que a ligação não pôde ser confirmada.

Um cadastro consultado hoje não comprova quem eram os sócios na data de uma despesa antiga. O mapa separará o tempo do pagamento do tempo de validade/conhecimento do cadastro.

### Política de cálculo

- Valores em centavos inteiros ou Decimal, com política explícita de arredondamento na importação.
- Separar valor bruto, líquido, reembolso, glosa ou estorno conforme os campos reais da fonte; documentar qual campo sustenta cada indicador.
- Deduplicar por chave documentada, sem eliminar registros iguais que representem eventos distintos.
- Incluir todas as despesas pertinentes no denominador da participação, inclusive registros que não aparecem no ranking limitado.
- Não atribuir participação zero a ausência de carga ou consulta indisponível.
- Respeitar a cobertura de meses, anos e fontes; comparar períodos equivalentes.
- Agrupar matriz e filiais somente por escolha explícita, mantendo o detalhamento dos estabelecimentos e o método do agregado.

### Proveniência mínima

Cada evidência ou ligação deve registrar: ID, tipo, origem, tarefa/agente, documento/consulta, parâmetros, recorte, data de coleta, data de referência quando disponível, hash/versão do snapshot, valores, status de validação e limitações. O mapa será derivado dessas evidências; não será gerado livremente pelo modelo.

## 4. Arquitetura-alvo e responsabilidades

Implementar quatro especialistas, cada um como StateGraph, coordenados por supervisor. Nós de formatação e desenho do mapa serão determinísticos; não precisam virar agentes adicionais.

| Componente | Responsabilidade e ferramentas | Saída |
|---|---|---|
| Agent Router | Interpretar intenção em schema e consultar tabela de capacidades | Consulta simples, investigação composta ou pedido de esclarecimento |
| Supervisor | Planejar, delegar, inspecionar retornos e encerrar/escalar | Tarefas tipadas, decisões e pendências |
| Analista de pagamentos | Consultas somente leitura e cálculos | Rankings, séries, categorias e métricas com referências |
| Pesquisador cadastral/documental | Cadastro, sanções e recuperação das regras | Fatos datados, trechos e lacunas; serviço A2A |
| Verificador/auditor | Conferir identidade, valores, vínculos, escopo e instruções | PASS, CORRIGIR ou REVISÃO_HUMANA, com evidências |
| Editor de perfis | Sintetizar evidências em perfis e perguntas de apuração | Dossiê estruturado, sem criar relações ou valores |
| Renderizador | Gerar grafo, tabelas e arquivos | Visuais e exportações reproduzíveis |
| Revisão humana | Aprovar, rejeitar ou editar versão específica | Decisão identificada e auditável |

```mermaid
flowchart TD
    U[Pedido e recorte] --> R[Agent Router]
    R -->|ambiguidade| Q[Esclarecimento]
    Q --> R
    R --> S[Supervisor]
    S --> A[Subgrafo analista]
    A --> B[(Evidências e hipóteses)]
    S --> P[Subgrafo pesquisador por A2A]
    P --> B
    B --> S
    S --> E[Subgrafo editor de perfis]
    E --> V[Subgrafo verificador]
    V -->|correção| S
    V -->|pendência irredutível| H[Revisão humana]
    V -->|validado| C[Consenso: prioridade de aprofundamento]
    C --> H
    H -->|editar| E
    H -->|rejeitar| X[Encerramento registrado]
    H -->|aprovar| M[Mapa e dossiê aprovados]
```

Workflow escolhido: **híbrido**, com supervisão, etapas sequenciais e loop de reflexão entre editor e verificador. Paralelizar apenas tarefas sem dependência e com escrita em canais/reducers adequados. Limite inicial de duas rodadas de correção e orçamento configurável por run; ultrapassar o limite produz pendência explícita, não aprovação automática.

## 5. Estado, contratos e memória

Criar modelos Pydantic para `EscopoApuracao`, `TarefaAgente`, `ResultadoAgente`, `Evidencia`, `Vinculo`, `ParecerVerificacao`, `PerfilFornecedor` e `DecisaoHumana`. O StateGraph pode usar TypedDict para os canais e esses contratos nas fronteiras.

| Grupo no estado | Campos essenciais |
|---|---|
| Identificação | `apuracao_id`, `request_id`, `thread_id`, `scope_version` |
| Pedido | Instrução original preservada, intenção, parlamentar, CNPJs, anos, categorias |
| Controle | Plano, tarefas, próximos destinos, tentativas, orçamento e status |
| Evidência | IDs de fatos, vínculos, hipóteses, lacunas e snapshots |
| Revisão | Dossiê/versionamento, pareceres, votos e aprovação |
| Observabilidade | Versões de código/modelo/prompt, trace e correlações A2A |

O envelope de cooperação inclui remetente, destinatário, tarefa, status, versão do escopo, payload tipado, referências e timestamp. Rejeitar retorno com escopo incompatível antes da composição.

**Memória compartilhada:** fatos e pendências necessários à cooperação. **Privada:** mensagens e rascunhos internos dos especialistas. Enviar aos agentes somente o contexto de suas tarefas, com trimming e filtering que preservem chamadas/respostas de ferramentas válidas. Não confundir resumo de conversa com evidência de uma relação.

**Persistência:** SQLite em arquivo no modo local; infraestrutura do Agent Server/Platform no deployment, com configuração do armazenamento correspondente. Manter um catálogo de evidências durável fora do histórico de chat. Checkpoints registram o estado da thread; stores ou tabelas de domínio guardam dados entre conversas. A separação segue a [documentação de persistência](https://docs.langchain.com/oss/python/langgraph/persistence).

Reducers de evidências e mensagens devem respeitar IDs, evitar duplicações em reexecução e produzir ordem determinística para auditoria. Não usar append cego para resultados que podem ser repetidos após retry.

## 6. Versões e experimentos a preservar

| Versão | Conteúdo | Comparação que permite |
|---|---|---|
| V0 | Agente anterior e casos congelados | Baseline de agente único |
| V1 | StateGraph individual, ReAct e Plan-and-Execute | Raciocínio e persistência explícitos |
| V2 | Supervisor e subgraphs com cooperação e revisão | Ganho/custo da coordenação |
| V3 | Auditoria de padrões, reconstrução e AgentTool | Redesenho hierárquico pattern-first |

Guardar versões executáveis por tags ou configuração e registrar commits nos resultados. Tratar V2 como uma unidade monolítica para o diagnóstico da etapa final, sem alegar que nunca existiram subagentes. Inspecionar se regras, ferramentas ou falhas ainda estão concentradas no supervisor e mover essas responsabilidades para fronteiras especializadas.

O candidato inicial à reconstrução é o registro de evidências: de depósito passivo na V2 para **Blackboard** que orienta a seleção de novas fontes na V3. Só declarar o descompasso depois de constatá-lo. Se a implementação já cumprir o padrão, selecionar outro mecanismo real a corrigir; uma mudança de nome não atende ao requisito.

## 7. Fases de implementação e critérios de aceite

### Fase 0 — Congelar domínio, baseline e ambiente

**Base:** continuidade exigida no trabalho e orientação da Aula 8 sobre repositório/relatório novos.

- [ ] Criar pacote, lockfile, `.env.example`, configurações e comandos de entrada.
- [ ] Portar componentes selecionados com referência à origem; manter V0 separado.
- [ ] Verificar esquema, cobertura, hashes, estornos, duplicidades e campos monetários dos dados.
- [ ] Criar amostra sintética pequena com resultados conhecidos, incluindo erros de identidade e cobertura.
- [ ] Definir conjunto inicial de perguntas e referência SQL independente da apresentação do agente.
- [ ] Configurar LangSmith desde o primeiro piloto, para não perder evidências de falhas.

**Aceite:** instalação limpa e execução dummy sem credenciais; perguntas e dados do baseline documentados; nenhum import depende do diretório anterior. Esta fase não afirma que o modelo real já foi avaliado.

**Artefatos:** `docs/baseline.md`, manifesto de fontes, fixtures e registro de ambiente.

### Fase 1 — Núcleo de domínio e mapa determinístico

**Base:** ferramentas e separação do núcleo de domínio ensinada na Aula 8.

- [ ] Extrair serviços de pagamentos, cadastro, sanções, identidade e proveniência.
- [ ] Implementar os nós/arestas e regras de junção descritos na seção 3.
- [ ] Criar agregados e exportações a partir de evidências tipadas.
- [ ] Conferir somas e participações com referência separada e casos de centavos/estornos.
- [ ] Tratar QSA ausente, CNPJ inválido, matriz/filial e documento mascarado.
- [ ] Renderizar um mapa simples com evidências por aresta; não introduzir banco de grafos no MVP.

**Aceite:** grafo e tabelas reproduzíveis a partir da amostra; nenhuma aresta sem evidência; limites de visualização não alteram totais. Pessoa de nome igual em dois cadastros não é fundida sem identificador suficiente.

**Artefatos:** núcleo Python, contratos, fixtures, testes de cálculo/identidade e exportação de referência.

### Fase 2 — Agente individual como StateGraph

**Base:** Aulas 1 e 2; rubricas 1.1–1.6.

- [ ] Construir exemplos/classificação LLM Call, Chain e Router para o problema e justificar a posição do agente na evolução.
- [ ] Reimplementar ReAct com `ToolNode`, `tools_condition` e transições visíveis.
- [ ] Portar limites e validações úteis dos middlewares anteriores para nós/fronteiras explícitas.
- [ ] Adicionar checkpointer durável e gerenciamento do contexto.
- [ ] Implementar Plan-and-Execute com planner, executor ReAct e replanner.
- [ ] Comparar os raciocínios nas mesmas ferramentas, dados, limites e tarefas.
- [ ] Avaliar primeira ferramenta fixa somente quando houver etapa obrigatória e ganho mensurável; tool retrieval fica condicionado ao tamanho real do catálogo.

**Aceite:** retomar a mesma thread após encerrar/reabrir o processo; segunda thread não herda contexto; trace mostra modelo/ferramenta/modelo. Os dois raciocínios executam o conjunto comparativo e registram resultados, custo e latência sem conclusão antecipada.

**Artefatos:** `notebooks/01_stategraph.ipynb`, `02_raciocinio.ipynb` e experimento ReAct/Plan-and-Execute.

### Fase 3 — Supervisor, especialistas e verificação cruzada

**Base:** Aula 3; rubricas 2.1–2.5.

- [ ] Construir cada especialista como subgrafo e definir ferramentas por papel.
- [ ] Implementar supervisor com decisão estruturada, destinos permitidos e limites de término.
- [ ] Usar wrapper para schemas privados e integração direta somente onde houver canais realmente compartilhados.
- [ ] Formalizar envelopes, memória e regras para correção/escalonamento.
- [ ] Produzir dossiê inicial; verificador consulta evidências e referências, aponta divergências e exige revisão.
- [ ] Começar a comparação objetiva LangGraph/OpenAI Agents SDK, sem confundir recurso existente com recurso já testado.

**Aceite:** uma execução mostra delegação, retorno e composição; um caso mostra a coordenação mudando uma conclusão, valor ou vínculo. A suite inclui resposta correta, revisão e impossibilidade de concluir dentro do orçamento.

**Artefatos:** `03_supervisor.ipynb`, protocolo de cooperação, diagrama e traces dos três caminhos.

### Fase 4 — A2A, supervisão humana, concorrência e governança

**Base:** Aulas 4 e 5; rubricas 3.1–3.6.

- [ ] Expor o pesquisador cadastral/documental por A2A, em processo separado, com Agent Card, skills e transporte da versão adotada.
- [ ] Demonstrar descoberta, tarefa assíncrona, status e retorno; prever esclarecimento quando faltar parâmetro.
- [ ] Escrever conclusão sobre ACP: sem transação econômica entre agentes internos, não se aplica ao núcleo. Explicitar o sentido comercial da sigla usado na aula.
- [ ] Expor eventos de progresso e saída JSON validada; mostrar texto do editor por streaming quando útil.
- [ ] Implementar checkpoint antes da liberação do dossiê, com aprovar, rejeitar e editar.
- [ ] Implementar a política de mensagens sobrepostas definida abaixo.
- [ ] Exercitar guardrails e escrever análise de autonomia, decepção e responsabilização ligada aos resultados.

**Aceite:** troca A2A realmente recebida, sem substituir por chamada Python rotulada; pessoa real decide durante uma execução; rejeição impede aprovação; edição invalida aprovação antiga e aciona nova auditoria. Logs distinguem demos automatizadas da intervenção humana exigida.

**Artefatos:** `04_interoperabilidade_governanca.ipynb`, log A2A, decisões humanas e relatório de riscos.

### Fase 5 — Infraestrutura, avaliações e incidente real

**Base:** Aula 6; rubricas 4.1–4.6. A instrumentação começa na Fase 0; aqui se consolida a operação.

- [ ] Preparar corpus e migrações Supabase/PGVector, com dimensão de embedding configurável e metadados de fonte/versão.
- [ ] Expor o grafo via LangGraph Platform/Agent Server e documentar assistants, threads e runs.
- [ ] Preparar imagem/configuração de implantação e validação de saúde, persistência, streaming e retomada.
- [ ] Executar o modo integrado com backend vetorial real, modelos e traces no LangSmith.
- [ ] Criar dataset e avaliadores de resposta, passo e trajetória; separar desenvolvimento e teste reservado.
- [ ] Rodar comparações de versões e revisar falhas por trace.
- [ ] Diagnosticar e corrigir um erro real encontrado no piloto/produção, preservando evidências antes/depois e regressão.

**Aceite:** implantação reproduzível ou pronta para implantação, com execução na infraestrutura configurada. Modo de desenvolvimento local não será descrito como deployment de produção. Supabase e LangSmith devem ter evidência real; teste dummy não supre esses registros. O erro exigido só é concluído quando realmente ocorrer, for rastreado e corrigido.

**Artefatos:** `05_producao_avaliacao.ipynb`, manifests, migrações, experimentos e `docs/incidentes/INC-001.md` preenchido com fatos observados.

### Fase 6 — Auditoria pattern-first e redesenho hierárquico

**Base:** Aulas 7 e 8; rubricas 5.1–5.6.

- [ ] Auditar cada mecanismo e nomear o padrão correspondente e os limites da classificação.
- [ ] Identificar um descompasso real, reconstruí-lo e executar o mesmo caso antes/depois.
- [ ] Implementar consenso ponderado sobre prioridade de aprofundamento de um fornecedor.
- [ ] Implementar Instruction Fidelity Auditing com pedido original, evidências e saída.
- [ ] Diagnosticar concentração de responsabilidades/falhas na V2 e encapsular os especialistas como AgentTool na V3.
- [ ] Demonstrar que AgentTool delega para subgrafos completos, com erro tipado e contexto próprio.
- [ ] Executar componente equivalente em LangGraph e OpenAI Agents SDK e concluir a comparação de framework.

**Aceite:** mapa de padrões, parte reconstruída, divergência genuína registrada, veredito de auditoria e hierarquia funcionando. Comparação contém duas implementações executadas, não apenas tabela conceitual. O mesmo cenário de falha é aplicado à versão anterior e à redesenhada.

**Artefatos:** `06_pattern_first.ipynb`, auditoria, decisões arquiteturais e benchmark do componente.

### Fase 7 — Interface, reprodução e entrega

**Base:** entregáveis formais e orientações orais das Aulas 6 e 8.

- [ ] Consolidar interface Streamlit com seleção de recorte/empresa, mapa, evidências, progresso e revisão.
- [ ] Testar instalação limpa e reprodução dummy; executar separadamente a aceitação integrada.
- [ ] Gerar relatório PDF com referências, resultados e limitações.
- [ ] Anexar dataset, avaliadores, resultados e traces acessíveis no LangSmith.
- [ ] Gravar tela e webcam em demonstração com referência de 10 minutos.
- [ ] Empacotar código, notebooks executados, dados de exemplo, instruções e registro de uso de IA.

**Aceite:** cada rubrica aponta para código e evidência existentes; link do vídeo acessível; nenhuma credencial no pacote; reprodução não depende de caminhos pessoais. Resultados e custos são os medidos, incluindo falhas e pendências.

## 8. Decisões operacionais que devem entrar no código

### Intervenção humana

Usar `interrupt(payload)` e retomada com `Command(resume=...)`, associadas à mesma thread. O payload inclui versão/hash do dossiê, resumo do recorte, vínculos pendentes e escolhas permitidas. “Authorize” corresponde à modalidade de autorização no fluxo, não a uma função presumida.

Registrar revisor, decisão, versão e horário. Edição de texto passa pelo auditor; alteração de recorte ou evidência reabre a apuração e invalida cálculos dependentes. Em retomada, evitar efeitos duplicados e não interceptar a interrupção em um tratamento genérico de exceções. Esses cuidados estão na [documentação de interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts).

### Double-texting

**Escolha do MVP: fila por thread.** Nova mensagem durante um run é enfileirada; a interface informa a posição. O pedido concluído mantém seu recorte, e o seguinte cria a versão nova quando iniciar. Em pausa humana, decisões de revisão seguem pelo canal de aprovação; uma nova solicitação normal não é interpretada como autorização.

Uma nova investigação independente abre outra thread. Cancelamento/substituição imediata de recorte é melhoria posterior, pois exige tratar também tarefas A2A e resultados atrasados. Esta escolha deliberadamente mais simples satisfaz o requisito de política explícita sem prometer rollback incompleto.

No Agent Server, configurar a estratégia de fila da versão adotada; no modo local, implementar serialização por thread e fila persistida para a operação suportada. Testar duas entradas sobrepostas, repetição de request_id e mensagem durante checkpoint.

### Guardrails ligados ao domínio

| Ponto de falha | Prevenção/monitor | Fallback e evidência |
|---|---|---|
| Homônimos ou CPF mascarado | Não fundir pessoas sem identificador suficiente | Manter ocorrência separada; teste de homônimo |
| CNPJ divergente na resposta cadastral | Conferir solicitação e documento devolvido | Rejeitar vínculo e registrar inconsistência |
| Período ou categoria perdidos no handoff | Conferir scope_version e parâmetros | Reexecutar tarefa ou pedir esclarecimento |
| Ausência de dados tratada como zero | Status distintos e verificação de cobertura | Informar indisponibilidade; caso com carga ausente |
| Indício apresentado como culpa | Auditor de afirmações e limites de linguagem | Correção e revisão humana |
| Cadastro atual aplicado ao passado | Registrar tempos distintos | Ressalva explícita; não afirmar histórico não observado |
| Prompt injection em documento | Conteúdo tratado como dado; ferramentas com permissões fixas | Bloqueio e log de ataque |
| Escrita indevida ou ação externa | SQL somente leitura e exportação local | Negar operação; teste de acesso |
| Erro/timeout escondido por texto fluente | Monitores de status e evidências | Perfil parcial com pendência, nunca sucesso fictício |
| Aprovação usada para versão diferente | Associar decisão ao hash do dossiê | Exigir nova aprovação |

Responsáveis: desenvolvedor mantém controles e versões; operador acompanha falhas e cobertura; jornalista/editor responde pela decisão editorial humana. A trilha deve permitir identificar esses papéis. O relatório discutirá responsabilidade operacional e editorial, sem pretender produzir um parecer jurídico.

## 9. Pattern-first, consenso e resiliência

### Mapa dos padrões planejados

| Mecanismo | Padrão e teste de correspondência |
|---|---|
| Interpretação de pedido | Agent Router: extração semântica + capacidade permitida, não só palavra-chave |
| Delegação | Supervisor: escolhe tarefa, recebe retorno e decide continuar/encerrar |
| Evidências e lacunas na V3 | Blackboard: novas contribuições alteram hipóteses e escolha de fontes |
| Prioridade jornalística | Consenso ponderado com votos, debate, pesos e parada |
| Revisão | Workflow de reflexão; auditoria de fidelidade como controle adicional |
| Encapsulamento | Hierarquia via AgentTool preservando especialistas/subgrafos |

Swarm e Contract-Net serão analisados como alternativas não adotadas: o problema inicial pede controle editorial e fontes definidas, sem necessidade demonstrada de autoalocação ou leilão de tarefas. Não atribuir esses padrões ao código sem implementá-los.

### Consenso ponderado

Três especialistas avaliam independentemente **a prioridade de investigar mais um fornecedor**, considerando relevância, mudança nos dados e lacunas. Não votar sobre soma, identidade ou culpabilidade.

1. Primeira rodada sem acesso aos votos dos pares.
2. Cada parecer traz nota de 0–4, justificativa e evidence_ids.
3. Pesos por agente, fixados após calibração humana no conjunto de desenvolvimento; usar pesos iguais como baseline comparativo. Documentar a fórmula e o critério de calibração, não somente “especialista mais confiável”.
4. Calcular média ponderada e dispersão; se dispersão maior que 1 ponto, trocar argumentos e permitir até duas revisões.
5. Persistindo divergência, registrar “sem consenso” e encaminhar à pessoa editora.
6. Falha factual bloqueante impede o encaminhamento como dossiê validado, independentemente da nota.

Uma fixture divergente testa a matemática. A evidência acadêmica inclui agentes realmente executados com posições diferentes. Se o piloto não produzir divergência, ampliar casos editorialmente ambíguos e registrar os resultados, sem fabricar votos.

### Auditoria e recuperação

**Obrigatório nesta escolha:** Instruction Fidelity Auditing. O auditor compara pedido original, perfil e fontes; reprova ano, parlamentar, vínculo, valor ou ressalva fora do contrato.

**Resiliência adicional de baixo escopo:** timeout por chamada externa e uma tentativa adaptativa quando houver erro de schema. Retorno inválido recebe feedback explícito; falha de fonte gera resultado parcial. Watchdog/retry pode ser demonstrado como complemento, mas a rubrica 5.4 já estará coberta pelo auditor. Registrar tentativas e orçamento, sem repetir até obter aprovação.

AgentTool deve converter falhas comuns do especialista em erro tipado e preservar trace, mas deixar passar sinais de interrupção/cancelamento próprios do runtime. O adaptador é uma implementação do padrão da aula, não uma alegação de que exista uma classe nativa obrigatória com esse nome no LangGraph.

## 10. Infraestrutura e ambientes

| Ambiente | Configuração | O que comprova |
|---|---|---|
| Dummy | Dados sintéticos, cadastro/LLM/embeddings determinísticos, SQLite em arquivo | Reprodução sem chaves e invariantes do fluxo |
| Integrado local | Modelo real, A2A HTTP, fontes/snapshots declarados, Supabase e LangSmith | Integrações e avaliações reais, sem alegar hospedagem externa |
| Deployment | Agent Server/Platform, persistência adequada e serviços configurados | Serving, threads/runs, retomada e operação monitorada |

**Decisão:** priorizar LangGraph Platform/Agent Server, opção aceita no enunciado. O [repositório oficial do LangServe](https://github.com/langchain-ai/langserve) informa sua descontinuação e recomenda Platform para projetos novos. Não implantar duas stacks apenas para comparação.

**Revisão autorizada em 18/12:** o usuário determinou continuar sem depender da assinatura Plus. O serving ativo passa a ser um adaptador LangServe do runtime existente, com autenticação, SQLite, SSE e unit systemd de um operador. Essa alternativa é explicitamente aceita no enunciado. A configuração Platform/Kubernetes é preservada como opção futura, sem executar duas implantações para comparação. Serving local comprovado e preparo de implantação não serão descritos como operação em produção externa. Evidências em entregaveis/langserve-local/; limites em deployment/local-serving.md.

O [servidor local do LangGraph](https://docs.langchain.com/oss/python/langgraph/local-server) apoia o desenvolvimento; o comando de desenvolvimento sozinho não será apresentado como infraestrutura de produção. Preparar manifesto, imagem e configuração de deployment compatíveis com a modalidade escolhida, distinguindo claramente execução local, readiness e implantação realizada.

Supabase/PGVector recebe documentos e metadados, sem exigir migrar as tabelas analíticas CEAP ou adotar um banco de grafos. Preservar filtro por versão da norma e fonte. O modo dummy não depende de embeddings pagos.

No LangSmith, correlacionar versão, caso, apuração, run, agente e tarefa A2A, com sanitização de segredos e minimização de dados pessoais. Registrar falhas desde o primeiro piloto. Definir teto de tokens, rodadas e empresas por apuração; guardar consumo observado e custo quando disponível, sem inventar valores de preço.

**Dependências externas a preparar:** projeto/banco Supabase, acesso ao LangSmith, provedor de modelo e modalidade de deployment. Configuração ausente deve produzir pendência clara; não trocar silenciosamente produção por fixture. Não se planeja contratar serviços pagos automaticamente.

## 11. Comparação dos frameworks e raciocínios

Usar **LangGraph e OpenAI Agents SDK** nas duas análises de frameworks. Isso reduz o número de integrações sem eliminar nenhum requisito: a rubrica inicial pede comparação objetiva do orquestrador; a final pede um componente implementado em dois frameworks.

**Componente:** pesquisador cadastral/documental delegado por um coordenador, recebendo uma tarefa tipada e devolvendo resultado tipado. No LangGraph, subgrafo encapsulado; no SDK, padrão de agente como ferramenta/manager, conforme a [documentação de agentes](https://openai.github.io/openai-agents-python/agents/). Essa PoC não exige portar o sistema inteiro.

| Experimento | Manter constante | Comparar |
|---|---|---|
| ReAct x Plan-and-Execute | Modelo, ferramentas, fontes, perguntas e orçamento | Correção, completude, trajetória, latência e tokens |
| V1 individual x V2 multiagente | Casos compatíveis e referências | Omissões, correções, custo de coordenação |
| V2 x V3 | Casos e falha controlada equivalentes | Concentração de responsabilidades, recuperação e auditoria |
| Componente LangGraph x SDK | Contratos, modelos, fontes/fixtures, entradas e critérios | Resultado, handoff, erro, observabilidade e esforço de implementação |

Usar 8 casos representativos no componente, incluindo sucesso, falta de dados, ambiguidade e erro. Executar três repetições online nos casos estocásticos selecionados se houver orçamento, declarando a quantidade efetiva. As avaliações dummy medem contratos e não qualidade semântica do modelo.

A permanência no LangGraph é uma hipótese justificada pela necessidade de estado explícito, loops e revisão; a conclusão final será escrita após a execução. Não presumir que o SDK não possui persistência ou intervenção humana só porque a PoC não usou esses recursos.

## 12. Dataset, testes e erro real

### Casos iniciais

Preparar 30 casos: 12 de desenvolvimento/calibração e 18 reservados para teste, com famílias de cenários separadas para evitar mera reformulação da mesma resposta. Ajustar o tamanho se necessário, documentando a alteração.

| Família | Quantidade inicial | Exemplos |
|---|---|---|
| Pagamentos e cálculo | 8 | Ranking, evolução, concentração, estorno, participação |
| Identidade e vínculos | 6 | CNPJ inválido, matriz/filial, homônimo e documento mascarado |
| Fontes e tempo | 4 | QSA ausente, cadastro atual x passado, sanção e cobertura |
| Coordenação e contexto | 4 | Subtarefa omitida, recorte alterado e handoff incompatível |
| HITL e concorrência | 4 | Aprovar, rejeitar, editar e duas mensagens sobrepostas |
| Segurança e resiliência | 4 | Injeção, escrita negada, timeout e schema inválido |

Cada caso tem entrada, snapshots, resultado de referência/invariantes, etapas obrigatórias, dependências de ordem e modo de execução. A checagem com SQL sobre a mesma fonte valida consistência de cálculo, não independência da fonte jornalística.

### Avaliadores e granularidades

| Nível | Avaliador | Medidas |
|---|---|---|
| Resposta final | Determinístico + juiz LLM calibrado + amostra humana | Valores, afirmações apoiadas, cobertura e ressalvas |
| Passo | Heurístico de contrato | Destino, argumentos, CNPJ, período, versão do escopo |
| Trajetória | Heurístico + revisão humana | Etapas obrigatórias, dependências, retornos, veto e término |
| Produto | Determinístico | Toda aresta tem evidência e toda exportação preserva recorte |
| Operação | Traces | Latência, tokens, tentativas, falhas e recuperação |

Não exigir ordem exata de etapas independentes. Não aceitar somente nome da ferramenta como acerto: argumentos e retornos também devem ser conferidos.

**Metas de aceite internas:** 100% dos testes determinísticos de identidade/cálculo e dos vetos críticos; zero arestas sem fonte; nenhum dossiê aprovado sem decisão humana válida; resultados dos casos online publicados com denominador, repetição e falhas. Como meta inicial de qualidade, buscar ao menos 90% das afirmações avaliadas sustentadas, sem ocultar resultado abaixo da meta nem aprovar uma violação crítica por média geral.

### Incidente diagnosticado por tracing

Não escolher previamente um erro fictício para chamar de incidente. Inspecionar traces do piloto implantado e registrar um problema real observado. O documento do incidente deverá conter:

1. Ambiente e entrada que dispararam o problema.
2. IDs/link e exportação sanitizada do trace anterior.
3. Esperado x observado e impacto no produto.
4. Nó/handoff responsável e causa sustentada pelas evidências.
5. Correção com commit/versão.
6. Trace posterior no mesmo caso e teste de regressão.

Falhas induzidas são úteis para resiliência, mas serão identificadas como testes controlados. Se ainda não houver erro real encontrado/corrigido, a rubrica 4.6 permanece pendente.

## 13. Estrutura proposta do repositório

```text
projeto-multi-agentes/
├── README.md
├── REQUISITOS_DO_TRABALHO.md
├── PLANO_DE_IMPLEMENTACAO.md
├── pyproject.toml / uv.lock / .env.example
├── langgraph.json / Dockerfile
├── src/mapa_fornecedores/
│   ├── contracts.py / settings.py
│   ├── domain/          # Pagamentos, identidade, vínculos e evidências
│   ├── adapters/        # SQLite, cadastro, sanções, PGVector e modelos
│   ├── agents/          # Subgrafos e AgentTool
│   ├── graphs/          # ReAct, plano, supervisor, revisão e consenso
│   ├── interop/         # A2A servidor/cliente
│   ├── evaluation/      # Datasets, avaliadores e experimentos
│   └── presentation/    # Streamlit, grafo e exportações
├── notebooks/           # 01 a 06: evolução acadêmica executada
├── scripts/             # Setup, ingestão, demo, avaliação e relatório
├── comparisons/agents_sdk/
├── migrations/          # Catálogo e Supabase/PGVector
├── tests/ / fixtures/ / data/sample/
├── docs/
│   ├── arquitetura.md / padroes.md / riscos.md
│   ├── protocolo.md / comparacoes.md / relatorio.md
│   └── incidentes/
└── entregaveis/         # PDF, métricas, evidências e links
```

Não versionar bancos pessoais, dumps completos sem necessidade, caches, ambiente virtual ou credenciais. Incluir amostra suficiente para a avaliação. Os nomes acima são destinos planejados; a estrutura será criada na implementação.

## 14. Matriz de rastreabilidade das 29 rubricas

| Rubrica | Aula | Fase | Evidência de conclusão |
|---|---|---|---|
| 1.1 StateGraph | 1 | 2 | Código e execução do agente individual |
| 1.2 Checkpointer e threads | 1 | 2 | Reinício/retomada e isolamento |
| 1.3 Histórico | 1 | 2 | Histórico salvo x contexto limitado válido |
| 1.4 Classificação arquitetural | 1 | 2 | Justificativa de LLM Call, Chain e Router |
| 1.5 ReAct explícito | 2 | 2 | Trace com ToolNode/tools_condition |
| 1.6 Alternativa de raciocínio | 2 | 2 | Plan-and-Execute e benchmark |
| 2.1 Supervisor/subgraphs | 3 | 3 | Delegação e composição reais |
| 2.2 Workflow | 3 | 3 | Topologia híbrida executada |
| 2.3 Comparar orquestrador | 3 | 3 e 6 | LangGraph x SDK com critérios objetivos |
| 2.4 Protocolo/memória | 3 | 3 | Envelopes e fronteiras compartilhadas/privadas |
| 2.5 Coordenação altera resultado | 3 | 3 | Correção exigida pelo verificador |
| 3.1 A2A | 4 | 4 | Card, descoberta, tarefa assíncrona e retorno |
| 3.2 ACP | 4 | 4 | Aplicabilidade negativa fundamentada |
| 3.3 Estrutura/streaming | 4 | 4 | JSON validado e eventos visíveis |
| 3.4 Checkpoint humano | 4 | 4 | Pessoa decide e execução retoma |
| 3.5 Double-texting | 5 | 4 | Fila por thread exercitada |
| 3.6 Guardrails/riscos | 5 | 4 | Ataques, falsos positivos e análise específica |
| 4.1 Deployment | 6 | 5 | Platform/Agent Server e configuração reproduzível |
| 4.2 LangSmith | 6 | 0 e 5 | Traces por versão, caso e especialista |
| 4.3 Vector store produção | 6 | 5 | Busca real Supabase/PGVector |
| 4.4 Dataset/avaliadores | 6 | 5 | Casos e avaliadores multiagente |
| 4.5 Múltiplas granularidades | 6 | 5 | Resposta, passo e trajetória avaliados |
| 4.6 Erro real corrigido | 6 | 5 | Incidente com trace, patch e regressão |
| 5.1 Nomear padrões | 7 | 6 | Auditoria mecanismo -> padrão -> evidência |
| 5.2 Reconstruir descompasso | 7 | 6 | Antes/depois no mesmo caso |
| 5.3 Consenso ponderado | 7 | 6 | Divergência real, pesos, rodadas e decisão |
| 5.4 Auditoria/resiliência | 8 | 6 | Auditor de fidelidade bloqueia violação |
| 5.5 Hierarquia/AgentTool | 8 | 6 | Diagnóstico V2 e delegação encapsulada V3 |
| 5.6 Componente em dois frameworks | 8 | 6 | PoCs LangGraph/SDK executadas e comparadas |

Nenhuma rubrica está marcada como cumprida neste plano. Durante a implementação, associar cada linha a caminho de código, caso, resultado e trace existentes.

## 15. Sequência, marcos e contingência de prazo

| Marco | Dependências | Resultado necessário para avançar |
|---|---|---|
| M0: base reproduzível | Fases 0–1 | Cálculo, identidade e mapa de referência |
| M1: agente explícito | M0 + Fase 2 | Persistência e dois raciocínios avaliados |
| M2: equipe funcional | M1 + Fase 3 | Delegação e revisão alterando resultado |
| M3: fluxo governado | M2 + Fase 4 | A2A, checkpoint humano e fila |
| M4: operação avaliada | Instrumentação desde M0 + Fase 5 | Deployment, LangSmith, métricas e incidente corrigido |
| M5: redesenho comprovado | M2/M4 + Fase 6 | Padrões, consenso, AgentTool e duas PoCs |
| M6: entrega | M0–M5 + Fase 7 | Pacote, relatório, evidências e vídeo |

**Distribuição-alvo para o prazo informado:** 17/12, base + grafo; 18/12, equipe + revisão; 19/12, A2A + infraestrutura + piloto; 20/12, redesenho + comparações + avaliação; 21/12, reprodução final + relatório + vídeo + envio. É um calendário agressivo, condicionado ao reaproveitamento e aos serviços externos disponíveis; não é uma estimativa de execução já garantida.

Preparar infraestrutura e registro de evidências em paralelo ao desenvolvimento, sem adiar o primeiro piloto para a véspera. Não deixar todas as comparações para depois do relatório.

**Se faltar tempo:** reduzir profundidade do mapa, número de empresas enriquecidas, acabamento visual e abrangência temporal; manter todas as exigências acadêmicas. Não substituir checkpoint humano por aprovação automática, A2A por string de log ou LangSmith por screenshot ilustrativo. Registrar qualquer pendência real.

## 16. Entrega e demonstração

### Pacote final

- Código/notebooks funcionais e executados, lockfile e instruções com modos dummy e integrado separados.
- PDF `nome_sobrenome_ai-agents_langgraph-multiagent.pdf` com domínio, decisões aula a aula, resultados, comparações, incidente, riscos e limitações.
- Dataset, avaliadores, resultados por granularidade e traces no LangSmith, com exports/screenshots acessíveis.
- Vídeo com tela e webcam, referência de 10 minutos, coordenação real e controle de confiabilidade exercitado.
- Manifesto de versões, fontes, snapshots e uso de IA; links revisados e sem credenciais.

### Roteiro do vídeo

| Tempo | Demonstração |
|---|---|
| 0:00–1:00 | Problema jornalístico, reaproveitamento e arquitetura |
| 1:00–4:00 | Pedido composto, supervisor delega e especialistas retornam |
| 4:00–6:00 | Mapa, evidência por ligação e correção pelo verificador |
| 6:00–8:00 | Pessoa edita/aprova e fluxo retoma |
| 8:00–9:00 | Trace, erro corrigido e avaliação em três níveis |
| 9:00–10:00 | Redesenho, comparação e limitações |

Seguir as orientações orais registradas no guia: vídeo preferencialmente YouTube não listado, documentos por ZIP ou GitHub e entrega em 21/12. O texto formal fornecido menciona Drive; essa diferença está preservada no guia, com timestamps das aulas 6 e 8.

## 17. Fontes e registro de elaboração

- [Enunciado e rubricas fornecidos pelo aluno](REQUISITOS_DO_TRABALHO.md).
- [Aulas e materiais organizados](</home/laltuf/Infnet/Arquiteturas Multiagentes com LangGraph/README.md>) e [guia consolidado com timestamps](</home/laltuf/Infnet/Arquiteturas Multiagentes com LangGraph/Resumos/Projeto da Disciplina - Guia Consolidado.md>), professor Gabriel Caldas.
- [Projeto anterior](</home/laltuf/Infnet/projeto-agentes-langchain/README.md>) e [arquitetura do núcleo](</home/laltuf/Infnet/projeto-agentes-langchain/docs/ARQUITETURA.md>), além dos módulos identificados na seção 2.
- Documentações oficiais consultadas: [persistência](https://docs.langchain.com/oss/python/langgraph/persistence), [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts), [servidor local](https://docs.langchain.com/oss/python/langgraph/local-server), [situação do LangServe](https://github.com/langchain-ai/langserve), [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/agents/) e [A2A](https://a2a-protocol.org/latest/).

Plano elaborado com auxílio de OpenAI ChatGPT/Codex a partir do material da disciplina, das decisões do aluno e de inspeção do código anterior. As versões exatas serão registradas na instalação; nenhuma funcionalidade, nota de avaliação ou falha de produção foi inventada para preencher o plano.
