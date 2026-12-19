# Avaliação real de desenvolvimento

Foram executados 6 recortes reais, com 0 erros de execução.

| Métrica | Casos avaliados | Resultado |
|---|---:|---:|
| Referência numérica e contrato da resposta | 6 | 100% |
| Parecer do juiz não calibrado | 6 | 100% |
| Delegações e recorte por passo | 6 | 100% |
| Dependências da trajetória | 6 | 100% |

[Experimento no LangSmith](https://smith.langchain.com/o/d018734c-9bf1-40b6-b0d7-2c3d5d46f8fe/datasets/53c0d3c6-6643-4d8b-8b0b-b131a448313a/compare?selectedSessions=7315a674-6a35-47c5-8a42-78458839296f). Artefatos em `entregaveis/avaliacao-online-auditor-final/`.

As referências usam Decimal sobre linhas originais persistidas, sem reutilizar a agregação SQL. Essa independência computacional não audita a importação ou a veracidade da fonte. Os seis casos desta tabela são de desenvolvimento. Quatro casos novos foram congelados e avaliados separadamente, sem ajustar prompts sobre seus resultados; detalhes abaixo.

O score semântico reflete o próprio modelo, ainda sem calibração humana. Os quatro controles adicionais são sintéticos e técnicos, não rótulos humanos. As tentativas anteriores foram preservadas. A comparação inicial/final também envolve mudanças no contrato/prompt; não isola o efeito do modelo.

O dossiê principal recebeu aprovação humana real, registrada separadamente em `entregaveis/piloto-auditor-acionavel/revisao-humana.json`. Essa aprovação não foi propagada aos seis casos de avaliação.


## Casos novos e repetições

H01–H04 usam deputados distintos do desenvolvimento. A primeira passagem em entregaveis/avaliacao-holdout/result.json acertou os quatro casos em resposta numérica, protocolo por passo e dependências da trajetória, sem erro de execução. O juiz GPT-4.1 retornou PASS em 4/4, ainda sem calibração humana. Fontes foram consultadas novamente no fluxo; as comparações pareadas usaram coletas reais congeladas.

Após diagnosticar o erro monetário nos casos de desenvolvimento (INC-007), o consenso passou a receber BRL/proporções formatados. A política de debate também passou a considerar o limiar 3. Repetições ficam em avaliacao-holdout-pos-correcao/ e avaliacao-holdout-politica-final/. Elas não são novos testes intocados, e não apagam a primeira execução. Não há aprovação humana dos casos de teste. As comparações online estão em comparacoes.md.
