# Guia Rápido de Operação — Demo BSBora na Azure (`rg-bsbora-ncus`)

Guia prático para qualquer integrante do grupo **ligar, validar, atualizar e pausar** o ambiente da demonstração no Azure Container Apps (`northcentralus`) sem desperdiçar créditos do *Azure for Students*.

---

## 1. Endereços e Recursos Provisionados

- **Site + API (`bsbora-demo`):** `https://bsbora-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io`
- **Embeddings (`ollama-demo`):** `https://ollama-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io`
- **Resource Group / Região:** `rg-bsbora-ncus` (`northcentralus`)
- **Container Registry:** `acrbsbora3265084.azurecr.io/bsbora:<tag>`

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
3. **Baixe o modelo de embeddings no `ollama-demo`** *(necessário sempre que o `ollama-demo` reiniciar do zero)*:
   ```bash
   curl -X POST https://ollama-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io/api/pull \
     -H "Content-Type: application/json" \
     -d '{"name":"embeddinggemma:300m","stream":false}'
   ```

---

## 3. Como VALIDAR se está tudo no ar

```bash
curl -s https://bsbora-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io/api/health
```

Deve retornar `HTTP 200` com `"status": "configured"`, `"provider": "deepseek"` e `"embedding_model": "embeddinggemma:300m"`.

---

## 4. Como ATUALIZAR a imagem após novos merges na `main`

1. No GitHub, vá em **Actions** → **Build e Push de Imagem para ACR (BSBora)** → **Run workflow** (informe uma tag, ex.: o SHA curto do commit).
2. Atualize a Container App com a nova tag:
   ```bash
   az containerapp update --name bsbora-demo --resource-group rg-bsbora-ncus \
     --image acrbsbora3265084.azurecr.io/bsbora:<NOVA_TAG> -o none
   ```

---

## 5. Como PAUSAR após a demonstração (economizar créditos)

```bash
az containerapp update --name bsbora-demo --resource-group rg-bsbora-ncus --min-replicas 0 -o none
az containerapp update --name ollama-demo --resource-group rg-bsbora-ncus --min-replicas 0 -o none
```
