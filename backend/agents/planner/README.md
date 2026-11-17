# Agente Planejador (Orquestrador)

O Planejador recebe o pedido do usuário, consulta os outros agentes do BSBora,
sugere **3 passeios** e, quando o usuário escolhe um, monta um **roteiro do dia**
com horários, custos, transporte e plano B para chuva.

> **Status:** as duas fases funcionam de ponta a ponta, tanto com os mocks quanto
> com os agentes reais (RAG, Eventos, Clima, Transporte e Financeiro, com Ollama
> `qwen3:8b`). As rotas estão registradas na API principal (`backend/main.py`).
> O site (`web/`) ainda não chama essas rotas.

## Como funciona

Os agentes do BSBora são **módulos Python no mesmo processo**, não serviços HTTP
separados. Por isso, o Planejador os chama diretamente com `asyncio.gather`
(`return_exceptions=True`), timeout por chamada (`asyncio.wait_for`, padrão de 10 s)
e `asyncio.to_thread` para os agentes síncronos.

### Fase 1: `POST /api/agents/planner/planejar`

| Etapa | Agentes, em paralelo | Por que nesta etapa |
| --- | --- | --- |
| 1 | RAG, Eventos e Clima | Não dependem de nada |
| 2 | Transporte, um por candidato | Precisa do endereço vindo do Eventos |
| 3 | Financeiro, um por candidato | Precisa do preço e do custo de transporte |

Em seguida, a LLM escolhe 3 candidatos e explica por quê. Ela **só escolhe e
explica**: custos, tempos e preços vêm sempre dos agentes. Se a LLM devolver um
código que não está entre os candidatos, ou não responder, o Planejador completa
as 3 opções por regra fixa (primeiro os aprovados pelo Financeiro, na ordem de
relevância do RAG). Se o clima prevê chuva, os passeios cobertos vêm primeiro.

As 3 opções e os candidatos ficam guardados em memória por `session_id`.

### Fase 2: `POST /api/agents/planner/detalhar`

Recupera a opção escolhida da sessão e monta o roteiro. O plano B para chuva é
uma alternativa coberta entre os candidatos já consultados. Se a LLM falhar, o
roteiro é montado por regra fixa com o tempo de deslocamento e a duração do passeio.

### Quando um agente falha

O Planejador segue sem ele. A resposta traz, em `agentes`, a situação de cada
chamada (`ok`, `falhou` ou `timeout`, e se a fonte é `real` ou `mock`). Também
inclui um aviso em `avisos`. Um dado ausente nunca vira zero: sem transporte, o
Financeiro responde `dados_insuficientes`. Sem o Agente de Eventos não há
candidatos, então a resposta vem sem sugestões e com o aviso.

## Arquivos

| Arquivo | Responsabilidade |
| --- | --- |
| `config.py` | Lê as variáveis `PLANNER_*` de `backend/.env` |
| `schemas.py` | Contratos pydantic do Planejador e do Transporte |
| `agents.py` | Chamadas aos agentes, com timeout, fallback e troca entre mock e real |
| `mocks.py` | Agentes falsos, com dados fictícios |
| `llm.py` | Cliente Ollama (mesmo padrão de `backend/assistant.py`) e modo fake |
| `orchestrator.py` | Fluxo das fases 1 e 2 e regras determinísticas |
| `sessions.py` | Sessões em memória, com expiração de 1 hora |
| `router.py` | Rotas FastAPI |
| `server.py` | Servidor só do Planejador, para testes manuais |
| `CONTRATOS.md` | JSON de entrada e saída de cada agente |

## Como rodar

Na raiz do repositório, com o `.venv` já criado (veja `COMO_RODAR_MAC.md`):

```sh
.venv/bin/python -m pip install -r backend/requirements-dev.txt

# Testes (mocks e LLM fake, sem rede)
.venv/bin/python -m pytest backend/tests/test_planner_agent.py -q

# Servidor só do Planejador, com mocks e LLM fake
PLANNER_AGENTS_MODE=mock PLANNER_LLM_MODE=fake \
  .venv/bin/python -m uvicorn backend.agents.planner.server:app --reload --port 8001
```

Abra http://127.0.0.1:8001/docs para testar pelo navegador, ou use o terminal:

```sh
curl -s -X POST http://127.0.0.1:8001/api/agents/planner/planejar \
  -H 'Content-Type: application/json' \
  -d '{"mensagem":"Quero um passeio cultural","origem":"Taguatinga","data":"2026-11-22","participantes":2,"orcamento_centavos":15000}'

# Use o session_id devolvido acima
curl -s -X POST http://127.0.0.1:8001/api/agents/planner/detalhar \
  -H 'Content-Type: application/json' \
  -d '{"session_id":"COLE_AQUI","opcao":1}'
```

Os mocks rodam **dentro** do processo do Planejador. Não há servidor de mock
separado para subir.

### Usando os agentes reais

```sh
# Todos reais, exceto o Transporte
PLANNER_AGENTS_MODE=real PLANNER_MOCK_AGENTS=transporte \
  .venv/bin/python -m uvicorn backend.agents.planner.server:app --port 8001
```

Os agentes reais usam o `backend/.env` (Supabase e Ollama), como a API principal.

## Variáveis de ambiente

Coloque as linhas desejadas em `backend/.env`. O modelo está em [.env.example](.env.example).

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `PLANNER_AGENTS_MODE` | `mock` | `mock`: todos usam mock. `real`: usa os agentes de `backend/agents/` |
| `PLANNER_MOCK_AGENTS` | vazio | Com `real`, agentes que continuam em mock: `rag`, `eventos`, `clima`, `transporte`, `financeiro` |
| `PLANNER_AGENT_TIMEOUT_SECONDS` | `10` | Tempo máximo de cada chamada a um agente |
| `PLANNER_LLM_MODE` | `auto` | `ollama`, `fake` (JSON fixo) ou `auto` (tenta o Ollama e usa o fake se ele não responder) |
| `PLANNER_TRANSPORT_CONCURRENCY` | `1` | Chamadas simultâneas ao Transporte real (o Nominatim aceita 1 requisição por segundo) |
| `PLANNER_MAX_CANDIDATES` | `6` | Quantos candidatos do Eventos seguem para Transporte e Financeiro |
| `OLLAMA_URL`, `OLLAMA_MODEL` | de `backend/.env` | Mesmo Ollama da API principal |

## Integração com a API principal

As rotas já estão registradas em `backend/main.py`. Com a API principal rodando
(`python -m uvicorn backend.main:app --port 8000`), o Planejador responde em
`http://127.0.0.1:8000/api/agents/planner/planejar` e `/detalhar`, reaproveitando
as configurações e o `httpx.AsyncClient` da API.

Para usar os agentes reais na API principal, `backend/.env` precisa de
`PLANNER_AGENTS_MODE=real`. **O padrão é `mock`.**

## Tempo de resposta medido (agentes reais, Ollama `qwen3:8b`)

| Etapa | Tempo aproximado |
| --- | --- |
| RAG, Eventos e Clima (em paralelo) | 4 a 6 s |
| Transporte (6 candidatos, em fila) | 1 a 3 s cada; uma chamada levou 9,99 s |
| Financeiro | menos de 5 ms |
| LLM, fase 1 | cerca de 20 s |
| **Total da fase 1** | **30 a 40 s** |
| **Fase 2** (só a LLM) | **cerca de 17 s** |

## Pendências conhecidas

- **Clima:** o `weather.py` usa `logger` sem defini-lo. Quando a Open-Meteo
  demora mais de 4 s, o erro vira `NameError` em vez de "previsão indisponível".
  O Planejador segue sem clima. A correção é uma linha no arquivo:
  `logger = logging.getLogger(__name__)`.
- **Transporte:** o Nominatim não encontra os endereços completos do catálogo.
  Por isso o destino é a Região Administrativa do passeio, e passeios na mesma
  RA ficam com o mesmo custo de deslocamento. As chamadas são bloqueantes e
  feitas uma por vez, por causa do limite do Nominatim. Se uma passar de 10 s, o
  Planejador registra `timeout`, mas a thread termina em segundo plano.
- **Volta:** o Transporte calcula só a ida. O Planejador estima a volta igual à
  ida e avisa o usuário.
- **Feriados:** apenas o domingo libera a tarifa zero do ônibus.
- **RAG:** o Planejador consulta `backend/retrieval.search` diretamente para
  ordenar os candidatos do Eventos por relevância. Se o RAG virar um agente
  próprio, basta trocar `_rag_real` em `agents.py`.
- **Sessões:** ficam em memória. Somem ao reiniciar e não funcionam com vários
  workers do uvicorn.
