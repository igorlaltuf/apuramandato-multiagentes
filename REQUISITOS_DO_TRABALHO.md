# Projeto de Disciplina — Sistemas Multiagente com LangGraph

Este documento organiza os requisitos do enunciado para orientar a implementação, a documentação e a entrega do projeto. As listas representam tarefas a cumprir, e não funcionalidades já implementadas.

## 1. Objetivo e ponto de partida

Evoluir o agente desenvolvido na disciplina **Criação de Agentes Cognitivos com LangChain** para um sistema multiagente avaliável, com estado explícito, coordenação, interoperabilidade, governança, infraestrutura de produção e monitoramento.

- Manter o mesmo domínio do projeto anterior; não escolher um domínio novo.
- Partir do agente único já funcional, com raciocínio, ferramentas, memória e avaliação documentada.
- Reimplementar primeiro esse agente como grafo e depois compô-lo com agentes especializados.
- Justificar a divisão de responsabilidades por necessidades reais do domínio.
- Reutilizar RAG e memória vetorial existentes como componentes, ferramentas ou nós; não é necessário reconstruir a mecânica de indexação e recuperação ensinada anteriormente.
- Desenvolver as etapas de forma cumulativa: cada etapa parte do resultado das anteriores.

## 2. Etapa 1 — Do agente ao StateGraph

### Implementação e análise

- [ ] Reimplementar o agente anterior usando `StateGraph`, com estado, nós e arestas explícitos que reproduzam seu raciocínio.
- [ ] Substituir a memória de sessão única por persistência entre execuções, usando checkpointer e threads.
- [ ] Demonstrar que uma conversa interrompida pode ser retomada com seu estado preservado.
- [ ] Gerenciar o histórico com trimming, filtering ou merging para controlar a janela de contexto.
- [ ] Classificar a arquitetura inicial no espectro **LLM Call, Chain ou Router**, justificando a classificação antes da reconstrução do loop de raciocínio.
- [ ] Reconstruir o ciclo **ReAct** com `ToolNode`, `tools_condition` e arestas condicionais.
- [ ] Se o conjunto de ferramentas crescer, fixar a ordem de chamada quando houver redução mensurável de latência ou implementar pré-seleção semântica quando o conjunto for grande demais para os prompts.
- [ ] Implementar pelo menos uma alternativa: **Reflexion** ou **Plan-and-Execute**.
- [ ] Comparar a alternativa com o ReAct reconstruído e justificar qual se adequa melhor ao domínio.

### Evidências exigidas

- StateGraph funcional.
- Persistência e retomada entre execuções.
- ReAct operando via `ToolNode` e `tools_condition`.
- Alternativa de raciocínio implementada, resultados comparativos e justificativa escrita.

## 3. Etapa 2 — Composição multiagente e coordenação

### Implementação e análise

- [ ] Identificar pelo menos um papel especializado cuja separação tenha benefício técnico real.
- [ ] Criar pelo menos um segundo agente para esse papel.
- [ ] Implementar uma arquitetura **supervisor com subgraphs no LangGraph**.
- [ ] Demonstrar o agente principal delegando ao especialista e compondo o resultado recebido.
- [ ] Implementar pelo menos um padrão de workflow: **rede, reflexão, sequencial, hierárquico ou híbrido**.
- [ ] Comparar LangGraph com pelo menos um entre **AutoGen, TaskWeaver ou OpenAI Agents SDK**, usando critérios objetivos.
- [ ] Justificar a permanência no LangGraph com base na comparação e nas necessidades do sistema.
- [ ] Definir um protocolo explícito de cooperação, incluindo o que é memória compartilhada e o que permanece privado a cada agente.
- [ ] Implementar verificação cruzada entre dois agentes **ou** avaliar um cenário de roteamento supervisionado de ponta a ponta.
- [ ] Demonstrar como a coordenação altera o resultado do sistema.

### Evidências exigidas

- Execução real de delegação e composição de resultados.
- Justificativa da arquitetura e da escolha do orquestrador.
- Demonstração real do mecanismo de cooperação, verificação cruzada ou roteamento supervisionado.

## 4. Etapa 3 — Interoperabilidade, confiabilidade e governança ética

### Implementação e análise

- [ ] Implementar pelo menos uma troca de mensagens entre agentes seguindo convenções do **A2A**, incluindo cartões de agente e negociação assíncrona de tarefas. A troca pode ocorrer internamente ao sistema.
- [ ] Avaliar por escrito se um protocolo de transação econômica como **ACP** se aplica a alguma interação do domínio, justificando a conclusão positiva ou negativa.
- [ ] Garantir saída estruturada.
- [ ] Transmitir resultados em streaming ao longo do fluxo quando isso fizer sentido para a experiência do usuário.
- [ ] Implementar pelo menos um checkpoint humano usando as modalidades **interrupt, authorize e resume**.
- [ ] Permitir que uma pessoa aprove, rejeite ou edite uma decisão durante a execução.
- [ ] Exercitar o checkpoint com uma pessoa real em uma execução do sistema.
- [ ] Definir uma estratégia explícita de double-texting para requisições concorrentes ou sobrepostas: rejeitar, enfileirar, interromper ou reverter a execução em andamento.
- [ ] Aplicar guardrails concretos: restrições preemptivas de design, monitores em tempo real e fallback humano.
- [ ] Analisar os riscos de autonomia versus controle humano.
- [ ] Analisar o potencial de decepção entre agentes ou em relação ao usuário.
- [ ] Definir responsabilidades quando um agente agir de forma inesperada.
- [ ] Relacionar a análise ética aos comportamentos e pontos de falha reais do sistema.

### Evidências exigidas

- Checkpoint humano exercitado em execução real.
- Análise escrita de riscos específicos do sistema e dos guardrails aplicados aos pontos de falha identificados.

## 5. Etapa 4 — Produção, testes e monitoramento

### Implementação e análise

- [ ] Configurar deployment do sistema ou de uma fatia representativa com **LangServe ou LangGraph Platform**.
- [ ] Usar assistants, threads e runs quando aplicável ao domínio.
- [ ] Se houver recuperação de conhecimento, usar vector store de produção com **Supabase e PGVector**, em vez de índice local em memória.
- [ ] Instrumentar todo o sistema com **LangSmith**.
- [ ] Construir datasets de avaliação adequados à coordenação multiagente.
- [ ] Escolher avaliadores humanos, heurísticos ou LLM-as-judge conforme os critérios avaliados.
- [ ] Avaliar a resposta final, passos individuais e a trajetória completa, incluindo transições entre agentes.
- [ ] Monitorar a execução em produção com tracing.
- [ ] Diagnosticar e corrigir pelo menos um erro real identificado pelos traces; não basta descrever um erro hipotético.
- [ ] Registrar evidências do erro, do diagnóstico e da correção.

### Evidências exigidas

- Sistema implantado ou pronto para implantação, instrumentado com LangSmith.
- Dataset e resultados em mais de uma granularidade, contemplando resposta, passo e trajetória.
- Evidência de tracing de pelo menos um erro real diagnosticado e corrigido na infraestrutura de produção.

## 6. Etapa 5 — Síntese pattern-first e redesenho arquitetural

### Implementação e análise

- [ ] Auditar cada decisão de coordenação: roteamento, delegação, compartilhamento de estado e resolução de divergências.
- [ ] Nomear o padrão correspondente a cada mecanismo: **Agent Router, Supervisor, Swarm, Blackboard, Contract-Net ou Consenso**. Não é necessário implementar todos os padrões; é necessário classificar corretamente os mecanismos usados.
- [ ] Identificar descompassos entre os padrões declarados e a implementação real.
- [ ] Reconstruir pelo menos uma parte para corresponder efetivamente ao padrão nomeado, documentando o descompasso e a correção.
- [ ] Implementar **consenso ponderado** em pelo menos um ponto em que dois ou mais agentes possam divergir de fato.
- [ ] Documentar o critério de ponderação e de resolução da divergência.
- [ ] Adicionar pelo menos uma camada de auditoria ou resiliência: agente auditor com **Instruction Fidelity Auditing** ou **Watchdog Timeout com retry adaptativo**.
- [ ] Tratar a versão anterior ao redesenho como um agente monolítico e diagnosticar limitações arquiteturais reais, como concentração de carga cognitiva e ponto único de falha.
- [ ] Concluir o redesenho hierárquico, encapsulando os agentes especializados como **AgentTool**.
- [ ] Comparar pelo menos um componente representativo em **duas implementações de frameworks diferentes**, por exemplo LangGraph e CrewAI.
- [ ] Justificar a escolha do framework em função da arquitetura final e da maturidade de design alcançada.

### Evidências exigidas

- Auditoria escrita relacionando mecanismos aos padrões arquiteturais.
- Pelo menos uma parte reconstruída para implementar corretamente o padrão nomeado.
- Consenso ponderado e camada de auditoria ou resiliência implementados.
- Redesenho hierárquico com AgentTool concluído.
- Comparação de um componente implementado em dois frameworks e justificativa escrita.

## 7. Entregáveis finais

### 7.1. Código e/ou notebooks completos

**Formato:** scripts e/ou notebooks, acompanhados das instruções e dependências necessárias à reprodução.

- [ ] Código funcional, organizado e reprodutível.
- [ ] Todos os scripts ou notebooks necessários para reproduzir os resultados, da migração para StateGraph ao redesenho pattern-first final.
- [ ] Execução sem dependências ocultas.
- [ ] Alternativas dummy funcionais para avaliação do professor quando houver APIs ou credenciais.

### 7.2. Relatório técnico

**Formato:** PDF com o nome obrigatório:

```text
nome_sobrenome_ai-agents_langgraph-multiagent.pdf
```

Conteúdo exigido:

- [ ] Caracterização do domínio e da decomposição multiagente.
- [ ] Decisões técnicas e justificativas, aula a aula, da reconstrução do grafo ao redesenho pattern-first.
- [ ] Resultados de avaliação no LangSmith em múltiplas granularidades.
- [ ] Erro real de produção diagnosticado e corrigido.
- [ ] Análises comparativas de raciocínio, orquestradores e frameworks exigidas nas etapas.
- [ ] Limitações e possíveis melhorias.
- [ ] Evidências de execução: screenshots, logs e saídas do LangSmith.
- [ ] Referências e citações das fontes utilizadas, incluindo ferramentas de IA.

### 7.3. Registro de avaliação e monitoramento no LangSmith

**Formato:** registros no LangSmith contendo dataset, avaliadores, resultados e traces, com suas evidências disponíveis na entrega.

- [ ] Dataset de avaliação multiagente.
- [ ] Avaliadores escolhidos e critérios utilizados.
- [ ] Relatório de performance por resposta, passo e trajetória.
- [ ] Tracing do erro real de produção, com evidências de diagnóstico e correção.

### 7.4. Vídeo de demonstração e defesa

**Formato:** gravação com a tela do trabalho e a imagem da webcam, disponibilizada por link do Google Drive do aluno Infnet.

O vídeo deve mostrar:

- [ ] Sistema em execução pela linha de comando ou por interface Streamlit.
- [ ] Coordenação real: supervisor ou router delega uma tarefa a um especialista e compõe o resultado de volta.
- [ ] Pelo menos uma evidência de produção ou confiabilidade: checkpoint humano exercitado, guardrail acionado, watchdog/retry recuperando uma chamada ou auditor sinalizando um problema.
- [ ] Execução efetiva; texto ou narração de uma coordenação não substituem a demonstração.

Orientações para gravação e envio:

- [ ] Usar ferramenta que grave tela e webcam, como Loom ou OBS.
- [ ] Gravar em ambiente calmo, com áudio compreensível e sem distrações.
- [ ] Manter a webcam ligada, com boa iluminação e enquadramento claro.
- [ ] Revisar imagem e áudio antes de enviar.
- [ ] Fazer upload no Google Drive do aluno Infnet.
- [ ] Configurar o acesso como **qualquer pessoa com o link pode visualizar**.
- [ ] Enviar o link conforme as instruções da atividade.

## 8. Uso de inteligência artificial e integridade acadêmica

O uso de IA é incentivado (**sinal verde**), desde que todas as fontes e ferramentas utilizadas sejam devidamente citadas.

- [ ] Citar as ferramentas de IA e demais fontes utilizadas.
- [ ] Verificar a precisão das informações e dos resultados gerados por IA.
- [ ] Considerar possíveis vieses e imprecisões nas respostas.
- [ ] Assumir responsabilidade pelo conteúdo entregue.

O uso de IA sem a devida citação é considerado má conduta acadêmica e está sujeito ao código disciplinar.

**Registro de elaboração deste documento:** requisitos organizados com auxílio de IA (OpenAI, ChatGPT/Codex), a partir do enunciado fornecido pelo aluno nesta conversa, em 16/12/2026. Este registro se refere à organização deste documento; os demais usos de IA no projeto também devem ser registrados.

## 9. Critério geral de qualidade

Código funcional, isoladamente, não é suficiente. A avaliação considera também a qualidade da análise, a coerência das decisões técnicas, a capacidade de justificar escolhas e as evidências reais de execução, avaliação e monitoramento.

## 10. Template de Rubrica para ser utilizado com a extensão Rubricator

As 29 rubricas abaixo estão agrupadas nas cinco competências da atividade. Para cada item, selecionar apenas uma das duas opções de avaliação. Nenhuma opção foi marcada antecipadamente.

### 1. Construir agentes individuais como grafos de estado com LangGraph

#### Rubrica 1.1

O aluno construiu um grafo com estado usando StateGraph, nodes e edges reproduzindo o raciocínio do agente construído em Criação de Agentes Cognitivos com LangChain?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 1.2

O aluno persistiu o estado do agente entre execuções com checkpointer e threads?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 1.3

O aluno gerenciou o histórico de mensagens do grafo com técnicas de trimming, filtering ou merging?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 1.4

O aluno classificou a arquitetura do grafo entre LLM Call, Chain e Router, justificando a posição do próprio agente nesse espectro?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 1.5

O aluno reconstruiu o ciclo de raciocínio ReAct no LangGraph com ToolNode e tools_condition?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 1.6

O aluno implementou pelo menos uma arquitetura alternativa de raciocínio (Reflexion ou Plan-and-Execute) e a comparou com o ReAct, justificando qual se encaixa melhor no domínio escolhido?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

### 2. Implementar arquiteturas de coordenação multiagente com LangGraph

#### Rubrica 2.1

O aluno implementou uma arquitetura supervisor com subgraphs no LangGraph, compondo pelo menos um agente especializado adicional?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 2.2

O aluno implementou pelo menos um dos cinco padrões de workflow multiagente (rede, reflexão, sequencial, hierárquico ou híbrido) com StateGraph?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 2.3

O aluno comparou o LangGraph com outro orquestrador multiagente e justificou a escolha para o próprio sistema?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 2.4

O aluno estruturou um protocolo de cooperação com memória compartilhada entre os agentes do sistema?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 2.5

O aluno implementou um mecanismo de verificação cruzada entre agentes ou avaliou um cenário de roteamento supervisionado de ponta a ponta no próprio domínio, com evidência de que a coordenação mudou o resultado?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

### 3. Avaliar protocolos de interoperabilidade, confiabilidade e governança ética em sistemas multiagente

#### Rubrica 3.1

O aluno estruturou a comunicação entre agentes seguindo as convenções do protocolo A2A?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 3.2

O aluno avaliou se um protocolo de transação econômica como o ACP se aplicaria ao próprio sistema, justificando a conclusão por escrito?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 3.3

O aluno produziu saída estruturada e, quando pertinente, em streaming ao longo do fluxo multiagente?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 3.4

O aluno projetou pelo menos um ponto de checkpoint humano com as modalidades interrupt, authorize e resume, exercitado em uma execução real?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 3.5

O aluno definiu uma estratégia explícita para double-texting ou multitarefa no próprio sistema?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 3.6

O aluno aplicou guardrails éticos e de segurança e avaliou, com evidência específica do próprio sistema, riscos de autonomia, decepção e responsabilização?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

### 4. Configurar a infraestrutura de produção e o ciclo de testes de sistemas multiagente

#### Rubrica 4.1

O aluno configurou o deployment do sistema com LangServe ou LangGraph Platform?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 4.2

O aluno instrumentou o sistema com observabilidade via LangSmith?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 4.3

O aluno estruturou um vector store de produção com Supabase e PGVector, quando o domínio exigiu recuperação de conhecimento?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 4.4

O aluno construiu um dataset e avaliadores adequados a um sistema multiagente?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 4.5

O aluno avaliou a performance do sistema em mais de uma granularidade (resposta, passo e trajetória)?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 4.6

O aluno monitorou o sistema em produção com tracing e diagnosticou e corrigiu pelo menos um erro real?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

### 5. Aplicar padrões arquiteturais na composição de sistemas multiagentes

#### Rubrica 5.1

O aluno nomeou explicitamente, para cada mecanismo de coordenação do sistema, o padrão arquitetural correspondente (Agent Router, Supervisor, Swarm, Blackboard, Contract-Net ou Consenso)?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 5.2

O aluno reconstruiu pelo menos uma parte do sistema para que ela correspondesse de fato ao padrão nomeado?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 5.3

O aluno introduziu um mecanismo de consenso ponderado em pelo menos um ponto de divergência real entre agentes?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 5.4

O aluno implementou um agente auditor com o padrão Instruction Fidelity Auditing ou um padrão de resiliência como Watchdog Timeout e retry adaptativo?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 5.5

O aluno diagnosticou as limitações arquiteturais da versão anterior do sistema e a redesenhou como um sistema hierárquico com AgentTool?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica

#### Rubrica 5.6

O aluno elaborou a arquitetura pattern-first resultante comparando pelo menos um componente em dois frameworks diferentes, justificando a escolha por escrito?

- [ ] Não demonstrou o item de rubrica
- [ ] Demonstrou o item de rubrica
