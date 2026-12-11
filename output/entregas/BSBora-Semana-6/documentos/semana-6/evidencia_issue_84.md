# Issue #84 — Tempo de resposta de Planejar com custos

Em 3/12/2026, a mediana do clique à primeira opção com custo integral caiu de **41,39 s para 13,23 s** no cenário de R$ 80 e de **111,22 s para 14,60 s** no cenário de R$ 10, ambos sem cartaz e com limite de seis candidatos por rodada. As medianas ficaram 8,23 s e 9,60 s acima da meta de 5 s do RNF07. [Issue #84](https://github.com/aleesousa/BsBora/issues/84) · [RNF07](../semana-1/6-requisitos.md#requisitos-não-funcionais)

## Cenários e medição

Usei o Chrome 158 em modo headless a 1280 px, a API local e os agentes reais, com Supabase, Ollama (`qwen2.5:3b` e `embeddinggemma:300m`) e indexação automática desativada. A versão de referência foi `3c9494f`. A consulta sem cartaz reaproveitou o pedido registrado na #68, “Quero um passeio cultural no Plano Piloto, saindo às 18:00.”, para duas pessoas de Taguatinga, em 5/12/2026, de ônibus. Repeti a consulta com R$ 80 e com R$ 10. Também conferi o cartaz do Teatro Sesc Garagem, com os orçamentos originais de R$ 80 e R$ 50. Os três tempos manuais da #84 (90 s, 120 s e 130 s) vieram sem os parâmetros de cada tentativa. A comparação usa os pedidos reconstruíveis da #68. [Evidência da #68](evidencia_issue_68.md) · [Medições e logs por requisição](evidencias/issue-84/medicoes.json)

O navegador mediu do clique em **Buscar opções e avaliar custos** até aparecerem as avaliações com total calculado. O tempo inclui a rede local e a atualização da tela. Mediana e faixa usam as rodadas com custo integral. A proporção até 5 s usa todas as tentativas, incluindo falhas do serviço. O `request_id` liga cada resposta aos tempos dos agentes. O `execution_id` liga o planejamento à requisição posterior das justificativas. As séries usam os mesmos parâmetros e a mesma configuração por cenário, em rodadas feitas em horários diferentes. Houve variação nos serviços externos e no aquecimento dos modelos.

Essas medições antecedem a integração do PR #89. O Planejador passou a usar as coordenadas do catálogo na rota e só reaproveita uma estimativa entre destinos com os mesmos dados de transporte.

## Antes e depois com serviços reais

| Pedido sem cartaz | Versão | Custo integral | Mediana | Faixa | Até 5 s | Diferença para 5 s |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| R$ 80 | Antes, seis | 3/3 | 41,39 s | 39,25–79,73 s | 0/3 (0%) | +36,39 s |
| R$ 80 | Depois, seis | 3/3 | 13,23 s | 9,83–13,24 s | 0/3 (0%) | +8,23 s |
| R$ 10 | Antes, seis | 3/3 | 111,22 s | 74,49–120,44 s | 0/3 (0%) | +106,22 s |
| R$ 10 | Depois, seis | 3/3 | 14,60 s | 11,63–16,46 s | 0/3 (0%) | +9,60 s |

Com R$ 80, as duas versões aprovaram seis opções por tentativa e exibiram três. O ingresso de cada uma custava R$ 0 e o ônibus de ida e volta para duas pessoas custava R$ 24, com saldo de R$ 56. Com R$ 10, as duas versões tiveram zero aprovações. Cada opção com os custos completos somou R$ 24, com saldo de −R$ 14 e R$ 14 faltantes. A versão anterior avaliou 13 opções por tentativa e a nova avaliou 18.

No cenário de R$ 80, a mediana da soma dos tempos de Transporte passou de 22,99 s em seis consultas para 6,15 s em uma. A de RAG ficou em 4,90 s e a de Eventos em 1,63 s na versão nova. A resposta inicial fez zero chamadas de geração ao Ollama. As três justificativas apareceram de 4,98 s a 9,94 s depois dos custos (mediana de 6,43 s). A recuperação vetorial continuou usando o modelo de embeddings. No cenário de R$ 10, as três rodadas de busca da versão nova compartilharam a mesma estimativa de transporte. O Financeiro avaliou cada opção com o teto informado.

## Três e seis candidatos por rodada

A série com três candidatos e serviços reais terminou sem total em todas as tentativas por falhas de geocodificação. Para comparar os limites, repeti três rodadas por configuração alimentando o Transporte com os 14,7 km e 18 minutos observados na rota Taguatinga–Plano Piloto. O catálogo, o cálculo da tarifa e o Financeiro rodaram com a configuração real. Os tempos deste controle excluem geocodificação e consulta de rota.

| Pedido sem cartaz | Limite por rodada | Mediana | Faixa | Até 5 s | Avaliados por tentativa | Aprovados por tentativa | Aprovados exibidos |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| R$ 80 | 3 | 6,58 s | 4,51–9,45 s | 1/3 (33%) | 3 | 3 | 3 |
| R$ 80 | 6 | 4,96 s | 4,28–6,48 s | 2/3 (67%) | 6 | 6 | 3 |
| R$ 10 | 3 | 7,82 s | 7,46–8,18 s | 0/3 (0%) | 9 | 0 | 0 |
| R$ 10 | 6 | 7,75 s | 7,41–7,77 s | 0/3 (0%) | 18 | 0 | 0 |

As duas configurações fizeram uma estimativa por pedido no controle. Mantive o padrão de seis candidatos por rodada, que encontrou mais opções aprovadas no cenário de R$ 80 e exibiu as mesmas três. As faixas se sobrepõem e a amostra é pequena para atribuir uma diferença de tempo ao limite de candidatos.

## Controle com cartaz

Na série com serviços reais, o teste de R$ 80 retornou custo completo em 1/4 tentativas antes (10,36 s) e em 2/4 depois (mediana de 9,70 s, faixa de 8,23 a 11,16 s). Com R$ 50, houve custo completo em 1/4 antes (9,28 s) e 0/4 depois. Nenhuma das tentativas ficou em até 5 s. Nos demais pedidos o Transporte registrou falha de geocodificação. Para repetir a conferência dos valores, usei os dados da mesma rota no controle abaixo e mantive OCR, conciliação, cálculo de transporte e avaliação financeira.

| Orçamento | Ingressos | Transporte do grupo | Total | Saldo | Aprovados antes/depois |
| --- | ---: | ---: | ---: | ---: | ---: |
| R$ 80 | R$ 40 | R$ 24 | R$ 64 | R$ 16 | 1/1 |
| R$ 50 | R$ 40 | R$ 24 | R$ 64 | −R$ 14 | 0/0 |

Foi uma tentativa por versão e orçamento. Com R$ 80, o custo apareceu em 4,30 s antes e 4,26 s depois. Com R$ 50, apareceu em 4,69 s antes e 4,21 s depois, com aviso de R$ 14 faltantes. Cada medição é também a mediana e os limites da faixa da sua amostra. As quatro ficaram em até 5 s no controle (1/1 por combinação).

## Verificações

- No controle com largura de celular (390 px), os custos foram exibidos com foco no título dos resultados, sem rolagem horizontal. A atualização posterior aplicou as justificativas às mesmas opções.
- Passaram 173 testes do Planejador e 103 testes da interface web. A suíte completa de backend teve 989 testes aprovados e nove falhas, todas reproduzidas na revisão anterior. As falhas envolvem cálculos de combustível, coordenadas do catálogo e o catálogo local do agente de lojas.
