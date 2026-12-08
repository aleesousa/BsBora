# Semana 7 — Planejamento do deploy do BSBora no Azure Container Apps

Com os créditos do Azure for Students obtidos pela equipe, a demonstração será publicada no Azure Container Apps. O objetivo é disponibilizar uma URL HTTPS e validar o chat com fontes e o fluxo **Planejar com custos** com cartaz. A implantação e a janela da demonstração seguem pendentes. [Azure for Students](https://azure.microsoft.com/en-us/free/students)

## Arquitetura da demonstração

A imagem do BSBora contém o FastAPI, o site em `web/dist` e as dependências do RapidOCR. O ingress HTTPS encaminha as requisições ao contêiner do BSBora na porta `8000`, com o site e `/api/*` no mesmo endereço. Um segundo contêiner na mesma réplica executa o Ollama em `127.0.0.1:11434` e gera embeddings de 768 dimensões com `embeddinggemma:300m`. O Supabase fornece o catálogo e a busca no índice `pgvector`. A DeepSeek atende as chamadas de geração do chat e dos agentes. [Dockerfile](../../Dockerfile) · [Contêineres no Azure Container Apps](https://learn.microsoft.com/en-us/azure/container-apps/containers) · [Configuração do backend](../../backend/README.md)

Na primeira publicação, usar modo de revisão única, `minReplicas=1`, `maxReplicas=1` e um worker do Uvicorn. O Planejador guarda a sessão em memória entre o envio do cartaz e o detalhamento. Após um reinício ou troca de revisão, a pessoa precisa pedir um novo planejamento. [Sessões do Planejador](../../backend/agents/planner/sessions.py) · [Escala no Azure Container Apps](https://learn.microsoft.com/en-us/azure/container-apps/scale-app)

## Execução local com Docker Compose

O Docker Compose sobe o BSBora e o Ollama com rede compartilhada, como na réplica planejada para a Azure. A imagem do BSBora é construída para `linux/amd64`. O site e a API ficam acessíveis em `http://127.0.0.1:8000/`, e o Ollama atende ao BSBora na porta `11434` dentro dos contêineres. Os modelos baixados ficam no volume `ollama-models`. [Dockerfile](../../Dockerfile) · [Configuração do Compose](../../compose.yaml) · [Rede no Docker Compose](https://docs.docker.com/reference/compose-file/services/#network_mode)

Preencher `backend/.env` com os valores do ambiente local, alinhando projeto e tabelas do Supabase com `web/dist/config.mjs`. Para a configuração da demonstração, usar `CHAT_PROVIDER=deepseek` com as credenciais da API. O Compose injeta a configuração em tempo de execução, desativa a indexação automática e limpa a variável `SUPABASE_SECRET_KEY` no contêiner. [Exemplo de configuração](../../backend/.env.example)

Na raiz do repositório, com o Docker Desktop em execução:

```sh
docker compose up -d --build --wait
docker compose exec -T ollama ollama pull embeddinggemma:300m
curl --fail http://127.0.0.1:8000/api/health
docker compose exec -T bsbora python -m backend.embeddings
```

O download do modelo é necessário na primeira execução com um volume vazio. Se o ambiente local usar `CHAT_PROVIDER=ollama`, baixar também o modelo definido em `OLLAMA_MODEL`. Use `docker compose logs -f bsbora` para acompanhar a API e `docker compose stop` para parar os serviços.

### Evidência do teste em contêiner

Em 8 de dezembro de 2026, a imagem Linux AMD64 serviu o site e respondeu em `/api/health` com HTTP 200. Um cartaz sintético passou pelo RapidOCR e retornou saldo de R$ 8 em 3,17 s. O detalhamento recuperou a mesma sessão e retornou HTTP 200 em 0,01 s. Esse ensaio usou dados de demonstração e agentes simulados. Os critérios de publicação abaixo se aplicam à URL HTTPS na Azure.

Com o Docker Compose, os dois serviços iniciaram e passaram nas verificações de saúde. A API respondeu em `http://127.0.0.1:8000/api/health` com `status: configured`, catálogo Supabase e provedor DeepSeek configurados. O BSBora consultou o Ollama no contêiner vizinho e obteve dois vetores de 768 dimensões com `embeddinggemma:300m`. A busca vetorial isolada na tabela `passeios` do Supabase retornou três resultados em 6,15 s.

A consulta local a `POST /api/retrieve` com passeios, cinema e eventos excedeu os 45 s de espera do primeiro ensaio e os 130 s da repetição. A latência da consulta completa segue pendente de validação antes da demonstração.

## Sequência de implantação

1. **Confirmar os recursos.** Conferir saldo e validade dos créditos, permissões e quotas da região. Estimar Container Apps, registro de imagens, armazenamento do modelo e logs para a janela de demonstração. Conferir em separado o saldo da API DeepSeek. [Consulta aos créditos](https://learn.microsoft.com/en-us/azure/cost-management-billing/manage/azurestudents-subscription-disabled#you-used-all-of-your-credit) · [Quotas do Container Apps](https://learn.microsoft.com/en-us/azure/container-apps/quotas)
2. **Preparar a revisão e os dados de teste.** Selecionar o SHA aprovado com suporte à DeepSeek. Rodar `python -m pytest backend/tests -q` e `node --test web/tests/*.test.mjs` nessa revisão. Separar um passeio publicado e indexado, um cartaz legível para data futura, uma versão com preço cortado e uma origem com rota conhecida. [Execução local](../../COMO_RODAR.md) · [Roteiro de demonstração](../semana-6/demonstracao.md)
3. **Construir e testar a imagem local.** Subir a revisão aprovada com Docker Compose. Conferir o site, `/api/health` e a geração de embeddings antes de enviar a imagem Linux AMD64 ao registro. [Plataforma de imagem no Azure](https://learn.microsoft.com/en-us/azure/container-apps/containers)
4. **Disponibilizar a imagem para o Container Apps.** Enviar a imagem da revisão aprovada ao Azure Container Registry com uma etiqueta baseada no SHA. No Container Apps, selecionar essa imagem para o contêiner principal e configurar uma identidade gerenciada com permissão de leitura no registro. Ativar ingress HTTP externo com porta de destino `8000`, manter HTTPS obrigatório e usar `/api/health` como verificação HTTP do contêiner principal. [Publicação de imagens no registro](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-get-started-docker-cli) · [Identidade gerenciada](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity-image-pull) · [Verificações de saúde](https://learn.microsoft.com/en-us/azure/container-apps/health-probes)
5. **Preparar o Ollama.** Adicionar o contêiner oficial do Ollama com versão registrada na mesma Container App. Definir `OLLAMA_HOST=127.0.0.1:11434` no Ollama e `OLLAMA_URL=http://127.0.0.1:11434` no BSBora. Montar um compartilhamento do Azure Files em `/root/.ollama` para preservar o modelo. No console do contêiner Ollama, executar `ollama pull embeddinggemma:300m` e conferir a dimensão e o `digest` com o perfil usado pelo índice. Deixar `EMBEDDINGS_URL` e `EMBEDDINGS_API_TOKEN` vazios para usar o Ollama local. [Ollama no Docker](https://docs.ollama.com/docker) · [Console do Container Apps](https://learn.microsoft.com/en-us/azure/container-apps/container-console) · [Volumes no Container Apps](https://learn.microsoft.com/en-us/azure/container-apps/storage-mounts) · [Perfil de embeddings](../../backend/embedding_profile.py)
6. **Configurar o BSBora.** Definir `CATALOG_SOURCE=supabase`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_CATALOG_TABLES=passeios,sessoes_cinema,eventos_brasilia` e `AUTO_INDEX_ENABLED=false`. Alinhar as tabelas e o projeto com `web/dist/config.mjs`. Manter `SUPABASE_SECRET_KEY` vazia e executar eventual reindexação em outro ambiente. Definir `CHAT_PROVIDER=deepseek` e `DEEPSEEK_MODEL`. Configurar `DEEPSEEK_API_KEY` por referência a um segredo do Container Apps. Usar `PLANNER_AGENTS_MODE=real` e `PLANNER_MOCK_AGENTS` vazio. [Ambiente do backend](../../backend/.env.example) · [Segredos no Container Apps](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets)

## Critérios de publicação

- [ ] Abrir o site pela URL HTTPS em outro dispositivo. Conferir o catálogo real, as tabelas esperadas e `provider: deepseek` em `GET /api/health`.
- [ ] Consultar um passeio indexado em `POST /api/retrieve` e confirmar fonte e similaridade. Repetir no chat e verificar `model_called: true` e `provider: deepseek` no log `chat_response`.
- [ ] Enviar um cartaz legível pelo navegador e conferir OCR real, sessão, deslocamento, ingresso, total e saldo. Abrir o detalhamento da opção aprovada e conferir que a segunda requisição recupera a mesma sessão. Repetir com orçamento insuficiente e com preço ilegível sem confirmação no catálogo. Testar o envio próximo de 5 MiB e a mensagem para um arquivo acima do limite.
- [ ] Medir separadamente o envio e o detalhamento pela URL HTTPS, na primeira execução e nas seguintes. Registrar duração, status HTTP e `request_id` quando disponível. Cada requisição do Planejador deve concluir antes dos 240 s do ingress HTTP, enquanto o navegador aguarda até 300 s. Comparar as medições com a meta de 5 s do RNF07 e registrar os desvios. [Timeout do ingress](https://learn.microsoft.com/en-us/azure/container-apps/ingress-overview#http) · [Timeout no frontend](../../web/dist/financial-planner.mjs#L112) · [Medições da Semana 6](../semana-6/evidencia_issue_84.md)
- [ ] Reunir URL, SHA, modelos, `digest` dos embeddings, tempos, capturas e trechos de logs. Usar dados fictícios e remover credenciais e dados pessoais antes de compartilhar as evidências. [Roteiro de demonstração](../semana-6/demonstracao.md)

## Contingência e encerramento

Se houver regressão, publicar novamente a última imagem validada e sua configuração, e repetir os critérios de publicação. Se a primeira publicação ficar bloqueada por quota, integração ou tempo de resposta, usar a demonstração local e registrar a causa e as evidências. [Execução local](../../COMO_RODAR.md)

Ao fim da janela combinada, parar a Container App e conferir o saldo dos créditos e os custos residuais do registro, do armazenamento e dos logs. [Operações da Container App](https://learn.microsoft.com/en-us/cli/azure/containerapp#az-containerapp-stop) · [Cobrança do Azure Container Apps](https://learn.microsoft.com/en-us/azure/container-apps/billing)
