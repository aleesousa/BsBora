# Semana 4 — Arquitetura do Sistema Multiagentes

## 1. Descrição das Responsabilidades dos Agentes

O sistema é composto por **4 Agentes principais**. A arquitetura segue o princípio de responsabilidade única (SRP), onde o **Agente Planejador** atua como o **Orquestrador** do sistema, coordenando o trabalho dos demais agentes especializados.

| Agente | Responsabilidade Principal | Entradas | Saídas |
| :--- | :--- | :--- | :--- |
| **Agente Planejador (Orquestrador)** (Isabela) | Receber a requisição do usuário, distribuir as tarefas para os especialistas, consolidar as respostas, validar o roteiro final e ordenar cronologicamente os passeios nos dias/turnos disponíveis. | Pergunta do usuário, Perfil (contexto), dias livres. | Resposta final formatada, JSON de evidências e Roteiro/Itinerário final (dia, turno, passeio). |
| **Agente de Eventos** (Research) (Breno) | Consultar o catálogo de passeios e sessões de cinema no Supabase (incluindo multiplexes comerciais e o Cine Drive-in oficial via `cinedrivein.com`), integrar dados climáticos em alta resolução (Open-Meteo nas 37 RAs), aplicar filtros de restrição (crianças, acessibilidade, ambiente e orçamento) e retornar os candidatos com suas fontes. | Filtros de perfil (ex: "família", "Plano Piloto"), data, orçamento máximo e exclusões. | Lista de objetos JSON padronizados com os candidatos recuperados e avaliações meteorológicas. |
| **Agente de Transporte** (Larissa) | Calcular o custo e o tempo de deslocamento (ida e volta) para cada passeio candidato, aplicando regras determinísticas (RFs 27-37). | Localização (Origem/Destino), Meio de transporte, Nº de pessoas, Data. | Custo de transporte (R$) e tempo estimado (min). |
| **Agente Financeiro** (Alexandre) | Somar os custos (transporte + ingressos + alimentação), validar se o total respeita o orçamento do usuário e emitir alertas de estouro de teto. | Custo do Transporte, Preço do Ingresso, Custo de Alimentação, Orçamento. | Status de Viabilidade (Aprovado/Reprovado) e Custo Detalhado. |

## 2. Clima como ferramenta auxiliar

Na implementação atual, `backend/agents/weather.py` consulta a Open-Meteo como
ferramenta, sem um quinto agente especializado. O Planejador consulta o clima em
paralelo com Eventos e ranking RAG; envia `checar_clima=False` a Eventos para não
repetir a consulta. Eventos também pode consultar a ferramenta quando chamado
diretamente com essa opção habilitada.

O [pacote de entrega](Entrega/README.md) registra o diagrama, as limitações de
clima e transporte e a demonstração reproduzível com suas simulações identificadas.

## 3. Fluxo de Interação e Colaboração

O fluxo combina **etapas dependentes e chamadas paralelas**. Os agentes são módulos
Python no mesmo processo e trocam modelos Pydantic; os endpoints FastAPI recebem
e devolvem JSON. Eventos, ranking RAG e clima são consultados em paralelo; em
seguida vêm Transporte e Financeiro por candidato. O Planejador coordena as etapas.

1.  **Recepção:** O usuário envia uma pergunta ou preenche o perfil. O **Agente Planejador (Orquestrador)** recebe o input.
2.  **Descoberta:** O Planejador aciona o **Agente de Eventos** para recuperar candidatos do catálogo e consulta o ranking RAG separadamente para ordenar os resultados por relevância.
3.  **Avaliação Climática:** O Planejador consulta a Open-Meteo como ferramenta em paralelo com a descoberta e prioriza ambientes cobertos quando há previsão de chuva.
4.  **Cálculo Logístico:** Com os passeios em mãos, o Planejador envia os endereços para o **Agente de Transporte**, que calcula quanto vai custar e quanto tempo vai levar para chegar em cada um.
5.  **Validação Financeira:** O Planejador monta a proposta com transporte, entrada e gastos adicionais. O **Agente Financeiro** retorna `aprovado`, `revisao_necessaria` ou `dados_insuficientes`. Havendo reprovação e menos de três aprovados, o Planejador pede alternativas a Eventos, exclui os avaliados e recalcula transporte e finanças por até duas rodadas extras, sem aumentar o teto ou reduzir o grupo.
6.  **Detalhamento:** O usuário escolhe uma sugestão aprovada. O Planejador recalcula transporte e finanças antes de montar o roteiro do dia e valida o plano B separadamente. Se a opção perder aprovação, retorna HTTP 409. O roteiro dessa área não é salvo automaticamente na agenda mensal.
7.  **Entrega:** O Agente Planejador formata a resposta final (com as fontes, avisos de estimativa e o itinerário) e devolve ao Frontend.
