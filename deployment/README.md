# Implantação preparada, ainda não publicada

**Atualização:** o caminho local com LangServe foi implementado e validado separadamente, sem assinatura de hospedagem. Ver [operação e evidências locais](local-serving.md). As seções abaixo descrevem a alternativa Agent Server/Kubernetes e seus bloqueios; não são pré-requisito para demonstrar o serving local.

Foram executados Helm lint e renderização do chart oficial langgraph-cloud 0.4.1. A verificação confere uma réplica, estratégia Recreate, PVC, autenticação, serviço ClusterIP e PostgreSQL/Redis externos. [Registro estático e bloqueios reais](../entregaveis/deployment/validation.json). Isso não comprova build, licença, conexão ao cluster ou execução da imagem.

O preflight da CLI respondeu que a hospedagem LangSmith não está habilitada na organização. O Docker local respondeu permission denied no socket. Não foi contratado serviço pago, publicado endpoint ou apresentado servidor de desenvolvimento como produção.

## Caminho de publicação

1. Disponibilizar hospedagem LangSmith na conta autorizada, ou um cluster Kubernetes e PostgreSQL/Redis externos. Confirmar a licença aplicável à conta para Agent Server standalone. A opção cloud não elimina a necessidade de resolver a persistência dos dados SQLite da aplicação.
2. Construir a imagem deste repositório em Docker autorizado: `uv run langgraph build -t <registro>/mapa:<versao>`. Publicar a imagem no registro permitido e substituir repository/tag em values.yaml pela imagem verificada, preferencialmente com digest.
3. Criar PVC de storage.yaml no namespace desejado, com armazenamento em bloco e filesystem compatível com SQLite/WAL. Restaurar evidence.db e public_sources.db a partir de backups consistentes. A aplicação grava novas evidências no mesmo diretório; não montar somente leitura. Usar scripts/snapshot_deployment_data.py. Não copiar bancos ativos diretamente com arquivos WAL separados.
4. Provisionar Secrets existentes pelo gerenciador autorizado: mapa-platform (api_key e, se aplicável, langgraph_cloud_license_key); mapa-postgres (postgres_connection_url com TLS validado); mapa-redis (redis_connection_url); mapa-application (OPENAI_API_KEY, SUPABASE_URL e chave backend). Segredos não devem constar dos manifests ou do ZIP. Substituir REPLACE_WITH_WORKSPACE_ID pelo workspace autorizado.
5. Renderizar/aplicar o chart com o post-renderer incluído. Ele define Recreate, necessário para evitar dois pods simultâneos usando o SQLite durante upgrades. Uma réplica e um job por worker são limites operacionais desta versão; há interrupção durante upgrades. Não habilitar escala horizontal sem migrar o catálogo de evidências para armazenamento adequado.

Exemplo após preparar Secrets, PVC e os valores efetivos:

```bash
helm upgrade --install mapa langchain/langgraph-cloud --version 0.4.1 \
  --namespace mapa --create-namespace -f deployment/values.yaml \
  --post-renderer "$PWD/.venv/bin/python" \
  --post-renderer-args "$PWD/deployment/post_render.py" --wait
```

O repositório Helm é https://langchain-ai.github.io/helm. A identidade/hash do chart usado nesta preparação está em chart-manifest.json. O pacote deve ser conferido pelo hash antes de reproduzir a validação. Com o pacote e Helm presentes, `uv run python scripts/check_deployment.py --helm <helm> --chart <chart.tgz>` repete lint/render e preflight local. O script não instala no cluster.

## Validação pendente no ambiente real

Verificar rollout e /ok; realizar operação protegida sem credenciais e confirmar rejeição; executar uma apuração com chave autorizada e conferir trace, fontes e interrupção humana. Reiniciar pod e conferir a continuidade da thread e das evidências. Testar aprovação de uma nova execução com uma pessoa, sem reutilizar a aprovação de outro hash. Verificar backup/restore e drenagem antes de upgrades. Manter o serviço interno até configurar TLS e controles de acesso efetivos. O A2A continua restrito ao ambiente de confiança; isolamento de múltiplos usuários não foi homologado.

Um incidente de produção só pode ser documentado se realmente observado. As falhas de desenvolvimento preservadas não satisfazem essa evidência por mudança de nome.

Referências consultadas: [standalone Agent Server](https://docs.langchain.com/langsmith/deploy-standalone-server) e [chart oficial](https://github.com/langchain-ai/helm/tree/main/charts/langgraph-cloud). As configurações foram renderizadas localmente; o uso operacional continua condicionado à infraestrutura.
