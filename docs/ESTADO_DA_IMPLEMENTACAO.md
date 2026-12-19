# Estado da implementação e entrega

O dossiê principal foi aprovado e a decisão aplicada ao checkpoint. Comparações, quatro casos novos e debate real foram executados. A implantação local LangServe foi exercitada sem assinatura de hospedagem, com autenticação, SSE e persistência após reinício. Vídeo e evidência estrita de produção da rubrica 4.6 continuam distinguidos das evidências locais.

| Área | Evidência | Resultado e limite |
|---|---|---|
| Dossiê principal | piloto-auditor-acionavel/revisao-humana.json | Aprovado; vale apenas para esse hash |
| Dados | Manifestos CEAP e fontes públicas | 173.961 linhas de 2024, 209.081 de 2025; cadastro/QSA, CEIS/CNEP, Ibama/ICMBio, PGFN e normas |
| Supabase | supabase-validacao.json | 28 trechos reais; não comprova vigência histórica |
| Desenvolvimento | avaliacao-online-auditor-final/result.json | Seis recortes, referências Decimal e avaliação em três níveis |
| Casos novos | holdout/freeze.json; avaliacao-holdout/result.json | Quatro recortes congelados, 4/4 numérico/passo/trajetória, juiz não calibrado PASS; sem rótulos humanos |
| Repetições após correção | avaliacao-holdout-pos-correcao/ e avaliacao-holdout-politica-final/ | Identificadas como repetições dos mesmos casos, sem alegar teste intocado |
| Comparações | comparacao-online-{frameworks,reasoning,versions,v0}/ | ReAct/PlanExecute/V2/V3 4/4; LangGraph 4/4 e SDK 3/4; V0 não completou quatro pedidos compostos. Não mede superioridade geral |
| Consenso | debate-real-politica-final/result.json | Votos reais [2,3,2] e nova rodada [3,3,3]; política considera a fronteira moderada/alta. Pesos são prior de design |
| Qualidade | testes.xml e reproducao-limpa.json | Testes e instalação limpa; detalhes no registro atual |
| Implantação local | langserve-local/result.json; deployment/local-serving.md | HTTP real, autenticação, SSE, modelos/fontes reais, reinício e trace remoto verificados; sem produção externa alegada |
| Alternativa Kubernetes | deployment/validation.json | Helm lint/render; sem imagem construída ou cluster executado |
| Revisão dos pareceres | revisao-humana/declaracao-usuario.json | Aprovação global considerada por instrução do usuário; sem notas individuais ou calibração quantitativa inventadas |
| Falha no pedido livre | diagnostico-ultima-execucao/result.json; docs/incidentes/INC-008.md | Pergunta sobre Tabata rodou sem filtro de deputado, pesquisou três de cinco empresas e recebeu falso PASS. Corrigida com resolução por catálogo, veto determinístico e reexecução real; resultado anterior preservado |
| Vídeo | Material de gravação mantido localmente | Roteiro pronto; gravação pessoal pendente |

Os caminhos da tabela sem prefixo estão sob entregaveis/. Comparações detalhadas: [comparacoes.md](comparacoes.md). Fontes: [fontes-pesquisador.md](fontes-pesquisador.md). Configuração e publicação: [deployment](../deployment/README.md).

## Trabalho técnico concluído nesta etapa

Coletas reais congeladas e validadas para comparação pareada; baseline original reexecutada em isolamento; métricas de tokens/latência e traces por caso; falhas preservadas. A projeção de prioridade agora formata moeda e proporções antes da chamada ao modelo. INC-007 documenta o erro real de centavos/reais encontrado nesse ensaio. A política de debate registra a falta de consenso após três rodadas, sem forçar aprovação.

O sistema inclui supervisor, analista/pesquisador ReAct, editor, auditor, Blackboard e AgentTool; decisão por hash, reauditoria, fila e worker com lease; interface e exportações; A2A HTTP persistido com descoberta, streaming e continuação após reinício; Agent Server de desenvolvimento verificado; seis notebooks e testes de contrato. GPT-4.1 audita conteúdo; GPT-4o-mini atua nos demais papéis.

## O que depende de uma pessoa ou de infraestrutura

A correção do INC-008 foi validada: o pedido original resolveu Tabata 204534, pesquisou cinco empresas e gerou cinco respostas PGFN, com referência 30/09/2026 explícita. Determinístico, semântico e protocolo passaram. O resultado aguarda revisão humana, sem aprovação inventada. Novos testes cobrem escopo, cobertura, ambiguidades e veto a PASS antigo; a suíte completa passou em 123 testes. Evidências em entregaveis/correcao-inc008/. O guia didático apresenta o erro original e a correção, sem reescrever o trace antigo.

1. Gravar tela e webcam seguindo o roteiro, conferir link e enviar. PDF e ZIP técnicos são mantidos pelo assistente.
2. Preservar a ressalva da rubrica 4.6: há erros reais locais diagnosticados/corrigidos com tracing, mas não uma operação em produção externa validada. Não se inventará incidente. Aceitar a evidência local como suficiente é decisão do avaliador.
3. Calibração quantitativa com rótulos individuais continua disponível como validação adicional opcional. A declaração global dos pareceres não gera métricas automaticamente, e o formulário não bloqueia a continuidade solicitada.

Antes de uso externo, ainda faltam TLS, isolamento entre usuários e homologação da recuperação operacional A2A. A autenticação do operador foi testada no serviço local; não equivale a esses controles de uma equipe externa. As 29 rubricas mantêm seus limites explícitos. O enunciado não exige assinatura Plus ou URL pública: a alternativa implantada localmente e pronta para reprodução foi escolhida para avançar sem essa contratação.
