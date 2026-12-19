# Auditoria pattern-first

| Mecanismo | Padrão | Evidência local e limite |
|---|---|---|
| Intenção e capacidade autorizada | Agent Router | Implementação semântica integrada; modo dummy usa decisão roteirizada. Avaliação online preservada nos casos de desenvolvimento e teste |
| Delegação e retorno | Supervisor | Eventos do grafo e testes do fluxo completo |
| Acúmulo e investigação de lacunas | Blackboard | V3 seleciona fontes conforme fatos; hipótese de homônimo abre fonte de identidade |
| Revisão editor/auditor | Workflow de reflexão | Erro de um centavo injetado no primeiro rascunho é corrigido numa execução real do grafo |
| Prioridade de aprofundamento | Consenso ponderado | Votos independentes reais, debate ao cruzar prioridade alta e até duas revisões; calibração humana pendente |
| Instrução e fonte comparadas | Instruction Fidelity Auditing | Escopo, pedido, números e ligações conferidos; não avalia toda a verdade histórica da fonte |
| Especialistas encapsulados | Hierarquia/AgentTool | V3 contém falha conhecida e devolve erro tipado, preservando interrupções |

Swarm e Contract-Net não foram implementados nem atribuídos aos mecanismos existentes. A primeira versão não precisa de autoalocação descentralizada ou leilão de tarefas para cumprir suas responsabilidades editoriais.

## Reconstrução V2 → V3

Na V2, o estado compartilhado reúne resultados, mas não funciona como Blackboard: as contribuições não abrem uma etapa de identificação de ambiguidades. Na V3, fontes publicam fatos e lacunas; o controlador escolhe fonte compatível; a evidência de nomes iguais em empresas distintas gera a lacuna `identity_context`, que aciona o auditor de identidade e registra a decisão de manter ocorrências separadas.

O teste do Blackboard também inicia com fatos já conhecidos e verifica seleção diferente de fontes. Não se trata somente de renomear um dicionário. A implementação é centralizada e local; não comprova uma infraestrutura distribuída autônoma.

## Consenso

Pesos iniciais por competência editorial: analista 0,40, pesquisador 0,35, editor 0,25. Atribuem maior peso à análise documentada dos pagamentos e à qualidade das fontes, preservando voz editorial. São hipóteses de design, não estimativas de precisão histórica. O calibrador implementado estima pesos por erro em relação a rótulos humanos de desenvolvimento, bloqueia contaminação por casos de teste e rejeita artefatos sintéticos no modo integrado. A comparação aritmética com pesos iguais foi registrada no ensaio real, sem referência humana de qualidade. A coleta humana e validação dos pesos permanecem pendentes; veja [calibracao.md](calibracao.md).

Os agentes avaliam prioridade de aprofundamento, não culpa. Na primeira rodada online não recebem votos dos pares; nas seguintes recebem argumentos. A política final encerra quando a amplitude é até 1 e os agentes concordam sobre a faixa de prioridade (alta a partir de 3). Divergência entre moderada (2) e alta (3) também gera debate; após três rodadas, mantém “sem consenso” se necessário. A regra anterior aceitava essa diferença sem discussão. No caso real D01, [2,3,2] levou a nova rodada e [3,3,3], sem votos fabricados. Evidência: entregaveis/debate-real-politica-final/result.json. É política de design sem calibração humana. Os votos dummy são fixtures explícitas e não demonstram divergência espontânea.

## Diagnóstico da V2 como unidade monolítica

A coordenação inicial concentra dependências e propagação de falhas no macrofluxo. Ao tratar todo esse macrofluxo como uma unidade, há ponto de interrupção comum e interfaces heterogêneas. O AgentTool na V3 separa cada worker por contrato de saída/erro. As regras de negócio permanecem no núcleo Python e não crescem no prompt do supervisor.

Esse redesenho não elimina o supervisor como ponto central nem prova escalabilidade distribuída. A contenção de falha e a modularidade são ganhos demonstrados localmente; tokens e resultados online estão em comparacoes.md; superioridade de qualidade humana não foi demonstrada.
