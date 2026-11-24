# Fluxo de evolução dos agentes da Semana 4

**Branch de trabalho** `feat/evolucao-agentes`

Breno é responsável por Eventos, e Alexandre é responsável pelo Financeiro. Os dois podem trabalhar em paralelo depois de alinhar os dados da revisão. Alexandre fica com os ajustes compartilhados no Planejador, quando necessários, e Breno valida a integração com o catálogo e a seleção de alternativas.

## Ponto de partida

Os três agentes já usam LLM no fluxo **Planejar com custos**. Eventos seleciona candidatos com evidências, o Financeiro orienta a revisão a partir dos cálculos em centavos e o Planejador coordena as etapas. A demonstração atual registrou uma proposta de R$ 73,00, reprovada para um teto de R$ 50,00, e uma substituição aprovada por R$ 33,00. Esse cenário serve de regressão para comparar o fluxo após os ajustes. [Arquitetura e demonstração](../Entrega/README.md)

## 1. Alinhar a revisão juntos

1. Conferir o contrato atual entre os papéis. O Planejador encaminha a Eventos o código reprovado, a prioridade financeira e as restrições da nova proposta. Eventos devolve códigos existentes e evidências do catálogo. [Contratos](../../../backend/agents/planner/CONTRATOS.md)
2. Usar o cenário de R$ 50,00 como referência comum. Acrescentar um caso de custo obrigatório ausente e outro em que nenhuma alternativa cabe no orçamento.
3. Quando um campo precisar mudar, alinhar o nome, o significado e o tratamento da ausência antes de atualizar quem produz e quem consome esse campo.

## 2. Eventos com Breno

| Ordem | Mudança | Critério de aceite |
| --- | --- | --- |
| 1 | Validar a recuperação e a seleção com dois pedidos distintos, como passeio cultural e cinema com data definida. Conferir o efeito do ranking antes do corte da lista. | Cada seleção tem código e evidência do catálogo. Quando os dados forem insuficientes para atender a uma restrição obrigatória, o retorno indica a ausência de opção confirmada. |
| 2 | Refinar a seleção na revisão. Usar `reduzir_entrada` para priorizar tarifas menores com evidência e `reduzir_transporte` para considerar a região como pista de proximidade. | A nova seleção exclui os códigos avaliados e responde à prioridade financeira. O preço desconhecido continua pendente. O custo de deslocamento é calculado pelo Transporte. |
| 3 | Exercitar catálogo sem resultado, previsão indisponível e resposta inválida do Ollama. | A resposta indica quando faltam candidatos ou previsão. Em caso de resposta inválida da LLM, a seleção segue por regra fixa com aviso. A validação recusa códigos repetidos ou fora do catálogo. |

Os ajustes ficam principalmente na [seleção com LLM](../../../backend/agents/planner/eventos_llm.py), no [catálogo e filtros](../../../backend/agents/events.py) e nos [testes de Eventos](../../../backend/tests/test_events_agent.py).

## 3. Financeiro com Alexandre

| Ordem | Mudança | Critério de aceite |
| --- | --- | --- |
| 1 | Revisar a composição de entradas, transporte de ida e volta, alimentação e extras. Conferir incidência por pessoa ou pelo grupo, estimativas e valores ausentes. | O total em centavos corresponde aos itens informados. Propostas acima do teto ou com custo obrigatório ausente ficam fora das opções confirmáveis, inclusive quando o modelo falha. |
| 2 | Refinar a orientação da LLM para estouro de orçamento e dados faltantes. Usar os totais por categoria para escolher o foco e identificar a pendência ligada à opção escolhida. | A orientação aponta um código avaliado e uma prioridade compatível com seu status. Na revisão, o retorno conserva o teto original, a quantidade de participantes e a redução mínima calculada. |
| 3 | Verificar o tratamento de orientação inválida, indisponibilidade do Ollama e alteração de custo entre planejamento e detalhamento. | O fallback preserva a decisão do cálculo. Uma alternativa passa por avaliação própria. Se a opção selecionada perder a aprovação, `/detalhar` retorna HTTP 409. |

Os ajustes ficam principalmente na [orientação com LLM](../../../backend/agents/planner/financeiro_llm.py), no [cálculo financeiro](../../../backend/agents/financial.py), na [composição da proposta](../../../backend/agents/planner/financial_proposals.py) e nos [testes financeiros do Planejador](../../../backend/tests/test_planner_financial.py).

## 4. Planejador se a integração exigir

Alexandre centraliza alterações no [orquestrador](../../../backend/agents/planner/orchestrator.py) e nos [contratos da API](../../../backend/agents/planner/schemas.py). Breno confere a entrada da seleção e da revisão de Eventos.

- Ajustar o repasse quando o formato da orientação ou das evidências mudar. A resposta deve permitir acompanhar `execution_id`, tentativa e versão da proposta, com `analises_eventos` e `orientacoes_financeiras` para as decisões aceitas dos modelos.
- Confirmar que cada alternativa passa novamente por Transporte e Financeiro. A busca encerra ao encontrar opções suficientes, esgotar candidatos ou atingir o limite configurado de até duas revisões extras.
- Se o teste de detalhamento revelar incompatibilidade com sessão, deslocamento ou duração, validar os horários com os dados cadastrados. Quando faltar informação para confirmar a viabilidade, apresentar a pendência. Se a LLM acrescentar um gasto fora da avaliação, manter o fallback de roteiro.

## 5. Integrar, testar e registrar

1. Registrar na branch a base já testada e este fluxo em um commit de referência. Depois de compartilhar a branch, Breno e Alexandre usam commits separados por frente e revisam juntos as alterações nos arquivos compartilhados.
2. Primeiro rodar os testes de cada agente. Em seguida, exercitar a rota integrada com aprovação direta, reprovação seguida de alternativa, orçamento sem alternativa, dados insuficientes e falha de LLM. Conferir também a reavaliação em `/detalhar`.
3. Repetir a demonstração com Ollama e registrar os modelos, as decisões e as dependências simuladas de cada fase. Fazer uma consulta com catálogo real para conferir relevância e fontes.
4. Atualizar o pacote de entrega com o comportamento verificado e abrir o PR da branch para `main` quando os casos de aceite estiverem cobertos.

No Windows, rode os comandos a seguir na raiz do repositório.

```powershell
.venv\Scripts\python.exe -m pytest backend/tests/test_events_agent.py backend/tests/test_events_integration.py backend/tests/test_financial_agent.py backend/tests/test_planner_financial.py backend/tests/test_planner_llm_agents.py backend/tests/test_planner_agent.py -q
.venv\Scripts\python.exe documentos/semana-4/Entrega/demonstrar.py --ollama
```
