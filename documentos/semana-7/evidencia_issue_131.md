# Evidência — Issue #131: Monitoramento, Detecção de Drift, Shadow e Resposta à Degradação

**Issue:** `#131` — `[MLOps] Validar monitoramento, detecção de drift e resposta à degradação`  
**Data da execução:** `2026-12-10` (`2026-12-10T12:10:06+00:00`)  
**Revisão base (Git SHA):** `b23ff49` (branch `feat/mlops-monitoramento-drift-131`)  
**Script reproduzível:** [`backend/experiments/mlops_monitor_drift.py`](../../backend/experiments/mlops_monitor_drift.py)  
**Testes automatizados:** [`backend/tests/test_mlops_monitor_drift.py`](../../backend/tests/test_mlops_monitor_drift.py) (`4 passed`)  
**Artefato JSON bruto:** [`evidencias/issue-131/execucao_mlops_drift.json`](evidencias/issue-131/execucao_mlops_drift.json)

---

## 1. Política de Monitoramento Contínuo (Logs + Referência #81)

O monitoramento reaproveita diretamente os eventos estruturados já emitidos pelo backend (`uvicorn.error` em nível `INFO`) — **`chat_response`**, **`planner_fase`** e **`planner_catalogo`** — combinados à bateria de 15 consultas padronizadas da Issue `#81` ([`evidencia_avaliacao_chat_rag.json`](evidencia_avaliacao_chat_rag.json) e [`evidencia_avaliacao_chat_rag_deepseek.json`](evidencia_avaliacao_chat_rag_deepseek.json)).

### Privacidade e sanitização
A função `agregar_logs_estruturados` aplica uma *allowlist* estrita (`_CAMPOS_PERMITIDOS_LOG`) contendo apenas metadados operacionais (`event`, `provider`, `model`, `status_code`, `total_elapsed_ms`, `duracao_ms`, `fase`, `origem`, `situacao`, `erro_tipo`, `event_ranking`). **Nenhuma mensagem livre de usuário, histórico, endereço pessoal ou credencial entra nos logs ou relatórios.**

### Parâmetros da política (`POLITICA_MONITORAMENTO_MLOPS`)
- **Janela:** rodada semanal ou pós-release (janela móvel de `7 dias`).
- **Amostra mínima:** `15` consultas padronizadas (`11` com alvo cadastrado para `Hit@3` e `4` de abstenção).
- **Destinos de alerta:**
  1. Log JSON estruturado em `stdout` (`uvicorn.error` → Azure Container Apps Log Stream);
  2. Resumo automático em `$GITHUB_STEP_SUMMARY` (GitHub Actions);
  3. Artefato versionado em [`execucao_mlops_drift.json`](evidencias/issue-131/execucao_mlops_drift.json).

| Métrica | Fonte | Referência (DeepSeek `c97346e`) | Limiar de alerta | Código do alerta | Ação definida |
| --- | --- | --- | --- | --- | --- |
| **Qualidade da recuperação (`Hit@3`)** | `/api/retrieve` (#81) | `100,0%` (`11/11`) | `< 90,0%` (`CRITICAL`) | `DRIFT_RECUPERACAO_HIT3` | Auditar Supabase, reexecutar coleta/saneamento e reindexar `pgvector` |
| **Cobertura de fontes/links** | `/api/chat` (`200 OK` com alvo) | `100,0%` (`10/10`) | `< 85,0%` (`WARNING`), `< 70,0%` (`CRITICAL`) | `QUEDA_COBERTURA_FONTES` | Checar `url_evento`/`fonte_url` nos scrapers e `grounding.py`; despublicar inválidos |
| **Taxa de erro HTTP do provedor** | `chat_response.status_code != 200` | `6,7%` (`1/15`) | `> 10,0%` (`CRITICAL`) | `DEGRADACAO_PROVEDOR_ERROS` | Verificar cota/saúde do provedor; acionar failover de `CHAT_PROVIDER` e revalidar |
| **Taxa de fallback operacional** | `event_ranking=text_fallback` / `planner_catalogo` | `0,0%` (`0/15`) | `> 15,0%` (`WARNING`) | `FALLBACK_OPERACIONAL_ALTO` | Verificar `ollama-demo` (`embeddinggemma:300m`) e latência do `pgvector` |
| **Latência mediana (`/api/chat`)** | `chat_response.total_elapsed_ms` | `5,557 s` | `> 7,0 s` (`WARNING`), `> 10,0 s` (`CRITICAL`) | `DEGRADACAO_LATENCIA_MEDIANA` | Checar réplicas/cold-start na Azure, provedor LLM e cache de embeddings |
| **Latência P95 (`/api/chat`, nearest-rank)** | `chat_response.total_elapsed_ms` | `6,575 s` | `> 10,0 s` (`WARNING`), `> 15,0 s` (`CRITICAL`) | `DEGRADACAO_LATENCIA_P95` | Investigar cauda de latência (timeout de provedor ou fila de transporte) |

> **Nota sobre o critério determinístico de `Hit@3`:** o script usa `REGRAS_ALVO_HIT3` por identificador de pergunta (`S3-01`..`CN-02`), tornando o cálculo de `Hit@3` 100% reproduzível por código sem depender de julgamento manual.

---

## 2. Roteiro Reproduzível de Execução

Para reproduzir integralmente o ensaio (referência → drift induzido → alertas → revalidação → shadow → sonda em produção):

```bash
# 1. Testes unitários determinísticos (offline)
.venv/bin/python -m pytest backend/tests/test_mlops_monitor_drift.py -v

# 2. Execução do monitor com sonda somente leitura em produção (Azure Container Apps)
.venv/bin/python -m backend.experiments.mlops_monitor_drift \
  --azure-url https://bsbora-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io
```

Saída JSON estruturada observada em `2026-12-10`:

```json
{
  "event": "mlops_drift_validation",
  "git_sha": "b23ff49",
  "baseline_status": "OK",
  "drift_dados_status": "CRITICAL",
  "drift_provedor_status": "CRITICAL",
  "revalidacao_status": "OK",
  "shadow_decisao": "PROMOVER",
  "producao_health_ok": true,
  "producao_retrieve_ok": true
}
```

---

## 3. Demonstração de Detecção de Drift e Sinais Operacionais

Partindo da referência validada (`deepseek-flash`, SHA `c97346e`, `status_geral = OK`, `0` alertas), o script induz duas degradações controladas sobre cópias isoladas do conjunto de referência (`simulacao_controlada_sobre_referencia_81`) e verifica o disparo de alertas e a recuperação:

| Etapa do ensaio | `Hit@3` | Cobertura de links (`200` c/ alvo) | Taxa erro HTTP | Taxa fallback | Status geral | Alertas disparados |
| --- | :---: | :---: | :---: | :---: | :---: | --- |
| **1. Referência (`c97346e`)** | `100,0%` (`11/11`) | `100,0%` (`10/10`) | `6,7%` (`1/15`) | `0,0%` | **`OK`** | Nenhum (`0`) |
| **2A. Drift de dados/recuperação (induzido)** | **`72,7%`** (`8/11`) | **`70,0%`** (`7/10`) | `6,7%` (`1/15`) | `0,0%` | **`CRITICAL`** | `DRIFT_RECUPERACAO_HIT3` (`CRITICAL`), `QUEDA_COBERTURA_FONTES` (`WARNING`) |
| **2B. Degradação de provedor + fallback (induzido)** | `100,0%` (`11/11`) | `100,0%` (`7/7`) | **`26,7%`** (`4/15`) | **`26,7%`** (`4/15`) | **`CRITICAL`** | `DEGRADACAO_PROVEDOR_ERROS` (`CRITICAL`), `FALLBACK_OPERACIONAL_ALTO` (`WARNING`) |
| **3. Revalidação pós-recuperação** | `100,0%` (`11/11`) | `100,0%` (`10/10`) | `6,7%` (`1/15`) | `0,0%` | **`OK`** | Nenhum (`0`) — `recuperado_com_sucesso: true` |

- **O que foi induzido no Cenário 2A:** corrupção do top-3 e remoção de links nas consultas `S3-01`, `EV-01` e `EV-03` (simulando expiração de eventos/passeios ou desalinhamento de embeddings).
- **O que foi induzido no Cenário 2B:** injeção de 3 erros `HTTP 502` adicionais (`S3-02`, `EV-01`, `CN-01`) e 4 quedas para `event_ranking=text_fallback` (`S3-01`, `S3-03`, `EV-03`, `EV-04`), simulando instabilidade simultânea do provedor LLM e do serviço de embeddings.

---

## 4. Avaliação em Shadow (Sem Interferir na Resposta ao Usuário)

A configuração candidata (`deepseek / deepseek-flash`, SHA `c97346e`) foi avaliada em modo **shadow replay** (`homologacao_local_shadow_replay`, `interferencia_usuario: false`) sobre as mesmas `15` consultas de referência usadas na baseline anterior (`ollama / qwen2.5:3b`, SHA `d48b76c`), ambas compartilhando o mesmo catálogo Supabase (`passeios`, `sessoes_cinema`, `eventos_brasilia`) e o mesmo modelo de embeddings (`embeddinggemma:300m`, 768d).

| Métrica (`n = 15`) | Baseline (`ollama/qwen2.5:3b`, `d48b76c`) | Candidata Shadow (`deepseek/deepseek-flash`, `c97346e`) | Delta | Critério de promoção |
| --- | :---: | :---: | :---: | :---: |
| **`Hit@3` (11 alvos)** | `100,0%` (`11/11`) | `100,0%` (`11/11`) | `0,0 pp` | `>= baseline` e `>= 90%` (**PASS**) |
| **Taxa de erro HTTP** | `20,0%` (`3/15`) | `6,7%` (`1/15`) | **`-13,3 pp`** | `<= baseline` e `<= 10%` (**PASS**) |
| **Cobertura de links (`200` c/ alvo)** | `100,0%` (`8/8`) | `100,0%` (`10/10`) | `0,0 pp` | `>= 85%` (**PASS**) |
| **Latência mediana (`/api/chat`)** | `9,825 s` | `5,557 s` | **`-4,268 s (-43,4%)`** | `<= baseline` (**PASS**) |
| **Latência P95 (nearest-rank)** | `17,219 s` | `6,575 s` | **`-10,644 s (-61,8%)`** | Informativo (**MELHOROU**) |
| **Respostas `200 OK` em até `5 s`** | `6,7%` (`1/15`) | `33,3%` (`5/15`) | **`+26,6 pp`** | Informativo (**MELHOROU**) |

- **Decisão automatizada:** **`PROMOVER`** (6/6 critérios atendidos).
- **Critério de rollback imediato:** retornar `CHAT_PROVIDER=ollama` (`qwen2.5:3b`) caso `Hit@3 < 90%`, `taxa_erro_http > 10%` ou `cobertura_links < 85%` em qualquer janela de monitoramento.
- **Limitação registrada para `#82`:** o comparativo shadow foi executado em **homologação local** (`shadow replay` offline sobre o mesmo conjunto de consultas, sem espelhamento de tráfego real de usuários em produção); a promoção resultante (`deepseek-flash` + `embeddinggemma:300m`) foi validada em seguida na instância de **produção na Azure** (Seção 6).

---

## 5. Resposta à Degradação e Estratégia de Atualização / "Retreino"

### Condição dos modelos (transparência técnica para a banca)
O BSBora utiliza **modelos pré-treinados e/ou gerenciados** — geração via `deepseek-flash` (API DeepSeek) ou `qwen2.5:3b` (Ollama) e embeddings via `embeddinggemma:300m` (Ollama, 768 dimensões). **A equipe não executa ajuste fino (*fine-tuning*) de pesos de rede neural.**

Nesse contexto de arquitetura RAG, a estratégia equivalente a "retreino" e resposta à degradação atua sobre as camadas sob controle direto da equipe:

| Gatilho (alerta) | Responsável | Ação de recuperação executável | Revalidação obrigatória | Critério de retorno ao normal |
| --- | --- | --- | --- | --- |
| `DRIFT_RECUPERACAO_HIT3` (`Hit@3 < 90%`) | Frente de Dados/Catálogo + Backend RAG | 1) Reexecutar pipelines de atualização/saneamento (`atualizar_eventos_sympla.yml`, `atualizar_cinemas.yml`, `atualizar_locais_osm.yml`) despublicando registros vencidos/inválidos;<br>2) Reindexar embeddings no `pgvector` (`python -m backend.embeddings`). | Rodar `mlops_monitor_drift.py` e suíte `pytest backend/tests -q`. | `Hit@3 >= 90%` e `status_geral == "OK"`. |
| `QUEDA_COBERTURA_FONTES` (`< 85%`) | Frente de Dados/Scrapers | Corrigir extração de `url_evento`/`fonte_url`, despublicar registros sem fonte válida (`publicado = false`) e validar `grounding.py`. | Reexecutar consultas afetadas e `test_scraper_semantic_validation.py`. | Cobertura de links `>= 85%` sem links quebrados. |
| `DEGRADACAO_PROVEDOR_ERROS` (`> 10%`) ou `FALLBACK_OPERACIONAL_ALTO` (`> 15%`) | Frente de Infraestrutura/Backend | 1) Alternar `CHAT_PROVIDER` (`deepseek` ↔ `ollama`) via variável de ambiente no Azure Container Apps sem rebuild de imagem;<br>2) Reiniciar/escalar réplica de `ollama-demo` (`embeddinggemma:300m`). | Verificar `/api/health`, `/api/retrieve` (`event_ranking: hybrid`) e bateria de 15 perguntas. | Taxa de erro `<= 10%` e `event_ranking == "hybrid"`. |
| `DEGRADACAO_LATENCIA_MEDIANA` / `P95` | Frente de Infraestrutura/Backend | Garantir `min-replicas >= 1` na janela de uso (evita *cold start* na Azure), revisar cache de embeddings e timeouts de provedor. | Medir mediana e P95 após ajuste. | Mediana `<= 7,0 s` e P95 `<= 10,0 s`. |

---

## 6. Sonda em Produção (Azure Container Apps) e Matriz para a Issue #82

Em `2026-12-10T12:10:06+00:00`, o roteiro executou uma sonda somente leitura contra a instância publicada na Azure (`https://bsbora-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io`):

- **`GET /api/health`:** `HTTP 200` em `3.597,7 ms` — `status: configured`, `provider: deepseek`, `model: deepseek-flash`, `embedding_model: embeddinggemma:300m` (`768d`), `retrieval: hybrid`, `event_ranking: hybrid`, fontes `passeios`, `sessoes_cinema`, `eventos_brasilia`.
- **`POST /api/retrieve`** (`"Onde fica a Catedral Metropolitana de Brasília?"`): `HTTP 200` em `3.993,8 ms` — `retrieval_method: hybrid`, `event_ranking: hybrid` (sem fallback textual), `published_count: 3872`, `indexed_count: 138`, top-3 `["PSS-002", "EVT-civico-catedral-metropolitana-brasilia-2026-12-12", "PSS-073"]` (`Hit@3 = true`).

### Matriz de ambientes executados (para registro fiel no relatório final `#82`)

| Etapa | Ambiente executado | Estado na data de corte (`10/12/2026`) |
| --- | --- | --- |
| Logs estruturados (`chat_response`, `planner_fase`, `planner_catalogo`) sem PII | **Produção (Azure)** e **Homologação (local)** | **Implementado e ativo** |
| Alertas operacionais dos pipelines de coleta/saneamento (`GitHub Actions`) | **Produção (GitHub Actions + Supabase)** | **Implementado e ativo** |
| Sonda de saúde e recuperação híbrida (`/api/health` + `/api/retrieve`) | **Produção (Azure Container Apps HTTPS)** | **Executado e comprovado (`200 OK`, `Hit@3 = true`)** |
| Avaliação comparativa em Shadow (`qwen2.5:3b` vs. `deepseek-flash`, `n = 15`) | **Homologação (local — shadow replay)** | **Executado e comprovado (`PROMOVER`)** |
| Ensaio de drift induzido, disparo de alertas e revalidação pós-recuperação | **Simulação controlada sobre referência `#81`** | **Executado e comprovado (`OK → CRITICAL → OK`)** |
| Espelhamento automático de tráfego real de usuários (shadow/canary em tempo real) | **Produção** | **Pendente (fora do escopo do piloto acadêmico; documentado como próximo passo)** |
| Fine-tuning / retreino de pesos de LLM ou embeddings | **Não aplicável** | **Modelos pré-treinados/gerenciados; mitigação via atualização de catálogo, reindexação `pgvector` e troca controlada de provedor** |
