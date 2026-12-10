# Issue #124 — Latência do agente de Transporte

Com três destinos distintos e uma origem compartilhada por texto, a mediana
por estimativa caiu de **1,506 s para 0,991 s** (34%).
O P95 observado caiu de 1,508 s para 0,995 s. As geocodificações
caíram de três para uma por planejamento. As duas versões completaram as
15 estimativas do cenário. [Issue #124](https://github.com/aleesousa/BsBora/issues/124)

## Comparação

Ensaio de 10/12/2026 em macOS arm64, Python 3.14.6 e HTTPX
0.28.1. A versão anterior é `7d1b6e9`. A versão nova usa a mesma
base com as mudanças da issue. Foram **cinco pedidos por cenário e versão**
(30 por versão). Cada pedido teve cache de geocodificação frio. O limitador
público da versão nova permaneceu ativo entre pedidos do mesmo processo.

As duas versões executaram as rotas FastAPI, o Planejador, os cálculos do
Transporte e o Financeiro com a mesma configuração. RAG, Eventos, clima e
leitura de cartaz usaram dados simulados. O cartaz entrou pelo formulário
multipart. Usamos três candidatos com coordenadas distintas em `/planejar`
e um evento com destino por texto em `/planejar-com-cartaz`. Concorriam até
três estimativas por planejamento. O prazo foi de 10 s nos cenários normais
e de 1,6 s nas falhas.

Os provedores simulados demoraram 180 ms no Nominatim e 210 ms no OSRM em
condições normais. O OSRM lento aguardou até 5 s e o indisponível respondeu
HTTP 503. As chamadas da tabela incluem o trabalho observado após a
resposta HTTP. O P95 usa a posição `ceil(0,95 × n)` da amostra ordenada e
corresponde ao máximo observado com estes tamanhos de amostra. Os tempos
do Transporte incluem a fila.

| Cenário | Estimativas por versão | Transporte antes, mediana / P95 (s) | Transporte depois, mediana / P95 (s) | Nominatim / OSRM antes → depois | Completas antes → depois |
| --- | ---: | ---: | ---: | ---: | ---: |
| `/planejar`, texto, normal | 15 | 1,506 / 1,508 | 0,991 / 0,995 | 15 / 15 → 5 / 15 | 15/15 → 15/15 |
| `/planejar`, coordenadas, normal | 15 | 0,215 / 0,216 | 0,212 / 0,213 | 0 / 15 → 0 / 15 | 15/15 → 15/15 |
| `/planejar-com-cartaz`, texto, normal | 5 | 2,794 / 2,796 | 1,472 / 1,487 | 10 / 5 → 10 / 5 | 5/5 → 5/5 |
| `/planejar-com-cartaz`, coordenadas, normal | 5 | 1,506 / 1,506 | 0,484 / 0,485 | 5 / 5 → 5 / 5 | 5/5 → 5/5 |
| `/planejar`, coordenadas, lento | 15 | 1,601 / 1,601 | 1,601 / 1,602 | 0 / 15 → 0 / 15 | 0/15 → 0/15 |
| `/planejar-com-cartaz`, coordenadas, indisponível | 5 | 1,601 / 1,601 | 1,419 / 1,419 | 5 / 15 → 5 / 15 | 0/5 → 0/5 |

## Primeira avaliação e RNF07

A primeira avaliação é medida do envio local do pedido à primeira resposta
do Financeiro, inclusive quando o custo ainda é parcial. A coluna HTTP mede
quando o cliente recebeu a resposta. **20/20 dos
pedidos normais** entregaram custo completo em até 5 s nas duas versões.
Os pedidos com falha entregaram avaliações parciais e nenhum custo
completo. A validação do RNF07 de ponta a ponta em produção permanece
pendente. [RNF07](../semana-1/6-requisitos.md#requisitos-não-funcionais)

| Cenário | Primeira avaliação antes (s) | Primeira avaliação depois (s) | HTTP antes (s) | HTTP depois (s) | Respostas com custo completo até 5 s, antes → depois |
| --- | ---: | ---: | ---: | ---: | ---: |
| `/planejar`, texto, normal | 1,510 / 1,514 | 0,998 / 0,999 | 1,510 / 1,515 | 1,000 / 1,001 | 5/5 → 5/5 |
| `/planejar`, coordenadas, normal | 0,220 / 0,221 | 0,218 / 0,220 | 0,222 / 0,223 | 0,220 / 0,221 | 5/5 → 5/5 |
| `/planejar-com-cartaz`, texto, normal | 3,314 / 3,365 | 1,998 / 2,001 | 3,315 / 3,366 | 1,999 / 2,003 | 5/5 → 5/5 |
| `/planejar-com-cartaz`, coordenadas, normal | 2,029 / 2,044 | 0,998 / 1,000 | 2,030 / 2,044 | 0,999 / 1,003 | 5/5 → 5/5 |
| `/planejar`, coordenadas, lento | 1,608 / 1,611 | 1,606 / 1,611 | 1,612 / 1,612 | 1,609 / 1,612 | 0/5 → 0/5 |
| `/planejar-com-cartaz`, coordenadas, indisponível | 2,119 / 2,148 | 1,942 / 1,958 | 2,120 / 2,151 | 1,943 / 1,959 | 0/5 → 0/5 |

Cada célula de tempo mostra mediana / P95. Nas amostras normais, a primeira
avaliação já tinha custo completo. O relatório bruto inclui os três tempos
por pedido, os identificadores e os registros de Transporte. [Antes](evidencias/issue-124/antes.json) · [Depois](evidencias/issue-124/depois.json)

## Cancelamento e valores

- Com OSRM lento, a versão anterior devolveu as respostas com 15 chamadas
  ainda ativas. A nova encerrou as 15 chamadas até a resposta. O teste de
  concorrência também verifica que uma estimativa na fila consome o prazo
  sem iniciar nova conexão e que o cancelamento fecha o corpo HTTP em leitura.
- No cartaz com HTTP 503, o código antigo iniciou duas retentativas por
  pedido após a resposta. A versão nova executou as retentativas dentro do
  prazo. O Planejador retornou HTTP 200 com aviso, transporte desconhecido e
  estado financeiro `dados_insuficientes`.
- Com o mesmo retorno de rota (14,7 km e 18 min), as duas versões cobraram
  1.200 centavos de ida e volta para uma pessoa de ônibus nos dias tarifados.
  Os totais e as decisões de orçamento coincidiram em cada resposta.
  Os testes de integração também conferem carro, moto, aplicativo,
  gratuidade e o bloqueio quando falta um centavo.
- Os testes com dois Planejadores concorrentes verificam o intervalo de um
  segundo entre consultas ao Nominatim público, incluindo retentativas.
  Os registros guardam tempos, contagens, acertos de cache e resultado por
  `request_id`. Endereços e coordenadas ficam fora dos registros.

## Reprodução

A partir da raiz, rode a mesma ferramenta contra a cópia limpa e contra a
versão atual. O ensaio intercepta todo o tráfego de mapas e usa
`TestClient` para as rotas HTTP.

```sh
proj="$PWD"
antes="$(mktemp -d)"
git archive 7d1b6e9 | tar -x -C "$antes"
(
  cd "$antes"
  PYTHONPATH="$antes" CHAT_PROVIDER=ollama "$proj/.venv/bin/python" \
    "$proj/backend/experiments/compare_transport_latency.py" --saida /tmp/bsbora-124-antes.json
)
CHAT_PROVIDER=ollama .venv/bin/python -m backend.experiments.compare_transport_latency \
  --saida /tmp/bsbora-124-depois.json
```
