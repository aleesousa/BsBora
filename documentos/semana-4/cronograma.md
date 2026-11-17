# Cronograma — Semana 4

[← Semana 4](README.md) · [Decisão de arquitetura](decisao-multiagentes.md)

**Entrega:** sexta-feira, 20/11/2026. **Disponibilidade:** terça e quinta, 8h–12h e 14h–18h; sexta, 14h–18h. Horários de Brasília (America/Sao_Paulo).

São **20 horas por integrante**: 8h na terça, 8h na quinta e 4h na sexta. Terça e quinta têm pausa das **12h às 14h**. Não há atividades previstas na quarta-feira nem na sexta de manhã.

Este cronograma registra metas de trabalho; os resultados precisam ser comprovados pelas implementações e execuções.

## Terça-feira — 17/11/2026

**Meta:** primeira colaboração entre Orquestrador e Eventos funcionando no chat, com contratos e registros definidos.

| Horário | Atividade | Entrega verificável |
| --- | --- | --- |
| 8h–10h | Alinhar responsabilidades dos quatro agentes, contratos JSON, informações compartilhadas e cenário de demonstração. Distribuir as frentes entre os integrantes. | Contratos definidos, fluxo acordado e responsáveis registrados pela equipe. |
| 10h–12h | Preparar a estrutura dos agentes e separar a recuperação de catálogo como ferramenta de Eventos, reaproveitando o backend. Definir o registro das interações. | Estrutura inicial, ferramenta de busca e formato dos registros disponíveis. |
| 12h–14h | **Pausa.** | — |
| 14h–16h | Integrar Orquestrador e Eventos ao chat existente, com instruções especializadas e respostas validadas. | Pedido encaminhado a Eventos e candidatos devolvidos ao Orquestrador. |
| 16h–18h | Executar o primeiro fluxo; verificar fontes, informações ausentes e compatibilidade com o chat. Preparar os contratos e funções de cálculo para Transporte e Financeiro e atualizar a documentação. | Execução registrada, lista de ajustes e base preparada para os dois agentes restantes. |

**Condição para encerrar o dia:** um pedido no chat aciona Eventos, recupera candidatos do catálogo e retorna ao Orquestrador, com entradas e saídas registradas. Pendências ficam identificadas para o primeiro bloco de quinta.

## Quinta-feira — 19/11/2026

**Meta:** fluxo dos quatro agentes, revisão por orçamento e consulta de clima integrados, com evidências iniciais.

| Horário | Atividade | Entrega verificável |
| --- | --- | --- |
| 8h–10h | Resolver bloqueios de terça e integrar Transporte, distinguindo dados de fontes, hipóteses e simulações. Implementar ou conferir as funções determinísticas de custo. | Alternativas de deslocamento com custo do grupo e duração estimada, ou ausência de dados explícita. |
| 10h–12h | Integrar Financeiro, cálculos em centavos e retorno de revisão ao Orquestrador. Conferir recálculo após mudança de destino. | Fluxo dos quatro agentes com identificação de excesso de orçamento e uma rodada de revisão. |
| 12h–14h | **Pausa.** | — |
| 14h–16h | Integrar a API de clima como ferramenta de Eventos. Registrar o provedor escolhido, cobertura e tratamento de falhas e datas sem previsão. | Consulta documentada, uso da previsão na avaliação dos candidatos e indisponibilidade tratada. |
| 16h–18h | Executar e registrar casos de orçamento suficiente, revisão por excesso e dados indisponíveis. Corrigir falhas e atualizar diagrama, instruções e roteiro da demonstração. | Evidências iniciais, verificações dos cálculos e primeira versão da documentação de execução. |

**Condição para encerrar o dia:** fluxo completo executado e revisão entre agentes demonstrada. Integrações não concluídas devem constar como pendências; dados simulados não comprovam integração com uma API real.

## Sexta-feira — 20/11/2026

**Horário único:** 14h–18h. **Meta:** verificar a demonstração e concluir o pacote de entrega.

| Horário | Atividade | Entrega verificável |
| --- | --- | --- |
| 14h–15h | Conferir os casos principais e corrigir falhas que impeçam a demonstração. Validar orçamento, datas, conflitos e identificação de estimativas. | Fluxo pronto para demonstração e limitações atualizadas. |
| 15h–16h | Executar a demonstração completa e preservar entradas, saídas, revisões, fontes e tempos dos agentes. | Registro completo do fluxo e material para apresentação. |
| 16h–17h | Finalizar diagrama, responsabilidades, instruções de execução e relato dos resultados. Conferir que os arquivos e registros sustentam as afirmações. | Documentação revisada e evidências vinculadas. |
| 17h–18h | Reunir a equipe para revisar o pacote, conferir acesso aos arquivos e enviar à pasta da equipe no Teams, canal `4_Second Challenge`. | Artefatos enviados e envio conferido pela equipe até 18h. |

## Ordem de dependência

Contratos e responsabilidades → Orquestrador + Eventos → Transporte + Financeiro → revisão da proposta → clima e tratamento de indisponibilidade → demonstração e documentação → envio pela equipe.

A documentação deve avançar junto com a implementação. O sucesso da entrega depende das interações observáveis e da qualidade dos resultados, não apenas da existência de quatro arquivos com nomes de agentes.
