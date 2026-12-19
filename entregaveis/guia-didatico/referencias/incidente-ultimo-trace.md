# INC-008 — Pedido sobre Tabata executado sem filtro de deputado

Status: corrigido e reexecutado com o pedido original em uma conversa nova. Ambiente: Streamlit/runtime local com modelos, fontes e traces reais. Não é incidente em produção externa. A execução incorreta foi preservada.

O pedido “Os 5 maiores fornecedores da Tabata tem divida com a uniao?” foi executado em 18/12/2026 às 23:23, horário de São Paulo. Request 565d329e-ae31-4eff-9ab8-a97231c3d3a7, na conversa real-pilot-20261217-180511. A execução durou aproximadamente 95 segundos e parou em revisão humana, sem exceção técnica.

O escopo de entrada tinha deputy_id=null, limit=5 e enrich_limit=3. A consulta SQL fez ranking de fornecedores no recorte geral 2024–2025, com mais de um parlamentar, sem filtro do deputado. A base CEAP identifica Tabata Amaral pelo ID 204534. A aplicação não resolveu o nome do pedido nem exigiu esclarecimento antes da consulta.

Foram retornadas TAM, Pantanal Veículos, Gol, Facebook e Azul. Somente as três primeiras tiveram pesquisa de fontes; as duas últimas ficaram not_consulted. Esses resultados não identificam os cinco maiores fornecedores da Tabata e não respondem integralmente à pergunta.

O auditor determinístico retornou PASS por coerência com o escopo estruturado recebido. O auditor semântico também retornou PASS, declarou instruction_faithful=true e tratou a ausência de duas consultas como uma limitação transparente aceitável. Foi um falso aceite: transparência sobre uma omissão não equivale a atender à pergunta, e faltou comparar a pessoa mencionada com o filtro efetivamente executado.

Há ainda limitação de apresentação: o dossiê reúne dados e cobertura, mas os achados principais continuam genéricos sobre pagamentos, em vez de responder diretamente à pergunta sobre PGFN. As consultas usam snapshot de setembro de 2026 e não certificam situação atual, mesmo quando houver registros.

O dossiê principal aprovado anteriormente permanece arquivado e associado ao seu hash. Esta nova pergunta iniciou outra execução na mesma conversa; o estado atual da conversa não é mais aquele checkpoint aprovado. Não transferir a aprovação anterior ao novo dossiê.

Correção aplicada: request_scope.py resolve nomes inequívocos contra o catálogo CEAP, solicita esclarecimento para desconhecidos/ambíguos ou conflitos com o ID selecionado e ajusta ranking/pesquisa ao pedido dentro do limite de dez. Uma limitação parcial explicitamente solicitada é respeitada. A checagem determinística do auditor compara o pedido com o filtro e a cobertura, sem depender de PASS do modelo. Uma fonte solicitada indisponível vai para revisão humana. A aprovação também revalida esses critérios, bloqueando um PASS antigo armazenado. Cada novo pedido limpa o estado de trabalho e os eventos da execução anterior, mantendo os registros históricos.

O dossiê agora traz respostas PGFN por fornecedor e referência temporal, exibidas diretamente na interface. Não se converte ausência de registro em regularidade nem inscrição em irregularidade. Nomes só são resolvidos na cobertura do catálogo local; não há busca aproximada ou garantia de compreender toda formulação livre.

Regressão real: a mesma pergunta e o mesmo escopo de entrada (deputy_id=null, ranking 5, pesquisa 3) resultaram em deputy_id=204534 e pesquisa 5. Foram encontrados SJR Imóveis, Farol, Huevos, Ashlley e LFMB, com cinco consultas PGFN concluídas e cinco respostas explícitas. Quatro não tiveram registros e uma teve cinco registros na fotografia de 30/09/2026, sem afirmar situação atual. Verificadores determinístico e semântico retornaram PASS; resposta parou em revisão humana, sem aprovação automática. Protocolo por passo e trajetória passaram. Evidências em entregaveis/correcao-inc008/, com estado, dossiê, cobertura e trace.

O conjunto completo passou em 123 testes. As novas regressões cobrem a pergunta original, ambiguidade, ID conflitante, quantidade fora do limite, pesquisa parcial explícita, cobertura incompleta, reuso da conversa e veto à aprovação de PASS antigo indevido. O teste de serving também verifica a recuperação do resultado histórico de um pedido após a conversa avançar.

[Trace após a correção](https://smith.langchain.com/o/d018734c-9bf1-40b6-b0d7-2c3d5d46f8fe/projects/p/16032518-6157-49aa-8bc1-8d0dfb9bfd20/r/01a28c3f-fe8a-7111-aa9d-9d896b591cc2?poll=true).

[Trace real](https://smith.langchain.com/o/d018734c-9bf1-40b6-b0d7-2c3d5d46f8fe/projects/p/16032518-6157-49aa-8bc1-8d0dfb9bfd20/r/01a28c1c-57bd-75ff-8254-bde128a5232d?poll=true). Evidência com SQL, parâmetros, cobertura e veredito em entregaveis/diagnostico-ultima-execucao/result.json.
