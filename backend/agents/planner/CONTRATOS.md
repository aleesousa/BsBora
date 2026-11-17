# Contratos entre o Planejador e os agentes

Este documento registra o que o Planejador **envia** e o que **espera receber** de
cada agente. Ele serve para validar com cada responsável. Os modelos pydantic
oficiais estão em [`../contracts.py`](../contracts.py). Os do Planejador estão em
[`schemas.py`](schemas.py).

Convenção do projeto: **valores monetários em centavos inteiros** (R$ 25,00 = `2500`).

| Agente | Responsável | Interface hoje | Contrato formal |
| --- | --- | --- | --- |
| Eventos | Breno | `EventsAgent(settings).discover(EventsFilter)` (async) | Sim |
| RAG | (dentro de Eventos) | `retrieval.search(SearchRequest, settings, client)` (async) | Sim |
| Clima | (decisão em aberto) | `get_weather_forecast(regiao, data, client)` (async) | Sim |
| Transporte | Larissa | `calcular_transporte(meio, pessoas, origem, destino, domingo)` (síncrono) | **Não** (dict) |
| Financeiro | Alexandre | `FinancialAgent().evaluate(FinancialRequest)` (síncrono) | Sim |

---

## Eventos

**O Planejador envia** (`EventsFilter`). O clima é consultado em paralelo pelo próprio
Planejador, por isso `checar_clima` vai como `false`. `preco_maximo` é o teto **por
pessoa, em reais**, calculado como orçamento ÷ participantes.

```json
{
  "categorias": ["cultura"],
  "criancas": null,
  "acessibilidade": null,
  "preco_maximo": "75.00",
  "data_desejada": "2026-11-22",
  "checar_clima": false,
  "limite": 20
}
```

**O Planejador espera** (`EventsResponse`). Se `status` for `"error"`, conta como falha do agente.

```json
{
  "agente_origem": "eventos",
  "status": "ok",
  "situacao": "ok",
  "total_encontrados": 1,
  "candidatos": [
    {
      "codigo": "museu-nacional",
      "nome": "Museu Nacional da República",
      "descricao": "Exposições de arte contemporânea.",
      "categoria": "cultura",
      "regiao_administrativa": "Plano Piloto",
      "endereco": "Setor Cultural Sul, Lote 2",
      "horarios": "09:00-18:30",
      "preco_minimo_centavos": 0,
      "preco_maximo_centavos": 0,
      "custo_base_tipo": "por_pessoa",
      "ambiente": "coberto",
      "duracao_estimada_minutos": 120,
      "fonte_url": "https://...",
      "verificado_em": "2026-11-01",
      "tipo": "passeio"
    }
  ],
  "previsao_clima": null,
  "filtros_aplicados": { "...": "eco do filtro enviado" },
  "mensagens_aviso": []
}
```

Campos que o Planejador usa: `codigo`, `nome`, `descricao`, `regiao_administrativa`,
`endereco` (destino do Transporte), `preco_minimo_centavos`, `custo_base_tipo`, `ambiente`
(`"coberto"` define o plano B), `tipo`, `horarios`, `duracao_estimada_minutos` e `fonte_url`.

---

## RAG

**O Planejador envia** (`SearchRequest`):

```json
{ "message": "Quero um passeio cultural no domingo", "preferred_dates": ["2026-11-22"] }
```

**O Planejador espera** (`SearchResult`). Usa apenas a **ordem** dos `codigo` em `matches`
para ordenar os candidatos do Eventos.

```json
{
  "status": "ok",
  "matches": [
    { "codigo": "museu-nacional", "title": "Museu Nacional da República", "similarity": 0.71, "metadata": {} }
  ]
}
```

---

## Clima

**O Planejador envia:** `regiao` = origem do usuário (ex.: `"Taguatinga"`) e `data` = `2026-11-22`.

**O Planejador espera** (`WeatherForecast`). `chove: true` faz os passeios cobertos
virem primeiro. `aviso` é repassado ao usuário.

```json
{
  "regiao": "Taguatinga",
  "data": "2026-11-22",
  "status": "disponivel",
  "temperatura_maxima": 29.0,
  "temperatura_minima": 18.0,
  "probabilidade_chuva": 60,
  "precipitacao_mm": 4.0,
  "descricao_clima": "Pancadas de chuva",
  "chove": true,
  "recomendacao_ambiente": "coberto",
  "aviso": "Atenção ao clima em Taguatinga: ..."
}
```

---

## Transporte

**O Planejador envia**, por candidato (argumentos posicionais). O destino é a
**Região Administrativa** do passeio, porque o Nominatim não encontrou os
endereços completos do catálogo (ex.: "SDS Bloco C, Edifício Conchita de Moraes,
Conic"). O endereço só é usado quando a RA vem como "Não informada".

```json
{
  "meio_de_transporte": "onibus",
  "pessoas": 2,
  "origem": "Taguatinga",
  "destino": "Plano Piloto",
  "is_domingo_ou_feriado": true
}
```

**Hoje o agente devolve** um dict com custo em **reais (float)**, só da ida:

```json
{ "meio": "onibus", "distancia_km": 21.4, "tempo_estimado_min": 28, "custo_total_brl": 0.0 }
```

Em caso de erro, devolve `{"erro": "mensagem"}`, e o Planejador trata isso como falha.

**O Planejador normaliza para** `TransportEstimate` (centavos inteiros):

```json
{ "meio": "onibus", "distancia_km": 21.4, "tempo_estimado_min": 28, "custo_trecho_centavos": 0 }
```

Para validar com a Larissa:
1. Devolver `custo_centavos: int` em vez de `custo_total_brl: float`, seguindo a convenção do Financeiro.
2. Devolver ida e volta, ou deixar explícito que é só a ida (hoje o Planejador estima a volta igual à ida).
3. Considerar feriados, além do domingo (o Planejador hoje só detecta domingo).
4. `requests==2.34.2` já foi adicionado a `backend/requirements.txt`. Avaliar a troca por `httpx`, que já é dependência.
5. Criar um modelo pydantic em `contracts.py` e uma versão async, para não bloquear threads.
6. Melhorar a busca de endereços completos (ex.: tentar o endereço e cair para a RA), ou aceitar coordenadas do catálogo.
7. Fazer cache das coordenadas da origem, que hoje é geocodificada de novo a cada candidato.

---

## Financeiro

**O Planejador envia** (`FinancialRequest`), por candidato. Valores desconhecidos vão
como `null`, nunca como zero.

```json
{
  "participantes": 2,
  "orcamento_disponivel_centavos": 15000,
  "custos": [
    { "descricao": "Entrada: Museu Nacional da República", "categoria": "entradas",
      "valor_centavos": 0, "incidencia": "por_pessoa" },
    { "descricao": "Transporte (ida)", "categoria": "transporte",
      "valor_centavos": 0, "incidencia": "grupo" },
    { "descricao": "Transporte (volta, estimada igual à ida)", "categoria": "transporte",
      "valor_centavos": 0, "incidencia": "grupo" }
  ]
}
```

**O Planejador espera** (`FinancialResponse`). Usa `status` e `total_centavos`, e repassa a
resposta inteira no roteiro (`custos`).

```json
{
  "status": "aprovado",
  "total_centavos": 0,
  "saldo_restante_centavos": 15000,
  "excedente_orcamento_centavos": 0,
  "dados_faltantes": [],
  "custos_discriminados": ["..."],
  "totais_por_categoria_centavos": { "entradas": 0, "transporte": 0, "alimentacao": 0, "outros": 0 },
  "total_conhecido_centavos": 0,
  "restricoes_nova_proposta": { "...": "..." }
}
```

Alimentação ainda não é enviada: falta definir quem estima esse custo.

---

## Planejador (para o frontend)

### `POST /api/agents/planner/planejar`

```json
{
  "session_id": null,
  "mensagem": "Quero um passeio cultural no domingo",
  "origem": "Taguatinga",
  "data": "2026-11-22",
  "participantes": 2,
  "orcamento_centavos": 15000,
  "meio_transporte": "onibus",
  "categorias": [],
  "criancas": null,
  "acessibilidade": null
}
```

```json
{
  "session_id": "b5979791252e4274bf8e58b00c6cc955",
  "sugestoes": [
    {
      "opcao": 1, "codigo": "museu-nacional", "nome": "Museu Nacional da República",
      "motivo": "Coberto, gratuito e combina com o interesse por cultura.",
      "regiao_administrativa": "Plano Piloto", "ambiente": "coberto",
      "preco_entrada_centavos": 0,
      "transporte": { "meio": "onibus", "distancia_km": 21.4, "tempo_estimado_min": 28, "custo_trecho_centavos": 0 },
      "custo_total_centavos": 0, "status_financeiro": "aprovado", "fonte_url": "https://..."
    }
  ],
  "clima": { "...": "WeatherForecast" },
  "agentes": [
    { "agente": "eventos", "situacao": "ok", "fonte": "real", "duracao_ms": 412, "detalhe": null },
    { "agente": "transporte", "situacao": "timeout", "fonte": "real", "duracao_ms": 10002, "detalhe": "Sem resposta em 10s." }
  ],
  "avisos": ["Agente Transporte indisponível: o Planejador seguiu sem parte dos dados dele."],
  "llm": "ollama"
}
```

### `POST /api/agents/planner/detalhar`

```json
{ "session_id": "b5979791252e4274bf8e58b00c6cc955", "opcao": 1 }
```

```json
{
  "session_id": "b5979791252e4274bf8e58b00c6cc955",
  "opcao": 1,
  "passeio": { "...": "a Suggestion escolhida" },
  "data": "2026-11-22",
  "participantes": 2,
  "etapas": [
    { "horario": "09:00", "atividade": "Saída de ônibus", "observacao": "Cerca de 28 min de deslocamento." },
    { "horario": "09:28", "atividade": "Chegada em Museu Nacional da República", "observacao": "09:00-18:30" },
    { "horario": "11:28", "atividade": "Retorno para casa", "observacao": null }
  ],
  "custos": { "...": "FinancialResponse" },
  "plano_b_chuva": { "codigo": "museu-nacional", "nome": "Museu Nacional da República",
                     "descricao": "O passeio escolhido já é coberto; a chuva não deve atrapalhar a visita." },
  "clima": { "...": "WeatherForecast" },
  "avisos": [],
  "llm": "deterministico"
}
```

Erros: `404` quando a sessão não existe ou expirou; `400` quando o pedido contém
tentativa de prompt injection; `422` quando os dados são inválidos.
