# Melhoras do Planejador / Orquestrador

[← Plano de quinta-feira](README.md)

**Responsável:** Isabela. **Execução:** quinta-feira, 19/11/2026.

Arquivos principais: [orchestrator.py](../../../backend/agents/planner/orchestrator.py), [agents.py](../../../backend/agents/planner/agents.py), [schemas.py](../../../backend/agents/planner/schemas.py), [llm.py](../../../backend/agents/planner/llm.py) e [sessions.py](../../../backend/agents/planner/sessions.py).

## Tarefas e critérios de aceite

- [ ] **O-01 — P0 — Respeitar a decisão do Financeiro.** Hoje a seleção aceita códigos conhecidos sem exigir `status=aprovado`. Foi reproduzida a recomendação de três opções reprovadas, deixando de fora uma alternativa aprovada. Filtrar a seleção e validar novamente ao detalhar. **Aceite:** uma opção em `revisao_necessaria`, `dados_insuficientes` ou `nao_avaliado` não é apresentada como confirmada; uma escolha da LLM não ultrapassa essa regra. Se houver menos de três opções viáveis, retornar menos opções e explicar o motivo.

- [ ] **O-02 — P0 — Implementar revisão limitada por orçamento.** Consumir as restrições numéricas do Financeiro, solicitar alternativas a Eventos com exclusão dos códigos já avaliados e recalcular transporte e custos. Definir limite explícito de rodadas, manter participantes e orçamento originais e encerrar com explicação quando não houver alternativa. **Aceite:** proposta cara → reprovação → candidato diferente → nova avaliação → aprovação ou impossibilidade explicada, sem loop infinito e sem reaproveitar o custo do passeio anterior.

- [ ] **O-03 — P1 — Preservar a relevância do pedido antes de limitar candidatos.** A mensagem não é enviada a Eventos; o corte em 20 candidatos ocorre antes da ordenação pelo RAG. Na avaliação, um pedido de cinema recebeu 20 candidatos sem cinema e sem interseção com os resultados do RAG. Alinhar a recuperação dos dois caminhos e aplicar o limite final depois de considerar relevância e restrições. Evitar duas buscas semânticas redundantes. **Aceite:** pedido de cinema encontra as sessões compatíveis, inclusive quando aparecem depois dos primeiros 20 registros do catálogo; ausência real de correspondência não vira uma recomendação genérica silenciosa.

- [ ] **O-04 — P0 — Validar horários e viabilidade do roteiro.** A LLM tem seus passos apenas ordenados, e a contingência fixa a saída às 9h. Foi reproduzido um roteiro encerrado às 11h30 para uma sessão às 21h. Respeitar data/hora fixa, funcionamento, duração e deslocamentos; validar também a saída da LLM. **Aceite:** chegada antes da sessão, saída e retorno cronologicamente possíveis, tratamento de virada do dia e rejeição de horários como `99:99`. Dados temporais ausentes devem gerar pendência ou estimativa identificada.

- [ ] **O-05 — P0 — Não inventar dados na contingência.** O modo `fake` produz horários fixos e motivos como “cabe no orçamento”, mesmo para opções reprovadas. A contingência determinística assume 30 minutos de deslocamento e 120 minutos de visita quando faltam dados. Reservar os mocks a demonstrações identificadas e basear a resposta real apenas em fatos ou estimativas explícitas. **Aceite:** falha do Ollama não confirma custo, horário, refeição ou transporte desconhecido; a origem da resposta continua indicada.

- [ ] **O-06 — P0 — Validar o plano B de chuva.** Hoje a primeira opção coberta pode virar alternativa sem verificar sua aprovação financeira ou seu transporte. Submeter a alternativa às mesmas regras de perfil, data, acessibilidade, deslocamento e orçamento. **Aceite:** o plano B não recomenda uma opção reprovada, indisponível ou incompatível; quando não houver alternativa viável, informar essa ausência. A descrição gerada pela LLM deve corresponder ao código validado.

- [ ] **O-07 — P1 — Validar a data de entrada.** `PlanRequest` aceita datas passadas. Aplicar a data local de Brasília e distinguir data inválida de data fora da cobertura meteorológica. **Aceite:** datas passadas são recusadas com mensagem clara; a falta de previsão para uma data futura não impede, por si só, consultar o catálogo.

- [ ] **O-08 — P1 — Preservar avisos e decisões entre as fases.** O detalhamento não recupera todos os avisos de falha registrados no planejamento. Guardar os avisos necessários na sessão, verificar sua validade e manter a decisão financeira visível. **Aceite:** a fase 2 continua informando transporte indisponível, custos pendentes e estimativas, sem depender de o usuário reler a fase 1. Expiração de sessão deve pedir novo planejamento.

- [ ] **O-09 — P2 — Correlacionar as chamadas dos agentes.** Propagar um identificador de execução, associar resultados ao código do candidato e registrar tentativas de revisão. Usar um envoltório de observabilidade quando necessário, preservando a compatibilidade do contrato financeiro. **Aceite:** é possível explicar quais dados, fontes, custos e falhas produziram cada sugestão, sem registrar credenciais.

## Dependências e ordem interna

1. Implementar `O-01`, `O-07` e os testes de contingência enquanto os especialistas são corrigidos.
2. Integrar `O-03` depois de `E-01`, `E-02` e `E-07`; combinar a consulta de clima com `C-03`.
3. Montar custos conforme `F-01`/`F-02`, usando o contrato e os trechos definidos em Transporte.
4. Implementar `O-02` após a primeira avaliação financeira integrada funcionar.
5. Finalizar `O-04`, `O-05` e `O-06` com tempos, preços e horários preservados.
6. Validar `O-08`/`O-09` junto da operação de sessões e do site em `I-02`/`I-03`.

## Regressões obrigatórias

Adicionar casos em [test_planner_agent.py](../../../backend/tests/test_planner_agent.py) e, quando necessário, em novos arquivos específicos:

- Opção aprovada existente, mas LLM escolhe apenas reprovadas.
- Zero, uma ou duas opções viáveis: não completar com opções inviáveis.
- Revisão por orçamento sem alterar participantes ou teto e com limite de tentativas.
- Cinema às 21h, local fechado pela manhã e passeio que atravessa meia-noite.
- Ollama indisponível com transporte e duração desconhecidos.
- Plano B coberto que ultrapassa o orçamento.
- Pedido de cinema sem `categorias` explícitas e candidato relevante além do corte inicial.
- Data passada, sessão expirada e preservação dos avisos da fase 1 na fase 2.
