import json

from fastapi.testclient import TestClient
import httpx
import pytest
from pydantic import ValidationError

from backend.agents import FinancialAgent, FinancialRequest
from backend.config import Settings
from backend.main import create_app


@pytest.fixture
def proposal():
    return {
        "participantes": 3,
        "orcamento_disponivel_centavos": 20000,
        "custos": [
            {"descricao": "Ingressos", "categoria": "entradas", "valor_centavos": 2500, "incidencia": "por_pessoa"},
            {"descricao": "Transporte ida e volta", "categoria": "transporte", "valor_centavos": 4000, "incidencia": "grupo"},
            {"descricao": "Lanche", "categoria": "alimentacao", "valor_centavos": 1500, "incidencia": "por_pessoa"},
            {"descricao": "Estacionamento", "categoria": "outros", "valor_centavos": 1000, "incidencia": "grupo"},
        ],
    }


def evaluate(payload):
    return FinancialAgent().evaluate(FinancialRequest.model_validate(payload))


def test_mixed_costs_are_itemized_and_group_costs_are_counted_once(proposal):
    result = evaluate(proposal)

    assert result.status == "aprovado"
    assert result.total_centavos == result.total_conhecido_centavos == 17000
    assert result.saldo_restante_centavos == 3000
    assert result.excedente_orcamento_centavos == 0
    assert result.dados_faltantes == []
    assert result.totais_por_categoria_centavos == {
        "entradas": 7500, "transporte": 4000, "alimentacao": 4500, "outros": 1000,
    }
    assert [cost.quantidade for cost in result.custos_discriminados] == [3, 1, 3, 1]
    assert [cost.subtotal_centavos for cost in result.custos_discriminados] == [7500, 4000, 4500, 1000]


@pytest.mark.parametrize("budget,status,balance,excess", [
    (17000, "aprovado", 0, 0),
    (16999, "revisao_necessaria", -1, 1),
    (0, "revisao_necessaria", -17000, 17000),
])
def test_budget_boundary_and_numeric_revision_constraints(proposal, budget, status, balance, excess):
    proposal["orcamento_disponivel_centavos"] = budget
    result = evaluate(proposal)

    assert result.status == status
    assert result.saldo_restante_centavos == balance
    assert result.excedente_orcamento_centavos == excess
    constraints = result.restricoes_nova_proposta
    assert constraints.custo_maximo_total_centavos == budget
    assert constraints.reducao_minima_centavos == excess
    assert constraints.participantes_a_manter == 3


def test_new_proposal_is_evaluated_again_after_revision(proposal):
    proposal["orcamento_disponivel_centavos"] = 10000
    agent = FinancialAgent()
    rejected = agent.evaluate(FinancialRequest.model_validate(proposal))
    assert rejected.status == "revisao_necessaria"
    assert rejected.restricoes_nova_proposta.reducao_minima_centavos == 7000

    proposal["custos"][0]["valor_centavos"] = 0
    approved = agent.evaluate(FinancialRequest.model_validate(proposal))
    assert approved.status == "aprovado"
    assert approved.total_centavos == 9500
    assert approved.saldo_restante_centavos == 500
    assert rejected.total_centavos == 17000


@pytest.mark.parametrize("costs", [[], [
    {"descricao": "Passeio gratuito", "categoria": "entradas", "valor_centavos": 0, "incidencia": "por_pessoa"},
]])
def test_explicitly_free_proposal_with_zero_budget(costs):
    result = evaluate({"participantes": 2, "orcamento_disponivel_centavos": 0, "custos": costs})
    assert result.status == "aprovado"
    assert result.total_centavos == result.saldo_restante_centavos == result.excedente_orcamento_centavos == 0


@pytest.mark.parametrize("field", ["participantes", "orcamento_disponivel_centavos", "custos"])
@pytest.mark.parametrize("use_null", [True, False])
def test_missing_context_requires_data_instead_of_approval(proposal, field, use_null):
    if use_null:
        proposal[field] = None
    else:
        del proposal[field]
    result = evaluate(proposal)

    assert result.status == "dados_insuficientes"
    assert result.dados_faltantes == [field]
    assert result.saldo_restante_centavos is None
    assert result.excedente_orcamento_centavos is None
    if field != "orcamento_disponivel_centavos":
        assert result.total_centavos is None
    else:
        assert result.total_centavos == 17000


@pytest.mark.parametrize("field", ["valor_centavos", "incidencia"])
@pytest.mark.parametrize("use_null", [True, False])
def test_unknown_cost_does_not_become_zero(proposal, field, use_null):
    if use_null:
        proposal["custos"][0][field] = None
    else:
        del proposal["custos"][0][field]
    result = evaluate(proposal)

    assert result.status == "dados_insuficientes"
    assert result.dados_faltantes == [f"custos[0].{field}"]
    assert result.total_centavos is None
    assert result.total_conhecido_centavos == 9500
    assert result.custos_discriminados[0].subtotal_centavos is None
    assert result.totais_por_categoria_centavos["entradas"] is None
    assert result.saldo_restante_centavos is None
    assert result.excedente_orcamento_centavos is None
    assert result.restricoes_nova_proposta.reducao_minima_centavos is None


@pytest.mark.parametrize("unknown_first", [True, False])
def test_unknown_item_keeps_category_incomplete_even_with_known_items(proposal, unknown_first):
    unknown = {"descricao": "Entrada não confirmada", "categoria": "entradas", "incidencia": "grupo"}
    proposal["custos"].insert(0 if unknown_first else len(proposal["custos"]), unknown)
    result = evaluate(proposal)
    assert result.status == "dados_insuficientes"
    assert result.total_conhecido_centavos == 17000
    assert result.totais_por_categoria_centavos["entradas"] is None
    assert result.totais_por_categoria_centavos["transporte"] == 4000


def test_no_input_returns_all_missing_fields_without_fabricating_totals():
    result = evaluate({})
    assert result.status == "dados_insuficientes"
    assert result.dados_faltantes == ["participantes", "orcamento_disponivel_centavos", "custos"]
    assert result.total_centavos is None
    assert result.total_conhecido_centavos == 0
    assert all(value is None for value in result.totais_por_categoria_centavos.values())


def test_missing_participants_allows_known_group_costs_but_prevents_approval(proposal):
    del proposal["participantes"]
    proposal["custos"] = [cost for cost in proposal["custos"] if cost["incidencia"] == "grupo"]
    result = evaluate(proposal)
    assert result.status == "dados_insuficientes"
    assert result.total_centavos == result.total_conhecido_centavos == 5000
    assert result.saldo_restante_centavos == 15000


def test_data_insufficiency_takes_priority_over_known_overspending(proposal):
    proposal["orcamento_disponivel_centavos"] = 1
    proposal["custos"][0]["valor_centavos"] = None
    result = evaluate(proposal)
    assert result.status == "dados_insuficientes"
    assert result.total_conhecido_centavos == 9500
    assert result.excedente_orcamento_centavos is None


def test_integer_precision_is_preserved_in_calculation_and_json(proposal):
    large_amount = 2**53 + 1
    proposal["custos"] = [
        {"descricao": "Custo preciso", "categoria": "outros", "valor_centavos": large_amount, "incidencia": "por_pessoa"},
        {"descricao": "Um centavo", "categoria": "outros", "valor_centavos": 1, "incidencia": "grupo"},
    ]
    proposal["orcamento_disponivel_centavos"] = large_amount * 3 + 2
    result = evaluate(proposal)
    assert result.total_centavos == large_amount * 3 + 1
    assert result.totais_por_categoria_centavos["outros"] == large_amount * 3 + 1
    assert result.saldo_restante_centavos == 1
    assert json.loads(result.model_dump_json())["total_centavos"] == large_amount * 3 + 1


@pytest.mark.parametrize("field,invalid", [
    ("participantes", 0), ("participantes", -1), ("participantes", True),
    ("participantes", 2.0), ("participantes", "2"),
    ("orcamento_disponivel_centavos", -1), ("orcamento_disponivel_centavos", False),
    ("orcamento_disponivel_centavos", 100.0), ("orcamento_disponivel_centavos", "100"),
    ("valor_centavos", -1), ("valor_centavos", True),
    ("valor_centavos", 10.5), ("valor_centavos", 100.0), ("valor_centavos", "100"),
    ("incidencia", "por_grupo"), ("categoria", "desconhecida"), ("descricao", "  "),
])
def test_contract_rejects_invalid_values_without_coercion(proposal, field, invalid):
    target = proposal if field in proposal else proposal["custos"][0]
    target[field] = invalid
    with pytest.raises(ValidationError):
        FinancialRequest.model_validate(proposal)


@pytest.mark.parametrize("budget,status", [
    (20000, "aprovado"), (10000, "revisao_necessaria"), (None, "dados_insuficientes"),
])
def test_api_returns_each_status_without_external_services(proposal, budget, status):
    def no_network(request):
        pytest.fail(f"A avaliação financeira não deve consultar serviços: {request.url}")

    proposal["orcamento_disponivel_centavos"] = budget
    app = create_app(Settings(catalog_source="demo"), transport=httpx.MockTransport(no_network))
    with TestClient(app) as client:
        response = client.post("/api/agents/financial/evaluate", json=proposal)

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == status
    assert data["total_centavos"] == 17000
    assert data["custos_discriminados"][1]["subtotal_centavos"] == 4000
    assert data["restricoes_nova_proposta"]["custo_maximo_total_centavos"] == budget


def test_api_distinguishes_missing_data_from_invalid_input(proposal):
    client = TestClient(create_app(Settings(catalog_source="demo")))
    missing = client.post("/api/agents/financial/evaluate", json={})
    assert missing.status_code == 200
    assert missing.json()["status"] == "dados_insuficientes"

    proposal["custos"][0]["valor_centavos"] = 25.50
    invalid = client.post("/api/agents/financial/evaluate", json=proposal)
    assert invalid.status_code == 422

    proposal["custos"][0]["valor_centavos"] = 2550
    proposal["campo_desconhecido"] = True
    assert client.post("/api/agents/financial/evaluate", json=proposal).status_code == 422


def test_known_transport_and_unknown_meal_keep_partial_total_and_provenance():
    result = evaluate({
        "participantes": 6, "orcamento_disponivel_centavos": 10000,
        "custos": [
            {"descricao": "Dois veículos, ida", "categoria": "transporte", "valor_centavos": 2000,
             "incidencia": "grupo", "tipo_valor": "estimado", "fonte": "Estimativa para dois veículos"},
            {"descricao": "Dois veículos, volta", "categoria": "transporte", "valor_centavos": 2000,
             "incidencia": "grupo", "tipo_valor": "estimado"},
            {"descricao": "Almoço", "categoria": "alimentacao", "incidencia": "por_pessoa"},
        ],
    })
    assert result.status == "dados_insuficientes"
    assert result.total_conhecido_centavos == 4000
    assert result.total_centavos is result.saldo_restante_centavos is None
    assert result.totais_por_categoria_centavos["alimentacao"] is None
    assert result.dados_faltantes == ["custos[2].valor_centavos"]
    assert result.custos_discriminados[0].quantidade == 1
    assert result.custos_discriminados[0].tipo_valor == "estimado"
    assert result.custos_discriminados[0].fonte == "Estimativa para dois veículos"


def test_http_preserves_unknown_meal_and_known_subtotal():
    with TestClient(create_app(Settings(catalog_source="demo"))) as client:
        response = client.post("/api/agents/financial/evaluate", json={
            "participantes": 2, "orcamento_disponivel_centavos": 5000,
            "custos": [
                {"descricao": "Ida e volta", "categoria": "transporte", "valor_centavos": 2200,
                 "incidencia": "grupo", "tipo_valor": "estimado"},
                {"descricao": "Almoço", "categoria": "alimentacao", "incidencia": "por_pessoa"},
            ],
        })
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "dados_insuficientes"
    assert data["total_centavos"] is data["saldo_restante_centavos"] is None
    assert data["total_conhecido_centavos"] == 2200
    assert data["custos_discriminados"][0]["tipo_valor"] == "estimado"
