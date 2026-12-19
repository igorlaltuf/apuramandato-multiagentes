# Calibração humana de consenso e auditoria semântica

Atualização de continuidade: o usuário instruiu considerar aprovados os pareceres e prosseguir. A declaração global está em entregaveis/revisao-humana/declaracao-usuario.json; não foram geradas notas individuais ou métricas. Os procedimentos abaixo ficam disponíveis como validação quantitativa adicional. Eles não tornam obrigatório contratar hospedagem nem preencher novamente o formulário para avançar na entrega acadêmica.

A implementação oferece dois processos distintos. Nenhum deles preenche julgamentos em nome de uma pessoa, e não há artefato calibrado de produção enquanto os rótulos reais não forem fornecidos.

## Pesos de prioridade editorial

`uv run python scripts/calibrate_consensus.py pareceres.json --output entregaveis/pesos-calibrados.json`

Cada registro precisa de `case_id`, `split="development"`, `vote_mode="integrated"`, `reviewer`, `reviewed_at`, `priority` de 0–4 e três votos (`agent`, `score`, `rationale`, `evidence_ids`), um de cada papel: analyst, researcher e editor. Usar o primeiro voto independente de cada agente, antes de apresentar os argumentos dos pares.

A média de erro absoluto de cada agente em relação à referência humana define o peso bruto `1/(MAE+0,25)`. Os pesos são normalizados. O termo 0,25 evita divisão por zero e limita a dominância de quem acerta uma amostra pequena. O critério é explícito e deve ser comparado ao prior de design e a pesos iguais nas tarefas reservadas para teste; uma amostra pequena não comprova confiabilidade geral.

São exigidos ao menos seis casos distintos de desenvolvimento. Casos de teste, repetidos, pesos não positivos e pesos não finitos são rejeitados. O limiar de seis é uma decisão inicial do projeto, não um requisito da disciplina.

Configurar `MAPA_CONSENSUS_WEIGHTS_FILE` com o artefato. Sem arquivo, o sistema continua usando o prior declarado de design e registra `calibrated=false`. Um arquivo gerado com `--synthetic-test` é rotulado como teste e não pode ser usado no modo integrado.

## Auditoria semântica

Após passar pelo veto determinístico, o auditor integrado faz uma chamada independente que recebe pedido original minimizado, perfil candidato e fatos identificados por evidência. Confere fidelidade ao pedido, suporte e linguagem não enganosa, inclusive perguntas que pressuponham culpa. A saída não pode citar ID inexistente nem retornar PASS contradizendo suas próprias verificações.

O contrato separa `observations`, que preserva ressalvas e comentários sem bloquear, de `blocking_issues`. Uma falha bloqueante exige critério não atendido, caminho JSON Pointer do candidato, trecho literal (ou objeto existente para omissão), explicação, correção proposta e referências. Os IDs permitidos são restritos por enumeração no schema enviado ao modelo. O código verifica a existência do caminho e a correspondência do trecho. Respostas inválidas vão para revisão humana; não são convertidas automaticamente em PASS. O campo legado `issues` é derivado dos apontamentos estruturados e não é solicitado duas vezes ao modelo.

O auditor usa `MAPA_AUDITOR_MODEL=gpt-4.1`; os demais agentes continuam com `MAPA_MODEL=gpt-4o-mini`. Nos quatro controles técnicos de desenvolvimento (um texto adequado e três injeções de falhas), GPT-4.1 acertou os quatro resultados; os modelos menores testados acertaram três nesse conjunto. Isso motivou a separação por papel. Esses controles usam dados sintéticos, não rótulos humanos, e não demonstram precisão geral. Os resultados anteriores, inclusive falhas e problemas de contrato durante o desenvolvimento, foram preservados em `entregaveis/controles-juiz-*`.

Reproduzir os controles: `uv run python scripts/check_editorial_judge.py --model gpt-4.1 --output entregaveis/controles-juiz-gpt41`. Uma reauditoria explícita pode usar `scripts/revise_editorial_pilot.py --reaudit-only`; preserva texto e hash, registra a nova avaliação e mantém o checkpoint humano.

O resultado preserva modelo, hash do prompt e status de calibração. Sem rótulos humanos, é registrado como `pending_human_calibration`; não é apresentado como juiz validado. O modo dummy não simula aprovação semântica de um modelo real: registra que essa chamada não foi executada.

`uv run python scripts/calibrate_judge.py revisoes-editoriais.json --output entregaveis/calibracao-juiz.json`

Cada revisão contém `case_id`, `dossier_hash`, `split="development"`, `review_mode="integrated"`, `reviewer`, `reviewed_at`, `human_outcome`, `judge_outcome`, `judge_model` e `judge_prompt_hash`. Os vereditos são PASS, CORRECT ou HUMAN_REVIEW. O arquivo registra o julgamento feito pela pessoa, não uma proposta gerada por IA.

A avaliação exige seis casos distintos, incluindo exemplos aprováveis e exemplos com falhas. O critério inicial é concordância mínima de 80% e nenhum falso PASS sobre caso reprovado pela pessoa. Falha nesse critério gera `needs_revision`. Modelos ou prompts diferentes não podem ser misturados. O arquivo é associado ao modelo e hash do prompt; mudar qualquer um invalida o reaproveitamento.

Configurar `MAPA_SEMANTIC_CALIBRATION_FILE` somente após a revisão. Artefato inválido é rejeitado antes da chamada paga ao juiz. Ensaios sintéticos testam os contratos e recebem `synthetic_test_only`; não substituem calibração real.

## Evidências ainda necessárias

Agentes, votos e vereditos reais já foram coletados. O formulário em [entregaveis/revisao-humana/index.html](../entregaveis/revisao-humana/index.html) abre localmente no navegador: preencher nome, nove pareceres sobre os textos e seis prioridades; baixar os dois JSONs e devolvê-los ao assistente. Não é necessário editar arquivos de configuração ou refazer a aprovação do dossiê principal.

Os seis textos R01–R06 vêm da avaliação de desenvolvimento. E07–E09 são alterações controladas do texto R01, com os mesmos fatos reais e chamadas reais ao juiz; avaliam suporte/linguagem, não pagamentos simulados. Essa dependência limita qualquer estimativa de precisão. O manifesto guarda proveniência; juiz e votos ficam ocultos durante a leitura para reduzir ancoragem. Não há resposta humana pré-preenchida.

As prioridades usam os primeiros votos independentes com moeda/proporções formatadas. A política final debate diferenças que cruzam a fronteira 3 (alta), além de amplitude maior que 1; até três rodadas. Os casos de teste H01–H04 não estão no formulário e não podem calibrar pesos ou juiz.

Após receber os pareceres, executar os dois calibradores e comparar os pesos com o prior de design e pesos iguais nos registros de teste, sem apresentar esse replay como uma nova coleta de votos. Uma reprovação da calibração deve continuar registrada; não corrigir os rótulos para aprovar o juiz. Os testes cobrem matemática, divisão dos dados e bloqueio de artefatos sintéticos, não concordância humana.
