# Referências e uso de IA

## Materiais da disciplina

Gabriel Caldas. **Arquiteturas Multiagentes com LangGraph**, aulas 1–8, notebooks e transcrições disponibilizados pelo professor, 16/11–14/12/2026. Materiais organizados localmente em `/home/laltuf/Infnet/Arquiteturas Multiagentes com LangGraph`. Os vídeos não foram utilizados como fonte de análise nesta implementação.

Enunciado e template de 29 rubricas fornecidos pelo aluno, reproduzidos em `REQUISITOS_DO_TRABALHO.md`. Orientações orais de entrega e comparação de PoCs registradas nos resumos e no guia consolidado.

ApuraMandato, código e documentação do projeto de **Agentes Cognitivos com LangChain**, preservados no ZIP e manifesto de baseline.

## Documentação técnica consultada

- [LangGraph: visão geral](https://docs.langchain.com/oss/python/langgraph/overview): estado, nós, arestas e controle explícito.
- [LangGraph: persistência](https://docs.langchain.com/oss/python/langgraph/persistence): checkpoints por thread e stores entre conversas.
- [LangGraph: interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts): pausa, retomada e efeitos idempotentes.
- [LangGraph: servidor local](https://docs.langchain.com/oss/python/langgraph/local-server): ambiente de desenvolvimento.
- [LangSmith: avaliação](https://docs.langchain.com/langsmith/evaluation): datasets, avaliadores, experimentos e feedback de produção.
- [OpenAI Agents SDK: agentes e delegação](https://openai.github.io/openai-agents-python/agents/): manager e agentes como ferramentas.
- [A2A Protocol](https://a2a-protocol.org/latest/): Agent Card, tarefas, streaming e interoperabilidade.
- [LangServe](https://github.com/langchain-ai/langserve): situação de descontinuação e recomendação de Platform.

Também foram inspecionados os contratos e assinaturas das versões instaladas. Versões verificadas constam no `uv.lock`; a introspecção evitou usar exemplos antigos do SDK A2A como se ainda tivessem a mesma API.

## Fontes de dados

- CEAP: arquivos anuais da Câmara, com URLs, hashes e cobertura nos manifestos e catálogo de snapshots.
- Cadastro empresarial: BrasilAPI/Minha Receita, com data da consulta; não é snapshot societário histórico.
- CEIS/CNEP: snapshots reais do projeto anterior, referência 13/11/2026, com hashes e contexto original, restritos a documentos empresariais na exportação.
- Ato da Mesa 43/2009: corpus reaproveitado do projeto anterior, snapshot obtido em 07/11/2026. O texto consolidado em 2026 não é automaticamente a redação aplicável a cada despesa histórica; a limitação é preservada nos metadados.
- [Ibama/Pamgia — autos de infração](https://pamgia.ibama.gov.br/server/rest/services/app_dadosabertos/adm_auto_infracao_p/FeatureServer/0): consulta por CNPJ, com limitação da camada e deduplicação de atributos idênticos.
- [ICMBio — exportações de autos de infração](https://www.gov.br/icmbio/pt-br/dados-icmbio/dados_geoespaciais/mapa-tematico-e-dados-geoestatisticos-das-unidades-de-conservacao-federais): XLSX oficial consultado em 17/12/2026; a data da coleta não foi apresentada como referência da base.
- [PGFN — dados abertos da dívida ativa](https://www.gov.br/pgfn/pt-br/assuntos/divida-ativa-da-uniao/transparencia-fiscal-1/dados-abertos): arquivos SIDA e previdenciário do terceiro trimestre de 2026, com partições 202609. Fonte, hashes e cobertura nos manifestos.

Dados sintéticos em `data/sample` são exemplos do projeto e não afirmam fatos sobre empresas ou pessoas reais.

## Uso de IA

OpenAI ChatGPT/Codex foi usado para planejamento, implementação, testes, diagnóstico e documentação, em dezembro de 2026. As afirmações de execução são baseadas em comandos, testes e artefatos efetivamente produzidos. Modelos dummy e votos roteirizados são identificados; não foram apresentados como resultados de LLM real. O responsável pela entrega deve revisar fontes, decisões e resultados, além de registrar outros usos de IA realizados depois desta implementação.
