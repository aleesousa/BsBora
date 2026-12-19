# Tempo de resposta do Plano com custo com DeepSeek Flash

Em 11/12/2026, as **30 buscas iniciais que acionaram o DeepSeek Flash** levaram em média **10,94 s** na API local do BsBora. A mediana foi **9,94 s**, com tempos de **7,65 s a 17,86 s**. Todas as buscas retornaram HTTP 200. [Registros da execução](plano-com-custo-30-testes-deepseek-2026-12-11.json)

## Condições do teste

A coleta ocorreu entre 18h37 e 18h43, no horário de Brasília, na revisão `8a85d63`, com o catálogo do Supabase e o modelo `deepseek-flash`. Os pedidos seguiram o roteiro da Semana 7 para 12/12/2026. A bateria inicial executou três vezes, em sequência, cada um dos dez cenários. Os cinco cenários por texto (PC-01 a PC-05) acionaram o DeepSeek e foram repetidos mais três vezes, totalizando 30 buscas com o provedor. Os cinco cenários com cartaz (PC-06 a PC-10) usaram OCR e regras do aplicativo. Ao todo foram registradas 45 buscas iniciais distintas. [Roteiro de testes](../situacoes-de-teste.MD)

O tempo corresponde ao campo `observability.total_elapsed_ms` de `POST /api/agents/planner/planejar`, exibido como **Resposta total**. A medição cobre o processamento da busca até o retorno inicial de opções, custos ou avisos e inclui o OCR quando há cartaz. O detalhamento de um roteiro e a justificativa posterior ficam fora dessa métrica. PC-04 e PC-10 foram medidos com os dados pendentes, antes do preenchimento complementar.

## Resultados

| Conjunto de buscas | Buscas | Com DeepSeek | Média | Mediana | Mínimo | Máximo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Pedidos por texto, PC-01 a PC-05** | **30** | **30** | **10,94 s** | **9,94 s** | **7,65 s** | **17,86 s** |
| Pedidos com cartaz, PC-06 a PC-10 | 15 | 0 | 4,70 s | 4,65 s | 3,55 s | 7,18 s |
| Roteiro original, três rodadas de PC-01 a PC-10 | 30 | 15 | 7,96 s | 7,42 s | 3,55 s | 17,86 s |

O roteiro original reúne 15 buscas por texto e as 15 buscas com cartaz já representadas na tabela. A média de **7,96 s** descreve essa combinação de cenários. A média de **10,94 s** descreve as buscas que fizeram chamadas reais ao DeepSeek.

### Tempos por cenário

| Cenário | Buscas | Média | Mediana |
| --- | ---: | ---: | ---: |
| PC-01 · Sugestão por texto | 6 | 10,77 s | 9,05 s |
| PC-02 · Orçamento insuficiente | 6 | 14,77 s | 14,28 s |
| PC-03 · Alimentação por pessoa e gasto do grupo | 6 | 9,20 s | 9,18 s |
| PC-04 · Valor do almoço pendente | 6 | 7,91 s | 7,90 s |
| PC-05 · Alternativa coberta para chuva | 6 | 12,07 s | 12,15 s |
| PC-06 · Cartaz completo com sessão e orçamento compatíveis | 3 | 6,05 s | 5,60 s |
| PC-07 · Cartaz acima do orçamento | 3 | 4,45 s | 4,50 s |
| PC-08 · Horário de saída incompatível | 3 | 4,71 s | 4,71 s |
| PC-09 · Preço cortado no cartaz | 3 | 4,10 s | 4,04 s |
| PC-10 · Origem não preenchida | 3 | 4,21 s | 4,41 s |

## Chamadas ao provedor

As 30 buscas por texto geraram **114 chamadas ao DeepSeek Flash**, todas com HTTP 200 e IDs distintos. Cada chamada ao provedor levou em média **1,06 s**, com mediana de **0,98 s**. PC-02 teve a maior média entre os cenários. Em cada uma das seis execuções desse caso, Eventos e Financeiro passaram por três rodadas, seguidas de uma chamada do Planejador, totalizando sete chamadas por busca. Cada busca dos demais cenários por texto fez três chamadas. [Tempos e IDs das chamadas](plano-com-custo-30-testes-deepseek-2026-12-11.json)

Os resultados medem a latência de buscas sequenciais nesse ambiente e com esse roteiro. O status HTTP 200 registra que a API respondeu, inclusive quando o resultado esperado era informar orçamento insuficiente ou dados pendentes. A coleta avaliou tempo de resposta e acionamento do provedor.
