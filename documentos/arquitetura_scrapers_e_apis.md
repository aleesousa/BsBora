# Arquitetura de Scrapers, Catálogo e APIs — BSBora

Este documento explica como funciona a camada de coleta de dados (**scrapers**), como os dados são persistidos e normalizados, e onde tudo se conecta com a arquitetura de **APIs e agentes** do backend.

---

## 1. Visão Geral do Fluxo (Ponta a Ponta)

```text
┌───────────────────────────────────────────────────────────────────────────┐
│ 1. CAMADA DE COLETA (dados/scraper/ + GitHub Actions)                     │
│                                                                           │
│  • Eventos (coletar_todos_eventos.py + 11 coletores temáticos/regionais)  │
│  • Cinemas (ingresso_cinemas.py: Ingresso.com + Cine Drive-in)            │
└───────────────────────────┬───────────────────────────┬───────────────────┘
                            │                           │
                            ▼                           ▼
              ┌─────────────────────────┐   ┌──────────────────────────┐
              │ Supabase (REST API)     │   │ Arquivos Locais (RNF05)  │
              │ • Upsert de ativos      │   │ • *_brasilia.json / .csv │
              │ • PATCH publicado=false │   │ • *_metricas.json        │
              │   para vencidos/ausentes│   │ (escrita atômica)        │
              └─────────────┬───────────┘   └────────────┬─────────────┘
                            │                            │
                            └──────────────┬─────────────┘
                                           ▼
┌───────────────────────────────────────────────────────────────────────────┐
│ 2. PONTE DE DOMÍNIO E ADAPTAÇÃO (backend/)                                │
│                                                                           │
│  • backend/catalog.py           → lê Supabase ou faz fallback p/ JSON     │
│  • backend/events_adapter.py    → normaliza eventos/cinemas (centavos/RA) │
│  • backend/events_reconciler.py → cruza cartazes (OCR) com o catálogo     │
└──────────────────────────────────────────┬────────────────────────────────┘
                                           ▼
┌───────────────────────────────────────────────────────────────────────────┐
│ 3. CAMADA DE AGENTES E API REST (backend/main.py + backend/agents/)       │
│                                                                           │
│  • /api/retrieve, /api/chat                                               │
│  • /api/agents/events/{discover,reconcile}                                │
│  • /api/agents/financial/evaluate, /api/agents/stores/check               │
│  • /api/agents/poster/read                                                │
│  • /api/agents/planner/{planejar,detalhar}                                │
└──────────────────────────────────────────┬────────────────────────────────┘
                                           ▼
                                  [ Frontend (web/) ]
```

---

## 2. Como os Scrapers Funcionam (`dados/scraper/`)

Para detalhes de execução individual de cada coletor, veja também [`dados/scraper/README.md`](../dados/scraper/README.md).

### 2.1. Coletores e Orquestração
- **Eventos e Lazer (`coletar_todos_eventos.py`):** executa e consolida os coletores de Brasília em um catálogo unificado (`eventos_consolidados_brasilia.json` e `.csv`):
  - Plataformas de ingressos/comunidades: `sympla_eventos.py`, `bilheteria_digital_eventos.py`, `luma_meetup_eventos.py`.
  - Equipamentos culturais e cena local: `ccbb_eventos.py`, `espacos_culturais_eventos.py`.
  - Coletores temáticos do DF: `geek_eventos.py`, `gastronomia_feiras_eventos.py`, `esportes_corridas_eventos.py`, `ecoturismo_natureza_eventos.py`, `infantil_familia_eventos.py`, `turismo_civico_eventos.py`.
- **Cinemas (`ingresso_cinemas.py`):** coleta as sessões em cartaz nas redes comerciais via Ingresso.com e integra o Cine Drive-in de Brasília, gerando `sessoes_brasilia.json` e `.csv`.

### 2.2. Como os Dados são Extraídos (APIs vs. HTML)
Os scrapers combinam três estratégias conforme a fonte:
1. **APIs JSON públicas / BFFs:**
   - **Sympla BFF** (`event-page.svc.sympla.com.br/api/event-bff/purchase/event/{event_id}/tickets`): a página HTML de listagem do Sympla não exibe preços; o scraper consulta esse BFF (Backend for Frontend) por `event_id` para obter lotes ativos, gratuidade (`isFree`) e `preco_minimo`.
   - **Ingresso.com / Luma:** endpoints JSON usados para sessões de cinema e eventos tech em Brasília.
2. **Raspagem de HTML e metadados estruturados (`application/ld+json`):**
   - Usada em páginas de listagem e detalhe (ex.: Bilheteria Digital, CCBB, Meetup, espaços culturais) para extrair título, data/período, horário, local, imagem e preço.
3. **Fallback / contingência (RNF05):**
   - Caso uma fonte externa falhe ou fique indisponível, o pipeline preserva continuidade usando snapshots locais validados e registra o ocorrido nas métricas.

### 2.3. Padrões de Engenharia dos Scrapers
- **Despublicação lógica no Supabase (`publicado=false`):** em vez de apagar registros antigos com `DELETE`, eventos e sessões vencidas ou removidas da fonte recebem `PATCH` marcando `publicado=false`, preservando histórico no banco.
- **Escrita atômica:** arquivos `.json`, `.csv` e `*_metricas.json` são gravados primeiro em arquivo temporário e movidos via `os.replace`, evitando arquivos corrompidos em caso de falha no meio da execução.
- **Telemetria (`*_metricas.json`):** registra duração, totais por fonte, falhas, itens sem preço e alertas operacionais.
- **Automação via GitHub Actions:** os workflows `.github/workflows/atualizar_eventos_sympla.yml` e `.github/workflows/atualizar_cinemas.yml` rodam testes (`pytest`), executam os coletores e atualizam os arquivos versionados no repositório e no Supabase.

---

## 3. Onde os Scrapers se Conectam à Arquitetura do Backend

Os agentes e endpoints do `backend/` **não chamam os scrapers em tempo real** durante uma requisição do usuário (o que deixaria a resposta lenta e frágil). Em vez disso, a conexão acontece por meio de uma **camada de catálogo e adaptação**:

1. **Configuração (`backend/config.py`):**
   - Define `CATALOG_SOURCE` (`supabase` ou `demo`), `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, tabelas habilitadas (`passeios`, `passeios_catalogo`, `sessoes_cinema`, `eventos_sympla`, `eventos_brasilia`) e a URL do **Ollama** local (`OLLAMA_URL`, padrão `http://127.0.0.1:11434`).
2. **Leitura e Fallback (`backend/catalog.py`):**
   - Consulta o **Supabase** via REST API quando disponível; se estiver offline ou sem credenciais, carrega automaticamente os arquivos JSON locais em `dados/scraper/` (atendendo ao RNF05).
3. **Normalização de Domínio (`backend/events_adapter.py`):**
   - Converte os registros heterogêneos vindos de `eventos_consolidados_brasilia.json` e `sessoes_brasilia.json` (ou das tabelas equivalentes no Supabase) para contratos Pydantic padronizados (`EventTour`, `EventCandidate`):
     - Preços convertidos para **centavos** (`int`);
     - Datas e horários normalizados;
     - Regiões Administrativas (RAs) e ambientes (`aberto` / `coberto`) padronizados para os filtros de clima, transporte e orçamento.
4. **Conciliação Multimodal (`backend/events_reconciler.py`):**
   - Quando o usuário envia um cartaz/print, o leitor OCR (`backend/agents/poster_reader.py`) extrai os dados da imagem e o conciliador cruza essa extração com o catálogo unificado (`load_reconciliation_catalog`) para confirmar preço, data, horário e local.

---

## 4. Mapa de APIs (Consumidas e Expostas)

### 4.1. APIs Externas e Locais Consumidas pelo Sistema
| Serviço | Onde é usado | Papel na arquitetura |
|---|---|---|
| **Supabase (REST API)** | `dados/scraper/` e `backend/catalog.py` | Persistência online do catálogo e leitura com fallback offline |
| **Ollama (HTTP local)** | `backend/config.py` e agentes LLM / RAG | Geração de linguagem e embeddings locais (`qwen3:8b`, `embeddinggemma:300m`) |
| **Sympla BFF** | `dados/scraper/sympla_eventos.py` | Consulta de preços reais e lotes ativos de eventos |
| **Ingresso.com** | `dados/scraper/ingresso_cinemas.py` | Coleta de sessões de cinema no DF |

### 4.2. API REST Exposta pelo Backend (`backend/main.py` e `backend/agents/planner/router.py`)
Essas são as rotas consumidas pelo frontend (`web/`):

- **Sistema, RAG e Chat:**
  - `GET /api/health` — status da API e dependências
  - `POST /api/retrieve` — busca semântica no catálogo (RAG)
  - `POST /api/chat` — atendimento conversacional
- **Agentes Especializados:**
  - `POST /api/agents/events/discover` — descoberta e filtragem de eventos (`backend/agents/events.py`)
  - `POST /api/agents/events/reconcile` — conciliação de dados de cartaz com o catálogo
  - `POST /api/agents/financial/evaluate` — validação financeira em centavos
  - `POST /api/agents/stores/check` — verificação de funcionamento de locais
  - `POST /api/agents/poster/read` — leitura de cartaz via OCR (`backend/agents/poster_reader.py`)
- **Agente Planejador (`backend/agents/planner/orchestrator.py`):**
  - `POST /api/agents/planner/planejar` — fase 1: monta sugestões validando eventos, clima, transporte e orçamento
  - `POST /api/agents/planner/detalhar` — fase 2: gera o roteiro detalhado da opção escolhida pelo usuário

