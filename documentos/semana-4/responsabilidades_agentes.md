# Semana 4 — Arquitetura do Sistema Multiagentes

## 1. Descrição das Responsabilidades dos Agentes

O sistema é composto por **4 Agentes principais**. A arquitetura segue o princípio de responsabilidade única (SRP), onde o **Agente Planejador** atua como o **Orquestrador** do sistema, coordenando o trabalho dos demais agentes especializados.

| Agente | Responsabilidade Principal | Entradas | Saídas |
| :--- | :--- | :--- | :--- |
| **Agente Planejador (Orquestrador)** (Isabela) | Receber a requisição do usuário, distribuir as tarefas para os especialistas, consolidar as respostas, validar o roteiro final e ordenar cronologicamente os passeios nos dias/turnos disponíveis. | Pergunta do usuário, Perfil (contexto), dias livres. | Resposta final formatada, JSON de evidências e Roteiro/Itinerário final (dia, turno, passeio). |
| **Agente de Eventos** (Research) (Breno) | Consultar o catálogo de passeios e sessões de cinema no Supabase (incluindo multiplexes comerciais e o Cine Drive-in oficial via `cinedrivein.com`), integrar dados climáticos em alta resolução (Open-Meteo nas 37 RAs), aplicar filtros de restrição (crianças, acessibilidade, ambiente e orçamento) e retornar os candidatos com suas fontes. | Filtros de perfil (ex: "família", "Plano Piloto"), data, orçamento máximo e exclusões. | Lista de objetos JSON padronizados com os candidatos recuperados e avaliações meteorológicas. |
| **Agente de Transporte** (Larissa) | Calcular o custo e o tempo de deslocamento (ida e volta) para cada passeio candidato, aplicando regras determinísticas (RFs 27-37). | Localização (Origem/Destino), Meio de transporte, Nº de pessoas, Data. | Custo de transporte (R$) e tempo estimado (min). |
| **Agente Financeiro** (Alexandre) | Somar os custos (transporte + ingressos + alimentação), validar se o total respeita o orçamento do usuário e emitir alertas de estouro de teto. | Custo do Transporte, Preço do Ingresso, Custo de Alimentação, Orçamento. | Status de Viabilidade (Aprovado/Reprovado) e Custo Detalhado. |

## 2. Decisão Pendente: Agente de Clima vs. API

A integração das condições climáticas na recomendação dos passeios está registrada como uma **decisão em aberto, baseada em testes empíricos**.

*   **Hipótese A (API):** O Agente de Eventos ou o Planejador consultam uma API externa (ex: OpenWeather) de forma direta como uma ferramenta auxiliar.
*   **Hipótese B (Agente Dedicado):** Cria-se um 5º agente (Agente de Clima) com responsabilidade própria para checar o clima, avaliar riscos de chuva e sugerir substituições proativamente.
*   **Critério de Decisão:** A equipe realizará testes de viabilidade técnica e de latência. Se a API integrada aos agentes existentes entregar a informação com qualidade e baixo tempo de resposta, o 5º agente será descartado para não inflar o escopo. Caso a API se mostre limitada, o Agente de Clima será implementado.

## 3. Fluxo de Interação e Colaboração

O fluxo foi desenhado para ocorrer de forma **sequencial com dependência de dados**. A comunicação entre os agentes ocorre via troca de objetos JSON no backend (FastAPI). O Agente Planejador atua como o maestro, chamando os demais especialistas.

1.  **Recepção:** O usuário envia uma pergunta ou preenche o perfil. O **Agente Planejador (Orquestrador)** recebe o input.
2.  **Descoberta:** O Planejador aciona o **Agente de Eventos**. Este busca no banco vetorial (pgvector) os passeios que combinam com o perfil.
3.  **Avaliação Climática (Em teste):** A verificação do clima ocorre durante o fluxo (seja via chamada de API pelo Agente de Eventos ou acionamento de um Agente de Clima dedicado, conforme a decisão pendente).
4.  **Cálculo Logístico:** Com os passeios em mãos, o Planejador envia os endereços para o **Agente de Transporte**, que calcula quanto vai custar e quanto tempo vai levar para chegar em cada um.
5.  **Validação Financeira:** O Planejador pega os custos de transporte e os preços de entrada e envia para o **Agente Financeiro**. Este verifica se a soma de tudo cabe no bolso do usuário. Se estourar o orçamento, o Financeiro devolve um erro e o Planejador pede novas opções ao Agente de Eventos.
6.  **Montagem da Agenda (Planejamento):** Estando tudo aprovado no orçamento, o **Agente Planejador** pega a lista final e os dias livres do usuário e encaixa os passeios nos turnos corretos.
7.  **Entrega:** O Agente Planejador formata a resposta final (com as fontes, avisos de estimativa e o itinerário) e devolve ao Frontend.
