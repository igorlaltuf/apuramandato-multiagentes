# Comparações com modelos reais

Quatro recortes foram congelados antes dos benchmarks: Danilo Forte (2024), Julio Arcoverde (2025), Fausto Pinato (2024–2025) e Bacelar (divulgação, 2024–2025). São deputados distintos dos recortes de desenvolvimento. [Dataset, referências e congelamento](../entregaveis/holdout/freeze.json).

Cada par usa a mesma coleta real de cadastro, sanções, normas, Ibama, ICMBio e PGFN, por hash. Os modelos realmente decidem chamadas nos frameworks; o backend reproduz a coleta registrada, validando recorte, documentos e evidências. A latência exclui o preparo das fontes. A avaliação separada do fluxo completo consulta novamente os serviços. Agentes usam GPT-4o-mini; auditor editorial usa GPT-4.1.

| Comparação | Variante | Contrato/referência | Média segundos | Tokens entrada / saída |
|---|---|---:|---:|---:|
| Análise e pesquisa | ReAct | 4/4 | 13,39 | 15.144 / 2.793 |
| Análise e pesquisa | Plan-and-Execute | 4/4 | 22,43 | 72.000 / 5.887 |
| Pesquisa delegada | LangGraph | 4/4 | 4,59 | 2.280 / 1.103 |
| Pesquisa delegada | OpenAI Agents SDK | 3/4 | 4,21 | 2.012 / 363 |
| Fluxo completo | V2 | 4/4 | 44,95 | 154.627 / 11.849 |
| Fluxo completo | V3 | 4/4 | 42,99 | 156.358 / 11.767 |

ReAct foi mais econômico em tokens nesta fatia simples, sem perda numérica observada. Plan-and-Execute executou planner, executor e replanner reais. Ambos terminam com composição e verificação determinísticas. Não houve avaliação editorial humana desse par. [Resultados de raciocínio e traces](../entregaveis/comparacao-online-reasoning/result.json).

O SDK encerrou o caso H03 sem executar a consulta: o adaptador rejeitou a execução sem inventar um artefato. Sua média de tempo inclui essa falha e não constitui vantagem de velocidade. Os outros casos preservaram o mesmo conteúdo das fontes. O manager usa pesquisador como ferramenta; o LangGraph usa subgrafo. Só o componente de pesquisa foi portado; a PoC não permite inferir ausência de persistência ou revisão humana no SDK. [Resultados e erro](../entregaveis/comparacao-online-frameworks/result.json).

V2 e V3 tiveram PASS editorial nos quatro casos, além da referência numérica correta. Ambas pararam na revisão humana; não receberam aprovação automática. A V3 permanece por suas fronteiras de especialistas, AgentTool e Blackboard, sem alegação de ganho percentual de qualidade nesta amostra. [Estados, protocolo e traces](../entregaveis/comparacao-online-versions/result.json).

O código congelado V0 foi executado em seu ambiente Python original com as mesmas linhas CEAP. Não concluiu os quatro pedidos compostos: pediu seleção prévia dos CNPJs. Isso mede a conclusão da sequência pela entrada natural original, não precisão numérica após interação guiada. RAG e memória episódica opcionais ficaram desligados. Cada caso fez uma chamada real ao juiz original. [Método](baseline.md), [resultados V0](../entregaveis/comparacao-online-v0/result.json).

Há uma execução por caso e variante: não se estima significância estatística nem superioridade geral. Tokens vêm de callbacks/hooks; custo monetário não foi inventado. Os escopos das comparações são diferentes e não admitem ranking único. As falhas iniciais foram preservadas sem ajustar prompts para melhorar os resultados.

Os benchmarks antecedem a correção da projeção monetária e a política de debate descritas em [INC-007](incidentes/INC-007.md). Seus números não foram reescritos. Repetições do fluxo após correções estão identificadas separadamente; os casos usados não voltam a ser apresentados como teste ainda intocado. Benchmarks dummy anteriores continuam como controles de contrato.

Com dados e integrações preparados, executar `uv run python scripts/compare_online.py frameworks`, `reasoning` ou `versions`. Arquivar resultados antes de repetir: os comandos geram nova execução e têm custo de API.
