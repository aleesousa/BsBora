# Semana 4 — Primeiro sistema multiagentes

[← README do projeto](../../README.md) · [Decisão de arquitetura](decisao-multiagentes.md) · [Cronograma](cronograma.md)

**Objetivo:** implementar e demonstrar a colaboração entre quatro agentes no planejamento de passeios do BSBora: Orquestrador, Eventos, Transporte e Financeiro.

**Decisão registrada em:** 17/11/2026. Os documentos desta pasta definem o planejamento; a implementação, as execuções e suas evidências ainda serão produzidas.

## Dias e horários

Horários de Brasília (America/Sao_Paulo).

| Dia | Manhã | Pausa | Tarde | Horas de trabalho |
| --- | --- | --- | --- | --- |
| Terça-feira — 17/11/2026 | 8h–12h | 12h–14h | 14h–18h | 8h |
| Quinta-feira — 19/11/2026 | 8h–12h | 12h–14h | 14h–18h | 8h |
| Sexta-feira — 20/11/2026 | Sem atividade prevista | — | 14h–18h | 4h |

**Total: 20 horas por integrante.** Não há atividades previstas para quarta-feira. A distribuição dos blocos e os resultados esperados estão no [cronograma](cronograma.md).

## Escopo da decisão

- Quatro agentes com responsabilidades, instruções e respostas estruturadas próprias.
- Clima consultado por API como ferramenta do agente de Eventos.
- Organização de datas e horários sob responsabilidade do Orquestrador, com validação por código.
- Cálculos financeiros em centavos e verificações de orçamento por código, utilizados pelo agente Financeiro.
- Construção incremental, começando pela colaboração entre Orquestrador e Eventos e chegando ao fluxo dos quatro agentes.
- Registro das interações, revisões, fontes e tempos para sustentar a demonstração.

## Entrega de sexta-feira — 20/11/2026 (feriado)

Finalizar até quinta- feira. Sexta-feira não haverá aula, preparar e enviar os artefatos para a **pasta da equipe no Teams, no canal `4_Second Challenge`**. O envio será feito pela equipe.

- Implementação dos quatro agentes e instruções para executar o fluxo.
- Diagrama da arquitetura, responsabilidades e descrição da colaboração.
- Demonstração de um fluxo completo com registros das entradas, saídas e decisões dos agentes.
- Caso de revisão por orçamento, evidenciando como um resultado modifica a proposta inicial.
- Identificação de fontes, estimativas, dados simulados, falhas e limitações observadas.

O [documento de decisão](decisao-multiagentes.md) contém o diagrama e o roteiro proposto para a demonstração. Evidências e resultados efetivamente obtidos deverão ser vinculados aqui após a execução.
