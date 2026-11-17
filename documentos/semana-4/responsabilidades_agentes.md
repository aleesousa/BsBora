# Semana 4 — Arquitetura do Sistema Multiagentes

## 1. Descrição das Responsabilidades dos Agentes

O sistema é composto por um **Agente Orquestrador** e **4 Agentes Especializados**. A arquitetura segue o princípio de responsabilidade única (SRP), onde cada agente resolve um domínio específico do problema.

| Agente | Responsabilidade Principal | Entradas | Saídas |
| :--- | :--- | :--- | :--- |
| **Orquestrador** (Agente Principal) | Receber a requisição do usuário, distribuir as tarefas para os especialistas, consolidar as respostas e validar o roteiro final antes de enviar ao Frontend. | Pergunta do usuário, Perfil (contexto). | Resposta final formatada e JSON de evidências. |
| **Agente de Eventos** (Research) | Consultar o catálogo no Supabase (RAG), aplicar filtros de restrição (público-alvo, acessibilidade, região) e retornar os passeios candidatos com suas fontes. | Filtros de perfil (ex: "família", "Lago Sul"). | Lista de objetos JSON com os passeios recuperados. |
| **Agente de Transporte** (Larissa) | Calcular o custo e o tempo de deslocamento (ida e volta) para cada passeio candidato, aplicando regras determinísticas (RFs 27-37). | Localização (Origem/Destino), Meio de transporte, Nº de pessoas, Data. | Custo de transporte (R$) e tempo estimado (min). |
| **Agente Financeiro** | Somar os custos (transporte + ingressos + alimentação), validar se o total respeita o orçamento do usuário e emitir alertas de estouro de teto. | Custo do Transporte, Preço do Ingresso, Custo de Alimentação, Orçamento. | Status de Viabilidade (Aprovado/Reprovado) e Custo Detalhado. |
| **Agente Planejador** | Ordenar cronologicamente os passeios aprovados, alocando-os nos dias e turnos disponíveis do usuário, resolvendo conflitos de tempo. | Lista de passeios aprovados, Agenda do usuário. | Roteiro/Itinerário final (dia, turno, passeio). |

## 2. Fluxo de Interação e Colaboração

O fluxo foi desenhado para ocorrer de forma **sequencial com dependência de dados**. A comunicação entre os agentes ocorre via troca de objetos JSON no backend (FastAPI).

1.  **Recepção:** O usuário envia uma pergunta ou preenche o perfil. O **Orquestrador** recebe o input.
2.  **Descoberta:** O Orquestrador aciona o **Agente de Eventos**. Este busca no banco vetorial (pgvector) os passeios que combinam com o perfil.
3.  **Cálculo Logístico:** Com os passeios em mãos, o Orquestrador envia os endereços para o **Agente de Transporte**, que calcula quanto vai custar e quanto tempo vai levar para chegar em cada um.
4.  **Validação Financeira:** O Orquestrador pega os custos de transporte e os preços de entrada e envia para o **Agente Financeiro**. Este verifica se a soma de tudo cabe no bolso do usuário. Se estourar o orçamento, o Financeiro devolve um erro e o Orquestrador pede novas opções ao Agente de Eventos.
5.  **Montagem da Agenda:** Estando tudo aprovado no orçamento, o **Agente Planejador** recebe a lista final e os dias livres do usuário. Ele encaixa os passeios nos turnos corretos (ex: Museu na tarde de sábado, Parque na manhã de domingo).
6.  **Entrega:** O Orquestrador recebe o roteiro do Planejador, formata a resposta final (com as fontes e avisos de estimativa) e devolve ao Frontend.