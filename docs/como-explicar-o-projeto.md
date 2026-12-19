# Como explicar o ApuraMandato multiagente

“O sistema transforma uma pergunta sobre fornecedores de deputados em uma apuração com pagamentos calculados, fontes identificadas, relações visuais e um dossiê revisável. Um supervisor coordena especialistas, e uma pessoa decide a aprovação final.”

## Conceitos da arquitetura

| Conceito | Explicação simples | Onde aparece no projeto |
|---|---|---|
| Decomposição e especialização | Dividir uma tarefa grande em responsabilidades menores | Analista calcula; pesquisador cruza fontes; editor organiza; auditor confere |
| Supervisor e delegação hierárquica | Um coordenador escolhe quem trabalha em seguida | O supervisor encaminha tarefas a subgrafos; dependências obrigatórias limitam suas escolhas |
| Grafo de execução e estado compartilhado | Definir caminhos e manter os resultados entre etapas | O StateGraph do LangGraph guarda escopo, análise, pesquisa, dossiê e pareceres |
| ReAct e uso de ferramentas | O agente decide uma ação, observa o retorno e continua | Analista/pesquisador chamam ferramentas; cálculos e consultas são executados pelo código |
| Contratos e evidências | Trocar resultados verificáveis, com formato e referências | Pydantic, envelopes de tarefa, CNPJ completo, IDs de evidência e valores em centavos |
| Blackboard | Consultar um quadro de fatos para escolher a próxima lacuna | A V3 acumula fatos de pagamentos, cadastro e contexto de identidade |
| Reflexão e ciclos de correção | Um revisor aponta problemas e outro agente corrige | Auditor devolve falhas acionáveis ao editor, com limites de rodadas |
| Consenso ponderado | Especialistas comparam pareceres sobre uma decisão | Analista, pesquisador e editor votam prioridade de aprofundamento de 0 a 4; há debate quando a política exige |
| Human-in-the-loop | Reservar uma decisão importante à pessoa responsável | O grafo interrompe na revisão humana; a decisão pertence a uma versão identificada do dossiê |
| Checkpoint e persistência | Salvar o progresso e permitir retomada | Checkpoints e fila em SQLite, com testes de recuperação; cada envio da interface cria uma busca independente |
| Guardrails | Impor regras que o modelo não pode ignorar | Resolução inequívoca do parlamentar, conferência de recorte/cobertura e veto de relações sem suporte |
| Observabilidade e avaliação | Mostrar o caminho e medir o resultado | Traces LangSmith e avaliadores de resposta, passo e trajetória |
| Interoperabilidade A2A | Permitir que um especialista seja acessado por protocolo | Integração A2A de pesquisa com testes próprios; não significa que toda busca da interface faça delegação remota |
| RAG | Recuperar referências antes de elaborar uma resposta | Normas recuperadas no Supabase/PGVector; os pagamentos são calculados em SQL |

Multiagente não significa necessariamente execução paralela nem um modelo diferente para cada papel. Nesta implementação, a sequência e as dependências são controladas; os papéis recebem responsabilidades e contratos distintos.

## Dois grafos com finalidades diferentes

O **grafo de execução**, implementado em LangGraph, organiza quem trabalha e quais etapas vêm depois. O **grafo de relações** da interface apresenta parlamentares, fornecedores, sócios e registros ligados a evidências. Uma seta no mapa não representa uma delegação de tarefa.

## Exemplo para narrar

“Pergunto pelos cinco maiores fornecedores de Tabata Amaral em 2025. O supervisor coordena a execução; o analista calcula o ranking; o pesquisador consulta cadastros e fontes de registros; o editor organiza os achados; e o auditor confere o dossiê. Os especialistas também avaliam prioridade de aprofundamento. O mapa e o resumo apresentam os resultados, mas a aprovação humana continua sendo uma etapa própria.”

No caso arquivado da thread `520b5911-a108-440f-9b3d-6e82a81e2c12`, há cinco CNPJs. Dois têm o nome Ashlley e compartilham apenas o cartão visual: seus pagamentos e os cinco registros PGFN de um deles continuam identificados pelo CNPJ correspondente. Isso demonstra como separar visualização, identidade e evidência.

## Perguntas adequadas à ferramenta atual

- “Mapeie os cinco maiores fornecedores da Tabata Amaral em 2025, mostrando valores e categorias.”
- “Quem são os sócios dos três maiores fornecedores de Danilo Forte em 2024?”
- “Os cinco maiores fornecedores da Tabata Amaral em 2025 têm registros no CEIS ou CNEP?”
- “Consulte Ibama, ICMBio e dívida ativa da União para os cinco maiores fornecedores da Tabata Amaral em 2025.”
- “Mapeie o CNPJ 32.731.094/0001-65 em 2024 e 2025, incluindo pagamentos de outros deputados e fontes cadastrais.”
- “Quais os três maiores fornecedores da Tabata Amaral em combustível em 2025? Mostre o cadastro e os sócios.”

Informe nome/CNPJ, período e recorte em cada envio. A versão atual é orientada a rankings e apurações de fornecedores, com até dez empresas e os anos disponíveis. Fontes e snapshots têm datas próprias; uma ocorrência em uma exportação posterior não demonstra que ela existia no ano do pagamento.

## Comparação com o Apura Cota

| Aspecto | Apura Cota / projeto anterior | Projeto multiagente atual |
|---|---|---|
| Uso principal | Conversa flexível sobre gastos, estatísticas e regras | Apuração estruturada de fornecedores, relações e dossiê |
| Coordenação | Agente ReAct central com ferramentas e verificações | Supervisor e especialistas com contratos, auditoria e ciclos de correção |
| Verificação | Já tem reexecução de dados e avaliação da resposta | Acrescenta auditor especializado, veto de pedido/recorte/cobertura e aprovação vinculada ao conteúdo |
| Fontes deste fluxo | CEAP, cadastro/QSA, CEIS/CNEP e normas | Inclui também Ibama, ICMBio e PGFN, com cobertura por fornecedor |
| Navegação | Histórico conversacional e continuidade entre turnos | Cada envio atual é uma busca independente; prioriza mapa, achados e revisão |
| Ganho demonstrável | Mais flexibilidade para exploração e perguntas avulsas | Mais estrutura, rastreabilidade, inspeção das fontes e controle editorial da apuração |

O ganho arquitetural não comprova superioridade universal de qualidade ou velocidade. Na comparação arquivada, a V0 não concluiu quatro pedidos compostos sem seleção prévia de CNPJs; isso mede aquela forma de entrada, não toda a capacidade da ferramenta anterior. Ambas já usam cálculos por ferramentas e recuperação de referências. Resultados e limites estão em [comparacoes.md](comparacoes.md) e [baseline.md](baseline.md).
