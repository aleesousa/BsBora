# Semana 4 — Arquitetura do Sistema Multiagentes

## 1. Descrição das Responsabilidades dos Agentes

O fluxo **Planejar com custos** combina três agentes LLM e o cálculo de Transporte.
O Planejador coordena as etapas. Cada agente LLM tem instruções e contrato próprios
e pode usar o mesmo modelo local do Ollama.

| Agente | Responsabilidade Principal | Entradas | Saídas |
| :--- | :--- | :--- | :--- |
| **Agente Planejador (LLM)** (Isabela) | Coordenar as etapas e consolidar as respostas. | Pedido, evidências de Eventos e aprovação financeira. | Até três sugestões aprovadas e roteiro da opção escolhida. |
| **Agente de Eventos (LLM)** (Breno) | Selecionar e ordenar candidatos recuperados do catálogo filtrado. | Pedido, candidatos, data, clima e orientação financeira na revisão. | Códigos selecionados, evidências e fonte de cada candidato. |
| **Agente de Transporte** (Larissa) | Calcular o custo e o tempo de deslocamento (ida e volta) para cada passeio candidato, aplicando regras determinísticas (RFs 27-37). | Localização (Origem/Destino), Meio de transporte, Nº de pessoas, Data. | Custo de transporte (R$) e tempo estimado (min). |
| **Agente Financeiro (LLM e cálculo em código)** (Alexandre) | Calcular em centavos, verificar orçamento e orientar a próxima decisão. | Avaliações com custos, teto, grupo e pendências. | Status calculado e prioridade validada para revisão ou destaque entre aprovados. |

## 2. Clima como ferramenta auxiliar

Na implementação atual, `backend/agents/weather.py` consulta a Open-Meteo como
ferramenta. O Planejador consulta clima e ranking RAG em paralelo, e passa o
contexto ao agente de Eventos. A consulta direta de Eventos pode chamar clima
quando `checar_clima` estiver habilitado.

O [pacote de entrega](Entrega/README.md) registra o diagrama, as limitações de
clima e transporte e a demonstração reproduzível com suas simulações identificadas.

## 3. Fluxo de Interação e Colaboração

O fluxo combina **etapas dependentes e chamadas paralelas**. Os agentes são módulos
Python no mesmo processo e trocam modelos Pydantic; os endpoints FastAPI recebem
e devolvem JSON. A seleção de Eventos vem após as consultas de RAG e clima.
Transporte e cálculo financeiro são executados por candidato.

1.  **Recepção:** O usuário envia uma pergunta ou preenche o perfil. O **Agente Planejador (Orquestrador)** recebe o input.
2.  **Recuperação e clima:** O Planejador consulta o ranking RAG e a Open-Meteo em paralelo.
3.  **Seleção:** O **Agente de Eventos** usa o pedido e o clima para selecionar códigos do catálogo filtrado e indicar as evidências.
4.  **Cálculo Logístico:** Com os passeios em mãos, o Planejador envia os endereços para o **Agente de Transporte**, que calcula quanto vai custar e quanto tempo vai levar para chegar em cada um.
5.  **Validação Financeira:** O cálculo retorna `aprovado`, `revisao_necessaria` ou `dados_insuficientes`. Havendo reprovação e menos de três aprovados, a LLM financeira indica onde priorizar a redução. O Planejador devolve essa orientação a Eventos e reavalia alternativas por até duas rodadas com o mesmo teto e grupo.
6.  **Detalhamento:** O usuário escolhe uma sugestão aprovada. O Planejador recalcula transporte e finanças antes de montar o roteiro do dia e valida o plano B separadamente. Se a opção perder aprovação, retorna HTTP 409. O roteiro dessa área não é salvo automaticamente na agenda mensal.
7.  **Entrega:** O Agente Planejador formata a resposta final (com as fontes, avisos de estimativa e o itinerário) e devolve ao Frontend.
