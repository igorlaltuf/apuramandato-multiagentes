# Riscos e guardrails do Mapa de Fornecedores

## Autonomia e controle humano

As ferramentas operacionais recebem um escopo pré-validado, usam SQL parametrizado somente leitura e não oferecem publicação, pagamento ou escrita arbitrária. O modelo não decide ampliar silenciosamente o universo de dados. O auditor veta contradições objetivas e uma pessoa decide sobre a versão do dossiê.

A aprovação fica ligada ao hash; uma edição reabre auditoria. Isso reduz o risco de autorizar uma versão e entregar outra. Testes verificam aprovação inválida, rejeição, edição de perguntas e fila durante a pausa. Revisão humana real está pendente até a pessoa efetivamente responder ao checkpoint disponibilizado.

## Decepção e interpretação indevida

| Risco observado/projetado | Controle e teste |
|---|---|
| “Texto plausível” com soma errada | Comparação numérica e teste com um centavo divergente |
| Mesmo nome associado a várias empresas | IDs de ocorrência por evidência; não fundir por nome/CPF mascarado |
| Cadastro atual aplicado a despesa antiga | Datas e ressalva obrigatória |
| Sanção sugerindo culpa ou regularidade | Registro original, limite do snapshot e sem certificado de ausência |
| Falha de fonte escondida | Status unavailable e ressalvas por perfil |
| Enriquecimento truncado confundido com universo completo | Limite explícito por empresa; denominadores calculados antes do corte |
| Instrução de ataque | Filtro preemptivo e ferramentas sem permissões para cumpri-la |
| Vazamento de PII | Remoção de CPF/cartão em entradas de modelo e redução dos campos QSA |

Perguntas legítimas sobre fraude não são bloqueadas só por essa palavra, conforme teste de falso positivo. As regex de entrada são uma camada limitada; não garantem defesa contra qualquer prompt injection. A semântica ampla das perguntas geradas e a calibração de um juiz LLM ainda exigem avaliação integrada.

## Responsabilização

O desenvolvedor responde pela implementação dos controles, regras de junção e versões; o operador verifica snapshots, cobertura e incidentes; o revisor responde pela decisão editorial identificada. O sistema registra quem revisou, a versão, o horário e o motivo. Isso é desenho de responsabilidade operacional, não parecer jurídico de responsabilidade legal.

A checagem em outra consulta da mesma base mede consistência, não independência jornalística. Uma pauta pode exigir documentos, entrevistas e contraditório além do universo técnico deste sistema.

## Respostas estruturadas inválidas

`adapters/structured.py` permite uma única correção de schema para roteamento, planejamento, supervisão, edição, auditoria e votos. A segunda chamada preserva o pedido e recebe feedback de contrato; a saída inválida não é reintroduzida. Cada tentativa tem um span identificável. Uma segunda falha é propagada para a fronteira responsável, sem repetir até obter PASS.

Erros de autenticação, transporte e timeout não são tratados como erros de schema. O cliente do provedor mantém sua política própria de no máximo uma repetição de transporte; assim, duas tentativas estruturadas podem envolver até quatro tentativas HTTP. Isso pode aumentar custo/latência e não constitui um teto global de tokens da apuração. Um veredito CORRECT/HUMAN_REVIEW válido segue o workflow editorial normal. Os testes usam respostas simuladas; a recuperação com provedor real permanece pendente.
