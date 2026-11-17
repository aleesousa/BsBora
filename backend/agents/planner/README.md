# Agente Planejador (Orquestrador)

O Planejador recebe o pedido do usuário, consulta os outros agentes do BSBora,
sugere **3 passeios** e, quando o usuário escolhe um, monta um **roteiro do dia**
com horários, custos, transporte e plano B para chuva.

> **Status:** esqueleto funcional. Com os mocks, as duas fases funcionam de ponta a
> ponta. As rotas ainda **não** estão registradas em `backend/main.py` (veja
> [Integração com a API principal](#integração-com-a-api-principal)).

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

Quando a equipe aprovar, adicione em `backend/main.py`, dentro de `create_app`:

```python
from .agents.planner.router import router as planner_router
app.include_router(planner_router)  # antes do app.mount("/", ...)
```

O router reaproveita o `httpx.AsyncClient` do lifespan da API.

## Pendências conhecidas

- **Transporte real:** `backend/agents/transport.py` importa `requests`, que não
  está em `backend/requirements.txt`. Sem ele, o Transporte real falha e o
  Planejador segue sem custos de deslocamento. As chamadas ao Nominatim e ao OSRM
  são bloqueantes e podem passar de 10 s. Nesse caso, o Planejador registra
  `timeout`, mas a thread termina em segundo plano.
- **Volta:** o Transporte calcula só a ida. O Planejador estima a volta igual à
  ida e avisa o usuário.
- **Feriados:** apenas o domingo libera a tarifa zero do ônibus.
- **RAG:** o Planejador consulta `backend/retrieval.search` diretamente para
  ordenar os candidatos do Eventos por relevância. Se o RAG virar um agente
  próprio, basta trocar `_rag_real` em `agents.py`.
- **Sessões:** ficam em memória. Somem ao reiniciar e não funcionam com vários
  workers do uvicorn.
