# Agente Financeiro

Primeira implementação determinística do especialista financeiro. Pode ser chamada
diretamente em Python ou por `POST /api/agents/financial/evaluate`, com a API local
em execução. Não depende do Ollama, do catálogo nem de serviços externos. A
integração ao fluxo do Orquestrador e ao chat ainda está pendente.

## Entrada

Todos os valores monetários são **inteiros em centavos**: R$ 25,00 corresponde a
`2500`. Não são aceitos números decimais, strings numéricas, booleanos ou valores
negativos. `participantes` deve ser um inteiro positivo.

```json
{
  "participantes": 2,
  "orcamento_disponivel_centavos": 10000,
  "custos": [
    {
      "descricao": "Ingressos",
      "categoria": "entradas",
      "valor_centavos": 3500,
      "incidencia": "por_pessoa"
    },
    {
      "descricao": "Transporte de ida e volta",
      "categoria": "transporte",
      "valor_centavos": 4000,
      "incidencia": "grupo"
    }
  ]
}
```

- Categorias: `entradas`, `transporte`, `alimentacao` e `outros`.
- `por_pessoa`: multiplica o valor pelo número de participantes.
- `grupo`: contabiliza o valor uma única vez.
- Cada item precisa de `descricao` e `categoria`. Valor e incidência desconhecidos
  podem ser omitidos ou enviados como `null`.
- A lista deve incluir **todos os gastos previstos**. Itens de uma categoria podem
  ser repetidos; seus subtotais são somados. Categorias sem gastos na lista valem
  zero. Transporte deve informar o total previsto de ida e volta ou cada trecho
  como um item separado. Não há duplicação automática de trechos.
- `custos: []` confirma que a proposta não tem gastos. Lista ausente ou `null`
  significa custos ainda não informados, e não gratuidade. Um gasto gratuito
  confirmado usa `valor_centavos: 0` e explicita sua incidência.
- Participantes e orçamento também podem ser omitidos ou enviados como `null`
  para receber a indicação de dados insuficientes.

## Saída

O exemplo anterior resulta em entradas de `7000`, transporte de `4000`,
`total_centavos: 11000`, `saldo_restante_centavos: -1000` e
`excedente_orcamento_centavos: 1000`.

- `status`: `aprovado` quando todos os dados estão presentes e o total cabe no
  orçamento, inclusive se o saldo for zero; `revisao_necessaria` quando o total
  excede o orçamento; `dados_insuficientes` quando faltam dados necessários. A
  ausência de dados tem prioridade sobre os demais estados.
- `custos_discriminados`: itens recebidos com a quantidade aplicada e o subtotal
  de cada um, sem modificar a entrada.
- `totais_por_categoria_centavos`: soma de cada categoria; uma categoria com item
  incalculável fica `null`. Sem a lista de custos, todas ficam `null`.
- `total_conhecido_centavos`: soma apenas dos subtotais calculáveis, mesmo com
  dados incompletos. Não representa o total definitivo nesses casos.
- `total_centavos`: soma completa, ou `null` quando a lista não foi informada ou
  há algum item incalculável.
- `saldo_restante_centavos`: orçamento menos total; pode ser negativo. Fica `null`
  quando orçamento ou total são desconhecidos.
- `excedente_orcamento_centavos`: excesso positivo ou zero, se calculável;
  caso contrário, `null`.
- `dados_faltantes`: caminhos dos campos a completar, como
  `custos[0].valor_centavos` ou `participantes`.
- `restricoes_nova_proposta`: teto total, redução mínima em centavos, número de
  participantes a manter e orientações de revisão. No exemplo:

```json
{
  "custo_maximo_total_centavos": 10000,
  "reducao_minima_centavos": 1000,
  "participantes_a_manter": 2,
  "orientacoes": [
    "O custo total da nova proposta deve ser de no máximo 10000 centavos.",
    "Manter os 2 participantes informados.",
    "Reduzir os gastos em pelo menos 1000 centavos.",
    "Recalcular entradas, transporte e demais gastos após alterar a proposta."
  ]
}
```

Os limites permanecem `null` quando não podem ser calculados. Mesmo sem
participantes, gastos de grupo podem ser calculados e apresentados, mas o estado
continua `dados_insuficientes`. Uma proposta alterada deve passar por nova
avaliação; o agente não muda o orçamento ou o número de participantes para
aprovar uma proposta.

Os três estados retornam HTTP 200. Dados inválidos, como custos negativos,
incidências desconhecidas ou campos extras, retornam HTTP 422.

## Uso em Python

```python
from backend.agents import FinancialAgent, FinancialRequest

proposta = FinancialRequest.model_validate({
    "participantes": 2,
    "orcamento_disponivel_centavos": 10000,
    "custos": [
        {"descricao": "Ingressos", "categoria": "entradas",
         "valor_centavos": 3500, "incidencia": "por_pessoa"},
        {"descricao": "Transporte ida e volta", "categoria": "transporte",
         "valor_centavos": 4000, "incidencia": "grupo"},
    ],
})
resultado = FinancialAgent().evaluate(proposta)
print(resultado.model_dump_json(indent=2))
```

Todos os cálculos usam soma, multiplicação e subtração de inteiros em Python,
sem conversão intermediária para ponto flutuante. A entrada já deve estar em
centavos; o agente não interpreta valores em reais. Estimativas, preços e a
completude da lista são responsabilidade de quem prepara a proposta.

## Validação

```sh
.venv/bin/python -m pytest backend/tests/test_financial_agent.py -q
```

Os testes cobrem discriminação, revisão e reavaliação, limites de orçamento,
gratuidade explícita, dados ausentes, validação estrita, precisão inteira e o
contrato HTTP sem dependências externas.

---

# Ferramenta de Lojas e Funcionamento Comercial (`StoresTool`)

Módulo que avalia o status de funcionamento de lojas, feiras e pontos comerciais em Brasília e gera links universais do Google Maps para navegação e descoberta no entorno.

## Como funciona (Arquitetura Híbrida)
1. **Verificação Determinística Local:** Analisa o horário cadastrado do local no BSBora e verifica se está aberto agora (fuso `America/Sao_Paulo`), fechado ou mediante agendamento.
2. **Deep Links Universais do Google Maps:** Constrói links oficiais pré-filtrados (`maps_local`, `maps_lojas_entorno`, `maps_como_chegar`) sem necessidade de chave de API.
3. **Preservação de Grounding:** Se o usuário consultar um local fora do catálogo interno, o sistema informa com transparência que o dado não consta no BSBora e monta a busca em tempo real no Google Maps.

## Endpoint HTTP
`POST /api/agents/stores/check`
Payload:
```json
{
  "termo": "Feira da Torre de TV",
  "regiao_administrativa": "Plano Piloto"
}
```

## Uso em Python
```python
from backend.agents import StoresTool

tool = StoresTool()
resp = tool.check("Feira do Guará")
print(resp.status)              # "aberto" ou "fechado"
print(resp.maps_lojas_entorno)  # Link para ver lojas abertas no Google Maps
```
