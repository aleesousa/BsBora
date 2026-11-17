# Semana 4 — Arquitetura do Sistema Multiagentes

## 1. Descrição das Responsabilidades dos Agentes

O sistema é composto por **4 Agentes** no total. A arquitetura segue o princípio de responsabilidade única (SRP), onde o **Agente Planejador** atua como o **Orquestrador** do sistema, coordenando o trabalho dos demais agentes especializados.

| Agente | Responsabilidade Principal | Entradas | Saídas |
| :--- | :--- | :--- | :--- |
| **Agente Planejador (Orquestrador)** (Isabela) | Receber a requisição do usuário, distribuir as tarefas para os especialistas, consolidar as respostas, validar o roteiro final e ordenar cronologicamente os passeios nos dias/turnos disponíveis. | Pergunta do usuário, Perfil (contexto), dias livres. | Resposta final formatada, JSON de evidências e Roteiro/Itinerário final (dia, turno, passeio). |
| **Agente de Eventos** (Research) (Breno) | Consultar o catálogo no Supabase (RAG), aplicar filtros de restrição (público-alvo, acessibilidade, região) e retornar os passeios candidatos com suas fontes. Consultar API de Clima como ferramenta auxiliar. | Filtros de perfil (ex: "família", "Lago Sul"). | Lista de objetos JSON com os passeios recuperados e dados climáticos. |
| **Agente de Transporte** (Larissa) | Calcular o custo e o tempo de deslocamento (ida e volta) para cada passeio candidato, aplicando regras determinísticas (RFs 27-37). | Localização (Origem/Destino), Meio de transporte, Nº de pessoas, Data. | Custo de transporte (R$) e tempo estimado (min). |
| **Agente Financeiro** (Alexandre) | Somar os custos (transporte + ingressos + alimentação), validar se o total respeita o orçamento do usuário e emitir alertas de estouro de teto. | Custo do Transporte, Preço do Ingresso, Custo de Alimentação, Orçamento. | Status de Viabilidade (Aprovado/Reprovado) e Custo Detalhado. |

## 2. Fluxo de Interação e Colaboração

O fluxo foi desenhado para ocorrer de forma **sequencial com dependência de dados**. A comunicação entre os agentes ocorre via troca de objetos JSON no backend (FastAPI). O Agente Planejador atua como o maestro, chamando os demais especialistas.

1.  **Recepção:** O usuário envia uma pergunta ou preenche o perfil. O **Agente Planejador (Orquestrador)** recebe o input.
2.  **Descoberta:** O Planejador aciona o **Agente de Eventos**. Este busca no banco vetorial (pgvector) os passeios que combinam com o perfil e verifica as condições climáticas na API.
3.  **Cálculo Logístico:** Com os passeios em mãos, o Planejador envia os endereços para o **Agente de Transporte**, que calcula quanto vai custar e quanto tempo vai levar para chegar em cada um.
4.  **Validação Financeira:** O Planejador pega os custos de transporte e os preços de entrada e envia para o **Agente Financeiro**. Este verifica se a soma de tudo cabe no bolso do usuário. Se estourar o orçamento, o Financeiro devolve um erro e o Planejador pede novas opções ao Agente de Eventos.
5.  **Montagem da Agenda (Planejamento):** Estando tudo aprovado no orçamento, o próprio **Agente Planejador** pega a lista final e os dias livres do usuário e encaixa os passeios nos turnos corretos (ex: Museu na tarde de sábado, Parque na manhã de domingo).
6.  **Entrega:** O Agente Planejador formata a resposta final (com as fontes, avisos de estimativa e o itinerário) e devolve ao Frontend.
