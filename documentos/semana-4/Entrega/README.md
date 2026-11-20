# Entrega — Primeiro sistema multiagentes

O BSBora implementa três agentes especializados que usam LLM no fluxo **Planejar
com custos**. Planejador, Eventos e Financeiro têm instruções, contextos e
contratos JSON próprios e podem usar o mesmo modelo do Ollama. Transporte estima
os deslocamentos. O cálculo em centavos determina a aprovação financeira.

## Atendimento ao enunciado

| Requisito | Evidência e situação |
| --- | --- |
| Três agentes especializados com LLM | Eventos em `eventos_llm.py`, Financeiro em `financeiro_llm.py` e Planejador em `llm.py` e `orchestrator.py`, em `backend/agents/planner/`. |
| Responsabilidades e colaboração | Tabela e fluxo abaixo; [contratos técnicos](../../../backend/agents/planner/CONTRATOS.md). |
| Diagrama da arquitetura | [Fonte Mermaid](arquitetura.mmd) e [SVG importável no Figma](arquitetura.svg). Falta anexar o link compartilhável do arquivo Figma ao publicar. |
| Execução completa | [Script reproduzível](demonstrar.py) com `--ollama` e [evidência dos três agentes](../../../output/evidencia-tres-agentes-ollama.json). A [execução de 19/11](evidencia-fluxo.json) usou LLM simulada. |
| Verificação | Teste de integração da rota confirma a colaboração e verifica o fallback em caso de indisponibilidade ou resposta inválida. |

## Responsabilidades

| Agente | Recebe | Entrega / colaboração |
| --- | --- | --- |
| Planejador (LLM) | Pedido, evidências de Eventos e avaliações financeiras | Coordena as revisões, explica as sugestões aprovadas e monta o roteiro. |
| Eventos (LLM) | Catálogo filtrado, pedido, clima e orientação para revisão | Escolhe e ordena códigos existentes, indicando a evidência que embasa cada seleção. |
| Transporte | Origem, região de destino, data, meio e grupo | Estima distância, tempo e custos com Nominatim, OSRM e regras de tarifa. |
| Financeiro (LLM e cálculo em código) | Propostas calculadas com entradas, transporte, gastos adicionais, grupo e teto | O cálculo determina o status e os limites. A LLM indica a prioridade de revisão ou a opção aprovada que merece destaque. |

## Fluxo de colaboração implementado

1. O frontend **Planejar com custos** chama `POST /api/agents/planner/planejar`.
2. O Planejador consulta ranking RAG e clima em paralelo. A LLM de Eventos
   seleciona candidatos entre os códigos do catálogo filtrado.
3. Para cada candidato, chama Transporte e depois Financeiro. Os cálculos dependem
   dos dados recebidos na etapa anterior; chamadas independentes são agrupadas.
4. Se houver reprovação e menos de três aprovados, a orientação da LLM financeira
   volta a Eventos. O Planejador exclui candidatos avaliados e recalcula transporte
   e finanças por até duas rodadas extras, preservando participantes e orçamento.
5. A LLM do Planejador escolhe e explica até três aprovados a partir das evidências
   de Eventos e da orientação financeira.
6. O usuário escolhe uma opção com `session_id` em
   `POST /api/agents/planner/detalhar`. O Planejador recalcula transporte e finanças;
   se a opção perder aprovação, retorna HTTP 409. O plano B coberto tem avaliação própria.
7. A resposta inclui roteiro, custos, fontes, avisos e avaliações versionadas.

`agentes` registra fonte (`real`/`mock`), duração e situação por chamada;
`avaliacoes_financeiras` registra proposta, resultado, tentativa, `execution_id` e
`versao_proposta`. `analises_eventos`, `orientacoes_financeiras` e
`modelo_planejador` registram o modelo e as decisões aceitas de cada papel.

## Demonstração reproduzível

Na raiz do repositório, com as dependências do backend instaladas:

```sh
.venv/bin/python documentos/semana-4/Entrega/demonstrar.py --ollama
```

No Windows, usar `.venv\Scripts\python.exe` no lugar de `.venv/bin/python`.
O script usa o Ollama com o modelo local indicado em `OLLAMA_MODEL`. Catálogo,
ranking RAG, clima e rota são simulados. O cenário controla os candidatos para
exercitar reprovação e revisão com duas pessoas, carro e teto de R$ 50,00. A saída
fica em `output/evidencia-tres-agentes-ollama.json`.

Na execução de 20/11/2026, os três agentes usaram `bsbora-chat:4b` no planejamento.
A proposta de R$ 73,00 excedeu o teto de R$ 50,00. O Financeiro indicou reduzir
o custo de entrada, Eventos selecionou a alternativa e o Planejador apresentou
o passeio aprovado por R$ 33,00. No detalhamento, a validação detectou um gasto
fora do orçamento aprovado e acionou o roteiro determinístico.

Na apresentação, mostrar nesta ordem: pedido → candidatos → custo de transporte
→ reprovação financeira → busca de alternativa → aprovação → escolha → roteiro.
Apontar o mesmo `execution_id` nas avaliações e o `session_id` nas duas fases.

Testes dirigidos ao fluxo dos três agentes:

```sh
.venv/bin/python -m pytest backend/tests/test_planner_llm_agents.py backend/tests/test_planner_agent.py backend/tests/test_planner_financial.py backend/tests/test_financial_agent.py backend/tests/test_events_agent.py backend/tests/test_transport_integration.py backend/tests/test_fluxo_multiagente_semana4.py -q
```

Os testes incluem revisão de propostas, dados ausentes, falhas e endpoints das
duas fases. O teste dos três agentes simula o transporte HTTP até o Ollama. Em
20/11/2026, passaram os 158 testes desse comando. A suíte completa registrou
761 aprovações e as mesmas três falhas de coleta já observadas na `main`, em
exportação CSV de esportes e cobertura/classificação de eventos Luma e Meetup.

Para demonstrar os serviços reais, seguir o [guia do Planejador](../../../backend/agents/planner/README.md),
configurar `PLANNER_AGENTS_MODE=real`, `PLANNER_MOCK_AGENTS` vazio e
`PLANNER_LLM_MODE=ollama`, iniciar a API e repetir as duas requisições. Registrar
os retornos e verificar `agentes[].fonte`, `situacao` e `llm`, sem divulgar `.env`.
O modo padrão dos agentes é `mock`; `auto` na LLM permite fallback.

Em 20/11/2026, uma chamada a `/planejar` pela API principal consultou Supabase,
RAG, clima, mapas e Ollama com os três agentes LLM. O pedido foi de um passeio
cultural para duas pessoas, saindo de Taguatinga de carro, com teto de R$ 150,00.
Com até três candidatos e sem rodadas extras, retornou HTTP 200 em 181,5 segundos.
O Museu Nacional da República e o Acervo Dulcina de Moraes foram aprovados, ambos
com estimativa de R$ 17,74. Uma terceira opção ficou com dados insuficientes
porque o destino não foi encontrado pelo serviço de mapas.

## Ajustes no diagrama enviado pela equipe

- Identificar os três agentes LLM e o cálculo de Transporte. RAG e clima são
  ferramentas chamadas pela orquestração. As validações ficam no código.
- Incluir Nominatim antes de OSRM, para converter endereços em coordenadas.
- Mostrar o retorno Financeiro → Planejador → Eventos e a nova avaliação.
- Identificar Ollama com modelo configurável (`OLLAMA_MODEL`), em vez de fixar Qwen 2.5.
- As fontes externas de eventos alimentam o catálogo por coleta/importação; não
  representar Bilheteria Digital, SECEC/GDF ou Event3 como APIs ao vivo comprovadas
  desta execução. O Planejador consulta o catálogo por meio de Eventos e RAG.
- Usar a fonte [Mermaid](arquitetura.mmd) ou importar o [SVG](arquitetura.svg) no
  Figma, revisar as setas e publicar um link com acesso de leitura para o avaliador.

## Limites conhecidos

- O teste ao vivo cobriu a fase de planejamento. A revisão e o detalhamento
  foram exercitados na demonstração controlada.
- O destino do Transporte é aproximado pela região administrativa; o tempo de
  ônibus é baseado em rota de carro. Tarifas e feriados usam regras limitadas.
- Sessões ficam em memória e expiram; o chat geral tem fluxo distinto desta área.

## Publicação no Teams

O planejamento da equipe indica o canal **4_Second Challenge**. Confirmar o local
da entrega (canal ou atividade) e inserir o link Figma com permissão de leitura.
Anexar README, SVG e evidência JSON; uma gravação curta pode complementar os logs.
Este pacote local ainda não foi publicado no Figma nem enviado ao Teams.

Texto sugerido para acompanhar os arquivos:

> BSBora — Semana 4. Planejador, Eventos e Financeiro usam LLM com responsabilidades
> próprias. A demonstração acompanha uma proposta acima do orçamento, a orientação
> do Financeiro, a busca de alternativas por Eventos e a escolha final. O diagrama
> e os registros identificam quais serviços foram simulados.
