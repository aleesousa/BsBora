# Guia Rápido de Operação — Demo BSBora na Azure (`rg-bsbora-ncus`)

Guia prático para qualquer integrante do grupo **ligar, validar, atualizar e pausar** o ambiente da demonstração no Azure Container Apps (`northcentralus`) sem desperdiçar créditos do *Azure for Students*.

---

## 1. Endereços e Recursos Provisionados

- **Site + API (`bsbora-demo`):** `https://bsbora-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io`
- **Embeddings (`ollama-demo`):** `https://ollama-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io`
- **Resource Group / Região:** `rg-bsbora-ncus` (`northcentralus`)
- **Managed Environment:** `aca-bsbora-demo` (Express Environment)
- **Container Registry:**
  - Aplicação: `acrbsbora3265084.azurecr.io/bsbora:<SHA_CURTO>`
  - Embeddings persistente: `acrbsbora3265084.azurecr.io/ollama-bsbora:embeddinggemma-300m`

### Persistência do modelo de embeddings (Issue #142)

O ambiente `aca-bsbora-demo` foi provisionado como **Azure Container Apps Express Environment**, que não suporta montagem de volumes Azure Files (`ExpressEnvironmentResourceNotSupported`). Na configuração inicial com a imagem oficial `ollama/ollama:0.40.21`, qualquer escalonamento para `min-replicas 0` ou recriação de réplica apagava `/root/.ollama`, fazendo `GET /api/tags` retornar `{"models":[]}` e causando falhas `503` / `text_fallback` na busca semântica.

Para garantir persistência sem alterar o domínio HTTPS nem aumentar custos:
- O modelo `embeddinggemma:300m` é embutido em `/root/.ollama` na imagem **`acrbsbora3265084.azurecr.io/ollama-bsbora:embeddinggemma-300m`**, construída a partir de [`Dockerfile.ollama`](../../Dockerfile.ollama) via GitHub Actions (`.github/workflows/deploy_acr_image.yml` com `build_ollama=true`).
- Assim, mesmo após pausar (`min-replicas 0`) ou recriar a réplica, o `ollama-demo` sobe já com `embeddinggemma:300m` pronto, **sem exigir novo `ollama pull`**.

---

## 2. Como LIGAR antes da demonstração

1. Autentique no Azure CLI (se ainda não estiver logado):
   ```bash
   az login --use-device-code
   ```
2. Escale os dois contêineres de `0` para `1` réplica:
   ```bash
   az containerapp update --name ollama-demo --resource-group rg-bsbora-ncus --min-replicas 1 -o none
   az containerapp update --name bsbora-demo --resource-group rg-bsbora-ncus --min-replicas 1 --max-replicas 1 -o none
   ```
   A API usa uma réplica e um worker enquanto consultar o Nominatim público diretamente. Isso mantém todas as consultas no mesmo limitador. [Política de uso do Nominatim](https://operations.osmfoundation.org/policies/nominatim/) · [Opções de escala do Azure CLI](https://learn.microsoft.com/en-us/cli/azure/containerapp#az-containerapp-update)
3. *(Contingência — somente se `ollama-demo` estiver na imagem oficial sem modelo embutido)*:
   ```bash
   curl -X POST https://ollama-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io/api/pull \
     -H "Content-Type: application/json" \
     -d '{"name":"embeddinggemma:300m","stream":false}'
   ```

---

## 3. Como VALIDAR (saúde + teste funcional de embeddings + busca semântica)

O `GET /api/health` confirma apenas configuração; sempre valide também **`/api/tags`**, **`/api/embed`** (768 dimensões) e **`/api/retrieve`**:

```bash
# 1. Saúde da API BSBora
curl -s https://bsbora-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io/api/health

# 2. Confirmar que embeddinggemma:300m está disponível no ollama-demo
curl -s https://ollama-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io/api/tags

# 3. Teste funcional de geração de embeddings (deve retornar vetor de 768 dimensões)
curl -s -X POST https://ollama-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io/api/embed \
  -H "Content-Type: application/json" \
  -d '{"model":"embeddinggemma:300m","input":"Catedral Metropolitana de Brasilia"}' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print('model:', d.get('model'), 'dim:', len(d['embeddings'][0]))"

# 4. Teste de recuperação semântica ponta a ponta no bsbora-demo
curl -s -X POST https://bsbora-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io/api/retrieve \
  -H "Content-Type: application/json" \
  -d '{"message":"Onde fica a Catedral Metropolitana de Brasília?"}' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print('retrieval:', d.get('retrieval_method'), 'event_ranking:', d.get('event_ranking'), 'top3:', [m['codigo'] for m in d.get('matches',[])[:3]])"
```

Resultado esperado:
- `/api/health`: `HTTP 200`, `"status": "configured"`, `"provider": "deepseek"`, `"embedding_model": "embeddinggemma:300m"`.
- `/api/tags`: lista `embeddinggemma:300m`.
- `/api/embed`: `dim: 768`.
- `/api/retrieve`: `retrieval: hybrid`, `event_ranking: hybrid`, `PSS-002` no top-3.

---

## 4. Como ATUALIZAR as imagens após novos merges na `main`

O fluxo abaixo é manual. A automação planejada está descrita na [proposta de deploy automático na Azure](proposta-deploy-automatico-azure.md).

1. No GitHub, vá em **Actions** → **Build e Push de Imagem para ACR (BSBora)** → **Run workflow**:
   - Deixe `tag` vazio para publicar automaticamente com o **SHA curto do commit** (facilita rastreabilidade e rollback na #131).
   - Marque `build_ollama = true` apenas quando precisar reconstruir a imagem de embeddings (`Dockerfile.ollama`).
2. Atualize a Container App correspondente:
   ```bash
   # Atualizar aplicação (usando o SHA curto gerado no workflow)
   az containerapp update --name bsbora-demo --resource-group rg-bsbora-ncus \
     --image acrbsbora3265084.azurecr.io/bsbora:<SHA_CURTO> -o none

   # Atualizar imagem persistente do ollama-demo (quando rebuildar Dockerfile.ollama)
   az containerapp update --name ollama-demo --resource-group rg-bsbora-ncus \
     --image acrbsbora3265084.azurecr.io/ollama-bsbora:embeddinggemma-300m -o none
   ```

---

## 5. Como PAUSAR após a demonstração (economizar créditos)

```bash
az containerapp update --name bsbora-demo --resource-group rg-bsbora-ncus --min-replicas 0 -o none
az containerapp update --name ollama-demo --resource-group rg-bsbora-ncus --min-replicas 0 -o none
```

---

## 6. Automação no GitHub Actions (Deploy e Operação)

O repositório conta com os workflows descritos na [proposta de deploy automático na Azure](proposta-deploy-automatico-azure.md):

- **CI (`ci-pr.yml`):** executa `pytest backend/tests -q` e `node --test web/tests/*.test.mjs` em PRs e pushes na `main`.
- **Build no ACR (`deploy_acr_image.yml`):** reutilizável via `workflow_call` (ou disparo manual com `workflow_dispatch`, inclusive `build_ollama=true`).
- **Deploy Automático (`deploy_azure_demo.yml`):** dispara em pushes na `main` que alterem código da aplicação (`backend/`, `web/dist/`, `dados/`, `Dockerfile`), executa as suítes de backend e frontend, publica a imagem `bsbora:<SHA_CURTO>`, atualiza `bsbora-demo`, aguarda a revisão ficar pronta, valida `/` e `/api/health` e grava o comando de rollback no resumo. Também aceita disparo manual informando `image_tag` para rollback rápido sem rebuild.
- **Operar Demo (`operar_demo_azure.yml`):** disparo manual (`Actions` → **Operar Demo Azure (BSBora)**) com as ações `ligar`, `validar` e `pausar` diretamente pelo GitHub.

### Configuração única do OIDC (Azure + GitHub)

Para que o GitHub Actions autentique na Azure sem armazenar senhas fixas (e sem precisar de permissão de administrador no Entra ID — compatível com contas *Azure for Students*):

1. No **Azure Cloud Shell (Bash)** em `https://portal.azure.com`, crie uma **User-Assigned Managed Identity** dentro de `rg-bsbora-ncus` vinculada à branch `main` do repositório:
   ```bash
   SUBSCRIPTION_ID=$(az account show --query id -o tsv)
   TENANT_ID=$(az account show --query tenantId -o tsv)
   az identity create --name "id-bsbora-github-actions" --resource-group rg-bsbora-ncus -o none
   CLIENT_ID=$(az identity show --name "id-bsbora-github-actions" --resource-group rg-bsbora-ncus --query clientId -o tsv)
   PRINCIPAL_ID=$(az identity show --name "id-bsbora-github-actions" --resource-group rg-bsbora-ncus --query principalId -o tsv)

   az role assignment create --assignee-object-id "$PRINCIPAL_ID" --assignee-principal-type ServicePrincipal --role "Container Apps Contributor" --scope "/subscriptions/$SUBSCRIPTION_ID/resourceGroups/rg-bsbora-ncus" -o none

   az identity federated-credential create --name "bsbora-main-branch" --identity-name "id-bsbora-github-actions" --resource-group rg-bsbora-ncus --issuer "https://token.actions.githubusercontent.com" --subject "repo:aleesousa/BsBora:ref:refs/heads/main" --audiences "api://AzureADTokenExchange" -o none

   echo "AZURE_CLIENT_ID=$CLIENT_ID"
   echo "AZURE_TENANT_ID=$TENANT_ID"
   echo "AZURE_SUBSCRIPTION_ID=$SUBSCRIPTION_ID"
   ```
2. No **GitHub** (*Settings → Secrets and variables → Actions → Repository secrets*, acessível por quem administra o repositório), cadastre os três valores impressos acima (esses IDs identificam a identidade/tenant/assinatura, não são senhas):
   - `AZURE_CLIENT_ID`
   - `AZURE_TENANT_ID`
   - `AZURE_SUBSCRIPTION_ID`
3. Garanta que os secrets `ACR_USERNAME` e `ACR_PASSWORD` já estejam cadastrados em *Repository secrets*.
