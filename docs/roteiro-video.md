# Gravação pessoal — roteiro de aproximadamente dez minutos

O usuário deve gravar a tela e sua webcam, com sua própria narração. O assistente preparou o sistema, as evidências e este roteiro; não há vídeo gravado ou aprovação simulada.

Antes: abrir a aplicação, o dossiê aprovado e os traces com login próprio. Esconder terminais com chaves e arquivos .env. Para a demonstração local sem chaves: `uv run mapa setup` e `uv run streamlit run app.py`; esse modo tem dados sintéticos e precisa ser identificado como tal. Resultados reais já registrados podem ser mostrados pelos arquivos e traces sem pagar por nova execução.

Na interface atual, digite a pergunta na única caixa, incluindo nome/ID, período e categoria quando necessário. Mostre o especialista animado durante a execução e, depois, o grafo e o “Histórico da busca”. As fontes, evidências e a revisão editorial ficam recolhidas em expansores. Um novo envio inicia uma busca independente.

| Minutos | Mostrar e explicar |
|---|---|
| 0–1 | Problema CEAP; agentes organizam a apuração, com cálculos determinísticos e fontes identificadas. Arquitetura em docs/arquitetura.md. |
| 1–3 | Supervisor, analista, pesquisador, editor e auditor no trace real H01 do holdout. Mostrar etapas e uma evidência de pagamento. |
| 3–4 | Dossiê principal: cadastro/QSA, sanções e cobertura Ibama, ICMBio e PGFN; abrir fonte e data de referência. Ausência de registro não certifica regularidade. |
| 4–6 | Aprovação humana real já aplicada: piloto-auditor-acionavel/revisao-humana.json e estado-aprovado.json. Na interface dummy, mostrar onde uma nova decisão seria feita; identificar qualquer clique demonstrativo como demonstração. Não atribuir a uma pessoa aprovação de teste automatizado. |
| 6–7 | Auditor bloqueando falha com trecho, ação e referência; INC-006 ou controles técnicos claramente identificados como controlados. |
| 7–8 | Três granularidades no LangSmith: resposta, protocolo por passo, dependências da trajetória. Juiz semântico ainda sem calibração humana. |
| 8–9 | Tabela de comparações online, inclusive a falha do SDK, maior consumo do Plan-and-Execute e limitação de entrada da V0. Não declarar superioridade geral com quatro casos. |
| 9–10 | Debate real, política do limiar de prioridade e correção monetária INC-007. Mostrar também o serving LangServe local com persistência, autenticação e trace real; explicar que não houve hospedagem pública e que a evidência estrita da rubrica 4.6 permanece distinguida dos incidentes locais. |

Os links de trace estão nos result.json de cada experimento e em entregaveis/langserve-local/result.json. O PDF e o ZIP devem refletir as mesmas evidências: serving local LangServe foi executado, e o cluster/serviço cloud não foi implantado. Após gravar, conferir áudio, webcam, duração, acesso ao link e instruções formais de envio da disciplina.
