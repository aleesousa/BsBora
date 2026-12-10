# Evidência — Issue #131: Monitoramento, Detecção de Drift, Shadow e Resposta à Degradação

**Issue:** `#131` — `[MLOps] Validar monitoramento, detecção de drift e resposta à degradação`
**Data de corte:** `2026-12-10` (relatório gerado em `2026-12-10T20:01:02+00:00`, revisão `315f7d3`)
**Script reproduzível:** [`backend/experiments/mlops_monitor_drift.py`](../../backend/experiments/mlops_monitor_drift.py)
**Testes automatizados:** [`backend/tests/test_mlops_monitor_drift.py`](../../backend/tests/test_mlops_monitor_drift.py) (`23 passed`) e [`backend/tests/test_observability.py`](../../backend/tests/test_observability.py)
**Workflow manual:** [`.github/workflows/monitor_mlops.yml`](../../.github/workflows/monitor_mlops.yml)

**Artefatos desta execução** ([`evidencias/issue-131/`](evidencias/issue-131/)):

| Arquivo | O que é | Ambiente |
| --- | --- | --- |
| [`execucao_mlops_drift.json`](evidencias/issue-131/execucao_mlops_drift.json) | Relatório consolidado (política, drift, shadow, rollback, sinais reais) | — |
| [`coleta_producao_azure_49a1417.json`](evidencias/issue-131/coleta_producao_azure_49a1417.json) | Bateria de 15 perguntas durante o incidente (`18:21:40Z`) | **Produção (Azure)** |
| [`coleta_revalidacao_azure_49a1417.json`](evidencias/issue-131/coleta_revalidacao_azure_49a1417.json) | Bateria de 15 perguntas após a recuperação (`18:58:10Z`) | **Produção (Azure)** |
| [`coleta_bateria_ampliada_azure_49a1417.json`](evidencias/issue-131/coleta_bateria_ampliada_azure_49a1417.json) | Bateria ampliada de 21 perguntas, 11 com alvo nomeado (`19:59:51Z`) | **Produção (Azure)** |
| [`coleta_shadow_ollama_3cd5632.json`](evidencias/issue-131/coleta_shadow_ollama_3cd5632.json) | Bateria com `CHAT_PROVIDER=ollama` (`qwen2.5:3b`) | Homologação local |
| [`coleta_shadow_deepseek_3cd5632.json`](evidencias/issue-131/coleta_shadow_deepseek_3cd5632.json) | Bateria com `CHAT_PROVIDER=deepseek` (`deepseek-flash`) | Homologação local |

> As coletas registram apenas identificadores das perguntas de teste, códigos do catálogo, status, tempos e links. O texto das respostas, mensagens de usuários reais, endereços e credenciais não são gravados.

---

## 1. Política de monitoramento

O monitoramento usa três fontes:

- **Logs estruturados do backend:** `chat_response`, `planner_fase` e `planner_catalogo`, no logger `uvicorn.error`. A partir desta entrega, o `chat_response` também registra **`event_ranking`** (`hybrid`, `text` ou `text_fallback`; `null` quando não há busca). Esse é o sinal de fallback da busca, que antes não existia no log. Só o modo de ranqueamento entra, nunca o texto consultado.
- **Bateria padronizada da #81:** 15 perguntas, sendo 5 com item nomeado no gabarito, 6 por categoria e 4 de abstenção. O modo `--coletar` executa a bateria contra qualquer ambiente e grava no mesmo formato.
- **Bateria de monitoramento da #131** ([`bateria_mlops_131.json`](../../backend/experiments/bateria_mlops_131.json)): as 15 perguntas da #81 mais 6 com item nomeado (`NM-01`..`NM-06`), totalizando **11 alvos para o Hit@3 estrito**. Ela é usada com `--coletar --bateria`.
- **Sonda somente leitura de produção:** `/api/health` e `/api/retrieve`.

A agregação de logs usa uma *allowlist* de campos operacionais (`_CAMPOS_PERMITIDOS_LOG`). Respostas sem chamada ao LLM ficam na chave `provider/sem_modelo`, separadas da latência do modelo.

- **Janela:** rodada pós-release ou disparo manual do workflow.
- **Amostra mínima:** 15 perguntas, com pelo menos 5 de alvo nomeado (o tamanho do conjunto da #81). A bateria de monitoramento tem 11.
- **Destinos de alerta:** JSON em `stdout`, `$GITHUB_STEP_SUMMARY` no workflow manual e artefato do workflow (30 dias).

| Métrica | Como é medida | Limiar | Alerta | Ação definida |
| --- | --- | --- | --- | --- |
| **Hit@3 estrito** | Código exato do gabarito no top-3, nas perguntas com item nomeado: 5 da #81 (`S3-01` → `PSS-002`, `S3-02` → `PSS-011`, `S3-04` → `PSS-008`, `S3-05` → `PSS-007`, `EV-02` → `EVT-CCB-`) e 6 da bateria ampliada (`NM-01` → `PSS-001`, `NM-02` → `PSS-003`, `NM-03` → `PSS-005`, `NM-04` → `PSS-010`, `NM-05` → `PSS-018`, `NM-06` → `PSS-046`) | `< 90%` CRITICAL | `DRIFT_RECUPERACAO_HIT3` | Auditar catálogo, rodar coleta e saneamento, reindexar `pgvector` |
| Aderência de fonte *(informativa)* | A fonte esperada (passeio, evento ou cinema) aparece no top-3, nas 6 perguntas por categoria | — | — | Não comprova relevância; não dispara alerta |
| **Cobertura de links** | Respostas `200` com alvo que trazem link | `< 85%` WARNING, `< 70%` CRITICAL | `QUEDA_COBERTURA_FONTES` | Corrigir `url_evento`/`fonte_url`; despublicar registros sem fonte |
| **Erro HTTP** | `chat_status != 200` | `> 10%` CRITICAL | `DEGRADACAO_PROVEDOR_ERROS` | Ver a seção 5 |
| **Fallback da busca** | `event_ranking == text_fallback` | `> 15%` WARNING | `FALLBACK_OPERACIONAL_ALTO` | Verificar o serviço de embeddings (`ollama-demo`) |
| **Latência mediana** (`/api/chat`) | Mediana de `chat_s` | `> 7 s` WARNING, `> 10 s` CRITICAL | `DEGRADACAO_LATENCIA_MEDIANA` | Réplicas e cold start, provedor, cache |
| **Latência P95** (nearest-rank) | P95 de `chat_s` | `> 10 s` WARNING, `> 15 s` CRITICAL | `DEGRADACAO_LATENCIA_P95` | Cauda de latência (timeouts) |

Regras de honestidade das métricas:

- **Pergunta com alvo e sem regra cadastrada** faz a execução falhar (`RegraAlvoAusente`). Ela não conta como acerto.
- **Execução sem `event_ranking`**, como as da #81, deixa o fallback como **não medido** (`null`, com aviso `METRICA_NAO_MEDIDA`). O valor não é registrado como 0%.
- **Latência "até 5 s"** é publicada com duas bases, cada uma com numerador e denominador da mesma população:
  - `ate_5s_200`: só respostas `200`;
  - `ate_5s_todas`: todas as requisições. É o critério do resumo da #81 e inclui erros rápidos, como o `502` de 1,9 s do `EV-02`.
- **Sensibilidade:** na referência da #81 (5 alvos), um único erro leva o Hit@3 a 80% e dispara CRITICAL. Na bateria de monitoramento (11 alvos), um erro dá 90,9% (OK) e dois dão 81,8% (CRITICAL).
- **Itens parecidos não contam:** a Torre de TV Digital (`PSS-035`) não vale como acerto para a Torre de TV (`PSS-001`), nem a Ermida Dom Bosco (`PSS-023`) para o Santuário Dom Bosco (`PSS-018`).

---

## 2. Roteiro reproduzível

```bash
# 1. Testes determinísticos (offline)
.venv/bin/python -m pytest backend/tests/test_mlops_monitor_drift.py backend/tests/test_observability.py -q

# 2. Coletas (uma chamada a /api/chat por pergunta: 15 na bateria da #81, 21 na ampliada)
.venv/bin/python -m backend.experiments.mlops_monitor_drift --coletar <URL> --revisao <SHA> --saida-coleta <arquivo.json>
.venv/bin/python -m backend.experiments.mlops_monitor_drift --coletar <URL> --revisao <SHA> \
  --bateria backend/experiments/bateria_mlops_131.json --saida-coleta <arquivo.json>

# 3. Relatório consolidado (com revalidação real em produção após a recuperação #142)
.venv/bin/python -m backend.experiments.mlops_monitor_drift \
  --azure-url https://bsbora-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io \
  --shadow-baseline-json  documentos/semana-7/evidencias/issue-131/coleta_shadow_ollama_3cd5632.json \
  --shadow-candidata-json documentos/semana-7/evidencias/issue-131/coleta_shadow_deepseek_3cd5632.json \
  --revalidacao-json      documentos/semana-7/evidencias/issue-131/coleta_revalidacao_azure_49a1417.json \
  --coleta-atual-json     documentos/semana-7/evidencias/issue-131/coleta_bateria_ampliada_azure_49a1417.json \
  --incidente-em          2026-12-10T18:21:40+00:00 \
  --falhar-em-alerta
```

No macOS, se o Python do python.org acusar `SSLCertVerificationError` em HTTPS, prefixe o comando com `SSL_CERT_FILE=$(.venv/bin/python -c "import certifi;print(certifi.where())")`. No GitHub Actions isso não é necessário.

Para o shadow na mesma revisão, sobe-se a API duas vezes no mesmo commit, mudando só o provedor:

```bash
CHAT_PROVIDER=ollama   .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8011
CHAT_PROVIDER=deepseek .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8012
```

Rode as duas coletas **em sequência**: em paralelo, elas disputam o mesmo Ollama local e distorcem a latência.

Saída observada em `2026-12-10T20:01Z` (após a restauração do `ollama-demo`, com a bateria ampliada como coleta atual; exit code `0` com `--falhar-em-alerta`):

```json
{"event": "mlops_drift_validation", "git_sha": "315f7d3", "baseline_status": "OK",
 "drift_dados_status": "CRITICAL", "drift_provedor_status": "CRITICAL", "revalidacao_status": "OK",
 "alvo_rollback": "c97346e", "shadow_modo": "comparativo_offline_replay", "shadow_decisao": "PROMOVER",
 "shadow_mesma_revisao_decisao": "PROMOVER", "producao_health_ok": true, "producao_retrieve_ok": true,
 "coleta_atual_status": "OK", "sinais_reais_de_falha": []}
```

---

## 3. Detecção de drift

### 3.1 Ensaio controlado (simulação sobre a referência da #81)

Partimos da referência `deepseek-flash` (`c97346e`, 08/12) e induzimos degradações em **cópias** do conjunto. Os alertas são disparados pelo mesmo código que avalia dados reais.

| Etapa | Hit@3 estrito | Cobertura de links | Erro HTTP | Fallback | Status | Alertas |
| --- | :---: | :---: | :---: | :---: | :---: | --- |
| **1. Referência** (`c97346e`) | 100% (5/5) | 100% (10/10) | 6,7% (1/15) | não medido | **OK** | — |
| **2A. Drift de dados/recuperação** *(simulado)* | **80% (4/5)** | **70% (7/10)** | 6,7% | não medido | **CRITICAL** | `DRIFT_RECUPERACAO_HIT3` (CRITICAL), `QUEDA_COBERTURA_FONTES` (WARNING) |
| **2B. Provedor + fallback** *(simulado)* | 100% (5/5) | 100% (7/7) | **26,7% (4/15)** | **26,7% (4/15)** | **CRITICAL** | `DEGRADACAO_PROVEDOR_ERROS` (CRITICAL), `FALLBACK_OPERACIONAL_ALTO` (WARNING) |
| **3. Revalidação por medição nova** (Azure, `18:58:10Z`) | 100% (5/5) | 100% (11/11) | 0% (0/15) | **0% (medido)** | **OK** | — |

- **2A:** o top-3 e os links de `S3-01`, `EV-01` e `EV-03` foram corrompidos. Isso simula eventos expirados ou embeddings desalinhados.
- **2B:** foram injetados 3 erros `502` (`S3-02`, `EV-01`, `CN-01`) e 4 `text_fallback` (`S3-01`, `S3-03`, `EV-03`, `EV-04`).
- **3:** a revalidação **não reaproveita a referência**. Ela exige uma execução nova, posterior ao incidente; sem ela, o status é `PENDENTE`, e com data anterior, `INVALIDA`. No relatório consolidado foi usada a coleta de produção `coleta_revalidacao_azure_49a1417.json` (`2026-12-10T18:58:10Z`), posterior ao incidente real das `18:21:40Z` (`--incidente-em`). A mesma medição fecha o incidente real da seção 3.2. Antes da recuperação da Azure, a revalidação tinha sido demonstrada em homologação local com `coleta_shadow_deepseek_3cd5632.json` (`18:27:29Z`, revisão `3cd5632`, também `OK`).

### 3.2 Incidente real detectado e recuperado em produção (Azure, 10/12/2026)

A coleta contra a demo publicada (`coleta_producao_azure_49a1417.json`, `2026-12-10T18:21:40Z`) encontrou **degradação real**; após a ação corretiva no `ollama-demo` (Issue `#142`), uma nova coleta completa no mesmo ambiente (`coleta_revalidacao_azure_49a1417.json`, `2026-12-10T18:58:10Z`) comprovou a recuperação integral:

| Métrica (`n = 15`, revisão `49a1417`) | Durante o incidente (`18:21:40Z`) | Revalidação pós-recuperação (`18:58:10Z`) | Status pós-recuperação |
| --- | :---: | :---: | :---: |
| **Erro HTTP** | **66,7% (10/15, todos `503`)** | **0,0% (0/15 — 15/15 `200 OK`)** | **OK** |
| **Hit@3 estrito** | **20,0% (1/5)** | **100,0% (5/5)** | **OK** |
| **Aderência de fonte** | 100,0% (6/6) | **100,0% (6/6)** | **OK** |
| **Cobertura de links** | **50,0% (2/4)** | **100,0% (11/11)** | **OK** |
| **Fallback da busca** | **33,3% (5/15)** | **0,0% (0/15, medido)** | **OK** |
| **Latência mediana (`/api/chat`)** | — *(maioria 503)* | **3,273 s** | **OK** (`<= 7 s`) |
| **Latência P95 (`/api/chat`)** | — *(maioria 503)* | **3,582 s** | **OK** (`<= 10 s`) |
| **Respostas `200` em até `5 s`** | 0,0% | **100,0% (15/15)** | **OK (RNF07)** |
| **Status geral / alertas** | **CRITICAL** (4 alertas) | **OK** (0 alertas) | **Recuperado** |

- **Causa raiz confirmada (`#142`):** o `ollama-demo` foi pausado com `min-replicas 0` e estava na imagem oficial `ollama/ollama:0.40.21` sem volume persistente (o ambiente `aca-bsbora-demo` é Express Environment e não suporta montagem Azure Files). Quando uma nova réplica subiu, `/root/.ollama` estava vazio (`GET /api/tags` retornou `{"models":[]}`), fazendo o `/api/retrieve` retornar `503` em consultas vetoriais e `text_fallback` em eventos.
- **Ação executada:** escalado `ollama-demo` para `min-replicas 1`, restaurado `embeddinggemma:300m` (`GET /api/tags` validado e `POST /api/embed` gerando vetor de `768` dimensões) e preparado `Dockerfile.ollama` + workflow ACR (`#142`) para persistir o modelo na própria imagem entre recriações de réplica.
- **Revalidação comprovada:** a coleta `coleta_revalidacao_azure_49a1417.json` (`18:58:10Z`, posterior ao incidente) e a sonda das `18:58:41Z` (`health_ok: true`, `retrieve_probe_ok: true`, `retrieval_method: hybrid`, `event_ranking: hybrid`, `PSS-002` em `2,408 s`) fecharam o ciclo **`INCIDENTE REAL (CRITICAL) → RECUPERAÇÃO → REVALIDAÇÃO REAL (OK)`** com exit code `0` em `--falhar-em-alerta`.

### 3.3 Monitoramento com a bateria ampliada (Azure, 10/12/2026)

Depois da recuperação, a bateria de 21 perguntas foi coletada na demo (`coleta_bateria_ampliada_azure_49a1417.json`, `19:59:51Z`). Ela é a **coleta atual** do relatório consolidado:

| Métrica | Valor | Status |
| --- | :---: | :---: |
| Respostas `200` | 21/21 (erro de 0%) | OK |
| **Hit@3 estrito** | **100% (11/11)** | OK |
| Aderência de fonte | 100% (6/6) | informativo |
| Cobertura de links | 100% (17/17) | OK |
| Fallback da busca | 0% (0/21, medido) | OK |
| Latência mediana / P95 | 3,223 s / 3,747 s | OK |
| Respostas `200` em até 5 s | 100% (21/21) | OK |

- Nos 6 alvos novos, o item nomeado ficou em 1º lugar no top-3. No `NM-01`, a Torre de TV Digital (`PSS-035`) aparece em 3º lugar e, sozinha, não contaria como acerto.
- Os alvos foram escolhidos no catálogo de locais fixos (`catalogo_locais_fixos.csv`) por terem nome único. Antes da inclusão, conferimos com `/api/retrieve` que o código existia no índice publicado. A bateria fica versionada para que as próximas coletas usem as mesmas perguntas.

---

## 4. Shadow e comparativo de configurações

| Métrica | `qwen2.5:3b` | `deepseek-flash` | Delta | Critério de promoção |
| --- | :---: | :---: | :---: | :---: |
| **A. Shadow na mesma revisão** (`3cd5632`, homologação local, mesmas 15 perguntas, 10/12) | | | | |
| Hit@3 estrito | 100% (5/5) | 100% (5/5) | 0 pp | `>= baseline` e `>= 90%` ✅ |
| Erro HTTP | 0% | 0% | 0 pp | `<= baseline` e `<= 10%` ✅ |
| Cobertura de links | 100% (11/11) | 100% (11/11) | 0 pp | `>= 85%` ✅ |
| Fallback da busca | 0% (medido) | 0% (medido) | 0 pp | — |
| Latência mediana | 9,996 s | 6,264 s | **−3,732 s (−37,3%)** | `<= baseline` ✅ |
| Latência P95 | 17,253 s | 8,029 s | **−9,224 s (−53,5%)** | informativo |
| Respostas 200 em até 5 s | 0% (0/15) | 33,3% (5/15) | +33,3 pp | informativo |
| **Status na política** | **CRITICAL** (P95 > 15 s; mediana > 7 s) | **OK** | | **Decisão: `PROMOVER`** |
| **B. Comparativo offline** (replay das execuções da #81: `d48b76c` × `c97346e`, 08/12) | | | | |
| Hit@3 estrito | 100% (5/5) | 100% (5/5) | 0 pp | ✅ |
| Erro HTTP | 20,0% (3/15) | 6,7% (1/15) | −13,3 pp | ✅ |
| Latência mediana / P95 | 9,825 s / 17,219 s | 5,557 s / 6,575 s | −43,4% / −61,8% | ✅ — `PROMOVER` |

- **A** é o shadow no sentido usado pela issue: **mesmo código, mesmas consultas, só muda a configuração do modelo**, sem interferir na resposta ao usuário.
  - O modo `--shadow-baseline-json`/`--shadow-candidata-json` **recusa** a comparação (`ShadowIncomparavel`) se as revisões ou o conjunto de perguntas forem diferentes.
  - **Ambiente: homologação local.** O DeepSeek foi chamado pela API pública; o qwen e os embeddings rodaram no Ollama local.
- **B** é registrado como `comparativo_offline_replay`: as execuções foram gravadas em revisões e datas diferentes, então outras mudanças de código e do catálogo podem explicar parte da diferença.
- **Nenhum dos dois espelha tráfego real de usuários** (`trafego_real: false`).
- Os dois modos chegaram à mesma decisão, e o shadow na mesma revisão confirma que o ganho de latência vem do provedor.

---

## 5. Resposta à degradação e rollback

### Condição dos modelos

O BSBora usa **modelos pré-treinados ou gerenciados**: `deepseek-flash` (API DeepSeek) ou `qwen2.5:3b` (Ollama) para geração, e `embeddinggemma:300m` para embeddings. **A equipe não faz fine-tuning.** A ação equivalente a "retreino" atua sobre o que a equipe controla: o catálogo (coleta e saneamento), o índice vetorial (reindexação `pgvector`) e a configuração do provedor.

### Estratégia de rollback (calculada pela política)

- **Regra:** o alvo de rollback é a configuração **mais recente que passa em todos os limiares**. Uma configuração reprovada nunca é alvo.
- **Alvo atual:** `deepseek/deepseek-flash`, revisão `c97346e` (status OK).
- **Contingência degradada (não é rollback):** `ollama/qwen2.5:3b`, reprovado na política (`DEGRADACAO_PROVEDOR_ERROS`, `DEGRADACAO_LATENCIA_MEDIANA` e `DEGRADACAO_LATENCIA_P95` na referência; P95 de 17,3 s também no shadow). Só deve ser usado com o DeepSeek totalmente indisponível, mantendo os alertas ativos e comunicando a degradação.
- **Mecanismo:** reimplantar a imagem do ACR construída a partir da revisão aprovada (`az containerapp update --name bsbora-demo --resource-group rg-bsbora-ncus --image acrbsbora3265084.azurecr.io/bsbora:<TAG> -o none`) e revalidar com `--coletar`.
- **Pré-requisito em andamento (PR #143, da #142):** o `deploy_acr_image.yml` passa a usar o SHA curto do commit como tag padrão.
  - Hoje, a única imagem publicada tem a tag `3265084` (construída do commit `49a1417`, em 08/12), e não há imagem da revisão `c97346e`.
  - Depois do merge do #143, cada imagem nova aponta para uma revisão, e o rollback por revisão passa a ser executável.

### Runbook

| Gatilho | Responsável | Ação | Revalidação | Critério de retorno |
| --- | --- | --- | --- | --- |
| `DRIFT_RECUPERACAO_HIT3` | Frente de Dados/Catálogo + Backend RAG | Rodar `atualizar_eventos_sympla.yml`, `atualizar_cinemas.yml` e `atualizar_locais_osm.yml`; despublicar registros vencidos; reindexar com `python -m backend.embeddings` | `--coletar` no ambiente afetado e avaliação com `--coleta-atual-json` | Hit@3 `>= 90%` e status `OK` |
| `QUEDA_COBERTURA_FONTES` | Frente de Dados/Scrapers | Corrigir `url_evento`/`fonte_url`; despublicar registros sem fonte; validar `grounding.py` | `--coletar` + `test_scraper_semantic_validation.py` | Cobertura `>= 85%` |
| `FALLBACK_OPERACIONAL_ALTO` | Frente de Infraestrutura | Reiniciar ou escalar o `ollama-demo` (`embeddinggemma:300m`) | `/api/retrieve` com `event_ranking: hybrid` + `--coletar` | Fallback `<= 15%` |
| `DEGRADACAO_PROVEDOR_ERROS` | Frente de Infraestrutura/Backend | 1) Corrigir a dependência que falha (embeddings ou provedor); 2) se o problema vier de uma release, **rollback para a imagem aprovada**; 3) só com o DeepSeek totalmente fora, contingência degradada (`CHAT_PROVIDER=ollama`) | `--coletar` | Erro `<= 10%` e status `OK` |
| `DEGRADACAO_LATENCIA_*` | Frente de Infraestrutura/Backend | `min-replicas >= 1` na janela de uso; revisar timeouts e cache | `--coletar` | Mediana `<= 7 s` e P95 `<= 10 s` |

### Alertas no CI

O workflow **manual** `Monitoramento MLOps (BSBora)` (Actions → Run workflow) faz a sonda na Azure e, se a caixa for marcada, coleta a bateria. Ele publica o resumo no `$GITHUB_STEP_SUMMARY` e guarda o JSON como artefato.

Com `--falhar-em-alerta`, o workflow **só falha com sinal real**: sonda `health` ou `retrieve` falhando, alerta CRITICAL na coleta atual, ou revalidação CRITICAL ou INVALIDA. Os cenários simulados aparecem no resumo, mas **nunca** derrubam o workflow (há teste garantindo isso). A coleta usa o `/api/chat` da própria demo, então o workflow não precisa de credenciais.

---

## 6. Matriz de ambientes para a #82

| Etapa | Ambiente | Estado em 10/12/2026 |
| --- | --- | --- |
| Logs estruturados sem PII (`chat_response` com `event_ranking`, `planner_fase`, `planner_catalogo`) | Código nesta branch; a produção (revisão inferida `49a1417`) ainda **não** tem `event_ranking` no log | Implementado e testado; **em produção após o próximo deploy** |
| Sonda de saúde e recuperação (`/api/health` + `/api/retrieve`) | **Produção (Azure)** | Executada antes (`retrieve` `503`) e após recuperação (`health` OK + `retrieve` OK em `2,408 s`, `hybrid`) |
| Coleta da bateria e alertas sobre dados reais | **Produção (Azure)** | Executada: **incidente real CRITICAL detectado (`18:21:40Z`) e recuperado (`18:58:10Z`)** (seção 3.2) |
| Resposta ao incidente real e revalidação em produção | **Produção (Azure)** | **Concluída (`OK`):** `15/15` HTTP 200, Hit@3 `5/5`, fallback `0%`, mediana `3,273 s`, P95 `3,582 s` (`100% <= 5 s`) |
| Ensaio de drift induzido (A e B) e disparo de alertas | Simulação sobre a referência da #81 | Executado (`OK → CRITICAL`) |
| Revalidação por medição nova | **Produção (Azure, `18:58:10Z`)**; antes, em homologação local (`3cd5632`) | Executada: `OK` nas duas |
| Monitoramento com a bateria ampliada (11 alvos nomeados) | **Produção (Azure, `19:59:51Z`)** | Executado: `OK` (21/21, Hit@3 11/11) |
| Shadow na mesma revisão (`qwen2.5:3b` × `deepseek-flash`) | **Homologação local** (`3cd5632`) | Executado: `PROMOVER` |
| Comparativo offline entre revisões | Replay das execuções da #81 | Executado: `PROMOVER` (com ressalva de comparabilidade) |
| Workflow manual de monitoramento | GitHub Actions | Implementado; **disponível após o merge na `main`** |
| Rollback para imagem aprovada | Azure | Estratégia definida; **pendente**: merge do PR #143 (tag = SHA) e publicação de uma imagem aprovada |
| Shadow ou canário com tráfego real de usuários | Produção | Pendente (fora do escopo do piloto acadêmico) |
| Fine-tuning de LLM ou embeddings | Não aplicável | Modelos pré-treinados; mitigação via catálogo, reindexação e configuração |

---

## 7. Limitações

1. **Amostra do Hit@3 estrito:** a bateria de monitoramento tem 11 alvos nomeados, e as referências gravadas da #81 têm 5 (nelas, um erro gera CRITICAL). As 6 perguntas por categoria só medem aderência de fonte, porque o JSON não traz preço nem região para provar relevância. Os alvos novos foram conferidos no índice antes da inclusão, então a primeira coleta com eles não mede uma regressão.
2. **Persistência definitiva do modelo de embeddings (`#142`):** o `ollama-demo` foi restaurado na réplica ativa (e validado com `15/15` `200 OK`), e o workflow com `Dockerfile.ollama` (`build_ollama=true`) + tags por SHA curto foi preparado na branch da `#142` para evitar perda do modelo em escalonamentos a zero.
3. **O shadow foi em homologação local:** DeepSeek pela API, qwen e embeddings no Ollama local. A latência do qwen depende do hardware da máquina.
4. **Rastreabilidade imagem → revisão:** a tag da imagem em produção (`3265084`) não é um SHA. As coletas de produção registram `49a1417` como revisão **inferida** do único build no ACR. O PR #143 corrige isso para as próximas imagens.
5. **Agregação de logs:** o relatório demonstra a agregação com uma **amostra sintética** derivada da #81, sem logs coletados da Azure. O fallback dessa amostra é reportado como não medido.
