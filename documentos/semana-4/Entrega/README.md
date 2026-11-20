# Entrega — Primeiro sistema multiagentes

O BSBora implementa três agentes especializados que usam LLM no fluxo **Planejar
com custos**. Planejador, Eventos e Financeiro têm instruções, contextos e
contratos JSON próprios e podem usar o mesmo modelo do Ollama. Transporte estima
os deslocamentos. O cálculo em centavos determina a aprovação financeira.

## Atendimento ao enunciado

| Requisito | Evidência e situação |
| --- | --- |
| Três agentes especializados com LLM | Eventos em `eventos_llm.py`, Financeiro em `financeiro_llm.py` e Planejador em `llm.py` e `orchestrator.py`, em `backend/agents/planner/`. |
| Responsabilidades e colaboração | Tabela e fluxo abaixo. [Contratos técnicos](../../../backend/agents/planner/CONTRATOS.md) |
| Diagrama da arquitetura | [Fonte Mermaid](arquitetura.mmd) e [SVG importável no Figma](arquitetura.svg). |
| Execução completa | [Validação com catálogo real](#validação-com-catálogo-real) e [respostas completas em JSON](evidencia-catalogo-real.json). A demonstração controlada também pode ser reproduzida com [demonstrar.py](demonstrar.py) e `--ollama`. |
| Verificação | Teste de integração da rota confirma a colaboração e verifica o fallback em caso de indisponibilidade ou resposta inválida. |

## Responsabilidades

| Agente | Recebe | Entrega / colaboração |
| --- | --- | --- |
| Planejador (LLM) | Pedido, evidências de Eventos e avaliações financeiras | Coordena as revisões, explica as sugestões aprovadas e monta o roteiro. |
| Eventos (LLM) | Catálogo filtrado, pedido, clima e orientação para revisão | Escolhe e ordena códigos existentes, indicando a evidência que embasa cada seleção. |
| Transporte | Origem, endereço ou nome do destino, data, meio e grupo | Estima distância, tempo e custos com Nominatim, OSRM e regras de tarifa. |
| Financeiro (LLM e cálculo em código) | Propostas calculadas com entradas, transporte, gastos adicionais, grupo e teto | O cálculo determina o status e os limites. A LLM indica a prioridade de revisão ou a opção aprovada que merece destaque. |

## Fluxo de colaboração implementado

1. O frontend **Planejar com custos** chama `POST /api/agents/planner/planejar`.
2. O Planejador consulta ranking RAG e clima em paralelo. A LLM de Eventos
   seleciona candidatos entre os códigos do catálogo filtrado.
3. Para cada candidato, chama Transporte e depois Financeiro. Os cálculos dependem
   dos dados recebidos na etapa anterior; chamadas independentes são agrupadas.
4. Se houver reprovação e menos de três aprovados, a orientação da LLM financeira
   volta a Eventos. O Planejador exclui candidatos avaliados e recalcula transporte
   e finanças por até duas rodadas extras, preservando participantes e orçamento.
5. A LLM do Planejador escolhe e explica até três aprovados a partir das evidências
   de Eventos e da orientação financeira.
6. O usuário escolhe uma opção com `session_id` em
   `POST /api/agents/planner/detalhar`. O Planejador recalcula transporte e finanças;
   se a opção perder aprovação, retorna HTTP 409. O plano B coberto tem avaliação própria.
7. O detalhamento confere funcionamento, duração da visita, deslocamentos de ida
   e volta e períodos livres. Quando falta uma janela viável, a resposta preserva
   a avaliação de custos e explica a pendência. O retorno inclui fontes, avisos e
   avaliações versionadas.

`agentes` registra fonte (`real`/`mock`), duração e situação por chamada;
`avaliacoes_financeiras` registra proposta, resultado, tentativa, `execution_id` e
`versao_proposta`. `analises_eventos`, `orientacoes_financeiras` e
`modelo_planejador` registram o modelo e as decisões aceitas de cada papel.

## Demonstração reproduzível

Na raiz do repositório, com as dependências do backend instaladas:

```sh
.venv/bin/python documentos/semana-4/Entrega/demonstrar.py --ollama
```

No Windows, usar `.venv\Scripts\python.exe` no lugar de `.venv/bin/python`.
O script usa o modelo local indicado em `OLLAMA_MODEL` (`qwen2.5:3b` por padrão).
Catálogo, ranking RAG, clima e rota são simulados. O cenário usa o dia seguinte à execução e controla
os candidatos para exercitar reprovação e revisão com duas pessoas, carro e teto
de R$ 50,00. A saída fica em
[`output/evidencia-tres-agentes-ollama.json`](../../../output/evidencia-tres-agentes-ollama.json).

Na nova execução de 20/11/2026, os três agentes usaram `qwen2.5:3b`. A primeira
proposta custava R$ 73,00 e excedeu o teto de R$ 50,00. O Financeiro indicou
reduzir o custo de entrada, Eventos selecionou a alternativa e o Planejador
apresentou o museu aprovado por R$ 33,00. O modelo montou um roteiro validado
das 08h40 às 11h20, com duas horas de visita e 20 minutos por deslocamento.
O planejamento levou 8,3 s.

Na apresentação do cenário controlado, mostrar nesta ordem: pedido → candidatos → custo de transporte
→ reprovação financeira → busca de alternativa → aprovação → escolha → roteiro.
Apontar o mesmo `execution_id` nas avaliações e o `session_id` nas duas fases.

Testes dirigidos ao fluxo dos três agentes:

```sh
.venv/bin/python -m pytest backend/tests/test_planner_llm_agents.py backend/tests/test_planner_agent.py backend/tests/test_planner_financial.py backend/tests/test_financial_agent.py backend/tests/test_events_agent.py backend/tests/test_transport_integration.py backend/tests/test_fluxo_multiagente_semana4.py -q
```

Em 20/11/2026, passaram os **201 testes dirigidos** ao fluxo e os **88 testes
web** (`node --test web/tests/*.test.mjs`). Os testes cobrem revisão de propostas,
validação de horários, dados ausentes, fallback e as duas rotas. O teste de
integração dos três agentes simula o transporte HTTP até o Ollama.

A execução de `pytest backend/tests dados -q` registrou **804 testes aprovados**
e três falhas reproduzidas na `main` (`2f8f20d`), na exportação de CSV de esportes
e na cobertura e classificação de eventos Luma e Meetup.

## Validação com catálogo real

### Fósseis e meteoritos em família

> Na segunda, 30/11, de manhã, quero levar dois adultos e uma criança ao
> Museu de Geociências da UnB para ver fósseis e meteoritos. Dá para montar
> uma visita de no máximo 1 hora, com entrada gratuita e acesso por rampa?

Na execução de 20/11/2026, o pedido incluiu saída da Praça do Relógio, em Taguatinga, de carro e
um teto de **R$ 50,00 para o grupo**. Eventos conferiu no catálogo a
adequação ao público infantil, a entrada gratuita, a duração estimada de
60 minutos e o registro de rampas e circulação ampla no ICC. O **Museu de
Geociências da UnB** foi a única sugestão aprovada. O acervo inclui fósseis,
meteoritos, rochas e minerais. [Museu de Geociências da UnB](https://mgeo.unb.br/sobre/)

O OSRM estimou **26,36 km e 31 min na ida** entre a Praça do Relógio e o
Museu de Geociências, no Campus Darcy Ribeiro. Em `/detalhar`, o roteiro
indicou saída às 07h59, visita das 08h30 às 09h30 e retorno estimado às 10h01.
Para o custo de ida e volta, o cálculo usou **52,72 km**, ou **R$ 34,27**
para o grupo, com saldo de **R$ 15,73**. As duas rotas retornaram HTTP 200, e Eventos,
Financeiro e Planejador usaram `qwen2.5:3b` no planejamento.
[Pedido, respostas e telemetria](evidencia-catalogo-real.json)

Para reproduzir, envie `cenarios.ciencia_em_familia.planejar.entrada` do JSON
para `POST /api/agents/planner/planejar`. Use o `session_id` retornado para
detalhar a opção 1. Se a data tiver passado, atualize a mensagem e o campo
`data` para um dia útil de visitação.

### Outras execuções registradas

#### Da 308 Sul ao Espaço Lúcio Costa

> Amanhã à tarde, quero passear ao ar livre pela Superquadra Modelo (308 Sul)
> para conhecer o urbanismo de Lúcio Costa. Se houver previsão de chuva,
> pode sugerir um local coberto com o mesmo tema?

A execução de 20/11/2026 consultou a previsão do Open-Meteo para 21/11/2026.
Para o Plano Piloto, o serviço indicou **100% de probabilidade de chuva** no
dia, com previsão de tempestade com trovoadas. Como o pedido aceitou a troca,
`/planejar` exibiu o alerta e sugeriu **Espaço Lúcio Costa**, na Praça dos
Três Poderes, em ambiente coberto. O local mantém o tema da 308 Sul ao
apresentar a maquete de Brasília e os croquis do Plano Piloto. A justificativa
da sugestão veio da descrição publicada no catálogo. [Fonte da Secretaria de Cultura e Economia Criativa do DF](https://www.cultura.df.gov.br/documents/d/secec/anexo-xvii-descricao-tecnica-dos-equipamentos-multicultural)

Em `/detalhar`, a API confirmou a própria opção como coberta e validou o
roteiro para duas pessoas, com entrada gratuita, **R$ 17,74** de transporte
estimado de ida e volta e **R$ 82,26** de saldo do teto de R$ 100,00. A chegada
estimada foi às 12h, com 45 min de visita. As duas rotas retornaram HTTP 200.
[Evidência com previsão, catálogo e telemetria](evidencia-catalogo-real.json)

Para reproduzir, use o corpo de `cenarios.passeio_chuva.planejar.entrada` do
JSON no `POST /api/agents/planner/planejar`. Se a data registrada tiver passado,
atualize tanto a data quanto a referência na mensagem e escolha um dia com
previsão de chuva. Use o `session_id` retornado para detalhar a opção 1.

#### Passeio cultural e cinema

Em uma execução anterior de 20/11/2026, uma chamada a `/planejar` pela API
principal consultou Supabase, RAG, clima, mapas e Ollama com os três agentes LLM. O pedido foi de um passeio
cultural para duas pessoas, saindo de Taguatinga de carro, com teto de R$ 150,00.
Com até três candidatos e sem rodadas extras, retornou HTTP 200 em 181,5 segundos.
O Museu Nacional da República e o Acervo Dulcina de Moraes foram aprovados, ambos
com estimativa de R$ 17,74. Uma terceira opção ficou com dados insuficientes
porque o destino não foi encontrado pelo serviço de mapas.

Na reexecução de 20/11/2026, o pedido foi de cinema em 21/11/2026 às 18h30,
no Plano Piloto, com saída de Taguatinga de carro, duas pessoas e teto de
R$ 100,00. O pedido deu preferência a *Eu Sou O Rocky* ou *100 Dias* e aceitou
outros filmes no mesmo horário. A API principal usou o Supabase do BSBora,
Open-Meteo, Nominatim, OSRM e Ollama, com todos os agentes em modo real.
As duas rotas retornaram HTTP 200. [Evidência da execução](evidencia-catalogo-real.json)

| Tentativa | Decisões registradas em `/planejar` |
| --- | --- |
| 0 | Eventos selecionou três sessões às 18h30. As propostas de R$ 127,18, R$ 122,62 e R$ 113,74 excederam o teto. O Financeiro orientou `reduzir_entrada`. |
| 1 | Eventos selecionou outras três sessões. Duas foram aprovadas por R$ 90,70 cada e uma excedeu o teto por R$ 54,46. O Financeiro orientou `menor_custo_total` para a segunda revisão. |
| 2 | Eventos selecionou uma nova sessão, aprovada por R$ 90,70. O Financeiro orientou `priorizar_aprovada` e o Planejador apresentou três opções aprovadas para duas pessoas. |

Eventos, Financeiro e Planejador usaram `qwen2.5:3b`, conforme a telemetria do
Ollama. O cálculo financeiro em código preservou o teto e os dois participantes
nas três tentativas. A fase levou 74,81 s.

Em `/detalhar`, a opção 1 foi *As Crianças Estão Bem*, no Cine Cultura
Liberty Mall. Transporte e Financeiro reavaliaram a opção na mesma sessão,
mantendo R$ 90,70 no total, com R$ 72,96 em dois ingressos, R$ 17,74 de
deslocamento estimado e saldo de R$ 9,30. O roteiro por regra fixa levou em
conta os 18 minutos de deslocamento e os 111 minutos do filme. Indicou saída
às 18h12, sessão às 18h30, fim às 20h21 e chegada à origem às 20h39. A sala
coberta da própria sessão foi indicada para chuva. A fase levou 24,74 s.

Para o cenário de cinema, o JSON contém os pedidos e as respostas HTTP, a telemetria por `request_id`,
as decisões dos agentes e os sete registros publicados de `sessoes_cinema`
consultados novamente para conferir data, horário e preço. O `session_id` liga
as duas chamadas. Cada fase tem seu próprio `execution_id`, usado nas
respectivas avaliações financeiras. A fonte registrada para as sessões foi
a [Ingresso.com](https://www.ingresso.com/cinemas).

Para repetir, iniciar a API principal com Supabase, `PLANNER_AGENTS_MODE=real`,
`PLANNER_MOCK_AGENTS` vazio, `PLANNER_LLM_MODE=ollama`,
`PLANNER_MAX_CANDIDATES=3` e `PLANNER_MAX_REVISION_ROUNDS=2`. Configure
`OLLAMA_MODEL=qwen2.5:3b` e deixe `PLANNER_EVENTS_MODEL` e
`PLANNER_FINANCIAL_MODEL` vazios para os três agentes herdarem o mesmo modelo.
O JSON contém os corpos das duas requisições e a configuração usada. Para executar depois
da data registrada, escolher outra data e horário publicados e usar o novo
`session_id` em `/detalhar`. [Guia do Planejador](../../../backend/agents/planner/README.md)

## Diagrama de arquitetura

O PDF e o SVG retomam a organização visual e as cores do diagrama da Larissa.
O Planejador fica no centro, com Transporte à esquerda, Eventos abaixo e
Guardrails, Open-Meteo e Financeiro à direita.

- Guardrails representam validações executadas em código. O Planejador consulta
  Open-Meteo e passa a previsão a Eventos junto com o pedido e as restrições.
- Transporte usa Nominatim para obter coordenadas e OSRM para calcular a rota.
  O Planejador repassa a orientação do Financeiro a Eventos quando há revisão.
- O Planejador faz a busca vetorial, e Eventos consulta o catálogo no Supabase.
  Os três agentes LLM usam o Ollama. O `qwen2.5:3b` foi o modelo desta execução.
- Bilheteria Digital, SECEC/GDF e Event3 aparecem como fontes externas do
  desenho original, ligadas à coleta ou importação fora da execução demonstrada.

O diagrama está disponível em [Mermaid](arquitetura.mmd) e em [SVG para o Figma](arquitetura.svg).

## Limites conhecidos

- As justificativas das opções 2 e 3 disseram “mesma sessão”. O catálogo
  registra filmes distintos, em sessões no mesmo horário e no mesmo cinema.
  As justificativas originais estão no JSON.
- **Localização:** o geocodificador pode associar um bairro, uma região ou um
  endereço ambíguo a um ponto diferente do local pretendido. Um erro na origem
  ou no destino afeta a distância, o tempo e o custo estimados da rota.
- **Melhoria futura:** incluir **Usar minha localização** no campo de origem.
  Com autorização, o navegador poderá enviar a latitude, a longitude e a margem
  de precisão do dispositivo ao agente de Transporte. O usuário também poderá
  informar o ponto de partida manualmente.
- O tempo do Transporte usa o perfil viário do OSRM. A estimativa de ônibus
  usa a rota de carro. Tarifas e feriados usam regras limitadas.
- Sessões ficam em memória e expiram; o chat geral tem fluxo distinto desta área.

## Pacote e publicação

O [ZIP BSBora Semana 4](../../../output/entregas/BSBora-Semana-4.zip) inclui este
README, o diagrama em SVG e Mermaid, o script de demonstração e três arquivos de
evidência em JSON. `evidencia-catalogo-real.json` registra a execução HTTP com
serviços reais, `evidencia-tres-agentes-ollama.json` registra os três agentes LLM
com serviços externos simulados e `evidencia-fluxo.json` registra o modo fake.
O script usa o backend do repositório para reproduzir a demonstração.

O planejamento da equipe indica o canal **4_Second Challenge** no Teams.
A confirmação da submissão e o link de leitura do Figma estão pendentes.

Texto sugerido para acompanhar os arquivos:

> BSBora — Semana 4. A demonstração planeja uma visita em família para ver
> fósseis e meteoritos no Museu de Geociências da UnB. A visita de uma hora
> tem entrada gratuita e acesso por rampa registrado no catálogo. O transporte
> de ida e volta ficou em R$ 34,27 para três pessoas, dentro do teto de R$ 50,00.
> O ZIP inclui o diagrama e a evidência das duas chamadas da API.
