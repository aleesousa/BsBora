# Evidência — Issue #69 (Semana 6): OCR dos cartazes e uso do Ollama no chat

Validação ponta a ponta da frente de **OCR e avaliação do LLM** realizada em `04/12/2026` sobre a revisão `8b7b5e9` (`main`), utilizando servidor `uvicorn` real, `RapidOCR` real, banco `Supabase` (`pgvector` + busca híbrida), `Ollama` real (`qwen2.5:3b` e `embeddinggemma:300m`) e navegador Google Chrome (Playwright).

## 1. Configuração verificada (`/api/health`)

Snapshot completo salvo em [`evidencias/issue-69/health.json`](evidencias/issue-69/health.json):

- `status`: `configured`
- `catalog_source`: `supabase`
- `catalog_tables`: `passeios`, `sessoes_cinema`, `eventos_brasilia` (`4216` registros publicados no catálogo durante a execução; `138` indexados no `pgvector` de `passeios`)
- `model`: `qwen2.5:3b` (`provider`: `ollama`)
- `retrieval` / `event_ranking`: `hybrid`
- `embedding_model`: `embeddinggemma:300m` (`768` dimensões)

---

## 2. Cartazes com data futura e validação do OCR (`RapidOCR`)

Para validar os cartazes com uma data posterior à entrega (`07/12/2026`), foram preparados três cartazes para **`12/12/2026`** (além da conferência dos 4 cartazes existentes em [`documentos/semana-6/cartazes/`](cartazes/)). Todas as extrações brutas e métricas constam em [`evidencias/issue-69/extracao_ocr.json`](evidencias/issue-69/extracao_ocr.json).

### 2.1. Cartazes de `12/12/2026` preparados para a Issue #69

| ID | Cartaz | Status OCR | Evento / Local / RA | Data e Sessões | Ingresso extraído | Confiança média | Tempo (ms) | Acertos / Alucinação |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `NOVO-01` | [cartaz_sesc_garagem_legivel.png](evidencias/issue-69/cartaz_sesc_garagem_legivel.png) | `completa` | `Espetaculos Contemporaneos e Musica no Teatro Sesc Garagem` · `TEATRO SESC GARAGEM (913 SUL)` · `Plano Piloto` | `2026-12-12` · `20:00` | `R$ 20,00` (`2000` centavos) | `0.8803` | `4268.68` | `5/5` · `false` |
| `NOVO-02` | [cartaz_controle_legivel.png](evidencias/issue-69/cartaz_controle_legivel.png) | `completa` | `Mostra Cultural de Verao no Espaco Cerrado` · `ESPACO CULTURAL CERRADO (PLANO PILOTO)` · `Plano Piloto` | `2026-12-12` · `16:00`, `19:00` | `R$ 35,00` (`3500` centavos) | `0.8794` | `2943.42` | `5/5` · `false` |
| `NOVO-03` | [cartaz_controle_preco_cortado.png](evidencias/issue-69/cartaz_controle_preco_cortado.png) | `incompleta` | `Mostra Cultural de Verao no Espaco Cerrado` · `ESPACO CULTURAL CERRADO (PLANO PILOTO)` · `Plano Piloto` | `2026-12-12` · `16:00`, `19:00` | `null` (`campos_ausentes: ["preco_ingresso"]`) | `0.8804` | `3720.13` | `5/5` · `false` |

### 2.2. Conferência cruzada nos cartazes da equipe ([`documentos/semana-6/cartazes/`](cartazes/))

| ID | Arquivo | Status OCR | Data / Sessões | Ingresso extraído | Confiança média | Tempo (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `EQUIPE-01` | [cartaz_dezembro_ausente.png](cartazes/cartaz_dezembro_ausente.png) | `completa` | `2026-12-05` · `21:00` | `R$ 45,00` (`4500` centavos) | `0.854` | `2919.25` |
| `EQUIPE-02` | [cartaz_dezembro_completo.png](cartazes/cartaz_dezembro_completo.png) | `completa` | `2026-12-05` · `20:00` | `R$ 20,00` (`2000` centavos) | `0.8886` | `3271.21` |
| `EQUIPE-03` | [cartaz_dezembro_divergente.png](cartazes/cartaz_dezembro_divergente.png) | `completa` | `2026-12-05` · `20:00` | `R$ 80,00` (`8000` centavos) | `0.8863` | `2728.35` |
| `EQUIPE-04` | [cartaz_dezembro_preco_cortado.png](cartazes/cartaz_dezembro_preco_cortado.png) | `incompleta` | `2026-12-05` · `20:00` | `null` (`campos_ausentes: ["preco_ingresso"]`) | `0.8701` | `2618.99` |

Nos cartazes com preço cortado (`NOVO-03` e `EQUIPE-04`), o OCR marcou `status: "incompleta"`, incluiu `"preco_ingresso"` em `campos_ausentes` e manteve `preco_ingresso_centavos: null`, emitindo o aviso para envio de imagem mais nítida ou informação manual do valor sem inventar preço.

---

## 3. Fluxo no navegador — Planejar com custos (OCR + conciliação)

Capturas completas e payloads HTTP salvos em [`evidencias/issue-69/navegador.json`](evidencias/issue-69/navegador.json) e [`evidencias/issue-69/logs.json`](evidencias/issue-69/logs.json). Todos os cenários saíram de `Taguatinga`, data `12/12/2026`, `2` participantes, meio `ônibus`:

1. **Cenário A — Cartaz legível confirmado (`cartaz_sesc_garagem_legivel.png`, orçamento `R$ 80,00`)**
   - `request_id`: `879e03ca98fe41da8d88b0e65346266c` (`HTTP 200`, `13181.27 ms`)
   - `planner_cartaz`: `ocr_status: "completa"`, `confianca_media: 0.8803`
   - `conciliacao_cartaz`: `status: "confirmado"` (`EVT-CUL-teatro-sesc-garagem-913-sul`)
   - Financeiro: `aprovado` — entradas `R$ 40,00` (`R$ 20,00` × 2), transporte `R$ 24,00`, total `R$ 64,00`, saldo `R$ 16,00`.
   - Captura: [03-planejador-cartaz-legivel.png](evidencias/issue-69/03-planejador-cartaz-legivel.png)

2. **Cenário B — Cartaz fora do catálogo com preço cortado (`cartaz_controle_preco_cortado.png`, orçamento `R$ 100,00`)**
   - `request_id`: `944ec97ce38742bbb0a9d04e42f2863b` (`HTTP 200`, `8612.06 ms`)
   - `planner_cartaz`: `ocr_status: "incompleta"`, `confianca_media: 0.8804`
   - `conciliacao_cartaz`: `status: "preco_desconhecido"`, `preco_estimado: null`, `sugestoes: []` (`0` opções aprovadas), exibindo aviso claro pedindo imagem mais nítida ou o valor do ingresso sem chutar orçamento.
   - Captura: [04-planejador-preco-cortado.png](evidencias/issue-69/04-planejador-preco-cortado.png)

3. **Cenário C — Recuperação com cartaz controle legível (`cartaz_controle_legivel.png`, orçamento `R$ 100,00`)**
   - `request_id`: `3537946c9f684446ab00dad1ad71f6ce` (`HTTP 200`, `9867.31 ms`)
   - `planner_cartaz`: `ocr_status: "completa"`, `confianca_media: 0.8794`
   - `conciliacao_cartaz`: `status: "ausente"` (`cartaz-85ac4c8d`, avaliação preliminar baseada no cartaz aguardando confirmação oficial)
   - Financeiro: `aprovado` — entradas `R$ 70,00` (`R$ 35,00` × 2, `tipo_valor: "estimado"`), transporte `R$ 24,00`, total `R$ 94,00`, saldo `R$ 6,00`.
   - Captura: [05-planejador-preco-recuperado.png](evidencias/issue-69/05-planejador-preco-recuperado.png)

---

## 4. Chat + `/api/retrieve` + confirmação de `model_called: true`

As mesmas perguntas enviadas no Chat no Chrome foram consultadas em `POST /api/retrieve` ([`evidencias/issue-69/retrieve.json`](evidencias/issue-69/retrieve.json)) e correlacionadas com os eventos `chat_response` em [`evidencias/issue-69/logs.json`](evidencias/issue-69/logs.json):

| Pergunta | Top `/api/retrieve` | Fonte recuperada | `request_id` (Chat) | `chat_response` (`model_called` / `provider` / `model`) | Duração (`model_elapsed_ms` / `total_elapsed_ms`) | Captura |
| --- | --- | --- | --- | --- | --- | --- |
| `Onde fica a Catedral Metropolitana de Brasília?` | `PSS-002` (`similarity: 0.6867`) | `https://catedral.org.br/` | `03626d00618048b292b5540d5838a943` | `true` · `ollama` · `qwen2.5:3b` | `116673.9 ms` / `122366.37 ms` | [01-chat-catedral-fonte.png](evidencias/issue-69/01-chat-catedral-fonte.png) |
| `Qual o horário de funcionamento e o preço do Museu Nacional da República?` | `PSS-011` (`similarity: 0.7147`) | `https://www.google.com/search?q=Museu+Nacional+da+Rep%C3%BAblica` | `4be39412d7c848a1a78cc02b8cbfa8ef` | `true` · `ollama` · `qwen2.5:3b` | `30570.73 ms` / `36579.59 ms` | [02-chat-museu-nacional.png](evidencias/issue-69/02-chat-museu-nacional.png) |

Ambas as respostas no navegador citaram exatamente os dados e as fontes cadastradas retornadas por `/api/retrieve`, sem invenção de endereço, horário ou preço.

---

## 5. Artefatos gerados

- Relatório: [`evidencia_issue_69.md`](evidencia_issue_69.md)
- Extrações OCR: [`evidencias/issue-69/extracao_ocr.json`](evidencias/issue-69/extracao_ocr.json)
- Configuração `/api/health`: [`evidencias/issue-69/health.json`](evidencias/issue-69/health.json)
- Recuperação `/api/retrieve`: [`evidencias/issue-69/retrieve.json`](evidencias/issue-69/retrieve.json)
- Payloads completos do navegador: [`evidencias/issue-69/navegador.json`](evidencias/issue-69/navegador.json)
- Logs estruturados sem credenciais: [`evidencias/issue-69/logs.json`](evidencias/issue-69/logs.json)
- Cartazes futuros (`12/12/2026`): [`cartaz_sesc_garagem_legivel.png`](evidencias/issue-69/cartaz_sesc_garagem_legivel.png), [`cartaz_controle_legivel.png`](evidencias/issue-69/cartaz_controle_legivel.png), [`cartaz_controle_preco_cortado.png`](evidencias/issue-69/cartaz_controle_preco_cortado.png)
- Capturas no Google Chrome: [`01-chat-catedral-fonte.png`](evidencias/issue-69/01-chat-catedral-fonte.png), [`02-chat-museu-nacional.png`](evidencias/issue-69/02-chat-museu-nacional.png), [`03-planejador-cartaz-legivel.png`](evidencias/issue-69/03-planejador-cartaz-legivel.png), [`04-planejador-preco-cortado.png`](evidencias/issue-69/04-planejador-preco-cortado.png), [`05-planejador-preco-recuperado.png`](evidencias/issue-69/05-planejador-preco-recuperado.png)
