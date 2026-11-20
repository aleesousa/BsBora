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

1. O Planejador consulta RAG e clima em paralelo. Eventos busca nas fontes
   configuradas e aplica as restrições do pedido antes do limite de candidatos.
   Com previsão de chuva, prioriza locais cobertos entre as opções compatíveis.
   A LLM de **Eventos** seleciona os códigos que seguem para análise, com
   evidências vinculadas ao catálogo.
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
por padrão, configurado como `qwen2.5:3b`. A orquestração em Python chama as
ferramentas. Na resposta, `llm` e `modelo_planejador` indicam a origem da escolha
final. `analises_eventos` e `orientacoes_financeiras` registram as decisões
validadas do Ollama e a tentativa.

As opções, avaliações por versão, candidatos e avisos ficam em memória por `session_id`.

Se o pedido de passeio ao ar livre aceitar expressamente uma alternativa coberta
em caso de chuva, a previsão chuvosa aciona a busca coberta já em `/planejar`.
O Planejador preserva os demais filtros e apresenta a primeira opção aprovada
que selecionou, com a descrição do catálogo. O campo `ambiente`, quando enviado,
determina o filtro da busca.

### Fase 2: `POST /api/agents/planner/detalhar`

Recupera a opção escolhida da sessão e recalcula transporte e custos. Para uma
atividade com hora fixa, monta a cronologia com a data e o início cadastrados,
valida o período na agenda e confere se ainda dá tempo de chegar. O detalhamento
retorna HTTP 409 se a opção perdeu a aprovação ou se a sessão é inviável. Tempos
de deslocamento ou duração ausentes aparecem como pendências. O plano B para chuva é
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
| `PLANNER_AGENTS_MODE` | `real` na API principal, `mock` no servidor isolado | `mock`: todos usam dados de teste. `real`: usa os agentes de `backend/agents/` |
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

Na API principal, o Planejador usa por padrão as fontes definidas em
`CATALOG_SOURCE` e `SUPABASE_CATALOG_TABLES`. O Web envia a mesma seleção usada
pelo chat, e a API retorna HTTP 409 quando o modo ou a lista de tabelas diverge.
Defina `PLANNER_AGENTS_MODE=mock` para executar uma demonstração com agentes simulados.

## Observabilidade do Planejador

O terminal da API registra os tempos em milissegundos como eventos JSON do logger `uvicorn.error`, em nível `INFO`.
Filtre pelo campo `event` para consultar as medições.

| Evento | O que mede |
| --- | --- |
| `planner_agente` | Cada chamada ao RAG, Eventos, Clima, Transporte ou Financeiro. `duracao_ms` mede a execução e `fila_ms` mede a espera pelo semáforo do Transporte. `fonte` distingue `real` de `mock` e `situacao` distingue `ok`, `falhou` e `timeout`. |
| `planner_ollama` | Cada consulta de Eventos, Financeiro ou Planejador ao Ollama, identificada por `agente`, `tarefa` e `modelo`. Inclui a chamada HTTP e a validação do JSON no contrato de saída. As verificações de negócio do agente podem acionar um fallback depois da consulta. |
| `planner_geracao` | Geração das sugestões ou do roteiro pelo Planejador. Inclui a consulta ao modelo ou a geração no modo `fake`. |
| `planner_fase` | O processamento de `planejar` ou `detalhar` no handler da API, incluindo filas, revisões e fallbacks. Registra `status_code` e, nas respostas concluídas, o `execution_id` da resposta e a origem final em `llm`. |

Os eventos da mesma requisição HTTP têm o mesmo `request_id`. Em `/planejar`, a lista `agentes` da resposta também traz a duração de execução de cada chamada do gateway em milissegundos inteiros. Agentes que rodam em paralelo podem ocupar o mesmo intervalo. Use `planner_fase` para medir o tempo total de cada fase.

As duas rotas enviam `observability` com esse mesmo `request_id`, o tempo total da fase e os tempos que aparecem no rodapé de **Planejar com custos**. O tempo de Eventos e o do Financeiro somam suas chamadas ao gateway e ao Ollama na fase atual, incluindo revisões. O tempo do Planejador vem de `planner_geracao`. Quando um agente fica fora da fase, a API devolve `null` e o rodapé mostra “Não acionado”.

Para testar, execute os comandos no PowerShell a partir da raiz do repositório.

```powershell
$env:PLANNER_AGENTS_MODE = "mock"
$env:PLANNER_LLM_MODE = "fake"
.venv\Scripts\python.exe -m uvicorn backend.agents.planner.server:app --port 8001 --log-level info
```

Envie um pedido em `http://127.0.0.1:8001/docs` e consulte os eventos no terminal. Para medir o Ollama configurado no `backend/.env`, reinicie com `PLANNER_LLM_MODE` definido como `ollama`.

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

- **Transporte:** a rota usa o endereço cadastrado ou o nome do local
  geocodificado. Registros que informam apenas a região recebem uma estimativa
  identificada como regional. Uma origem aproximada ou um endereço ambíguo pode
  ser associado a outro ponto e afetar a distância, o tempo e o custo estimados.
  A disponibilidade da rota depende do Nominatim e do OSRM. As chamadas são
  bloqueantes e, por padrão, feitas uma por vez. Se uma passar de 10 s, o
  Planejador registra `timeout` e a thread termina em segundo plano.
- **Geolocalização da origem (melhoria futura):** o frontend poderá solicitar
  autorização para obter latitude, longitude e precisão em metros. O Transporte
  poderá usar as coordenadas diretamente no OSRM como ponto de partida.
  O endereço informado manualmente continuará disponível. [API de Geolocalização](https://www.w3.org/TR/geolocation/)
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
