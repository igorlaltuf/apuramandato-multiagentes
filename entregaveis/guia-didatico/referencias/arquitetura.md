# Arquitetura implementada

O núcleo de domínio é independente do framework: `domain/payments.py` calcula métricas em centavos, `domain/dossier.py` compõe relações verificáveis e audita a projeção e `adapters/store.py` mantém evidências imutáveis. O grafo do mapa é uma projeção dos dados, não um grafo inventado pela LLM.

`graphs/react.py` implementa StateGraph com mensagens, ToolNode e tools_condition. O estado completo pode ser salvo enquanto o contexto enviado ao modelo é limitado por trimming. O contador local de tokens é aproximado, explicitado no código; não substitui os tokens de uso retornados pelo provedor.

A arquitetura evolui de LLM Call (transformação isolada) para Chain (gerar perfil e verificar em sequência), Router (intenção estruturada e whitelist) e agente ReAct (decisão iterativa sobre ferramentas). Um ReAct completo não deve ser classificado como uma simples LLM Call só porque usa um mesmo modelo.

O supervisor chama subgrafos de analista, pesquisador, editor e auditor. O analista e o pesquisador executam loops ReAct; o editor gera os dados estruturados a partir da evidência e, em modo integrado, elabora perguntas com o modelo. O auditor verifica valores, escopo, instrução e relações contra a projeção canônica. Após a verificação canônica, o modo integrado chama um juiz semântico independente, confere suas referências e devolve a crítica ao editor para correção. Há testes com respostas simuladas e pilotos com modelo e fontes reais; a calibração humana do juiz permanece pendente. O auditor não é certificado de veracidade da fonte.

O pesquisador reúne cadastro/QSA, CEIS/CNEP, documentos CEAP, autos Ibama/ICMBio e dívida ativa PGFN. A consulta Ibama usa a Pamgia quando não há CSV local; ICMBio e PGFN usam exportações oficiais indexadas em um SQLite separado, com WAL e cargas atômicas. A evidência preserva o resultado de cada fonte, cobertura e referência. Esses campos chegam ao editor e ao auditor e são comparados com a projeção canônica; a interface e o dossiê mostram a cobertura por fornecedor. Ver [fontes e atualização](fontes-pesquisador.md).

Cada worker troca envelopes com remetente, destinatário, tarefa, hash do escopo, status e evidências. O supervisor limita a ordem às dependências elegíveis; a decisão LLM integrada deve respeitar essas dependências. Esse controle reduz autonomia por decisão de engenharia.

```mermaid
flowchart LR
    R[Router] --> S[Supervisor]
    S --> A[Analista StateGraph]
    S --> P[Pesquisador StateGraph / A2A]
    A --> S
    P --> S
    S --> B[Blackboard V3]
    B --> S
    S --> E[Editor StateGraph]
    E --> S
    S --> V[Auditor StateGraph]
    V --> S
    S --> C[Consenso de prioridade]
    C --> S
    S --> H[Interrupt de revisão humana]
    H -->|editar| V
    H -->|aprovar/rejeitar| F[Fim]
```

A V3 encapsula especialistas como AgentTool, contendo falhas conhecidas de contrato, rede e orçamento e preservando sinais de interrupção. A V2 invoca subgrafos sem essa fronteira. Teste controlado aplica a mesma falha a ambas e verifica erro na V2 e encerramento com fallback humano na V3. Isso demonstra contenção, não recuperação automática da fonte.

O modo local usa SQLite de arquivo para checkpoints, fila e evidências. O Agent Server fornece seu runtime de checkpoints; o catálogo analítico continua explícito. As tarefas A2A também são persistidas em SQLite; a continuação do mesmo ID após reinício foi verificada, mas recuperação automática de tarefas interrompidas em execução e operação distribuída externa ainda exigem homologação.

A interface usa uma única caixa de texto, sem barra lateral, com a paleta do Apura Cota preservada em `.streamlit/config.toml`. O nome do parlamentar é resolvido no workflow; a entrada extrai anos/intervalos, ID explícito, CNPJ e categorias reconhecidas. Sem período, usa os dois anos mais recentes carregados; o padrão é ranking/pesquisa de cinco fornecedores, ajustado à quantidade reconhecida pelo resolvedor. Categorias ambíguas e IDs conflitantes pedem esclarecimento. A interpretação é delimitada por esses padrões, não uma garantia de compreensão de qualquer texto livre.

O avatar animado e o balão de atividade usam eventos reais de atualização do grafo: o destino anunciado pelo supervisor identifica o próximo especialista, e um retorno não mantém o especialista anterior marcado como ativo. Falhas, esclarecimentos e interrupção humana encerram a animação; o resultado mostra o mapa primeiro e detalhes em expansores. Cada envio cria uma nova conversa, preservando checkpoints/revisões anteriores e evitando que uma revisão pendente bloqueie outra busca. Essa escolha da interface não altera a fila por conversa da API/CLI. Animações respeitam a preferência de movimento reduzido. Não há publicação externa automática. Exportações em rascunho/revisão estão rotuladas; aprovação não é condição para inspecionar o material durante a revisão.

Nas ligações de pagamentos, o mapa exibe valor em reais seguido das categorias entre parênteses. As categorias são apuradas para o mesmo par parlamentar/fornecedor, anos, filtro de categoria e snapshots das evidências; a soma é conferida contra o valor da aresta. Múltiplas categorias são listadas juntas. Para snapshots antigos sem linhas disponíveis, somente informações preservadas e compatíveis na evidência podem ser usadas; caso contrário, o mapa indica categoria não disponível. Esse enriquecimento é de apresentação e não altera o conteúdo/hash do dossiê aprovado.

Ao final da página, “Histórico da busca” apresenta uma pipeline com avatares e resumos do supervisor, analista, pesquisador, editor, auditor, consenso de prioridade e revisão humana. A projeção usa os eventos e resultados do pedido atual, sem novas chamadas a modelos ou bases. Passagens repetidas são preservadas; o parecer atual não é atribuído retroativamente a auditorias anteriores. Falhas e esclarecimentos não geram etapas fictícias, e a revisão humana permanece pendente até uma decisão registrada. O JSON original fica em um expansor de detalhes técnicos. A tabela `requests` continua preservando os pedidos anteriores; essa seção resume a execução atualmente exibida.

O mapa agrupa visualmente fornecedores de mesmo nome em um cartão, identificando cada CNPJ completo e sua raiz dentro dele. Pagamentos e registros mantêm os CNPJs separados, com portas por CNPJ e rótulos explícitos nas setas de cartões agrupados; o agrupamento nominal não afirma identidade entre empresas. Raízes não ocupam retângulos separados. Relações QSA são exibidas da empresa para o nome cadastrado, no extremo direito, com o rótulo “Sócio/administrador no cadastro consultado”. Ocorrências de pessoas não são deduplicadas por nome. Essa projeção fica em `presentation/graph.py`; não muda os nós/relações canônicos, valores, evidências, auditorias ou hashes dos dossiês preservados.

O ambiente de desenvolvimento também é reproduzível com `devbox.json`/`devbox.lock`: Python 3.12, uv e Graphviz fornecidos pelo Devbox, dependências Python fixadas no `uv.lock`. O setup prepara exemplos apenas no diretório dummy. A checagem `scripts/check_devbox.py` usa uma cópia sem `.env`, credenciais, dados reais ou ambientes virtuais e verifica setup, suíte, lint e HTTP do Streamlit.

O mapa usa um componente Streamlit v2 com SVG gerado por Graphviz e sanitizado por lista de elementos/atributos permitidos. O quadro permite arraste, zoom e ajuste sem tela cheia, com botões e navegação por teclado; não carrega bibliotecas externas. HTML/CSS/JS do componente são estáticos; o SVG é passado como dado. Graphviz é fornecido pelo Devbox; sem o executável, a apresentação recorre ao gráfico nativo e identifica a limitação de navegação. O SVG é cacheado por conteúdo do DOT. Streamlit mínimo 1.68 acompanha o componente validado.

“Achados dos agentes” projeta resultados positivos dos campos estruturados: pagamentos, cadastros, sócios, registros com contagem positiva, referências normativas, perguntas editoriais, auditorias e prioridade. Resultados sem registros e indisponibilidades continuam preservados nos detalhes de fontes; não são transformados em achados. Após o histórico, “Resumo” consolida os resultados e informa o estado da revisão. Aprovação humana só é declarada quando decisão, status e hash da versão são compatíveis. A projeção não gera nova conclusão por LLM nem altera o dossiê auditado.

O botão “Histórico de pesquisas anteriores” abre um diálogo com pergunta, data e situação. A tabela `ui_search_history` registra apenas os pedidos explicitamente incluídos na interface, com chave estrangeira para `requests`; não faz backfill do arquivo de auditoria. Cada envio novo registra seu request_id. Ao abrir uma entrada, a interface consulta `requests.result` por esse ID, em vez de tomar o último checkpoint da thread como resultado histórico. O request_id também fica na URL para sobreviver à atualização da página. Controles de revisão só aparecem quando a entrada está aguardando revisão e seu conteúdo corresponde ao checkpoint humano atual. O catálogo não executa novamente modelos ou ferramentas.
