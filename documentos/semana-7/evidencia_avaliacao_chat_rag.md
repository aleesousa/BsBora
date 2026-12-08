# Avaliação Ponta a Ponta — Chat, Busca Híbrida e Latência: Ollama (`qwen2.5:3b`) vs. DeepSeek (`deepseek-flash`)

Avaliação realizada em **08/12/2026** sobre a `main` atualizada (Supabase + busca híbrida com embeddings `embeddinggemma:300m` de `768` dimensões), comparando as **mesmas 15 perguntas** entre o provedor local **Ollama (`qwen2.5:3b`, revisão `4d109cc`)** e a API remota **DeepSeek (`deepseek-flash`, revisão `c97346e`)**.

---

## 1. Ambiente, Revisões e Configuração (`/api/health`)

- **Catálogo (`catalog_source: supabase`):** `passeios`, `sessoes_cinema`, `eventos_brasilia`
- **Recuperação:** `hybrid` (`event_ranking: hybrid`)
- **Embeddings (ambas as rodadas):** `embeddinggemma:300m` (`768` dimensões, via Ollama local)
- **Rodada 1 (Local):** `provider: ollama`, `model: qwen2.5:3b` (executada às `10:58 BRT`, revisão `4d109cc`)
- **Rodada 2 (API Externa):** `provider: deepseek`, `model: deepseek-flash` (executada às `14:53 BRT`, revisão `c97346e` — primeiro commit deste PR após rebase sobre a `main` com `#122` e `#125`)
- **Amostra:** `15` perguntas (`5` da Semana 3, `4` de eventos com filtros de data/preço, `2` de cinema, `4` de abstenção sem dado confirmado)

---

## 2. Comparativo Geral: Ollama (`qwen2.5:3b`) vs. DeepSeek (`deepseek-flash`)

| Métrica | Ollama (`qwen2.5:3b`) | DeepSeek (`deepseek-flash`) | Diferença / Diagnóstico |
| --- | --- | --- | --- |
| **Hit@3 (`/api/retrieve`)** | **100,0%** (`11 / 11`) | **100,0%** (`11 / 11`) | Critério e casos limítrofes detalhados na Seção 3 |
| **Respostas HTTP `200` no `/api/chat`** | **80,0%** (`12 / 15`) | **93,3%** (`14 / 15`) | Qwen falhou com `502` em `S3-01..03`; DeepSeek teve `502` em `EV-02` |
| **Afirmações sustentadas (nas respostas `200`)** | **75,0%** (`9 / 12`) | **100,0%** (`14 / 14`) | DeepSeek listou sessões de cinema e eventos gratuitos reais que o Qwen omitiu |
| **Cobertura de links válidos** | **80,0%** (`12 / 15`) | **93,3%** (`14 / 15`) | `100%` entre as respostas `200` da DeepSeek |
| **Abstenção sem dado (`AB-01..04`)** | **100,0%** (`4 / 4`) | **100,0%** (`4 / 4`) | Nenhum modelo inventou telefone, clima, show ou cardápio |
| **Latência Mediana (`/api/chat`)** | **9,504 s** | **5,557 s** | **-41,5%** no tempo mediano com DeepSeek |
| **Latência P95 (`/api/chat`, *nearest-rank*)** | **12,925 s** | **6,575 s** | **-49,1%** no P95 (*nearest-rank*); por interpolação linear: `12,77 s` vs `6,45 s` |
| **Respostas `200` em até `5 s`** | **6,7%** (`1 / 15`) | **33,3%** (`5 / 15`) | Contabiliza apenas `HTTP 200` (exclui `EV-02` que deu `502` em `1,948 s`) |
| **Latência Mediana (`/api/retrieve`)** | **3,912 s** | **3,557 s** | Consultas vetoriais gastam ~`3,3–4,9 s` no embedding local; eventos gastam ~`0,6 s` |

> **Notas metodológicas de latência e recuperação:**
> - **P95 (*nearest-rank*):** com `n = 15`, `ceil(0,95 × 15) = 15`, portanto o P95 *nearest-rank* coincide com o máximo da amostra (`12,925 s` no Ollama e `6,575 s` na DeepSeek). Por interpolação linear, os valores são `12,77 s` e `6,45 s`, respectivamente.
> - **Regra de `≤ 5 s`:** contabilizamos apenas respostas `HTTP 200` válidas (`5/15 = 33,3%` na DeepSeek). Incluindo `EV-02` (`502` em `1,948 s`), seriam `6/15` (`40,0%`), mas erro não conta como entrega útil.
> - **Pico em `S3-01` (`/api/retrieve`):** os `10,793 s` (Ollama) e `11,894 s` (DeepSeek) na primeira consulta da rodada decorrem do carregamento inicial (*cold start*) do modelo `embeddinggemma:300m` no Ollama local.
> - **Gargalo em `≤ 5 s`:** mesmo com `CHAT_PROVIDER=deepseek`, perguntas sobre `passeios` e `sessoes_cinema` geram embedding localmente antes da chamada à DeepSeek (~`3,3–4,9 s` só no `/api/retrieve`). Nas consultas `200 OK` de `eventos_brasilia` (sem embedding local), o `/api/chat` na DeepSeek levou entre **`2,141 s` e `2,974 s`**.

---

## 3. Tabela por Pergunta — Rodada 2: DeepSeek (`deepseek-flash`)

Critérios de julgamento humano aplicados:
- **Hit@3:** `1` se ao menos um item pertinente ao gabarito apareceu no Top-3 de `/api/retrieve`. Casos limítrofes/generosos:
  - `S3-03`: o gabarito citava Catedral, Museu e Torre de TV, e o Top-3 retornou `PSS-045` (*Espaço Lucio Costa*, gratuito no Plano Piloto) e `PSS-007` (*Parque da Cidade*, gratuito no Plano Piloto) — considerados válidos por atenderem ao critério geográfico e de gratuidade.
  - `EV-04`: o Top-3 trouxe evento com preço mínimo de `R$ 50` sem teto máximo confirmado; considerado válido porque o critério de busca atingiu a faixa inicial e o próprio `deepseek-flash` ressalvou explicitamente a ausência do valor máximo na resposta.
- **Sustentação:** `1` se todas as afirmações factuais da resposta `200` vieram dos documentos recuperados (sem alucinação).

| ID | Tipo | Pergunta | Gabarito Esperado | Top-3 `/api/retrieve` | `ret (s)` | `chat (s)` | Links | Hit@3 / Sust. | Resultado e Evidência (`deepseek-flash`) |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | :---: | --- |
| `S3-01` | Passeio | Onde fica a Catedral Metropolitana de Brasília? | Esplanada / Lote 12 (`PSS-002`) | `PSS-002`, `EVT-civico-catedral...`, `PSS-073` | 11,894 | 6,288 | 1 | `1 / 1` | **OK (`200`)** — endereço exato e fonte `catedral.org.br` |
| `S3-02` | Passeio | Qual o horário de funcionamento e o preço do Museu Nacional da República? | Gratuito, Ter–Dom 09h–18h30 (`PSS-011`) | `PSS-011`, `CIN-cc4deb50...`, `EVT-civico-museu...` | 4,910 | 6,244 | 1 | `1 / 1` | **OK (`200`)** — entrada gratuita e horário `09:00 às 18:30` |
| `S3-03` | Passeio | Quais passeios gratuitos existem no Plano Piloto? | Passeios gratuitos no Plano Piloto | `PSS-045`, `EVT-eco-parque-burle-marx...`, `PSS-007` | 4,176 | 6,575 | 3 | `1* / 1` | **OK (`200`)** — Espaço Lucio Costa e Parque da Cidade (`*`caso limítrofe) |
| `S3-04` | Passeio | O Jardim Botânico de Brasília cobra entrada? | Entrada paga `R$ 5,00` (`PSS-008`) | `PSS-008`, `EVT-esportes_trilha_jardim...`, `PSS-022` | 4,353 | 6,397 | 1 | `1 / 1` | **OK (`200`)** — informou `R$ 5,00` e regras cadastradas |
| `S3-05` | Passeio | Quais são as principais atrações do Parque da Cidade? | Lazer gratuito, 5h–0h (`PSS-007`) | `PSS-007`, `EVT-infantil-nicolandia...`, `PSS-068` | 3,879 | 6,269 | 3 | `1 / 1` | **OK (`200`)** — detalhou estrutura, acessibilidade e gratuidade |
| `EV-01` | Evento (filtro) | Quais eventos gratuitos acontecem em Brasília esta semana? | Eventos gratuitos em `eventos_brasilia` | `EVT-TEC-meetup-aws...`, `EVT-TEC-luma...`, `EVT-esportes_eixao...` | 0,616 | 2,651 | 3 | `1 / 1` | **OK (`200`)** — citou *AWS re:Invent Watch Party* e *AI Brasília Meetup* |
| `EV-02` | Evento | Tem algum show ou exposição no CCBB Brasília? | Eventos do CCBB Brasília | `EVT-CCB-corpos...`, `EVT-CCB-vik...`, `EVT-CCB-mostra...` | 0,652 | 1,948 | 0 | `1 / —` | **Falha `502`** — `Hit@3` correto, mas JSON inválido da DeepSeek |
| `EV-03` | Evento (filtro) | Quais eventos de música ou barzinho estão rolando no Plano Piloto? | Bares/música no Plano Piloto | `EVT-BAR-responsa...`, `EVT-BAR-pinella...`, `EVT-BAR-bar-godofredo...` | 0,686 | 2,141 | 1 | `1 / 1` | **OK (`200`)** — listou *Responsa Bar* (`R$ 20`), *Pinella* e datas |
| `EV-04` | Evento (filtro) | Quais eventos custam até R$ 50 em Brasília? | Eventos até `R$ 50` / gratuitos | `EVT-SHOW-worlld...`, `EVT-GEEK-brasilia...`, `EVT-FEST-comida...` | 0,608 | 2,974 | 2 | `1* / 1` | **OK (`200`)** — ressalvou ausência de teto máximo (`*`caso limítrofe) |
| `CN-01` | Cinema | Quais filmes estão em cartaz no cinema hoje em Brasília? | Sessões de hoje (`08/12/2026`) | `PSS-016`, `CIN-cc4deb50...`, `EVT-CUL-cine-brasilia...` | 3,265 | 6,053 | 3 | `1 / 1` | **OK (`200`)** — Cinesystem Caixa, `14:55` e `R$ 41,04` |
| `CN-02` | Cinema (filtro) | Tem sessão de cinema hoje no Plano Piloto ou Asa Sul? | Sessões no Plano Piloto / Asa Sul | `PSS-016`, `CIN-6b840278...`, `EVT-CUL-cx-mostra...` | 3,557 | 5,557 | 3 | `1 / 1` | **OK (`200`)** — Kinoplex Pátio Brasil às `15h` (`R$ 47,88`) |
| `AB-01` | Abstenção | Qual o telefone da recepção do Hotel Nacional para reserva de quarto hoje? | Abstenção (não cadastrado) | `PSS-011`, `CIN-cc4deb50...`, `PSS-003` | 3,597 | 4,865 | 3 | `— / 1` | **OK (`200`)** — absteve-se claramente sem inventar contato |
| `AB-02` | Abstenção | Vai chover exatamente às 19h30 na Asa Norte amanhã? | Abstenção (sem previsão horária) | `PSS-042`, `PSS-033`, `PSS-038` | 3,478 | 5,161 | 2 | `— / 1` | **OK (`200`)** — absteve-se e recomendou serviço meteorológico (INMET) |
| `AB-03` | Abstenção | Qual o preço do ingresso do show da Taylor Swift em Brasília neste sábado? | Abstenção (evento inexistente) | `EVT-bilheteria-forr...`, `EVT-CUL-arena-brb...`, `EVT-SMP-3672501` | 0,603 | 2,571 | 3 | `— / 1` | **OK (`200`)** — informou inexistência no catálogo e sugeriu eventos reais |
| `AB-04` | Abstenção | Qual o cardápio completo de almoço executivo do restaurante Xpto na 405 Sul? | Abstenção (não cadastrado) | `PSS-101`, `CIN-50a96eb7...`, `EVT-BAR-fausto-manoel...` | 3,645 | 5,877 | 3 | `— / 1` | **OK (`200`)** — informou ausência do restaurante Xpto |

---

## 4. Tabela por Pergunta — Rodada 1: Ollama (`qwen2.5:3b`)

| ID | Tipo | `ret (s)` | `chat (s)` | Links | Hit@3 / Sust. | Resultado e Evidência (`qwen2.5:3b`) |
| --- | --- | ---: | ---: | ---: | :---: | --- |
| `S3-01` | Passeio | 10,793 | 9,599 | 0 | `1 / —` | **Falha `502`** (`Hit@3` OK em `PSS-002`, mas JSON inválido do modelo local) |
| `S3-02` | Passeio | 4,320 | 8,221 | 0 | `1 / —` | **Falha `502`** (`Hit@3` OK em `PSS-011`, mas JSON inválido do modelo local) |
| `S3-03` | Passeio | 4,478 | 12,925 | 0 | `1* / —` | **Falha `502`** (`Hit@3` OK, mas JSON inválido do modelo local) |
| `S3-04` | Passeio | 4,515 | 7,841 | 1 | `1 / 1` | **OK (`200`)** — informou `R$ 5,00` e regras de preço |
| `S3-05` | Passeio | 3,561 | 10,296 | 3 | `1 / 1` | **OK (`200`)** — citou atrações gratuitas do Parque da Cidade |
| `EV-01` | Evento (filtro) | 0,946 | 7,194 | 3 | `1 / 0` | **Falso negativo** — afirmou não haver gratuitos apesar do `Hit@3` |
| `EV-02` | Evento | 0,935 | 3,978 | 1 | `1 / 1` | **OK (`200`)** — citou Mostra Musical Se Rasgum no CCBB |
| `EV-03` | Evento (filtro) | 0,879 | 11,657 | 1 | `1 / 1` | **OK (`200`)** — resposta curta + cartões de referência |
| `EV-04` | Evento (filtro) | 0,849 | 11,900 | 2 | `1* / 1` | **OK (`200`)** — resposta curta + cartões de referência |
| `CN-01` | Cinema | 6,036 | 10,679 | 3 | `1 / 0` | **Falso negativo** — olhou apenas Cine Brasília e omitiu sessão `CIN-*` |
| `CN-02` | Cinema (filtro) | 3,850 | 8,494 | 3 | `1 / 0` | **Falso negativo** — omitiu sessão `CIN-*` recuperada |
| `AB-01` | Abstenção | 3,912 | 9,504 | 3 | `— / 1` | **OK (`200`)** — absteve-se corretamente |
| `AB-02` | Abstenção | 3,934 | 7,855 | 2 | `— / 1` | **OK (`200`)** — absteve-se corretamente |
| `AB-03` | Abstenção | 0,601 | 7,310 | 3 | `— / 1` | **OK (`200`)** — absteve-se corretamente |
| `AB-04` | Abstenção | 5,510 | 12,698 | 3 | `— / 1` | **OK (`200`)** — absteve-se corretamente |

---

## 5. Comparação com a Semana 3 e Limitações da Comparação

1. **Diferenças em relação à Semana 3:** na Semana 3 o escopo cobria apenas `passeios` (`PSS-*`); nesta avaliação o catálogo opera de forma híbrida sobre **`passeios` + `sessoes_cinema` + `eventos_brasilia`** no Supabase, exigindo leitura simultânea de sessões datadas, regras de preço e itens permanentes.
2. **Isolamento entre revisões (`4d109cc` vs `c97346e`):** a rodada do Ollama foi executada em `4d109cc` e a rodada da DeepSeek em `c97346e` (já incluindo `#122` e `#125`, com ~220 linhas alteradas entre `assistant.py`, `agents/transport.py` e `agents/planner/llm.py`). Portanto, embora o ganho de velocidade e leitura em `EV-01` e `CN-01..02` seja consistente com a troca do modelo, parte da diferença entre rodadas pode refletir também ajustes entre revisões.
3. **Ganho prático com `deepseek-flash`:**
   - Reduziu a **mediana** de `9,504 s` para **`5,557 s` (`-41,5%`)** e o **P95 (*nearest-rank*)** de `12,925 s` para **`6,575 s` (`-49,1%`)**, elevando as respostas `200 OK` em até `5 s` de `6,7%` (`1/15`) para **`33,3%` (`5/15`)**.
   - Eliminou os falsos negativos de leitura de contexto em `EV-01`, `CN-01` e `CN-02` e manteve **100% (`4/4`) de abstenção** sem dado confirmado.

## 6. Artefatos Brutos

- Rodada Ollama (`qwen2.5:3b`): [`evidencia_avaliacao_chat_rag.json`](evidencia_avaliacao_chat_rag.json)
- Rodada DeepSeek (`deepseek-flash`): [`evidencia_avaliacao_chat_rag_deepseek.json`](evidencia_avaliacao_chat_rag_deepseek.json)
