# Continuidade e baseline

O projeto evolui o ApuraMandato de LangChain. O [snapshot](baseline-langchain.zip) contém 106 arquivos; o [manifesto](baseline-manifest.json) registra SHA-256 d7cd41f7c3aa0dcc51c9ee22834ce7771b0f969b730c672c7b101fca8c2eab9e. Credenciais, bancos e caches não entram no snapshot.

A V0 foi extraída em data/runtime/baseline-v0 após conferir o hash e executada pelo Python original de /home/laltuf/Infnet/projeto-agentes-langchain/.venv/bin/python. Seus módulos não foram alterados. O worker externo coleta saídas, trajetórias, métricas e referências.

O preparador exporta as linhas CEAP originais persistidas: 173.961 de 2024 e 209.081 de 2025. Valores e denominadores são preservados; documentos pessoais ficam vazios sem remover pagamentos. O banco é construído pelas funções originais. Cache e banco não entram no ZIP acadêmico.

Nos mesmos pedidos compostos H01–H04, a V0 escolheu um cruzamento por categoria que exigia seleção anterior dos CNPJs. Pediu esclarecimento e não completou a sequência: 0/4 pedidos concluídos, com uma chamada ao juiz por caso e sem erro Python. O avaliador compara valores do deputado selecionado, não pagamentos globais. Isso evidencia uma limitação da interface/orquestração desses pedidos; não comprova erro de cálculo da V0 nem superioridade geral da V3. [Resultados e traces](../entregaveis/comparacao-online-v0/result.json).

RAG e memória episódica opcionais foram desligados. Modelo: GPT-4o-mini; juiz: GPT-4.1; modo online ativo, cache HTTP original desligado. Chaves autorizadas são herdadas pelo ambiente do subprocesso sem persistência no cache.

Para reproduzir: executar scripts/prepare_baseline_v0.py no Python novo, depois scripts/baseline_v0_worker.py no Python original, com cwd no snapshot. Passar --cases e --output absolutos; configurar APURAMANDATO_DB para o banco do cache, MODO_OFFLINE=false, USAR_CACHE_API=false, MODELO_AGENTE=gpt-4o-mini e MODELO_JUIZ=gpt-4.1. Fornecer chaves pelo ambiente. O ambiente antigo não é distribuído, uma dependência explícita desta reprodução.

| Versão | Mecanismo | Evidência |
|---|---|---|
| V0 | Agente/middleware originais | Snapshot e benchmark online |
| V1 | ReAct e Plan-and-Execute explícitos | Execuções dummy e online |
| V2 | Supervisor e subgrafos com estado passivo | Benchmark online completo |
| V3 | AgentTool e Blackboard ativo | Benchmark online, aprovação humana e avaliações |

O núcleo anterior já usava create_agent sobre LangGraph. A versão nova expõe StateGraph, ferramentas, persistência, especialistas e coordenação. A implementação em centavos é nova; não se alega portabilidade sem alterações. Módulos de referência: investigation_flow, identity, data, sanctions e verification.
