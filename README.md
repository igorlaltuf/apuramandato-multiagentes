# ApuraMandato — Mapa de Fornecedores da Câmara

Sistema de apuração multiagente com LangGraph para pagamentos CEAP, fornecedores, relações cadastrais e dossiês com evidências. Um supervisor delega a analista, pesquisador, editor e auditor; o mapa é derivado de fatos tipados e a aprovação final depende de uma pessoa.

Conceitos para a apresentação, exemplos de perguntas e comparação com o Apura Cota: [como explicar o projeto](docs/como-explicar-o-projeto.md).

Roteiro em bullets para apresentar o projeto, com o que falar e mostrar em 12 passos: [PDF](entregaveis/guia-didatico/roteiro-apresentacao.pdf), [versão em texto](docs/roteiro-apresentacao-bullets.md) e [HTML com modo apresentação](entregaveis/guia-didatico/roteiro-apresentacao.html).

**Estado:** fluxo integrado com modelos e fontes reais, dossiê aprovado, avaliações LangSmith e comparações online preservadas. Serving LangServe local com autenticação, SSE, SQLite e reinício foi executado sem assinatura de hospedagem. Veja [estado da entrega](docs/ESTADO_DA_IMPLEMENTACAO.md), [operação local](deployment/local-serving.md) e [comparações](docs/comparacoes.md).

O [relatório técnico em PDF](entregaveis/igor_laltuf_ai-agents_langgraph-multiagent.pdf) e as evidências de avaliação estão neste repositório. A execução usa dados sintéticos por padrão; as bases reais e credenciais são configuradas separadamente.

## Instalar e demonstrar sem chaves

Com [Devbox](https://www.jetify.com/docs/devbox), o projeto fornece Python 3.12, uv e Graphviz, com versões resolvidas em `devbox.lock`:

```bash
devbox run setup
devbox run demo
```

`demo` força dados sintéticos, sem chaves. Para usar a configuração de dados reais já preparada no `.env`, execute `devbox run app`. Verificação: `devbox run test` e `devbox run lint`. O setup prepara somente `data/runtime` em modo dummy e não importa exemplos sobre os dados integrados. A validação em cópia limpa, sem credenciais, pode ser repetida com `uv run python scripts/check_devbox.py`.

Alternativamente, com Python 3.12 e [uv](https://docs.astral.sh/uv/) instalados:

```bash
uv sync --frozen
uv run mapa setup
uv run streamlit run app.py
```

Abra http://localhost:8501. A tela tem uma única caixa de pergunta, sem barra lateral, na paleta verde e creme do Apura Cota. No modo padrão, os dados são **sintéticos**, sem afirmar vínculos reais: experimente “Mapeie os 3 maiores fornecedores do deputado ID 101 em 2024 e 2025”. Durante a execução, o especialista ativo aparece com um avatar animado e um balão explicando sua tarefa. Ao terminar, são exibidos o mapa, os achados e o histórico resumido; evidências, tabelas e revisão humana ficam em seções expansíveis. Cada envio inicia uma busca independente, preservando as revisões anteriores. Após alterar módulos importados ou o tema durante o desenvolvimento, reinicie o Streamlit; os checkpoints ficam salvos em arquivo.

O botão **Histórico de pesquisas anteriores** permite reabrir mapa, achados e resumo de resultados salvos, sem executar os agentes outra vez. As próximas pesquisas desta interface entram automaticamente na lista; a lista persiste no SQLite e não importa automaticamente pedidos antigos da API/CLI. Uma instalação nova começa com o catálogo vazio.

Pela linha de comando:

```bash
uv run mapa investigate 'Mapeie fornecedores, pagamentos e cadastros' --deputy 101 --thread minha-apuracao
uv run mapa inspect minha-apuracao
uv run mapa decide minha-apuracao approve 'Nome da pessoa revisora'
```

Use `reject` para rejeitar. Para editar achados, passe `edit` e `--edits arquivo.json` contendo uma lista de textos. A saída será reauditada; alterações factuais sem suporte são corrigidas ou bloqueadas e exigem nova aprovação. Aprovação automatizada em teste nunca é registrada como revisão humana real.

Uma mensagem nova na mesma thread fica na fila enquanto houver revisão pendente. Depois de aprovar/rejeitar, use `uv run mapa next minha-apuracao` ou mantenha `uv run mapa worker` em outro terminal. O worker varre filas e recupera processos locais mortos; `uv run mapa worker --once` faz uma varredura única. Ele preserva revisões pendentes e não repete automaticamente pedidos que falharam. Abrir outra thread cria uma investigação independente. As exportações estão em `data/runtime/exports/`.

## Testar e avaliar

```bash
uv run pytest -q
uv run ruff check src tests scripts comparisons
uv run python scripts/evaluate.py
uv run python scripts/compare_frameworks.py
uv run python scripts/compare_reasoning.py
uv run python scripts/generate_notebooks.py
```

A avaliação dummy compara respostas e denominadores com referência CSV/Decimal independente do serviço SQL e registra resposta, passo e trajetória. O avaliador de coordenação confere argumentos de recorte, correspondência entre delegação e retorno, referências de evidência, fontes antes da edição e auditoria da última versão. A comparação executa LangGraph e OpenAI Agents SDK com modelos roteirizados em oito casos; não mede a qualidade de modelos online. Notebooks 01–06 registram a evolução e foram executados no modo dummy.

## A2A por HTTP

Terminal 1:

```bash
uv run uvicorn mapa_fornecedores.interop.server:app --host 127.0.0.1 --port 8091
```

Terminal 2:

```bash
MAPA_A2A_URL=http://127.0.0.1:8091 uv run mapa investigate 'Pesquise fornecedores' --deputy 101 --thread apuracao-a2a
```

O cliente descobre a Agent Card e recebe uma tarefa/artefato por streaming real usando A2A SDK 1.4. Testes exercitam também `input_required` e continuação da mesma tarefa. As tarefas A2A, os checkpoints e o catálogo de evidências são persistidos em SQLite. Recuperação automática de tarefas A2A interrompidas e isolamento de múltiplos usuários ainda exigem homologação operacional.

## Agent Server e implantação

O serving ativo sem assinatura de hospedagem usa LangServe sobre o runtime/checkpoints existentes:

```bash
uv sync --frozen
uv run python scripts/install_local_serving.py --start
curl http://127.0.0.1:8123/healthz
```

O instalador gera a chave local fora do projeto, sob permissão 0600; a API exige Bearer e mantém o checkpoint humano. O modo padrão integrado exige dados preparados; para demonstração sintética, acrescentar --mode dummy. Ver [contratos, aceitação real e limites](deployment/local-serving.md). É uma execução local de um operador; não se alega hospedagem externa ou validação multiusuário. LangServe é aceito no enunciado, embora descontinuado pelo upstream, e a combinação instalada está fixada/testada.

A alternativa Agent Server de desenvolvimento continua disponível:

```bash
uv sync --group deploy
uv run langgraph validate
uv run langgraph dev --no-browser --allow-blocking
```

O grafo `mapa_fornecedores` fica disponível em http://127.0.0.1:2024. Esse é um **servidor de desenvolvimento**. `langgraph.json` e o Dockerfile gerado pela CLI preparam deployment; a imagem de produção precisa ser construída e implantada em ambiente com permissões e serviços apropriados. Não foi apresentado um servidor de desenvolvimento como produção.

O streaming do Agent Server foi exercitado via SDK, com assistant, thread e run. Evidências locais: [registro HTTP](entregaveis/agent-server-local.json).

## Configurar integrações reais

Copie `.env.example` para `.env` e configure `MAPA_MODE=integrated`, um diretório de dados separado, o modelo, LangSmith e Supabase. É possível indicar `MAPA_CONFIG_FILE` com um arquivo já autorizado; somente variáveis selecionadas são lidas, sem copiar seu conteúdo ao repositório.

```bash
MAPA_DATA_DIR=data/integrated uv run python scripts/import_ceap.py /caminho/ceap_2024.csv --manifest data/manifests/ceap_2024.json
MAPA_DATA_DIR=data/integrated uv run python scripts/import_ceap.py /caminho/ceap_2025.csv --manifest data/manifests/ceap_2025.json
```

Para obter arquivos sem depender do diretório do projeto anterior: `uv run python scripts/download_ceap.py --years 2024 2025`. Esse download é explícito e gera manifestos com meses observados e hashes; não roda automaticamente no chat.

Os manifestos devem refletir fonte e cobertura efetivas. `ideDocumento` pode aparecer em várias linhas: a importação preserva os eventos por posição no snapshot, sem deduplicar parcelas indevidamente. Valores inválidos causam erro, em vez de virarem zero.

Execute a migração [PGVector](migrations/001_pgvector.sql) no Supabase e carregue um corpus aprovado com `scripts/ingest_documents.py corpus.json`. Documentos precisam de `source`, `version`, `text` e `approved=true`. O corpus sintético de testes não é normativa oficial. Para reaproveitar as sanções reais do projeto anterior, use `uv run python scripts/import_sanctions.py /caminho/ceap.db`. A exportação preserva referência e contexto e exclui pessoas físicas. Para uma carga nova, prepare `data/integrated/sanctions.json` com fonte, referência, cargas CEIS/CNEP e registros no contrato demonstrado pela fixture, usando registros reais e preservando contexto.

Credenciais inválidas ou serviços ausentes não provocam substituição silenciosa por fixtures. A integração documental/cadastral retorna indisponibilidade explícita. O piloto real em `entregaveis/piloto-dominio/` usa pagamentos reais e consultas cadastrais reais, mas não inferência LLM.

## Limites e fontes

O pesquisador também consulta autos de infração do **Ibama e ICMBio** e dívida ativa da União na **PGFN**. A interface e as exportações mostram a cobertura por fornecedor, com fonte, referência, registros e indisponibilidades. Veja [bases disponíveis, atualização e limites](docs/fontes-pesquisador.md).

- Pagamentos da CEAP não representam faturamento total empresarial.
- Nomes ou documentos mascarados não confirmam que duas pessoas sejam a mesma.
- Cadastro atual não comprova quadro societário no passado.
- Ausência de registro em snapshot não certifica regularidade.
- Valores e relações vêm de cálculos/evidências, não de uma votação entre modelos.
- Consenso ponderado decide apenas prioridade de aprofundamento; os votos dummy são identificados como roteirizados.

[Plano](PLANO_DE_IMPLEMENTACAO.md) · [requisitos e rubricas](REQUISITOS_DO_TRABALHO.md) · [arquitetura](docs/arquitetura.md) · [baseline](docs/baseline.md) · [riscos](docs/riscos.md) · [relatório](docs/relatorio.md).

Continuação do ApuraMandato da disciplina de LangChain. Implementação com auxílio de OpenAI ChatGPT/Codex, com base nos materiais de Gabriel Caldas e fontes citadas na documentação. Nenhuma nota, aprovação humana ou evidência de produção foi fabricada.

## Calibração e auditoria semântica

O modo integrado acrescenta auditoria editorial após as verificações determinísticas. O auditor usa GPT-4.1 e separa observações de falhas com trecho, ação e evidência; os demais agentes usam GPT-4o-mini. O [dossiê final](entregaveis/piloto-auditor-acionavel/dossier.md) recebeu aprovação humana aplicada ao checkpoint. Seis recortes reais de desenvolvimento foram avaliados no LangSmith, com referências numéricas independentes do agregador. A calibração do juiz e dos pesos ainda exige múltiplos pareceres humanos; casos de teste e artefatos sintéticos não substituem esses rótulos. Veja [formatos, comandos e limites](docs/calibracao.md).

A carga e recuperação remotas podem ser conferidas com `uv run python scripts/check_supabase.py`. O script valida conteúdo e proveniência contra o corpus local e grava `entregaveis/supabase-validacao.json`; não avalia a vigência histórica da norma.
