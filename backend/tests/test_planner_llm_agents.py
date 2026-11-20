import json

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.agents.planner import mocks
from backend.agents.planner.config import PlannerSettings
from backend.agents.planner.server import create_app


PEDIDO = {
    "mensagem": "Quero um passeio cultural para duas pessoas, sem alimentação",
    "origem": "Taguatinga", "data": "2026-11-20", "participantes": 2,
    "orcamento_centavos": 5000, "meio_transporte": "carro", "categorias": ["cultura"],
}


def resposta_ollama(conteudo):
    return httpx.Response(200, json={"message": {"content": json.dumps(conteudo)}})


def test_tres_agentes_colaboram_no_planejamento_http(monkeypatch):
    monkeypatch.setitem(mocks.DISTANCIAS_KM, "Taguatinga", 10.0)
    monkeypatch.setitem(mocks.DISTANCIAS_KM, "Plano Piloto", 10.0)
    chamadas = []

    def ollama(request):
        corpo = json.loads(request.content)
        assert request.url.path == "/api/chat"
        papel = corpo["messages"][0]["content"].split(" do BSBora")[0]
        dados = json.loads(corpo["messages"][1]["content"])
        chamadas.append(papel)
        if papel == "Você é o Agente de Eventos":
            assert corpo["model"] == "eventos:teste"
            if dados["revisao_financeira"] is None:
                assert dados["pedido"]["mensagem"] == PEDIDO["mensagem"]
                return resposta_ollama({"selecao": [{"codigo": "mock-teatro", "campo_evidencia": "descricao"}]})
            revisao = dados["revisao_financeira"]
            assert revisao["codigo_reprovado"] == "mock-teatro"
            assert revisao["prioridade"] == "reduzir_entrada"
            assert revisao["restricoes"]["custo_maximo_total_centavos"] == 5000
            assert revisao["restricoes"]["reducao_minima_centavos"] == 2300
            assert revisao["restricoes"]["participantes_a_manter"] == 2
            assert [c["codigo"] for c in dados["candidatos"]] == ["mock-museu"]
            return resposta_ollama({"selecao": [{"codigo": "mock-museu", "campo_evidencia": "categoria"}]})
        if papel == "Você é o Agente Financeiro":
            assert corpo["model"] == "financeiro:teste"
            avaliacao, = dados["avaliacoes"]
            if avaliacao["status"] == "revisao_necessaria":
                assert avaliacao["total_centavos"] == 7300
                assert avaliacao["reducao_minima_centavos"] == 2300
                prioridade = "reduzir_entrada"
            else:
                assert avaliacao["total_centavos"] == 3300
                assert avaliacao["reducao_minima_centavos"] == 0
                prioridade = "priorizar_aprovada"
            return resposta_ollama({"codigo": avaliacao["codigo"], "prioridade": prioridade})

        assert papel == "Você é o Agente Planejador"
        assert dados["prioridade_financeira"] == "mock-museu"
        assert [c["codigo"] for c in dados["candidatos"]] == ["mock-museu"]
        assert dados["evidencias_eventos"]["mock-museu"]["evidencia"] == "cultura"
        return resposta_ollama({"sugestoes": [{"codigo": "mock-museu", "motivo": "Passeio cultural."}]})

    settings = PlannerSettings(llm_mode="ollama", max_revision_rounds=1,
                               events_model="eventos:teste", financial_model="financeiro:teste")
    with TestClient(create_app(settings, transport=httpx.MockTransport(ollama))) as client:
        resposta = client.post("/api/agents/planner/planejar", json=PEDIDO)

    assert resposta.status_code == 200, resposta.text
    plano = resposta.json()
    assert chamadas == ["Você é o Agente de Eventos", "Você é o Agente Financeiro"] * 2 + ["Você é o Agente Planejador"]
    assert plano["llm"] == "ollama" and plano["modelo_planejador"]
    assert [a["tentativa"] for a in plano["analises_eventos"]] == [0, 1]
    assert [o["prioridade"] for o in plano["orientacoes_financeiras"]] == ["reduzir_entrada", "priorizar_aprovada"]
    assert plano["revisoes_realizadas"] == 1
    assert [a["resultado"]["status"] for a in plano["avaliacoes_financeiras"]] == ["revisao_necessaria", "aprovado"]
    assert [s["codigo"] for s in plano["sugestoes"]] == ["mock-museu"]


def test_financeiro_llm_recebe_gastos_pendentes_identificados():
    def ollama(request):
        mensagens = json.loads(request.content)["messages"]
        if "Agente de Eventos" in mensagens[0]["content"]:
            return resposta_ollama({"selecao": [{"codigo": "mock-museu", "campo_evidencia": "categoria"}]})

        assert "Agente Financeiro" in mensagens[0]["content"]
        avaliacao, = json.loads(mensagens[1]["content"])["avaliacoes"]
        assert avaliacao["dados_faltantes"] == [
            {"caminho": "custos[3].valor_centavos", "descricao": "Almoço",
             "categoria": "alimentacao", "campo": "valor_centavos"},
            {"caminho": "custos[4].valor_centavos", "descricao": "Estacionamento",
             "categoria": "outros", "campo": "valor_centavos"},
            {"caminho": "custos[4].incidencia", "descricao": "Estacionamento",
             "categoria": "outros", "campo": "incidencia"},
        ]
        assert avaliacao["prioridades_permitidas"] == ["completar_dados"]
        return resposta_ollama({"codigo": avaliacao["codigo"], "prioridade": "completar_dados"})

    pedido = {**PEDIDO, "mensagem": "Quero um passeio cultural com almoço e estacionamento"}
    with TestClient(create_app(PlannerSettings(llm_mode="ollama"), transport=httpx.MockTransport(ollama))) as client:
        resposta = client.post("/api/agents/planner/planejar", json=pedido)

    assert resposta.status_code == 200, resposta.text
    plano = resposta.json()
    orientacao, = plano["orientacoes_financeiras"]
    assert (orientacao["codigo"], orientacao["prioridade"]) == ("mock-museu", "completar_dados")
    avaliacao, = plano["avaliacoes_financeiras"]
    assert avaliacao["resultado"]["dados_faltantes"] == [
        "custos[3].valor_centavos", "custos[4].valor_centavos", "custos[4].incidencia",
    ]


@pytest.mark.parametrize("invalido", [False, True])
def test_falha_llm_preserva_filtros_e_aprovacao_financeira(invalido):
    def ollama(request):
        if not invalido:
            return httpx.Response(503)
        mensagem = json.loads(request.content)["messages"][0]["content"]
        if "Agente de Eventos" in mensagem:
            return resposta_ollama({"selecao": [{"codigo": "inventado", "campo_evidencia": "descricao"}]})
        if "Agente Financeiro" in mensagem:
            return resposta_ollama({"codigo": "mock-teatro", "prioridade": "priorizar_aprovada"})
        return resposta_ollama({"sugestoes": [{"codigo": "mock-teatro", "motivo": "Cabe no orçamento."}]})

    with TestClient(create_app(PlannerSettings(llm_mode="ollama"), transport=httpx.MockTransport(ollama))) as client:
        resposta = client.post("/api/agents/planner/planejar", json=PEDIDO)

    assert resposta.status_code == 200, resposta.text
    plano = resposta.json()
    assert not plano["analises_eventos"] and not plano["orientacoes_financeiras"]
    assert [s["codigo"] for s in plano["sugestoes"]] == ["mock-museu"]
    assert any("Eventos selecionou candidatos por regra fixa" in aviso for aviso in plano["avisos"])
    assert any("Financeiro manteve os cálculos" in aviso for aviso in plano["avisos"])
