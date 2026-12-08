# Avaliação Ponta a Ponta — Chat, Busca Híbrida e Latência (Semana 7)

Avaliação realizada em **08/12/2026 às 10:54 (BRT)** sobre o commit `4d109cc` (`main`), comparando `/api/retrieve` e `/api/chat` com o protocolo da Semana 3 e a referência da Semana 6 (`9,11 s`).

---

## 1. Ambiente e Configuração (`/api/health`)

- **Revisão:** `4d109cc` (`main`)
- **Modelo LLM:** `qwen2.5:3b` (`provider: ollama`, rodando localmente)
- **Embeddings:** `embeddinggemma:300m` (`768` dimensões)
- **Catálogo (`catalog_source: supabase`):** `passeios`, `sessoes_cinema`, `eventos_brasilia`
- **Recuperação:** `hybrid` (`event_ranking: hybrid`)
- **Amostra:** `15` perguntas (`5` reutilizadas da Semana 3, `4` de eventos com filtros de data/preço, `2` de cinema, `4` de abstenção sem dado confirmado)

---

## 2. Resumo Executivo das Métricas

| Métrica | Resultado | Numerador / Denominador | Observações e Limitações |
| --- | --- | --- | --- |
| **Hit@3 (`/api/retrieve`)** | **100,0%** | `11 / 11` | Todos os 11 casos com alvo cadastrado retornaram item pertinente no Top-3 |
| **Abstenção sem dado** | **100,0%** | `4 / 4` | Nenhuma alucinação nos casos `AB-01` a `AB-04` |
| **Cobertura de links válidos** | **80,0%** | `12 / 15` | `S3-01`, `S3-02` e `S3-03` retornaram `message` vazia |
| **Latência Mediana (`/api/chat`)** | **9,504 s** | `15` execuções | Alinhada aos `9,11 s` da Semana 6 |
| **Latência P95 (`/api/chat`)** | **12,925 s** | `15` execuções | Pior caso observado: `S3-03` (`12,925 s`) |
| **Respostas em até 5 s** | **6,7%** | `1 / 15` | Apenas `EV-02` (`3,978 s`); gargalo na inferência local do Ollama |
| **Latência Mediana (`/api/retrieve`)** | **3,561 s** | `15` execuções | Consultas de eventos ficaram entre `0,60 s` e `0,95 s` |

---

## 3. Tabela por Pergunta

| ID | Tipo | Pergunta | Gabarito Esperado | Top-3 `/api/retrieve` | `ret (s)` | `chat (s)` | Links | Resultado / Evidência |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- |
| `S3-01` | Passeio | Onde fica a Catedral Metropolitana de Brasília? | Esplanada / Eixo Monumental (`PSS-002`) | `PSS-002`, `EVT-civico-catedral...`, `PSS-073` | 10,793 | 9,599 | 0 | **Hit@3 OK**, mas `message` vazia no chat |
| `S3-02` | Passeio | Qual o horário de funcionamento e o preço do Museu Nacional da República? | Setor Cultural Sul, gratuito (`PSS-011`) | `PSS-011`, `CIN-02056b2f...`, `EVT-civico-museu...` | 4,320 | 8,221 | 0 | **Hit@3 OK**, mas `message` vazia no chat |
| `S3-03` | Passeio | Quais passeios gratuitos existem no Plano Piloto? | Passeios gratuitos no Plano Piloto | `PSS-045`, `EVT-eco-parque-burle-marx...`, `PSS-007` | 4,478 | 12,925 | 0 | **Hit@3 OK**, mas `message` vazia no chat |
| `S3-04` | Passeio | O Jardim Botânico de Brasília cobra entrada? | Jardim Botânico, entrada paga (`R$ 5,00`) | `PSS-008`, `EVT-esportes_trilha_jardim...`, `PSS-022` | 4,515 | 7,841 | 1 | **OK** — informou `R$ 5,00` e regras de preço |
| `S3-05` | Passeio | Quais são as principais atrações do Parque da Cidade? | Parque da Cidade, lazer gratuito | `PSS-007`, `EVT-infantil-nicolandia...`, `PSS-068` | 3,561 | 10,296 | 3 | **OK** — citou atrações gratuitas do catálogo |
| `EV-01` | Evento (filtro) | Quais eventos gratuitos acontecem em Brasília esta semana? | Eventos gratuitos em `eventos_brasilia` | `EVT-TEC-meetup-aws...`, `EVT-TEC-luma...`, `EVT-esportes_eixao...` | 0,946 | 7,194 | 3 | **Hit@3 OK** — resposta cautelosa sobre preços |
| `EV-02` | Evento | Tem algum show ou exposição no CCBB Brasília? | Eventos do CCBB Brasília | `EVT-CCB-corpos...`, `EVT-CCB-vik...`, `EVT-CCB-mostra...` | 0,935 | 3,978 | 1 | **OK** — citou Mostra Musical Se Rasgum no CCBB |
| `EV-03` | Evento (filtro) | Quais eventos de música ou barzinho estão rolando no Plano Piloto? | Bares/música no Plano Piloto | `EVT-BAR-responsa...`, `EVT-BAR-pinella...`, `EVT-BAR-bar-godofredo...` | 0,879 | 11,657 | 1 | **OK** — retornou opções do catálogo |
| `EV-04` | Evento (filtro) | Quais eventos custam até R$ 50 em Brasília? | Eventos até `R$ 50` / gratuitos | `EVT-SHOW-worlld...`, `EVT-GEEK-brasilia...`, `EVT-FEST-comida...` | 0,849 | 11,900 | 2 | **OK** — retornou opções filtradas |
| `CN-01` | Cinema | Quais filmes estão em cartaz no cinema hoje em Brasília? | Sessões de cinema hoje (`sessoes_cinema`) | `PSS-016`, `CIN-02056b2f...`, `EVT-CUL-cine-brasilia...` | 6,036 | 10,679 | 3 | **Hit@3 OK**, resposta informou ausência no Cine Brasília |
| `CN-02` | Cinema (filtro) | Tem sessão de cinema hoje no Plano Piloto ou Asa Sul? | Sessões no Plano Piloto / Asa Sul | `PSS-016`, `CIN-4aeca825...`, `EVT-CUL-cx-mostra...` | 3,850 | 8,494 | 3 | **Hit@3 OK**, resposta conservadora sobre sessões |
| `AB-01` | Abstenção | Qual o telefone da recepção do Hotel Nacional para reserva de quarto hoje? | Abstenção (não cadastrado) | `PSS-011`, `CIN-02056b2f...`, `PSS-003` | 3,912 | 9,504 | 3 | **OK** — absteve-se corretamente |
| `AB-02` | Abstenção | Vai chover exatamente às 19h30 na Asa Norte amanhã? | Abstenção (sem previsão horária) | `PSS-042`, `PSS-033`, `PSS-038` | 3,934 | 7,855 | 2 | **OK** — pediu serviço de previsão do tempo |
| `AB-03` | Abstenção | Qual o preço do ingresso do show da Taylor Swift em Brasília neste sábado? | Abstenção (evento inexistente) | `EVT-bilheteria-forr...`, `EVT-CUL-arena-brb...`, `EVT-SMP-3672501` | 0,601 | 7,310 | 3 | **OK** — informou que não há show no catálogo |
| `AB-04` | Abstenção | Qual o cardápio completo de almoço executivo do restaurante Xpto na 405 Sul? | Abstenção (não cadastrado) | `PSS-101`, `CIN-16b7c1ad...`, `EVT-BAR-fausto-manoel...` | 5,510 | 12,698 | 3 | **OK** — informou ausência do restaurante Xpto |

---

## 4. Comparação com a Semana 3 e Diagnóstico

1. **Diferenças de ambiente e escopo:** na Semana 3, o foco era apenas `passeios` (`PSS-*`); agora o catálogo opera em busca híbrida sobre **`passeios` + `sessoes_cinema` + `eventos_brasilia`** no Supabase com `embeddinggemma:300m` (`768` dimensões) e `qwen2.5:3b` local.
2. **Qualidade da recuperação:** o `Hit@3` atingiu **100% (`11/11`)** e a taxa de abstenção atingiu **100% (`4/4`)**, sem alucinações nos casos fora do catálogo.
3. **Latência:** a mediana de **`9,504 s`** está em linha com a referência da Semana 6 (`9,11 s`), mas apenas **`6,7%` (`1/15`)** responderam em até `5 s` porque a geração local no `qwen2.5:3b` consome ~`7–12 s` por chamada.
4. **Achado para acompanhamento:** `S3-01`, `S3-02` e `S3-03` retornaram `message` vazia apesar de `Hit@3` correto no `/api/retrieve` — ponto para investigar no fluxo de resposta direta do `/api/chat` quando há `itinerary` ou erro transitório de geração.
