# Entrega — Primeiro sistema multiagentes

Avaliação local em **19/11/2026**. O BSBora implementa quatro papéis: Planejador,
Eventos, Transporte e Financeiro. A colaboração ocorre entre módulos Python no
mesmo processo, com contratos Pydantic e endpoints FastAPI. RAG e clima são
ferramentas auxiliares; Transporte e Financeiro usam regras determinísticas.
Há uma LLM compartilhada para seleção e explicação, sem uma LLM por especialista.

## Atendimento ao enunciado

| Requisito | Evidência e situação |
| --- | --- |
| Pelo menos dois especialistas implementados | Eventos em `backend/agents/events.py`, Transporte em `backend/agents/transport.py` e Financeiro em `backend/agents/financial.py`; coordenação em `backend/agents/planner/orchestrator.py`. |
| Responsabilidades e colaboração | Tabela e fluxo abaixo; [contratos técnicos](../../../backend/agents/planner/CONTRATOS.md). |
| Diagrama da arquitetura | [Fonte Mermaid](arquitetura.mmd) e [SVG importável no Figma](arquitetura.svg). Falta anexar o link compartilhável do arquivo Figma ao publicar. |
| Execução completa | [Script reproduzível](demonstrar.py) e [entrada e saídas das duas fases](evidencia-fluxo.json). Demonstração controlada, com serviços simulados explicitamente identificados. |
| Verificação | **142 testes passaram**, com um aviso de depreciação, no comando registrado abaixo. Não é validação dos serviços externos ao vivo. |

**Parecer:** a implementação oferece base para esta entrega. O pacote documenta e
demonstra a colaboração em ambiente controlado. Antes de enviar, concluir o link
do Figma e, para comprovar Eventos/RAG e Ollama ao vivo, anexar uma execução real
com os modos e fontes identificados. Não apresentar a evidência controlada como
validação de catálogo, clima, mapas ou LLM reais.

## Responsabilidades

| Agente | Recebe | Entrega / colaboração |
| --- | --- | --- |
| Planejador | Pedido, origem, data, participantes e teto | Distribui tarefas, combina os resultados, solicita revisões e produz sugestões e roteiro somente após aprovação financeira. |
| Eventos | Filtros, data, teto e exclusões | Recupera candidatos do catálogo e cinema com preços e fontes. Pode usar RAG e clima; neste fluxo o ranking RAG e o clima são consultados separadamente pelo Planejador. |
| Transporte | Origem, região de destino, data, meio e grupo | Estima distância, tempo e custos; converte localização com Nominatim e consulta rotas no OSRM. |
| Financeiro | Proposta com entradas, transporte, gastos adicionais, grupo e teto | Soma centavos inteiros e retorna `aprovado`, `revisao_necessaria` ou `dados_insuficientes`, com saldo e restrições para nova proposta. |

## Fluxo de colaboração implementado

1. O frontend **Planejar com custos** chama `POST /api/agents/planner/planejar`.
2. O Planejador consulta Eventos, ranking RAG e clima em paralelo. Não se trata de
   um fluxo inteiramente sequencial. No adaptador de Eventos, `checar_clima=False`
   evita repetir a consulta climática.
3. Para cada candidato, chama Transporte e depois Financeiro. Os cálculos dependem
   dos dados recebidos na etapa anterior; chamadas independentes são agrupadas.
4. Se houver reprovação e menos de três aprovados, pede alternativas a Eventos,
   exclui candidatos avaliados e recalcula transporte e finanças. São até duas
   rodadas extras, preservando participantes e orçamento.
5. A LLM escolhe e explica até três aprovados. Validações por código impedem a
   inclusão de opções reprovadas ou códigos inventados. Há fallback determinístico.
6. O usuário escolhe uma opção com `session_id` em
   `POST /api/agents/planner/detalhar`. O Planejador recalcula transporte e finanças;
   se a opção perder aprovação, retorna HTTP 409. O plano B coberto tem avaliação própria.
7. A resposta inclui roteiro, custos, fontes, avisos e avaliações versionadas.

`agentes` registra fonte (`real`/`mock`), duração e situação por chamada;
`avaliacoes_financeiras` registra proposta, resultado, tentativa, `execution_id` e
`versao_proposta`. Esses campos tornam a colaboração verificável.

## Demonstração reproduzível

Na raiz do repositório, com as dependências do backend instaladas:

```sh
.venv/bin/python documentos/semana-4/Entrega/demonstrar.py
```

No Windows, usar `.venv\Scripts\python.exe` no lugar de `.venv/bin/python`.
O script usa Planejador, Transporte e Financeiro reais, com Eventos/catálogo,
ranking, clima, mapas e LLM simulados. Usa duas pessoas, carro, teto de R$ 50,00 e
rota fictícia de 10 km por sentido. Regrava `evidencia-fluxo.json` com pedido,
avaliações, revisão e roteiro. Os dados são fictícios e não servem para recomendações.

Na apresentação, mostrar nesta ordem: pedido → candidatos → custo de transporte
→ reprovação financeira → busca de alternativa → aprovação → escolha → roteiro.
Apontar o mesmo `execution_id` nas avaliações e o `session_id` nas duas fases.

Validação executada:

```sh
.venv/bin/python -m pytest backend/tests/test_planner_agent.py backend/tests/test_planner_financial.py backend/tests/test_financial_agent.py backend/tests/test_events_agent.py backend/tests/test_transport_integration.py -q
```

Os testes incluem integração de Transporte e Financeiro reais com mapas simulados,
revisão de propostas, dados ausentes, falhas e endpoints das duas fases. Resultado:
`142 passed, 1 warning` (depreciação da integração TestClient/httpx).

Para demonstrar os serviços reais, seguir o [guia do Planejador](../../../backend/agents/planner/README.md),
configurar `PLANNER_AGENTS_MODE=real`, `PLANNER_MOCK_AGENTS` vazio e
`PLANNER_LLM_MODE=ollama`, iniciar a API e repetir as duas requisições. Registrar
os retornos e verificar `agentes[].fonte`, `situacao` e `llm`, sem divulgar `.env`.
O modo padrão dos agentes é `mock`; `auto` na LLM permite fallback.

## Ajustes no diagrama enviado pela equipe

- Preservar os quatro agentes. Desenhar RAG, clima, LLM e guardrails como ferramentas
  ou validações; guardrails atuais estão distribuídos no código, sem serviço próprio.
- Incluir Nominatim antes de OSRM, para converter endereços em coordenadas.
- Mostrar o retorno Financeiro → Planejador → Eventos e a nova avaliação.
- Identificar Ollama com modelo configurável (`OLLAMA_MODEL`), em vez de fixar Qwen 2.5.
- As fontes externas de eventos alimentam o catálogo por coleta/importação; não
  representar Bilheteria Digital, SECEC/GDF ou Event3 como APIs ao vivo comprovadas
  desta execução. O Planejador consulta o catálogo por meio de Eventos e RAG.
- Usar a fonte [Mermaid](arquitetura.mmd) ou importar o [SVG](arquitetura.svg) no
  Figma, revisar as setas e publicar um link com acesso de leitura para o avaliador.

## Limites conhecidos

- Não foi executado neste registro um fluxo integral com Supabase, Ollama,
  Nominatim, OSRM e Open-Meteo ao vivo.
- `backend/agents/weather.py` referencia `logger` sem defini-lo no tratamento de
  exceções. Uma falha da API pode gerar `NameError`; o Planejador registra a falha.
- O destino do Transporte é aproximado pela região administrativa; o tempo de
  ônibus é baseado em rota de carro. Tarifas e feriados usam regras limitadas.
- Sessões ficam em memória e expiram; o chat geral tem fluxo distinto desta área.

## Publicação no Teams

O planejamento da equipe indica o canal **4_Second Challenge**. Confirmar o local
da entrega (canal ou atividade) e inserir o link Figma com permissão de leitura.
Anexar README, SVG e evidência JSON; uma gravação curta pode complementar os logs.
Este pacote local ainda não foi publicado no Figma nem enviado ao Teams.

Texto sugerido para acompanhar os arquivos:

> BSBora — Semana 4: primeiro sistema multiagentes. Implementamos Planejador,
> Eventos, Transporte e Financeiro. O README descreve responsabilidades, contratos
> e colaboração, incluindo revisão por orçamento e revalidação do roteiro.
> Anexamos o diagrama e os logs de uma execução controlada completa, com dados
> simulados identificados. Os 142 testes selecionados passaram. Acrescentar o
> link compartilhável do diagrama no Figma antes da publicação.
