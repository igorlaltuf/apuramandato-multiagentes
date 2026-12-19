# Comunicação, memória e interoperabilidade

O `Scope` valida anos, IDs, limite, categoria e CNPJs. Seu hash identifica o recorte de cada tarefa e evidência. Um resultado de outro recorte não pode alimentar uma ligação aprovada. Mensagens locais dos especialistas são privadas; resultados e referências tipados são compartilhados. A instrução original permanece para auditoria, com minimização de CPF/cartão nas entradas enviadas a modelos.

O redutor de eventos é idempotente por hash. Evidências possuem IDs por conteúdo e não podem ser sobrescritas com outro corpo. O registro inclui snapshot, origem, consulta/argumentos e tempo. Reconsulta de cadastro pode produzir nova evidência porque é uma observação em outro instante; isso não é duplicação de um fato imutável.

## A2A

O servidor usa A2A SDK 1.4.1 com Agent Card, interface JSON-RPC e streaming. O cliente descobre o manifesto, envia recorte/CNPJs e recebe artefato JSON com evidências. Ausência de parâmetros produz input_required; a resposta pode continuar a mesma tarefa. Hash incorreto produz failed. Testes HTTP executam esses três caminhos em processos separados. As tarefas são armazenadas pelo DatabaseTaskStore do SDK em `data_dir/a2a-tasks.db` (SQLite assíncrono), separado das evidências e checkpoints. Um teste adicional cria `input_required`, encerra o servidor, inicia outro processo e conclui a mesma tarefa pelo mesmo ID. O engine é fechado no encerramento da aplicação.

O endpoint de demonstração é local e não anuncia autenticação inexistente. Para expor fora da máquina, preparar autenticação, controle de tenant, isolamento de tarefas por usuário autenticado e política de cancelamento. O cliente valida recorte e contratos recebidos; não trata o servidor como fonte infalível.

## ACP

A sigla é usada no sentido comercial da disciplina. O núcleo não compra serviços entre agentes internos, não movimenta pagamento e não mantém escrow. Portanto ACP não se aplica ao escopo atual. Uma futura compra de documentos de terceiro exigiria nova análise de contrato, entrega, autorização e responsabilidade.

## Revisão e concorrência

O checkpoint usa interrupt e Command(resume), com mesma thread e hash da versão do dossiê. Aprovar, rejeitar e editar são ações distintas. Questões editoriais podem ser editadas; mudança factual sem suporte reprova na auditoria e exige nova versão/revisão. Valores de aprovação inválidos são barrados antes de serem persistidos como retomada.

Double-texting usa fila persistida por thread. Enquanto há execução ou revisão pendente, a próxima entrada permanece queued. Uma decisão humana passa pelo canal de revisão, nunca é inferida de uma mensagem normal. Requests são idempotentes por request_id e corpo. Execuções concorrentes disputam a posse por transação SQLite; testes verificam apenas uma execução ativa.

O runtime local registra lease por host, boot e identidade de início do processo. Se o processo morre, a próxima chamada de run_next recupera o pedido e continua o checkpoint em vez de reiniciar a apuração. Um processo ainda vivo não perde a posse. Um teste encerra um subprocesso após a análise e comprova a recuperação. O comando `mapa worker` faz essa varredura automaticamente; `--once` executa um ciclo. O consumidor deixa revisões pendentes intactas, preserva FIFO na conversa e não repete pedidos failed. SIGINT/SIGTERM param a varredura após o processamento atual; não cancelam uma chamada em andamento. O worker é sequencial e local. Leases de outro host não são tomados: concorrência distribuída deve usar o runtime da Platform.

A persistência das tarefas não reexecuta automaticamente chamadas interrompidas no estado working nem garante entrega exatamente uma vez; esse caso requer política de recuperação antes de operação desassistida.
