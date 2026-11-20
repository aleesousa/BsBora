# Semana 4 — Primeiro sistema multiagentes

**Próximos ajustes:** [melhorias para a entrega até 20/11/2026](Entrega/melhorias-para-entrega.md),
com prioridades, responsáveis propostos e critérios de aceite para a evolução dos
agentes LLM, a demonstração e os artefatos.

**Entrega atualizada em 20/11/2026.** A execução com catálogo real validou a
colaboração dos três agentes LLM e aprovou três sessões de cinema após duas
rodadas de revisão. Passaram 201 testes dirigidos ao fluxo e 88 testes web.
[README da entrega](Entrega/README.md) · [Diagrama](Entrega/arquitetura.svg) ·
[Evidência da API](Entrega/evidencia-catalogo-real.json) ·
[Pacote ZIP](../../output/entregas/BSBora-Semana-4.zip)

← README do projeto · Decisão de arquitetura · Cronograma

**Objetivo:** Implementar e demonstrar a colaboração entre os agentes no planejamento de passeios do BSBora.

**Nota de Alinhamento Arquitetural:** Este documento substitui o planejamento anterior para corrigir o cronograma (considerando o feriado de sexta-feira) e registrar as decisões colegiadas da equipe sobre a arquitetura dos agentes e o uso da API de Clima.

## 1. Definição dos Agentes e Responsabilidades
A equipe definiu a seguinte arquitetura (4 Agentes):
1.  **Agente Planejador (Orquestrador):** Recebe o input, coordena os outros agentes e monta o roteiro final.
2.  **Agente de Eventos:** Busca os passeios no Supabase (RAG) e consulta a API de Clima (como ferramenta auxiliar).
3.  **Agente de Transporte (Larissa):** Calcula o custo e tempo de deslocamento.
4.  **Agente Financeiro:** Soma os custos e valida o orçamento.

## 2. Cronograma e Prazos (Ajustado)
**Prazo Final de Entrega:** Quinta-feira, 19/11/2026 (às 18h).
*Sexta-feira (20/11) é feriado e não haverá atividades ou aula.*

**Terça-feira — 17/11/2026 (8h às 18h)**
*   **Manhã (8h–12h):** Alinhamento de arquitetura e contratos de API (JSONs de comunicação entre agentes). Divisão de código (branches). Implementação do esqueleto do Orquestrador e do Agente de Eventos.
*   **Tarde (14h–18h):** Implementação do Agente de Transporte e do Agente Financeiro. Integração inicial e testes unitários (lógica determinística).

**Quinta-feira — 19/11/2026 (8h às 18h)**
*   **Manhã (8h–12h):** Integração final dos 4 agentes (Orquestrador chamando os demais). Testes do fluxo completo com a API de Clima.
*   **Tarde (14h–18h):** Gravação/registro da demonstração do fluxo completo. Finalização dos diagramas, documentação das evidências e upload no Teams (canal 4_Second Challenge). 

O [plano de melhoras para quinta-feira](melhoras/README.md) detalha as correções de cada agente e da ferramenta de clima, as prioridades, a ordem de execução, as dependências e os critérios de validação até as 18h. As configurações locais já concluídas estão separadas das correções ainda planejadas.

## 3. Entregáveis e Documentações Técnicas
*   Implementação dos quatro agentes e instruções para executar o fluxo.
*   Diagrama da arquitetura, responsabilidades e descrição da colaboração (Larissa).
*   Demonstração de um fluxo completo (gravação de tela ou logs) com registros de entradas e decisões.
*   Caso de revisão por orçamento (evidenciando como o Agente Financeiro barra um passeio caro e o Planejador propõe um alternativo).
*   [Integração Meteorológica Open-Meteo e 37 Regiões Administrativas](integracao-clima-open-meteo.md)
