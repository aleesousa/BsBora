# Agente Planejador (Orquestrador)

O Planejador recebe o pedido do usuário, consulta os outros agentes do BSBora,
sugere **até 3 passeios aprovados financeiramente** e, quando o usuário escolhe um, monta um **roteiro do dia**
com horários, custos, transporte e plano B para chuva.

> **Status:** as duas fases estão registradas na API principal (`backend/main.py`)
> e conectadas à área **Planejar com custos** (`#financeiro`) do site. As regressões
> financeiras e o fluxo no navegador foram verificados com serviços simulados.
> As medidas de serviços reais no fim deste documento são históricas.

## Como funciona

Os agentes do BSBora são **módulos Python no mesmo processo**, não serviços HTTP
separados. Por isso, o Planejador os chama diretamente com `asyncio.gather`
(`return_exceptions=True`), timeout por chamada (`asyncio.wait_for`, padrão de 10 s)
e `asyncio.to_thread` para os agentes síncronos.

### Fase 1: `POST /api/agents/planner/planejar`

1. O Planejador consulta RAG e clima em paralelo. O catálogo aplica filtros e usa
   o ranking antes de limitar os candidatos. A LLM de **Eventos** seleciona e ordena
   os códigos que seguem para análise, com evidências vinculadas ao catálogo.
2. **Transporte** estima custos por candidato. O cálculo financeiro soma os custos
   em centavos e determina `aprovado`, `revisao_necessaria` ou `dados_insuficientes`.
3. A LLM do **Financeiro** recomenda uma prioridade compatível com a avaliação.
   Se houver reprovação e menos de três aprovados, o Planejador devolve a orientação
   e as restrições a Eventos. Até duas revisões buscam novos candidatos e recalculam
   transporte e custos com o teto e o grupo originais.
4. A LLM do **Planejador** usa as evidências de Eventos e a prioridade financeira
   para sugerir até três opções aprovadas. Se uma chamada falhar ou devolver uma
   decisão incompatível, a API aplica as regras fixas e informa o fallback.

Os três papéis têm instruções e contratos JSON próprios. Compartilham `OLLAMA_MODEL`
por padrão. A orquestração em Python chama as ferramentas. Na resposta, `llm` e
`modelo_planejador` indicam a origem da escolha final. `analises_eventos` e
`orientacoes_financeiras` registram as decisões validadas do Ollama e a tentativa.

As opções, avaliações por versão, candidatos e avisos ficam em memória por `session_id`.

### Fase 2: `POST /api/agents/planner/detalhar`

Recupera a opção escolhida da sessão, recalcula transporte e custos e monta o roteiro
somente se continuar aprovada (caso contrário, HTTP 409). O plano B para chuva é
uma alternativa coberta com transporte e avaliação financeira próprios. Se a LLM falhar, o
roteiro é montado por regra fixa com o tempo de deslocamento e a duração do passeio.

### Quando um agente falha

O Planejador segue sem ele. A resposta traz, em `agentes`, a situação de cada
chamada (`ok`, `falhou` ou `timeout`, e se a fonte é `real` ou `mock`). Também
inclui um aviso em `avisos`. Um dado ausente nunca vira zero: sem transporte, o
Financeiro responde `dados_insuficientes` e a opção aparece apenas nas avaliações,
com pendências e subtotal conhecido, sem sugestão confirmável. Sem Eventos não há
candidatos, então a resposta vem sem sugestões e com o aviso.

## Arquivos

| Arquivo | Responsabilidade |
| --- | --- |
| `config.py` | Lê as variáveis `PLANNER_*` de `backend/.env` |
| `schemas.py` | Contratos pydantic do Planejador e do Transporte |
| `agents.py` | Chamadas aos agentes, com timeout, fallback e troca entre mock e real |
| `mocks.py` | Agentes falsos, com dados fictícios |
| `llm.py` | Cliente Ollama compartilhado, instruções do Planejador e modo fake |
| `eventos_llm.py` | Seleção fundamentada nos dados do catálogo |
| `financeiro_llm.py` | Escolha validada da prioridade de revisão ou da opção aprovada |
| `orchestrator.py` | Fluxo das fases 1 e 2 e regras determinísticas |
| `financial_proposals.py` | Preço aplicável/conservador, gastos previstos, trechos e versão da proposta |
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
| `PLANNER_LLM_MODE` | `auto` | `ollama` ativa os três papéis. `fake` usa regras nos especialistas e JSON fixo no Planejador. `auto` tenta o Ollama e usa fallback em caso de falha. |
| `PLANNER_EVENTS_MODEL`, `PLANNER_FINANCIAL_MODEL` | `OLLAMA_MODEL` | Modelos locais opcionais para Eventos e Financeiro |
| `PLANNER_TRANSPORT_CONCURRENCY` | `1` | Chamadas simultâneas ao Transporte real (o Nominatim aceita 1 requisição por segundo) |
| `PLANNER_MAX_CANDIDATES` | `6` | Quantos candidatos do Eventos seguem para Transporte e Financeiro |
| `PLANNER_MAX_REVISION_ROUNDS` | `2` | Rodadas extras de revisão por orçamento (0 a 2) |
| `OLLAMA_URL`, `OLLAMA_MODEL` | de `backend/.env` | Mesmo Ollama da API principal |

## Integração com a API principal

As rotas já estão registradas em `backend/main.py`. Com a API principal rodando
(`python -m uvicorn backend.main:app --port 8000`), o Planejador responde em
`http://127.0.0.1:8000/api/agents/planner/planejar` e `/detalhar`, reaproveitando
as configurações e o `httpx.AsyncClient` da API.

Para usar os agentes reais na API principal, `backend/.env` precisa de
`PLANNER_AGENTS_MODE=real`. **O padrão é `mock`.**

## Tempos históricos, anteriores às correções financeiras

As medidas abaixo não incluem revisões nem a nova consulta de Transporte no
detalhamento. Não representam uma validação real da implementação atual.

| Etapa | Tempo aproximado |
| --- | --- |
| RAG, Eventos e Clima (em paralelo) | 4 a 6 s |
| Transporte (6 candidatos, em fila) | 1 a 3 s cada; uma chamada levou 9,99 s |
| Financeiro | menos de 5 ms |
| LLM, fase 1 | cerca de 20 s |
| **Total da fase 1** | **30 a 40 s** |
| **Fase 2 antiga** (só a LLM) | **cerca de 17 s** |

## Pendências conhecidas

- **Transporte:** o Nominatim não encontra os endereços completos do catálogo.
  Por isso o destino é a Região Administrativa do passeio, e passeios na mesma
  RA ficam com o mesmo custo de deslocamento. As chamadas são bloqueantes e
  feitas uma por vez, por causa do limite do Nominatim. Se uma passar de 10 s, o
  Planejador registra `timeout`, mas a thread termina em segundo plano.
- **Integração de Transporte:** o adaptador envia data ISO e recebe centavos.
  Carro, moto e aplicativo fornecem um total de ida e volta, contado uma vez.
  Ônibus fornece uma tarifa por trecho para o grupo; a volta é estimada na mesma
  tarifa, com a limitação de tempo rodoviário identificada nas observações.
- **Feriados:** a regra do Transporte considera domingos e uma lista limitada
  de feriados, sem calendário completo. Os timeouts internos de 20 s e as
  repetições ainda podem ultrapassar o timeout externo; a espera em thread
  continua exigindo o trabalho de cancelamento da frente de Transporte.
- **RAG:** o Planejador consulta `backend/retrieval.search` diretamente para
  ordenar os candidatos do Eventos por relevância. Se o RAG virar um agente
  próprio, basta trocar `_rag_real` em `agents.py`.
- **Sessões:** ficam em memória. Somem ao reiniciar e não funcionam com vários
  workers do uvicorn.
