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
| Clima | Ferramenta auxiliar | `get_weather_forecast(regiao, data, client)` (async) | Sim |
| Transporte | Larissa | `calcular_transporte(meio, pessoas, origem, destino, data_viagem)` (síncrono) | Dict normalizado pelo Planejador |
| Financeiro | Alexandre | `FinancialAgent().evaluate(FinancialRequest)` (síncrono) | Sim |

---

## Eventos

**O Planejador envia** (`EventsFilter`). O clima é consultado em paralelo pelo próprio
Planejador, por isso `checar_clima` vai como `false`. `preco_maximo` recebe um
limite amplo em reais, igual ao orçamento total: dividir antes por participantes
excluiria indevidamente entradas com incidência coletiva. Esse filtro preliminar
não aprova custos: o Financeiro decide com preço aplicável, incidência e todos os gastos.
Nas revisões, `exclude_codigos` inclui todos os candidatos avaliados, e
`execution_id` identifica a execução que originou a busca.

```json
{
  "categorias": ["cultura"],
  "criancas": null,
  "acessibilidade": null,
  "preco_maximo": "150.00",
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
`endereco`, `preco_minimo_centavos`, `preco_maximo_centavos`,
`preco_aplicavel_centavos`, `preco_aplicavel_confirmado`, `custo_base_tipo`, `ambiente`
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
  "data_viagem": "2026-11-22"
}
```

**O agente devolve** um dict com custo em **centavos inteiros para o grupo**:

```json
{ "meio": "onibus", "distancia_ida_km": 21.4, "tempo_estimado_min": 28, "custo_total_centavos": 0, "gratuidade_aplicada": true, "aviso": "Tempo estimado baseado em rotas de carro." }
```

Em caso de erro, devolve `{"erro": "mensagem"}`, e o Planejador trata isso como falha.

**O Planejador normaliza para** `TransportEstimate` (centavos inteiros):

```json
{
  "meio": "onibus", "distancia_km": 21.4, "tempo_estimado_min": 28,
  "trechos": [
    { "sentido": "ida", "valor_centavos": 0, "incidencia": "grupo", "tipo_valor": "estimado" },
    { "sentido": "volta", "valor_centavos": 0, "incidencia": "grupo", "tipo_valor": "estimado" }
  ]
}
```

O adaptador envia `pedido.data.isoformat()`, preserva `distancia_ida_km` como
`distancia_km` e usa `custo_total_centavos` sem conversão monetária. Carro, moto
e aplicativo já calculam a distância de ida e volta: entram como um único item
`ida_e_volta`. Ônibus retorna uma tarifa de um trecho para o grupo; entram dois
itens, com a volta estimada na mesma tarifa. Nenhum modo multiplica participantes
novamente. O aviso de tempo de ônibus baseado em carro é preservado nas observações.

Gratuidade fica a cargo de `verificar_gratuidade` do Transporte, que atualmente
reconhece domingos e uma lista limitada de datas; isso não comprova cobertura
completa de feriados. Permanecem os trabalhos de cache, controle compartilhado de
requisições, destinos exatos e cancelamento de chamadas bloqueantes. Os timeouts
internos de 20 s e as repetições podem ultrapassar o timeout externo do Planejador;
esta adaptação não altera esses limites nem elimina threads após cancelamento.

O consumidor financeiro já aceita `TransportEstimate.trechos` como alternativa
ao campo legado. A lista tem no máximo dois itens, cada um com `sentido`
(`ida`, `volta` ou `ida_e_volta`), `valor_centavos`, `incidencia` (`grupo` ou
`por_pessoa`), `tipo_valor`, `fonte` e `observacao`. Trechos explícitos têm precedência sobre
`custo_trecho_centavos`: um total de ida e volta não é duplicado. Trecho faltante
vira custo desconhecido; repetição de sentidos e sobreposição com `ida_e_volta`
são rejeitadas. O adaptador real usa esses trechos explícitos. O campo legado
`custo_trecho_centavos` continua aceito para mocks e consumidores antigos que
informam somente a ida do grupo.

---

## Financeiro

**O Planejador envia** (`FinancialRequest`), por candidato. Valores desconhecidos vão
como `null`, nunca como zero.

Para entradas, usa a tarifa de `preco_aplicavel_centavos` somente se
`preco_aplicavel_confirmado` for verdadeiro para o perfil atual. Caso contrário,
usa o máximo cadastrado como limite conservador; mínimo isolado é insuficiente,
inclusive quando zero. Não presume descontos por idade ou condições promocionais.
Regras, fonte e natureza do valor acompanham o item.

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

**O Planejador espera** (`FinancialResponse`). Repassa a resposta inteira nas
sugestões e no roteiro (`custos`). A decisão é obrigatória:

| Estado | Ação |
| --- | --- |
| `aprovado` | Permite selecionar e detalhar; a aprovação pode depender de estimativas identificadas |
| `revisao_necessaria` | Busca outra opção com novo transporte e nova avaliação, respeitando o limite de rodadas |
| `dados_insuficientes` | Solicita os campos de `dados_faltantes`; somente `total_conhecido_centavos` é calculável como subtotal |
| Sem resposta | Não confirma a opção |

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

`alimentacao_prevista` e `gastos_adicionais` no pedido declaram alimentação e
outros gastos. Refeição citada no texto também gera item pendente se faltar custo.
O fluxo padrão contém somente a visita e deslocamentos. A LLM não pode acrescentar
alimentação ou extras fora da proposta; esse roteiro é rejeitado. Custo zero
precisa ser explícito, com incidência. O Financeiro não inventa estimativas de refeições.

Revisões mantêm participantes e orçamento originais. `PLANNER_MAX_REVISION_ROUNDS`
permite de zero a duas rodadas adicionais (padrão duas). A redução mínima e o
teto vêm de `restricoes_nova_proposta`; os custos da opção anterior não são
reutilizados. Nenhuma quantidade mínima de sugestões justifica incluir reprovações.

`PlanResponse.avaliacoes_financeiras` e `Itinerary.avaliacoes_financeiras` trazem
o envoltório `FinancialAssessment`: `execution_id`, `codigo`, `versao_proposta`
(SHA-256 dos dados que originaram o cálculo), `tentativa`, `proposta` e `resultado`.
O contrato de `POST /api/agents/financial/evaluate` continua compatível; a correlação
fica fora dele. Em cada custo, `tipo_valor`, `fonte` e `observacao` são opcionais.

O detalhamento consulta Transporte e Financeiro novamente para o passeio e as
alternativas cobertas. Alteração que retire a aprovação retorna HTTP 409 e exige
novo planejamento. `plano_b_chuva` inclui transporte, custos e versão próprios;
alternativa cara ou incompleta não é recomendada. A descrição permanece ligada
ao código validado. Exemplos completos e incompletos: [Financeiro](../README.md).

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
  "llm": "ollama",
  "modelo_planejador": "bsbora-chat:4b",
  "analises_eventos": [
    { "tentativa": 0, "modelo": "bsbora-chat:4b", "selecao": [
      { "codigo": "museu-nacional", "campo_evidencia": "ambiente", "evidencia": "coberto", "fonte_url": "https://..." }
    ] }
  ],
  "orientacoes_financeiras": [
    { "tentativa": 0, "modelo": "bsbora-chat:4b", "codigo": "museu-nacional", "prioridade": "priorizar_aprovada" }
  ]
}
```

`analises_eventos` vincula a seleção do modelo a evidências do catálogo.
`orientacoes_financeiras` vincula a prioridade escolhida pelo modelo a uma
avaliação por código. Os custos e o status calculados ficam em
`avaliacoes_financeiras`. Os registros dos especialistas contêm as respostas
validadas do Ollama. O campo `avisos` informa os fallbacks.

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

Erros: `409` quando não há aprovação financeira atual para detalhar;
`404` quando a sessão não existe ou expirou; `400` quando o pedido contém
tentativa de prompt injection; `422` quando os dados são inválidos.

No site, `#financeiro` consome as duas fases, mantém o `session_id` entre consulta
e seleção e exibe composição, estimativas e pendências. Propostas incompletas ou
reprovadas não têm botão de seleção. Sessão expirada (404) ou perda de aprovação
(409) exige nova consulta; alterações/cancelamento invalidam respostas pendentes.
O chat geral continua em `/api/chat`, e a agenda mensal mantém seu fluxo próprio.
