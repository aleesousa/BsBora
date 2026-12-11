# Agente Financeiro

Especialista financeiro determinístico. Pode ser chamado
diretamente em Python ou por `POST /api/agents/financial/evaluate`, com a API local
em execução. Não depende do Ollama, do catálogo nem de serviços externos. A
integração ao Planejador está implementada nas duas fases: somente propostas
aprovadas podem virar sugestões confirmáveis ou roteiros. No site, a área
**Planejar com custos** (`#financeiro`) consome essas duas fases, mostra custos e
pendências e só permite selecionar aprovados. O chat geral mantém seu fluxo próprio.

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
- Metadados opcionais, preservados na discriminação: `tipo_valor` (`confirmado`,
  `limite_conservador` ou `estimado`), `fonte` e `observacao`. Um valor `null`
  continua desconhecido independentemente desses metadados. Clientes antigos
  podem continuar usando os mesmos campos e o mesmo endpoint.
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

## Montagem e decisão no Planejador (F-01 a F-05)

O Planejador monta uma proposta por candidato. Usa `preco_aplicavel_centavos`
somente quando Eventos marca `preco_aplicavel_confirmado: true` para o perfil
consultado; na ausência dessa confirmação, usa `preco_maximo_centavos` como limite
conservador cadastrado. Mínimo isolado, inclusive zero, não confirma gratuidade.
Regras de preço seguem em `observacao`; idade e meia-entrada não geram descontos
automáticos. Quem adapta Eventos deve confirmar a tarifa e a incidência para
todos os participantes; tarifas diferentes podem ser consolidadas como custo de grupo.

`PlanRequest.gastos_adicionais` recebe alimentação e outros gastos, inclusive
itens sem valor conhecido. `alimentacao_prevista: true` ou uma refeição mencionada
no pedido acrescenta alimentação desconhecida quando não há item informado.
O roteiro padrão é somente visita e deslocamentos, sem refeição ou compras.
Almoço, jantar, lanche e café da manhã são conferidos separadamente; um item de
almoço não cobre jantar. Para declarar um custo que já reúne todas as refeições,
use a descrição `Alimentação` ou `Alimentação total`.
Uma refeição gratuita exige item explícito de valor zero. A detecção de gastos
em texto é uma proteção adicional; use os campos estruturados para declarar todos
os gastos. A LLM não pode acrescentar uma refeição ou extra fora da composição:
esse roteiro é recusado e substituído pela montagem determinística.

O Transporte pode informar `trechos` com `sentido: ida`, `volta` ou
`ida_e_volta`, valor em centavos e incidência. Esses itens têm precedência sobre
o campo legado `custo_trecho_centavos`. Um total de ida e volta entra uma única
vez; um trecho ausente vira custo desconhecido. Sem trechos explícitos, o valor
legado já é do grupo e a volta é uma estimativa igual à ida, identificada na resposta.

O adaptador real usa `custo_total_centavos` e `distancia_ida_km` do Transporte,
enviando a data ISO da viagem. Para cada modalidade, lança uma única estimativa
de ida e volta para o grupo. O módulo de Transporte aplica a quantidade de
participantes e veículos. Seus avisos acompanham o item em `observacao`.

| Estado | Consequência no Planejador |
| --- | --- |
| `aprovado` | Pode integrar as até três sugestões e ser detalhado |
| `revisao_necessaria` | Busca alternativas com exclusão dos códigos avaliados, novo transporte e nova avaliação |
| `dados_insuficientes` | Expõe campos pendentes; não confirma a opção nem aumenta o orçamento |
| Financeiro indisponível | Preserva a proposta sem resultado e impede confirmação |

`PLANNER_MAX_REVISION_ROUNDS` limita a revisão a zero, uma ou duas rodadas extras
(padrão: duas). O teto e os participantes permanecem os originais. Pode haver zero,
uma ou duas sugestões; a lista nunca é preenchida com opções reprovadas.

Cada entrada de `avaliacoes_financeiras` contém `execution_id`, `codigo`,
`tentativa`, `versao_proposta` (SHA-256), `proposta` e `resultado`. O envoltório fica
no Planejador: o endpoint financeiro mantém sua entrada e saída usuais, com os
metadados opcionais de item. A versão considera pedido, candidato, transporte e
todos os custos; qualquer mudança gera nova versão. As fases se relacionam pelo
`session_id`. O detalhamento recalcula os custos com novo transporte, e retorna
HTTP 409 se a opção deixar de estar aprovada. O plano B tem transporte, versão e
avaliação próprios; uma alternativa coberta cara ou incompleta não é recomendada.

### Proposta completa

```json
{
  "participantes": 2,
  "orcamento_disponivel_centavos": 10000,
  "custos": [
    {"descricao": "Entrada", "categoria": "entradas", "valor_centavos": 2000,
     "incidencia": "por_pessoa", "tipo_valor": "limite_conservador"},
    {"descricao": "Transporte ida", "categoria": "transporte", "valor_centavos": 1100,
     "incidencia": "grupo", "tipo_valor": "estimado"},
    {"descricao": "Transporte volta", "categoria": "transporte", "valor_centavos": 1100,
     "incidencia": "grupo", "tipo_valor": "estimado"},
    {"descricao": "Almoço", "categoria": "alimentacao", "valor_centavos": 1500,
     "incidencia": "por_pessoa", "tipo_valor": "confirmado"}
  ]
}
```

Resultado: `status: aprovado`, `total_centavos: 9200`,
`total_conhecido_centavos: 9200` e `saldo_restante_centavos: 800`. A aprovação é
relativa aos valores informados; os itens de transporte continuam identificados
como estimativas, e a entrada como limite conservador.

### Proposta incompleta

No exemplo acima, trocar somente `custos[3].valor_centavos` por `null` resulta em
`status: dados_insuficientes`, `total_centavos: null`,
`total_conhecido_centavos: 6200`, `saldo_restante_centavos: null` e
`dados_faltantes: ["custos[3].valor_centavos"]`. O subtotal de alimentação fica
`null`; os demais valores e metadados são preservados. A interface deve apresentar
R$ 62,00 como **subtotal conhecido**, junto da pendência de alimentação, e não
como custo final ou confirmação de viabilidade.

## Consulta no site

Com a API em execução, abra `http://127.0.0.1:8000/#financeiro` ou use
**Planejar com custos** no chat ou junto ao orçamento do mês. Informe a data,
o orçamento do passeio para o grupo e todos os gastos adicionais. Valor vazio
significa desconhecido. A tela distingue valores confirmados, limites conservadores
e estimativas, e mostra pendências sem oferecer confirmação de uma opção incompleta.

Selecionar uma opção aprovada chama o detalhamento, que reavalia os custos.
Mudança de preço ou sessão expirada pede nova consulta. Alterar o formulário,
cancelar ou sair da tela impede a aplicação de respostas antigas. O roteiro
consultado nessa área não é gravado automaticamente na agenda mensal.

## Validação

```sh
.venv/bin/python -m pytest backend/tests/test_financial_agent.py backend/tests/test_planner_agent.py backend/tests/test_planner_financial.py -q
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
