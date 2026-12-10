# Evidência — Interface e Transporte (Semana 6)

**Responsável:** Larissa (Arquiteta de Software)

[Relato e anexos de Larissa na issue #71](https://github.com/aleesousa/BsBora/issues/71#issuecomment-7422511344)

## 1. Teste do Fluxo com Cartaz (Ponta a Ponta)
*   **Cenário:** Cartaz real do "Teatro Sesc Garagem", origem "Taguatinga", 2 participantes, orçamento de R$ 50,00.
*   **Interface:** O botão de anexo funcionou, enviou a imagem via multipart/form-data e exibiu a prévia.
*   **Resultado do OCR:** O sistema leu o cartaz, cruzou com o catálogo (R$ 20,00/pessoa) e acionou o Transporte.
*   **Transporte:** Calculou a estimativa de ida e volta (R$ 24,00) e sinalizou corretamente como "Estimativa" na tela.
*   **Financeiro e Validação:** O total (R$ 64,00) ultrapassou o orçamento (R$ 50,00). A interface bloqueou a aprovação e mostrou o valor faltante (R$ 14,00), conforme as regras de negócio.
*   **Horário da sessão:** Larissa conferiu a compatibilidade no cenário do Teatro Sesc Garagem. No registro da #68, com o mesmo cartaz e orçamento de R$ 50,00, a saída às 18h tinha chegada estimada às 18h18 para a sessão das 20h. [Evidência da #68](evidencia_issue_68.md#planejar-com-custos)
*   **Evidência Visual:** [Resultado no navegador](evidencias/issue-68/08-planejador-insuficiente.png)

## 2. Tratamento de Erros (Origem Ausente)
*   **Cenário:** Envio do cartaz sem preencher o campo "De onde vocês saem?".
*   **Resultado:** A interface exibiu o subtotal conhecido de R$ 40,00 para dois ingressos de R$ 20,00. A ida e a volta ficaram pendentes, e a tela pediu a origem para estimar o transporte e calcular o total.
*   **Evidência Visual:** [Interface com origem ausente](evidencias/issue-71/interface-origem-ausente.png)

## 3. Geolocalização
*   Implementado e testado o botão "Usar minha localização" no Perfil e no Planejamento. Preenche a região corretamente com fallback para preenchimento manual.

## 4. Testes do agente no terminal

O campo `tempo_estimado_min` representa o tempo de ida. O teste por carro registrou 18 minutos e R$ 19,11 de custo total. Os testes por ônibus registraram 19 minutos, com gratuidade no feriado e R$ 12,00 no dia útil para uma pessoa. Os três resultados retornaram `is_estimativa: True`. Os casos sem origem ou sem destino retornaram mensagens específicas. [Saída do terminal](evidencias/issue-71/transporte-terminal.png)

O diagrama e a stack já constam no [guia de arquitetura e execução](arquitetura-e-execucao.md), incluído no commit [`bbbb620`](https://github.com/aleesousa/BsBora/commit/bbbb620249c04febf2def27f3415d0407fd83c85).

## 5. Regressões de combustível e orçamento

Na revisão `3c9494f`, quatro casos de carro e moto, um caso de planejamento e detalhamento e um caso com ingressos falhavam por esperar os valores do fallback. As simulações fixam distância, tempo, consumo e preço do litro. O cenário de duas fases também fixa a data da viagem e o relógio do Planejador.

A referência padrão usa gasolina a 619 centavos/L, carro compacto a 13,2 km/L e moto a 35,0 km/L no ciclo urbano. Até 15 km de ida vale o consumo urbano. Acima de 15 km, a base do projeto usa 60% do valor urbano e 40% do rodoviário, resultando em 14,08 km/L para carro e 36,20 km/L para moto. Os valores são da tabela local, que usa o PBE Veicular e a ANP como referências gerais, sem identificar modelo, amostra ou semana de coleta para esses números. O fallback usa 650 centavos/L e consumos fixos de 10 km/L para carro e 30 km/L para moto. [Tabela local](../../dados/scraper/combustivel_pbev_df.py) · [PBE Veicular do Inmetro](https://www.gov.br/inmetro/pt-br/assuntos/avaliacao-da-conformidade/programa-brasileiro-de-etiquetagem/tabelas-de-eficiencia-energetica/veiculos-automotivos-pbe-veicular) · [Série histórica da ANP](https://www.gov.br/anp/pt-br/assuntos/precos-e-defesa-da-concorrencia/precos/precos-revenda-e-de-distribuicao-combustiveis/serie-historica-do-levantamento-de-precos)

Com 10 km e 20 minutos na ida simulada, são 20 km de ida e volta. Para cada veículo, o custo em centavos é `round((20 ÷ consumo em km/L) × preço em centavos/L)`. O Transporte multiplica o valor arredondado pelo número de veículos, com capacidade de cinco pessoas por carro ou duas por moto. O Financeiro recebe uma linha `ida_e_volta` com incidência `grupo` e quantidade 1. Num passeio gratuito, os valores do Transporte e do Financeiro são iguais.

| Meio e cálculo | Centavos antes de arredondar, por veículo | Grupo de 2 | Grupo de 6 |
| --- | ---: | ---: | ---: |
| Carro, padrão | 20 ÷ 13,2 × 619 ≈ 937,88 | 938 | 1.876 (2 carros) |
| Carro, fallback | 20 ÷ 10 × 650 = 1.300 | 1.300 | 2.600 (2 carros) |
| Moto, padrão | 20 ÷ 35 × 619 ≈ 353,71 | 354 | 1.062 (3 motos) |
| Moto, fallback | 20 ÷ 30 × 650 ≈ 433,33 | 433 | 1.299 (3 motos) |

No cenário da luderia, três ingressos de 2.500 centavos somam 7.500. Com 18 km de ida, o cálculo para um carro é `round(36 ÷ 14,08 × 619) = 1583` centavos. O Financeiro soma 9.083 centavos e registra 8.917 de saldo sobre o orçamento de 18.000.

| Fase e cenário | Orçamento | Total | Saldo | Faltante | Resultado |
| --- | ---: | ---: | ---: | ---: | --- |
| Planejar e detalhar com um carro, preço de 619 centavos/L | 938 | 938 | 0 | 0 | `aprovado` nas duas fases |
| Planejar com teto um centavo menor | 937 | 938 | −1 | 1 | `revisao_necessaria`, sem sugestão |
| Detalhar a opção aprovada após o preço subir para 620 centavos/L | 938 | 939 | −1 | 1 | `revisao_necessaria` na reavaliação, com bloqueio 409 |

### Comparação com a rota registrada

A captura da issue #71 mostra dois participantes de Taguatinga ao Plano Piloto, com **14,70 km e 18 minutos de ida** e **R$ 19,11 de ida e volta** no terminal. Os R$ 19,11 coincidem com `29,4 ÷ 10 × 650 = 1911` centavos. Reaplicando a distância e o tempo da captura, o cálculo padrão dá `round(29,4 ÷ 13,2 × 619) = 1379` centavos. O Transporte retornou **18 minutos de ida e R$ 13,79 de ida e volta**, R$ 5,32 abaixo do registro histórico. O Financeiro manteve **R$ 13,79** para o grupo no cenário sem ingressos. O tempo vem da rota de carro do OSRM registrada na captura e o custo é uma estimativa de combustível. [Saída do terminal](evidencias/issue-71/transporte-terminal.png) · [Documentação do OSRM](https://project-osrm.org/docs/v26.5.0/http)

```sh
.venv/bin/python -m pytest -q backend/tests/test_transport_integration.py \
  backend/tests/test_combustivel_pbev_df.py backend/tests/test_fluxo_multiagente_semana4.py
```
