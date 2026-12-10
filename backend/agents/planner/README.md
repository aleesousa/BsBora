# Agente Planejador (Orquestrador)

O Planejador recebe o pedido do usuário, consulta os outros agentes do BSBora,
sugere **até 3 passeios aprovados financeiramente** e, quando o usuário escolhe um, monta um **roteiro do dia**
com horários, custos, transporte e plano B para chuva.

> **Status:** as duas fases estão registradas na API principal (`backend/main.py`)
> e conectadas à área **Planejar com custos** (`#financeiro`) do site. As regressões
> financeiras e o fluxo no navegador foram verificados com serviços simulados.
> As medidas de serviços reais no fim deste documento são históricas.

## Como funciona

Os agentes do BSBora são módulos Python no mesmo processo. O Planejador os
chama com `asyncio.gather` e aplica um prazo por chamada (10 s por padrão).
O Transporte consulta mapas de forma assíncrona. O cálculo do Financeiro roda
em uma thread.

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
   para sugerir até três opções aprovadas. Se a busca terminar sem candidatos
   ou sem aprovação financeira, o Planejador escolhe uma orientação compatível
   com o resultado. Ela aparece primeiro nos avisos do planejamento.
   Se uma chamada falhar ou devolver uma
   decisão incompatível, a API aplica as regras fixas e informa o fallback.

Os três papéis têm instruções e contratos JSON próprios. Usam o provedor definido
em `CHAT_PROVIDER`. Com `deepseek`, compartilham `DEEPSEEK_MODEL`. O Planejador
executa o fluxo completo também quando o site solicita resposta rápida, para que
Eventos e Financeiro possam consultar a DeepSeek. As consultas que acionam o modelo
enviam os dados do pedido e as evidências necessárias. Use um perfil fictício nos
testes e acompanhe os tokens em `planner_deepseek`.

Na resposta, `llm` e `modelo_planejador` indicam a origem da escolha final.
`analises_eventos` e `orientacoes_financeiras` registram as decisões validadas
do modelo e a tentativa.

As opções, avaliações por versão, candidatos e avisos ficam em memória por `session_id`.

#### Resposta inicial de Planejar com custos

Para pedidos sem cartaz, a interface envia `POST /api/agents/planner/planejar?resposta_rapida=true`.
O Planejador usa as regras do catálogo e o cálculo financeiro para responder na
primeira rodada que encontra opções aprovadas. Se houver reprovações e nenhuma
aprovação, mantém a busca de alternativas com o mesmo grupo e orçamento. Dentro
do pedido, candidatos com a mesma origem, destino de transporte (incluindo
coordenadas disponíveis), data, meio e grupo compartilham a estimativa. O limite por rodada é
`PLANNER_MAX_CANDIDATES`.

Quando `justificativas_pendentes` vem como `true`, a interface já exibe os custos
e envia `session_id` e `execution_id` em `POST /api/agents/planner/justificar`.
A resposta traz `execution_id` e um mapa `motivos`, por código de opção
aprovada. A consulta ao Ollama pode atualizar o texto, preservando a ordem, os
custos e as decisões financeiras da resposta inicial. Em caso de falha, a
justificativa inicial continua visível.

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
| `PLANNER_AGENT_TIMEOUT_SECONDS` | `10` | Prazo de cada chamada a um agente, incluindo a espera na fila do Transporte |
| `PLANNER_LLM_MODE` | `auto` | `auto` usa o provedor de `CHAT_PROVIDER` e permite respostas fixas se a geração do Planejador falhar. O valor legado `ollama` usa o provedor selecionado sem esse fallback. `fake` usa regras nos especialistas e JSON fixo no Planejador. |
| `PLANNER_EVENTS_MODEL`, `PLANNER_FINANCIAL_MODEL` | `OLLAMA_MODEL` | Modelos opcionais para Eventos e Financeiro quando `CHAT_PROVIDER=ollama` |
| `PLANNER_TRANSPORT_CONCURRENCY` | `3` | Estimativas simultâneas do Transporte por planejamento |
| `PLANNER_NOMINATIM_URL` | Nominatim público | URL do endpoint `/search` de um geocodificador compatível |
| `PLANNER_MAX_CANDIDATES` | `6` | Quantos candidatos do Eventos seguem para Transporte e Financeiro |
| `PLANNER_MAX_REVISION_ROUNDS` | `2` | Rodadas extras de revisão por orçamento (0 a 2) |
| `OLLAMA_URL`, `OLLAMA_MODEL` | de `backend/.env` | Mesmo Ollama da API principal |
| `EMBEDDINGS_URL`, `EMBEDDINGS_API_TOKEN` | vazios | Proxy HTTPS opcional para os embeddings usados pelo RAG. Veja a [configuração da VPS](../../README.md#usar-uma-vps-para-embeddings). |

## Integração com a API principal

As rotas já estão registradas em `backend/main.py`. Com a API principal rodando
(`python -m uvicorn backend.main:app --port 8000`), o Planejador responde em
`http://127.0.0.1:8000/api/agents/planner/planejar` e `/detalhar`, reaproveitando
as configurações e o `httpx.AsyncClient` da API.

Na API principal, o Planejador usa por padrão as fontes definidas em
`CATALOG_SOURCE` e `SUPABASE_CATALOG_TABLES`. O Web envia a mesma seleção usada
pelo chat, e a API retorna HTTP 409 quando o modo ou a lista de tabelas diverge.
Defina `PLANNER_AGENTS_MODE=mock` para executar uma demonstração com agentes simulados.

O Transporte usa coordenadas válidas recebidas para a origem e para o destino.
As geocodificações bem-sucedidas são compartilhadas em memória pelo cliente HTTP
por até uma hora, com limite de 1.024 entradas. Consultas concorrentes do mesmo
texto aguardam a mesma resolução. Cada estimativa inclui fila, geocodificação,
OSRM e eventuais retentativas no mesmo prazo. O cancelamento encerra a
requisição HTTP em andamento.

O Nominatim público permite no máximo uma requisição por segundo para todo o
BSBora. O limitador compartilhado cobre todas as requisições e retentativas no
processo. Use uma única réplica e um worker enquanto consultar a instância
pública diretamente. Para escalar, configure um provedor próprio ou um proxy
que centralize o limite de todas as réplicas. [Política de uso do Nominatim](https://operations.osmfoundation.org/policies/nominatim/)

## Observabilidade do Planejador

O terminal da API registra os tempos em milissegundos como eventos JSON do logger `uvicorn.error`, em nível `INFO`.
Filtre pelo campo `event` para consultar as medições.

| Evento | O que mede |
| --- | --- |
| `planner_cartaz` | Validação da imagem e leitura do cartaz (OCR), em `/planejar-com-cartaz` (`rota: multipart`) e em `/planejar` com `imagem_cartaz_base64` (`rota: base64`). Registra `situacao` e `duracao_ms`. Na rota multipart, inclui formato, tamanho e o status de cada campo (`lido` ou `desconhecido`); na rota base64, o resultado do OCR (`ocr_status`), os nomes dos campos legíveis e a confiança média. O valor lido nunca é registrado. Imagem recusada aparece com `situacao: falhou`. |
| `planner_catalogo` | Carga do catálogo usado na conciliação do cartaz. `origem` vale `completo`, `parcial` (alguma parte falhou ou caiu no arquivo local depois de uma falha), `indisponivel` ou `exemplos` (modo `mock`). `fontes` informa a origem de eventos, cinema e passeios: `supabase`, `arquivo_local`, `arquivo_local_apos_falha`, `falhou` ou `vazio`. |
| `planner_agente` | Cada chamada ao RAG, Eventos, Clima, Transporte ou Financeiro. `duracao_ms` mede a execução, `fila_ms` mede a espera pelo semáforo do Transporte e `total_ms` mede o prazo consumido pela estimativa. O Transporte real também registra `etapas.origem`, `etapas.destino` e `etapas.osrm` com duração, tentativas, acerto de cache e situação. `fonte` distingue `real` de `mock`. Na falha, `erro_tipo` traz só o tipo do erro. A conciliação do cartaz aparece como agente `eventos`, `tarefa: conciliacao`, com o `resultado` (`confirmado`, `divergencia`, `ausente` ou `preco_desconhecido`). |
| `planner_ollama` | Cada consulta de Eventos, Financeiro ou Planejador ao Ollama, identificada por `agente`, `tarefa` e `modelo`. Inclui a chamada HTTP e a validação do JSON no contrato de saída. As verificações de negócio do agente podem acionar um fallback depois da consulta. |
| `planner_geracao` | Geração das sugestões, justificativas, orientação ou roteiro pelo Planejador. |
| `planner_rodada` | Quantidade de candidatos avaliados e de aprovações acumuladas após cada rodada. |
| `planner_transporte_reuso` | Quantidade de candidatos, de consultas ao Transporte e de reutilizações na rodada. |
| `planner_fase` | Processamento de `planejar`, `planejar_com_cartaz`, `justificar` ou `detalhar` no handler da API, incluindo validação da imagem, OCR, filas, revisões e fallbacks. Registra `status_code` e o `execution_id` disponível. Quando o Financeiro avalia uma proposta, inclui `primeira_avaliacao_custo_ms` e `primeira_avaliacao_custo_completo_ms`. Este último fica nulo quando só há avaliações parciais. |

Os eventos da mesma requisição HTTP têm o mesmo `request_id`. Em `/planejar`, a lista `agentes` da resposta também traz a duração de execução de cada chamada do gateway em milissegundos inteiros. Agentes que rodam em paralelo podem ocupar o mesmo intervalo. Use `planner_fase` para medir o tempo total de cada fase.

### Correlação, erros e privacidade

Cada rota do Planejador cria o `request_id` antes de validar o pedido. O mesmo valor aparece nos eventos do log, no campo `observability.request_id` e no cabeçalho `X-Request-ID` da resposta. Nas respostas de erro do Planejador, o corpo traz `detail` e `request_id`. O erro interno responde 500 com uma mensagem genérica, e a mensagem técnica não é devolvida. As demais rotas da API mantêm o formato `{"detail": ...}`.

Os logs não guardam a pergunta, o texto lido do cartaz, o nome do arquivo, endereços, coordenadas, mensagens de erro nem credenciais. De cada erro fica só o tipo, por exemplo `ConnectError` ou `RuntimeError`.

Quando o catálogo não responde por inteiro, a resposta inclui um aviso para a pessoa, e `planner_catalogo` registra a parte afetada. No modo real, a conciliação nunca usa os lugares fictícios de `mocks.py`.

Para localizar uma requisição, salve a saída da API em um arquivo e filtre pelo `X-Request-ID` da resposta. Em **Planejar com custos**, o mesmo valor aparece ao passar o mouse sobre o rodapé de tempos.

```sh
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --log-level info 2>&1 | tee api.log
grep "<request_id>" api.log
```

A [evidência da Semana 6](../../../documentos/semana-6/evidencias/api-planejador/README.md) traz os recortes de sucesso e de falha (imagem inválida, preço cortado, Supabase e Ollama indisponíveis).

### Tempos na resposta

As rotas enviam `observability` com o `request_id` e o tempo total da fase. O rodapé de **Planejar com custos** usa os tempos de `planejar` ou `detalhar` conforme o resultado exibido. O tempo de Eventos e o do Financeiro somam suas chamadas ao gateway e ao Ollama na fase atual, incluindo revisões. O tempo do Planejador vem de `planner_geracao`. Quando um agente fica fora da fase, a API devolve `null` e o rodapé mostra “Não acionado”.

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

- **Transporte:** sem coordenadas válidas do destino, o agente usa a Região
  Administrativa ou, na ausência dela, o endereço disponível. Dois passeios na
  mesma RA podem ter a mesma estimativa quando só a região estiver disponível.
- **Integração de Transporte:** o adaptador envia data ISO e recebe centavos.
  Todos os meios fornecem um total de ida e volta para o grupo, contado uma vez.
  Para ônibus, a estimativa é de R$ 12 por pessoa pela ida e volta nos dias
  tarifados. A estimativa de tempo usa rota de carro, conforme indicado nas observações.
- **Feriados:** a regra do Transporte considera domingos e uma lista limitada
  de feriados.
- **RAG:** o Planejador consulta `backend/retrieval.search` diretamente para
  ordenar os candidatos do Eventos por relevância. Se o RAG virar um agente
  próprio, basta trocar `_rag_real` em `agents.py`.
- **Sessões:** ficam em memória. Somem ao reiniciar e não funcionam com vários
  workers do uvicorn.
