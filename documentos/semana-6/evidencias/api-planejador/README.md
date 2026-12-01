# Evidência da frente API, Planejador e monitoramento (issue #70)

> **Situação: em andamento.** Respostas coletadas em 01/12/2026. Faltam os recortes de log por `request_id`, a correção dos pontos abaixo e a nova execução do cenário 06.

## Ambiente

- Revisão: `3c9494f` (`main`) com as mudanças do commit `feat(planejador): logs correlacionados do fluxo com cartaz (#70)`, ainda não integradas.
- Execução local: `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --log-level info`, com `AUTO_INDEX_ENABLED=false` para isolar os logs do Planejador.
- `CATALOG_SOURCE=supabase`, `SUPABASE_CATALOG_TABLES=passeios,sessoes_cinema`, `PLANNER_AGENTS_MODE=real`, `PLANNER_LLM_MODE=auto`, Ollama local com `qwen3:8b` e `embeddinggemma:300m`.
- Cenário comum: cartaz `documentos/semana-6/cartazes/cartaz_dezembro_completo.png` (Teatro Sesc Garagem, 05/12/2026, 20h, R$ 20), origem Taguatinga, 1 participante.

Cada arquivo guarda o pedido (sem a imagem), o status HTTP, o `X-Request-ID`, o tempo medido no cliente e a resposta completa.

## Cenários

| Arquivo | Rota | Status | Resultado |
| --- | --- | --- | --- |
| `01_texto.json` | `/planejar` | 200 | Três sugestões com Ollama. Levou 169 s com `qwen3:8b`. |
| `02_cartaz_aprovado.json` | `/planejar-com-cartaz` | 200 | Sessão das 20h, R$ 20 + R$ 12 de transporte = R$ 32; sobram R$ 48 de R$ 80. Conciliação `confirmado`. |
| `03_cartaz_orcamento_menor.json` | `/planejar-com-cartaz` | 200 | Mesmo cenário com R$ 25: faltam R$ 7. |
| `04_imagem_invalida.json` | `/planejar-com-cartaz` | 415 | Mensagem de formato não suportado, com `request_id`. |
| `05_preco_cortado.json` | `/planejar-com-cartaz` | 200 | Total em aberto e pedido do preço. O Transporte falhou de fato (endereço lido pelo OCR não encontrado) e a resposta avisa. |
| `06_supabase_indisponivel.json` | `/planejar-com-cartaz` | 200 | **Inválido, refazer.** O endereço do Supabase foi trocado, mas os carregadores de `backend/events_adapter.py` caíram em um arquivo local sem sinalizar, e o log registrou `origem: supabase`. |
| `07_ollama_indisponivel.json` | `/planejar` | 200 | Ollama inacessível: cada chamada registrada com `ConnectError`, e a resposta avisa que o Planejador usou respostas fixas. |

## Pendências

1. **Log com conteúdo do cartaz.** Uma falha de agente gera `WARNING: Agente transporte falhou: RuntimeError('Endereço não encontrado: …')`, com texto lido do cartaz e sem `request_id` (`backend/agents/planner/agents.py`).
2. **Origem do catálogo.** O evento `planner_catalogo` não enxerga o fallback interno de `events_adapter.py`. Com a configuração acima, os eventos vêm sempre do arquivo local `dados/scraper/eventos_consolidados_brasilia.json`.
3. **Origem impressa pelo Transporte.** O agente de Transporte imprime `[OSRM] Calculando rota de '<origem>' …` fora dos logs estruturados.
4. **Tempo do fluxo só com texto.** 169 s com `qwen3:8b`; o padrão do projeto é `qwen2.5:3b`.
