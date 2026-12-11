# Evidência da frente API, Planejador e monitoramento (issue #70)

Validação dos fluxos de texto e imagem na API, do OCR até Eventos, Transporte e Financeiro, com logs correlacionados de sucesso e falha. Executada em 03/12/2026.

## Ambiente

| Item | Valor |
| --- | --- |
| Revisão | `b283744` na branch `feat/semana6-monitoramento-planejador` |
| Comando | `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --log-level info` |
| Catálogo | `CATALOG_SOURCE=supabase`, `SUPABASE_CATALOG_TABLES=passeios,sessoes_cinema,eventos_brasilia` |
| Agentes | `PLANNER_AGENTS_MODE=real`, `PLANNER_LLM_MODE=auto` |
| Modelos | Ollama local com `qwen2.5:3b` (conversa) e `embeddinggemma:300m` (embeddings) |
| Outros | `AUTO_INDEX_ENABLED=false` só nestas execuções, para isolar os logs do Planejador |

As dependências indisponíveis foram simuladas em cópias da API, sem alterar o `backend/.env`:

- **Supabase indisponível** (porta 8001): `SUPABASE_URL=https://127.0.0.1:9`.
- **Ollama indisponível** (porta 8002): `OLLAMA_URL=http://127.0.0.1:9`.

Cenário comum: cartaz [`cartaz_dezembro_completo.png`](../../cartazes/cartaz_dezembro_completo.png) (Teatro Sesc Garagem, 05/12/2026, 20h, R$ 20), origem Taguatinga, 1 participante.

## Cenários

Cada `0N_*.json` guarda o pedido (sem a imagem), o status HTTP, o cabeçalho `X-Request-ID`, o tempo medido no cliente e a resposta completa. O recorte de log de cada um está em [`logs/`](logs/), filtrado pelo mesmo `request_id`.

| Cenário | Rota | HTTP | Tempo | Resultado |
| --- | --- | --- | --- | --- |
| [01 Só texto](01_texto.json) | `/planejar` | 200 | 89,5 s | Três sugestões geradas com Ollama (Caixa Cultural, CCBB, Espaço Cultural Renato Russo). |
| [02 Cartaz, R$ 80](02_cartaz_aprovado.json) | `/planejar-com-cartaz` | 200 | 13,1 s | OCR com os cinco campos lidos, evento `confirmado` no catálogo. Sessão das 20h: R$ 20 + R$ 12 de transporte = R$ 32; sobram R$ 48. |
| [03 Cartaz, R$ 25](03_cartaz_orcamento_menor.json) | `/planejar-com-cartaz` | 200 | 12,8 s | Mesmo total: faltam R$ 7. |
| [04 Imagem inválida](04_imagem_invalida.json) | `/planejar-com-cartaz` | 415 | 0,01 s | "Formato não suportado…", com `request_id` no corpo e no cabeçalho. |
| [05 Preço cortado](05_preco_cortado.json) | `/planejar-com-cartaz` | 200 | 8,3 s | Preço `desconhecido` no OCR e `preco_desconhecido` na conciliação; total em aberto e pedido do valor. O Transporte falhou (destino lido do cartaz não encontrado) e a resposta avisa. |
| [06 Supabase indisponível](06_supabase_indisponivel.json) | `/planejar-com-cartaz` | 200 | 8,9 s | Catálogo `parcial`: eventos e cinema vieram do arquivo local depois da falha, passeios falharam. A pessoa recebe "Parte do catálogo não respondeu…". |
| [07 Ollama indisponível](07_ollama_indisponivel.json) | `/planejar` | 200 | 26,8 s | Cada chamada ao Ollama registrada com `ConnectError`; RAG `falhou`. A resposta avisa que o Planejador usou respostas fixas (`llm: fake`). |
| [Extra: timeout do Transporte](logs/extra_03_transporte_timeout_5a9f2ed.jsonl) | `/planejar-com-cartaz` | 200 | 18,9 s | Na primeira execução do cenário 03 (revisão `5a9f2ed`), o serviço de rotas não respondeu em 10 s. O Planejador seguiu com o saldo só do ingresso. A mensagem desse caso foi corrigida em `b283744`. |

## Como ler os logs

Cada requisição gera uma cadeia de eventos JSON com o mesmo `request_id`, que também volta na resposta (`observability.request_id` e `X-Request-ID`, inclusive em erros).

| Evento | Conteúdo |
| --- | --- |
| `planner_cartaz` | Validação e OCR: situação, duração, formato, tamanho e status de cada campo (`lido` ou `desconhecido`). |
| `planner_catalogo` | Origem do catálogo (`completo`, `parcial`, `indisponivel` ou `exemplos`), itens e fonte de cada parte (`supabase`, `arquivo_local`, `arquivo_local_apos_falha`, `falhou`). |
| `planner_agente` | Cada agente: situação (`ok`, `falhou`, `timeout`), fonte (`real` ou `mock`), duração e, na falha, só o tipo do erro. A conciliação aparece como agente `eventos`, tarefa `conciliacao`. |
| `planner_ollama` | Cada chamada ao modelo: agente, tarefa, modelo, duração e tipo do erro. |
| `planner_fase` | Requisição completa: status HTTP, duração total e modo do LLM. |

Recorte do cenário 06 (Supabase indisponível):

```json
{"event": "planner_cartaz", "situacao": "ok", "duracao_ms": 348, "mime": "image/png", "fonte": "ocr", "campos": {"evento": "lido", "data": "lido", "local": "lido", "sessoes": "lido", "preco": "lido"}, "request_id": "60059fbd…"}
{"event": "planner_catalogo", "origem": "parcial", "fontes": {"eventos": "arquivo_local_apos_falha", "cinema": "arquivo_local_apos_falha", "passeios": "falhou"}, "falhas": [], "request_id": "60059fbd…"}
{"event": "planner_agente", "agente": "eventos", "tarefa": "conciliacao", "situacao": "ok", "resultado": "confirmado", "catalogo": "parcial", "request_id": "60059fbd…"}
{"event": "planner_fase", "situacao": "ok", "status_code": 200, "duracao_ms": 8920, "llm": "deterministico", "request_id": "60059fbd…"}
```

## Privacidade

Os recortes foram verificados contra a pergunta, o texto e o nome do arquivo do cartaz, mensagens de erro e chaves do Supabase. Nenhum desses dados aparece. Os logs guardam se cada campo do cartaz foi lido, nunca o valor, e de cada erro só o tipo.

## Limitações encontradas

1. **Tempo do fluxo só com texto.** 89,5 s com `qwen2.5:3b` (169 s com `qwen3:8b` em 01/12). A seleção de Eventos com o modelo levou 34 s, e as seis estimativas de rota rodam em fila por causa do limite de uma requisição por segundo do serviço de geocodificação. O fluxo com cartaz não usa o modelo e fica entre 8 e 13 s.
2. **Carga do catálogo na conciliação.** Cada cartaz carrega cerca de 4.500 itens do Supabase, o que leva cerca de 6 s.
3. **Mensagens do Transporte fora dos logs estruturados** (frente de Transporte). O agente imprime `[OSRM] Calculando rota de '<origem>' para '<destino>'…`, sem `request_id`, e o destino pode vir do texto lido do cartaz.
4. **Serviço de rotas externo.** O Transporte pode exceder o tempo limite, como no caso extra; o Planejador segue com o saldo parcial e avisa.

## Reproduzir

Com a API no ar, enviar os mesmos pedidos registrados em cada `0N_*.json` para a rota indicada (`pedido` como campo de formulário e `cartaz` como arquivo nas rotas com cartaz) e filtrar o log pelo `X-Request-ID` da resposta.
