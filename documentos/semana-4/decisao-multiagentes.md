# Decisão — Quatro agentes e clima como ferramenta

[← Semana 4](README.md) · [Cronograma de implementação](cronograma.md)

**Data:** 17/11/2026. **Situação:** decisão de planejamento registrada; implementação e validação pendentes.

## Contexto e escolha

A atividade exige pelo menos dois agentes especializados, documentação da arquitetura e demonstração de colaboração. Para o BSBora, a equipe definiu quatro agentes: **Orquestrador, Eventos, Transporte e Financeiro**.

A previsão do tempo será obtida por uma API utilizada pelo agente de Eventos. Não haverá um agente exclusivo de clima nesta etapa. A organização do roteiro na agenda ficará com o Orquestrador, apoiado por verificações de datas e conflitos implementadas em código.

Esta decisão substitui, para a Semana 4, o planejamento anterior de cinco especialistas mais um agente principal. A escolha do provedor de clima e das fontes de transporte ainda deve ser registrada durante a implementação.

## Responsabilidades e troca de informações

| Agente | Recebe | Responsabilidade e ferramentas | Devolve |
| --- | --- | --- | --- |
| Orquestrador | Pedido, histórico relevante, preferências, participantes, origem, datas e orçamento disponível. | Interpretar o pedido, solicitar informações ausentes, delegar tarefas, organizar o roteiro, pedir revisões e consolidar a resposta. Utiliza verificações de datas e conflitos. | Tarefas para os especialistas e roteiro consolidado com justificativas e limitações. |
| Eventos | Preferências, datas e restrições, incluindo pedidos de substituição. | Recuperar passeios e eventos no catálogo por RAG; avaliar compatibilidade com o público e condições climáticas usando a API de clima. | Candidatos identificados pelo código do catálogo, preços, horários, fontes, condições conhecidas e informações ausentes. |
| Transporte | Origem, candidatos com seus destinos e horários, participantes e meios de transporte. | Comparar alternativas de deslocamento com base nas fontes disponíveis e ferramentas de estimativa. | Custo de ida e volta para o grupo, duração estimada, meio de transporte, fontes, hipóteses e dados indisponíveis. |
| Financeiro | Entradas, transporte, participantes e saldo disponível. | Usar cálculos determinísticos para avaliar o orçamento, identificar excessos e orientar a revisão das escolhas. | Total, saldo, situação da proposta e ajustes necessários. |

Os agentes podem compartilhar o mesmo modelo no Ollama. Cada um terá instruções próprias, ferramentas permitidas, objetivo delimitado e contrato de resposta validado. Separar funções ou arquivos sem decisões e interações especializadas não basta para demonstrar colaboração entre agentes.

## Arquitetura proposta

```mermaid
flowchart TD
    U[Usuário / Chat] --> O[Orquestrador]
    O -->|Preferências e restrições| E[Eventos]
    E <--> R[Catálogo / RAG]
    E <--> C[API de clima]
    E -->|Passeios candidatos| O
    O -->|Origem e destinos| T[Transporte]
    T <--> M[Fontes e ferramentas de estimativa]
    T -->|Custos e duração| O
    O -->|Proposta e orçamento| F[Financeiro]
    F <--> V[Cálculos em centavos e limites]
    F -->|Avaliação e ajustes necessários| O
    O -->|Pedido de substituição| E
    O -->|Novo destino para recalcular| T
    O <--> A[Validação de datas e conflitos]
    O -->|Roteiro e limitações| U
```

## Fluxo de colaboração

1. O Orquestrador interpreta o pedido e verifica se existem informações suficientes para a tarefa. Consultas informativas não precisam exigir todos os dados de um roteiro.
2. Eventos recupera candidatos do catálogo, avalia as preferências e consulta o clima quando houver localização e data compatíveis com a cobertura da API.
3. O Orquestrador encaminha os destinos ao Transporte, que devolve alternativas de deslocamento com estimativas identificadas.
4. O Orquestrador envia a proposta ao Financeiro. Funções em Python calculam os valores em centavos; o agente avalia os resultados e indica restrições.
5. Quando houver excesso de orçamento ou outra incompatibilidade, o Orquestrador pede uma alternativa a Eventos ou uma revisão a Transporte. Uma mudança de destino exige recalcular o deslocamento e reavaliar o orçamento.
6. Na primeira versão, permitir uma rodada de revisão. Persistindo a incompatibilidade, explicar o problema e solicitar ao usuário uma mudança nas restrições.
7. O Orquestrador consolida os resultados após as validações de orçamento, datas e conflitos, preservando fontes, hipóteses e informações ausentes.

As mensagens entre agentes devem usar JSON validado, com identificação da execução, agente de origem, destinatário, tarefa, resultado e situação (`ok`, `revisao_necessaria`, `dados_insuficientes` ou `erro`). Custos devem explicitar se são por pessoa ou pelo grupo e usar valores em centavos; dados desconhecidos devem permanecer ausentes ou `null`, sem virar zero.

## Reaproveitamento do backend

- [assistant.py](../../backend/assistant.py): conversa atual com o modelo, cálculo de entradas e validação do roteiro; extrair responsabilidades gradualmente.
- [retrieval.py](../../backend/retrieval.py): recuperação que servirá de ferramenta para Eventos.
- [contracts.py](../../backend/contracts.py): contratos existentes de pedido, contexto e resposta; definir os contratos entre agentes antes de integrar as etapas.
- [planning.py](../../backend/planning.py): interpretação da intenção de agendamento e apoio à organização do roteiro.
- [main.py](../../backend/main.py): manter a integração pelo chat existente, preservando o contrato com a interface ou documentando alterações necessárias.

## Clima, estimativas e informação ausente

A API de clima fornece dados; o agente de Eventos interpreta sua relevância para os candidatos. Registrar localização, data/período da previsão, fonte e momento da consulta. Não usar condições atuais como previsão para outra data.

Se a consulta falhar ou a data estiver fora da cobertura, informar previsão indisponível e manter a incerteza na recomendação. Dados simulados devem estar identificados na execução e na documentação.

Custos e tempos de transporte devem indicar fontes ou hipóteses de simulação. Sem dados suficientes, informar estimativa indisponível. Não declarar custo completo validado quando faltar transporte ou outro custo necessário. Preços e cálculos não devem ser inventados pelo modelo.

## Demonstração proposta

**Pedido:** “Quero sair no sábado, 21 de novembro, à tarde, com mais uma pessoa, partindo de Taguatinga. Temos R$ 100 no total e preferimos atividades culturais.”

O roteiro abaixo é ilustrativo, com valores fictícios; não constitui uma execução realizada nem descreve preços ou previsão reais.

| Etapa | Interação esperada |
| --- | --- |
| Seleção | Eventos devolve um passeio com entradas de R$ 70 para o grupo, com fontes e dados disponíveis. |
| Deslocamento | Transporte estima R$ 40 de ida e volta para o grupo. |
| Avaliação | Financeiro identifica R$ 110 no total e excesso de R$ 10. |
| Revisão | Orquestrador solicita alternativa mais barata; Eventos busca uma opção gratuita e considera a previsão disponível. |
| Recálculo | Transporte recalcula para o novo destino; Financeiro confere o novo total. |
| Resposta | Orquestrador apresenta a opção viável ou informa por que nenhuma atende às restrições. |

Na execução real, usar candidatos efetivamente recuperados e registrar todos os resultados, inclusive se não houver alternativa viável. Um cenário controlado pode garantir o caso de revisão, desde que esteja identificado como simulação.

Guardar tarefas, respostas estruturadas, ferramentas consultadas, fontes, revisões, falhas e duração por agente, associados ao mesmo identificador de execução. Esses registros devem mostrar a colaboração observável, sem exigir exposição do raciocínio interno do modelo.

## Critérios de conclusão

- Os quatro agentes participam de um fluxo completo, com responsabilidades verificáveis.
- Uma revisão mostra como a avaliação de um agente altera a proposta dos demais.
- Totais e saldo conferem com as funções de cálculo e as hipóteses registradas.
- Datas, horários e conflitos são verificados; funcionamento ou deslocamento não confirmado permanece identificado.
- Ausência de dados, falhas de API e simulações ficam visíveis.
- A documentação permite executar o fluxo e relacionar a resposta final aos registros dos agentes.
