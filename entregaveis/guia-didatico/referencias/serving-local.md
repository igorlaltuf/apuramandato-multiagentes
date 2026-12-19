# Serving local sem assinatura de hospedagem

O enunciado aceita LangServe ou LangGraph Platform e pede sistema implantado ou pronto para implantação. A opção executada nesta etapa é LangServe sobre o grafo/runtime existentes, sob Uvicorn e systemd do usuário. Não depende de Docker nem da assinatura de hospedagem LangSmith. Modelos e integrações continuam sujeitos ao uso das APIs já configuradas.

## Operação

Com Python 3.12, uv e systemd do usuário disponíveis:

```bash
uv sync --frozen
uv run python scripts/install_local_serving.py --start
systemctl --user is-active mapa-langserve.service
curl http://127.0.0.1:8123/healthz
```

O modo padrão do instalador é integrado e exige a base CEAP já preparada em data/integrated. Para demonstrar sem APIs/dados reais: acrescentar --mode dummy. O instalador gera chave de acesso em ~/.config/mapa-fornecedores/serve.env, com permissão 0600, sem imprimi-la. Esse arquivo não integra o ZIP. Configurações de APIs continuam no mecanismo de configuração já autorizado; não se copia a chave OpenAI para a unit.

O serviço escuta somente em 127.0.0.1:8123, com um worker, diretório persistente e permissão de escrita limitada à pasta data do projeto. Não é habilitado automaticamente no login. Comandos para parar/reiniciar: `systemctl --user stop mapa-langserve.service` e `systemctl --user restart mapa-langserve.service`. O instalador pode ser repetido e preserva o token existente.

## Contratos e autorização

Todas as operações, schemas e dados exigem Authorization: Bearer com a chave local; healthz é público e não expõe dados do dossiê. O serviço não inicia com chave ausente/curta. Sua configuração é fixada no servidor; o cliente não escolhe banco, modelo, diretório, grafo ou configuração do runtime. Não há endpoint de trace público nem playground habilitado.

| Rota | Função |
|---|---|
| POST /investigate/invoke | Pedido tipado: thread_id, request_id, instruction e scope |
| POST /investigate/stream | Mesmo pedido, com eventos SSE dos nós efetivamente executados e resultado final |
| GET /investigate/input_schema | JSON Schema da entrada |
| GET /investigate/output_schema | JSON Schema da resposta |
| GET /threads/{thread_id} | Estado e hash do dossiê persistido |
| GET /requests/{request_id} | Resultado histórico daquele pedido, mesmo após a conversa avançar |
| POST /threads/{thread_id}/decision | Decisão explícita com ação, revisor e hash da versão |
| GET /openapi.json | Contratos do serviço, sob autenticação |

O pedido LangServe usa envelope `{"input": {...}}`. Uma repetição com o mesmo request_id e outro conteúdo é rejeitada. Uma segunda mensagem na thread fica queued e não recebe o dossiê da primeira como se fosse seu. Após resolver a revisão atual, repetir o pedido queued permite processá-lo. O runtime conserva a aprovação/rejeição e os hashes; o servidor não aprova automaticamente novos dossiês.

O recorte é conferido com o texto antes das consultas. Nomes inequívocos são resolvidos no catálogo CEAP; ambiguidade, nome desconhecido e conflito com o ID selecionado pedem esclarecimento. A pesquisa é alinhada à quantidade solicitada até dez empresas, respeitando um recorte parcial explicitamente pedido. O retorno request_resolution informa alterações e perguntas. A auditoria tem veto determinístico para escopo/cobertura incompatíveis e a decisão de aprovação revalida o conteúdo.

Decisões com hash incorreto recebem 409 e preservam o checkpoint. As respostas expõem o dossiê e os vereditos, sem prompts internos ou credenciais. O primeiro voto/parecer e as fontes permanecem no catálogo/checkpoint do backend. A identidade do revisor é declarada pelo operador autenticado; não há autenticação individual ou isolamento de uma equipe multiusuário homologados nesta versão.

## Validação executável

`uv run python scripts/check_local_serving.py --restart` realiza chamadas HTTP reais, executa uma investigação com dados/modelos reais, confere progresso, veredito e pausa humana, rejeita decisão com hash inválido e reinicia o processo para verificar persistência. Também lê o dossiê anteriormente aprovado e confere o hash sem reaplicar aprovação. Resultados: entregaveis/langserve-local/.

Esse comando faz chamadas às APIs no modo integrado. Ele não fabrica decisão humana e deixa o novo caso em revisão. Os testes automatizados usam dados sintéticos e cobrem autenticação, schemas, SSE, fila, idempotência e rejeição de versão incorreta.

## Alcance da evidência

É uma implantação local de um operador com serving funcional e configuração reproduzível. Não é hospedagem pública, homologação multiusuário ou evidência de operação em produção externa. O requisito de tracing de erro real em infraestrutura de produção continua distinguido dos incidentes locais já documentados; não é atendido por renomear tags de execução. A aceitação acadêmica dessa diferença cabe ao avaliador.

LangServe está descontinuado no upstream e foi mantido nesta fatia para atender à alternativa explícita do enunciado sem assinatura de hospedagem. Usa-se 0.3.3 com FastAPI e SSE definidos no lockfile; não se instala o extra server, cujo pin antigo de SSE conflita com o SDK A2A atual. A combinação efetiva foi instalada e testada. Para uma evolução operacional de longo prazo, os manifests Agent Server/Kubernetes continuam preservados, sem alegar que foram executados.

Fontes: [enunciado](../REQUISITOS_DO_TRABALHO.md), [LangServe oficial](https://github.com/langchain-ai/langserve). Credenciais e bancos ficam fora da entrega acadêmica.
