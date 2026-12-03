# Proposta de Segurança (DevSecOps / AI Security) e MLOps — BSBora

Este documento consolida a proposta de segurança e MLOps **alinhada ao código real da `main`**, detalhando o que já está implementado, as correções técnicas necessárias e o **roteiro estruturado passo a passo** para execução após a entrega/gravação da Semana 6/7.

---

## 1. Diagnóstico Real contra a `main`

### O que já está implementado no repositório
| Controle | Situação real na `main` | Referência |
| --- | --- | --- |
| **Image bomb e magic bytes (OCR)** | **Já feito.** O OCR limita a `25 MP` e `8.000 px` por lado, trata `DecompressionBombError` e recusa arquivos > `10 MB`. O Planejador confere os primeiros bytes (`detectar_mime`) e limita upload a `5 MB`. | [poster_reader.py](../../backend/agents/poster_reader.py#L37-L154) |
| **Prompt injection via OCR** | **Em grande parte feito.** O texto do OCR passa por `reject_injection`, e o fluxo de cartaz calcula preço e orçamento de forma determinística (sem LLM). **Pendência:** avaliar descrições raspadas que chegam ao chat. | [poster_reader.py](../../backend/agents/poster_reader.py#L333) |
| **URLs `http:`/`https:` na tela** | **Metade feito.** O frontend já descarta links que não sejam `http:` ou `https:`. **Pendência:** validar esquema `https://` também no backend e nos scrapers antes de gravar no Supabase. | `web/dist/financial-planner-view.mjs`, `web/dist/cinema-references.mjs` |
| **Contratos, dados e RLS** | Contratos `Pydantic` (`extra="forbid"`), validação geográfica do DF e RLS de leitura pública (`publicado = true`). | `supabase/migrations/` |

### Lacunas confirmadas e cuidados técnicos
1. **Sem CI em Pull Requests:** os 4 workflows em `.github/workflows/` são apenas rotinas de coleta/imagens (`atualizar_cinemas.yml`, `atualizar_eventos_sympla.yml`, `atualizar_locais_osm.yml`, `buscar_imagens_passeios.yml`). Nenhum roda `pytest` em PRs.
2. **Sem Dependabot e sem Rate Limiting:** não há atualização agrupada de dependências nem proteção contra rajadas nas rotas caras de CPU/GPU (`/api/chat` e `/api/agents/planner`).
3. **Nomenclatura correta das chaves:** o backend usa `SUPABASE_SECRET_KEY` (em `backend/.env.example`), enquanto os workflows de coleta usam o secret `SUPABASE_SERVICE_KEY`.
4. **Exceção obrigatória no Gitleaks:** `web/dist/config.mjs` e dois testes de frontend contêm intencionalmente a chave pública do Supabase (`sb_publishable_...`). Sem allowlist, o Gitleaks falhará em todo PR.
5. **Bandit como informativo:** o código existente possui usos legítimos de `assert` em testes e chamadas antigas que geram ruído; deve entrar inicialmente em modo não bloqueante (`exit 0` / relatório).

---

## 2. Estratégia de Adoção (Quando executar)

- **Antes da entrega/gravação:** **não** ligar CI automático nem Dependabot agora, para evitar ruído de PRs e bloqueios durante o ensaio final.
- **Logo após a entrega (Semana 7):** executar na ordem exata da Seção 3 abaixo.

---

## 3. Estrutura Detalhada de Como Fazer (Passo a Passo)

### Passo 1 — Garantir suíte 100% determinística e livre de rede externa
- **Objetivo:** impedir que o CI falhe no dia 1 por timeouts de sites externos ou divergências de testes.
- **Como executar:**
  1. Conferir na `main` se os ajustes já feitos em `test_consolidar_eventos_apenas_geek_e_ccbb` (mock de rede) e `test_combustivel_pbev_df.py` (preço fixo de `calcular_carro`) mantêm `python -m pytest backend/tests -q` com **0 falhas**.
  2. Auditar se algum outro teste faz requisição HTTP real; caso exista, mockar com `httpx.MockTransport` ou marcar com `@pytest.mark.network` e filtrar no CI com `-m "not network"`.
- **Critério de conclusão:** `.venv/bin/python -m pytest backend/tests -m "not network" -q` passando com 0 falhas offline.

---

### Passo 2 — Criar CI de Pull Request (`.github/workflows/ci-pr.yml`)
- **Objetivo:** validar testes automaticamente em todo PR e rodar auditoria de CVEs/SAST de forma progressiva.
- **Como estruturar o arquivo `.github/workflows/ci-pr.yml`:**
  - **Gatilho:** `pull_request` para `main` e `push` na `main`.
  - **Job 1 (`testes-backend`, bloqueante):**
    - `pip install -r backend/requirements.txt -r dados/scraper/requirements.txt pytest pytest-asyncio`
    - `PYTHONPATH=. pytest backend/tests -m "not network" -q`
  - **Job 2 (`auditoria-seguranca`, não bloqueante na Fase 1):**
    - `pip install pip-audit bandit`
    - `pip-audit -r backend/requirements.txt -r dados/scraper/requirements.txt` com `continue-on-error: true`
    - `bandit -r backend dados/scraper -ll --skip B101` com `continue-on-error: true` (ignora `assert` e reporta apenas média/alta severidade no log/Summary).
- **Critério de conclusão:** PR abre com check verde obrigatório nos testes e relatório visível de `pip-audit`/`bandit`.

---

### Passo 3 — Configurar Gitleaks com Allowlist (`.gitleaks.toml`)
- **Objetivo:** barrar commit acidental de `SUPABASE_SECRET_KEY`, `SUPABASE_SERVICE_KEY` (`sb_secret_...`) e tokens, sem dar falso positivo na chave pública do navegador.
- **Como fazer:**
  1. Criar `.gitleaks.toml` na raiz estendendo a regra padrão (`[extend] useDefault = true`) e adicionando em `[allowlist]`:
     - `regexes = ['''sb_publishable_[A-Za-z0-9_-]+''']` (ou restrito a `web/dist/config.mjs` e `web/tests/*.mjs`).
  2. Adicionar step `uses: gitleaks/gitleaks-action@v2` no `.github/workflows/ci-pr.yml` (usando `GITLEAKS_ENABLE_COMMENTS: false`).
  3. Validar localmente simulando um scan em `HEAD` e garantindo zero falsos positivos em `web/dist/config.mjs`.

---

### Passo 4 — Configurar Dependabot Agrupado (`.github/dependabot.yml`)
- **Objetivo:** receber correções de vulnerabilidades em pacotes sem inundar o repositório de PRs individuais.
- **Como estruturar `.github/dependabot.yml`:**
  - `version: 2` com `updates:` para:
    - `package-ecosystem: "pip"` em `/backend` e `/dados/scraper` (`schedule.interval: "weekly"`, `open-pull-requests-limit: 3`, `groups` agrupando pacotes de produção em um único PR semanal).
    - `package-ecosystem: "github-actions"` em `/` (`schedule.interval: "weekly"`, agrupado).
- **Critério de conclusão:** no máximo 1–2 PRs semanais consolidados.

---

### Passo 5 — Validação de URLs (`https://`) e Descrições Raspadas no Backend
- **Objetivo:** evitar que URLs malformadas (`javascript:`, esquemas inválidos) ou textos raspados com instruções maliciosas entrem no Supabase/RAG.
- **Como fazer:**
  1. **Validação de URL (`backend/contracts.py` / `backend/events_adapter.py` / `dados/scraper/_common.py`):**
     - Criar validador Pydantic reutilizável (`Annotated[str, AfterValidator(...)]` ou `@field_validator`) exigindo esquema `https://` (ou `http://` quando estritamente oficial) em `EventRecord.url_evento`, `EventRecord.imagem_url`, `Tour.fonte_url` e no upsert de `locais_osm`.
  2. **Sanitização de descrições para o chat (`backend/retrieval.py` / `backend/assistant.py`):**
     - Delimitar trechos recuperados do catálogo no prompt do Ollama como blocos de dados e aplicar o mesmo padrão de filtragem/sanitização já existente no `poster_reader.py` (`reject_injection`) ou remoção de tags HTML nas descrições raspadas.
  3. **Testes:** cobrir URL inválida (`javascript:alert(1)`) rejeitada no contrato/scraper e descrição com tentativa de injeção neutralizada.

---

### Passo 6 — Evolução Pós-Entrega (Rate Limiting + MLOps)
1. **Rate Limiting nas rotas caras (`/api/chat` e `/api/agents/planner`):** adicionar `slowapi` (ou limite por IP no proxy reverso Nginx/Caddy) e garantir Ollama restrito a `127.0.0.1:11434`.
2. **Evals automatizadas (`Promptfoo`):** transformar `backend/experiments/event_retrieval_cases.json` + casos de *prompt injection* em bateria de regressão para validar trocas de modelo (`qwen2.5:3b` -> `qwen3:8b`) e limiar `RETRIEVAL_MIN_SIMILARITY`.
3. **Observabilidade de RAG (`Arize Phoenix` ou `Langfuse`):** monitorar similaridade média no `pgvector`, taxa de fallback e compatibilidade de digest do `embeddinggemma:300m`.

---

## 4. Resumo para Decisão do Grupo

- **Já pronto no projeto (não precisa refazer):** limites de imagem/magic bytes e filtro de *prompt injection* no OCR, validação `http:`/`https:` na tela.
- **Adotar logo após a entrega (nesta ordem):**
  - [ ] Passo 1: Confirmar suíte de testes 100% determinística e sem dependência de rede externa
  - [ ] Passo 2: Ligar CI de PR (`pytest` bloqueando + `pip-audit` e `bandit` informativos)
  - [ ] Passo 3: Gitleaks com allowlist para `sb_publishable_...` em `web/dist/config.mjs`
  - [ ] Passo 4: Dependabot semanal agrupado
  - [ ] Passo 5: Validação de `https://` e sanitização de descrições raspadas no backend
- **Próxima sprint (MLOps / Escala):**
  - [ ] Passo 6: Rate limiting (`/api/chat`, `/api/agents/planner`), Evals (`Promptfoo`) e observabilidade RAG (`Phoenix`/`Langfuse`)
