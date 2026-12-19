# Fontes consultadas pelo pesquisador

O pesquisador executa `consult_sources` sobre os CNPJs do ranking, até o limite de enriquecimento informado na interface. A ferramenta reúne as fontes abaixo e registra uma evidência com resultados individuais. Repetições da ferramenta na mesma delegação reutilizam essa consulta, sem multiplicar pedidos aos serviços.

| Fonte | Acesso implementado | Cobertura e atualização |
|---|---|---|
| Cadastro e QSA | BrasilAPI por CNPJ | Cadastro retornado na consulta; não é histórico societário |
| CEIS/CNEP | Arquivo local importado | Snapshot com referência própria; atualização por importação |
| Normas CEAP | Busca de trechos aprovados no Supabase | Corpus carregado, com fonte e versão |
| Ibama — autos de infração | Consulta oficial [Pamgia](https://pamgia.ibama.gov.br/server/rest/services/app_dadosabertos/adm_auto_infracao_p/FeatureServer/0) por CNPJ | Ao vivo; limitada à camada publicada. CSV local opcional |
| ICMBio — autos de infração | Importação do [XLSX oficial](https://www.gov.br/icmbio/pt-br/dados-icmbio/dados_geoespaciais/mapa-tematico-e-dados-geoestatisticos-das-unidades-de-conservacao-federais/autos_infracao_icmbio.xlsx) | Exportação publicada, sem data de referência informada no arquivo consultado |
| PGFN — dívida ativa da União | Importação das exportações [SIDA e previdenciária](https://www.gov.br/pgfn/pt-br/assuntos/divida-ativa-da-uniao/transparencia-fiscal-1/dados-abertos) | Mesmo trimestre nas duas bases; FGTS não incluído |

## Como conferir uma execução

A interface tem a tabela **Bases consultadas por fornecedor**; o Markdown e JSON exportados também apresentam a cobertura. Cada base distingue:

- **Consultado — com registros**: há registros correspondentes ao CNPJ.
- **Sem registros na cobertura consultada**: a consulta foi concluída e não retornou registros naquele recorte.
- **Indisponível**: fonte não carregada, falha de serviço ou índice ilegível.
- **Consulta parcial**: falta uma parte da PGFN, referências diferentes ou atualização falhou. Registros de uma carga anterior podem aparecer, mas não representam consulta completa atualizada.
- **Não consultado**: fornecedor fora do limite de enriquecimento ou execução anterior sem essa integração.

A data da consulta é diferente da referência da base. Uma resposta vazia da Pamgia não fornece uma data de atualização dos registros; o sistema não a inventa. CNPJs fora de uma extração restrita da PGFN ficam sem cobertura, em vez de receber resultado negativo.

## Carga e atualização

Com o ambiente integrado configurado em `.env`:

```bash
# Atualiza ICMBio e as duas bases PGFN para fornecedores da CEAP local.
uv run python scripts/sync_public_sources.py --ceap-suppliers

# Alternativa: carga integral das exportações, sem filtro por fornecedores.
uv run python scripts/sync_public_sources.py

# Somente uma base ou um conjunto de CNPJs.
uv run python scripts/sync_public_sources.py --datasets icmbio
uv run python scripts/sync_public_sources.py --datasets pgfn_sida pgfn_previdenciario --cnpj CNPJ_VALIDO
```

Os arquivos PGFN podem ser grandes. O script descobre o trimestre mais recente na página oficial e não combina arquivos de trimestres diferentes. Downloads usam arquivo temporário e hash, e revalidam o cache com o servidor. Toda a exportação é lida, incluindo todas as partições CSV do ZIP. Cabeçalhos incompatíveis, linhas truncadas, erros de decodificação e valores inválidos interrompem a publicação da nova carga. O snapshot anterior permanece preservado.

As cargas são indexadas por CNPJ em `data/integrated/public_sources.db`, separado do catálogo de evidências e dos checkpoints. O banco permite consultas durante uma atualização por meio de WAL. Os manifestos em `entregaveis/fontes-publicas/` registram URL, SHA-256, cobertura e contagens. Arquivos brutos ficam em `data/raw/public_sources/`, fora do pacote de entrega.

Também é possível importar um arquivo já obtido da fonte:

```bash
uv run python scripts/import_public_sources.py icmbio arquivo.xlsx --source-url URL_OFICIAL
uv run python scripts/import_public_sources.py pgfn_sida arquivo.zip --source-url URL_OFICIAL --reference-date AAAA-MM-DD
```

Para CSV do Ibama, usar o identificador `ibama`; o catálogo CKAN estava sem resolução DNS durante a integração de 17/12/2026. O pesquisador usa a Pamgia quando não há carga local disponível. O campo de fonte identifica o endpoint efetivamente consultado.

Não há atualização agendada. Reexecutar a sincronização após atualizar os pagamentos amplia a cobertura de CNPJs. A extração inicial da PGFN foi ampliada para todos os CNPJs válidos da CEAP local; não representa indexação de todos os devedores do país.

## Identidade, interpretação e auditoria

O cruzamento exige CNPJ completo com dígitos verificadores válidos. Não usa nome, CPF, raiz cadastral ou preenchimento de zeros para atribuir um registro à empresa.

Autos ambientais são apresentados com data, situação e julgamento quando disponíveis. A Pamgia informa repetições por geometrias/atributos; atributos idênticos são deduplicados, mas o número de registros não é certificado do total de infrações. A camada pode omitir autos sem georreferenciamento. Termos de embargo e outros atos ambientais não têm uma integração separada nesta versão.

Na PGFN, os valores são convertidos em centavos, e o tipo de devedor é preservado. O sistema não soma corresponsáveis como inscrições diferentes nem transforma uma inscrição em dívida ativa em conclusão de irregularidade na despesa parlamentar. O snapshot não comprova a situação no ano do pagamento ou na data atual.

O editor e o auditor recebem cobertura e registros; o verificador determinístico compara esses campos e as relações com a evidência armazenada. O mapa limita a apresentação a 50 nós, e os detalhes das fontes continuam nos perfis. Respostas extensas limitam os exemplos exibidos a 20 registros por base, com indicação do total e de truncamento.

A ampliação das fontes cria um novo dossiê. A aprovação do dossiê anterior permanece vinculada ao hash daquela versão.

## Validação de 17/12/2026

A carga ICMBio leu 42.560 linhas e indexou 3.019 registros com CNPJ válido. As exportações PGFN leram 49.617.572 linhas SIDA e 3.397.082 previdenciárias; foram indexados 177.802 e 15.062 registros, respectivamente, para os 32.083 CNPJs válidos da CEAP local. Esses números são contagens de registros, não de empresas ou dívidas distintas.

A versão final está no [dossiê aprovado](../entregaveis/piloto-auditor-acionavel/dossier.md). As perguntas e a ressalva geral foram revisadas, e o contrato do auditor foi corrigido para separar observações de falhas verificáveis. O usuário aprovou explicitamente o conteúdo, e a decisão foi aplicada ao hash e ao checkpoint. Uma verificação posterior com GPT-4.1 também retornou PASS, sem alterar o conteúdo. As etapas anteriores permanecem arquivadas nos diretórios de revisões.

Houve controles positivos nas três fontes, preservados em `entregaveis/fontes-publicas/validacao.json`. O piloto pesquisou cinco fornecedores; um teve cinco registros PGFN, e os demais resultados são descritos na cobertura. A avaliação posterior de seis recortes reais está em `entregaveis/avaliacao-online-auditor-final/`. Os resultados são de desenvolvimento, com juiz ainda sem calibração humana; não representam precisão geral. A contagem atual de testes está em `entregaveis/testes.xml`.
