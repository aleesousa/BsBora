import json
import logging
from datetime import datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.agents.planner import mocks
from backend.agents.planner import orchestrator
from backend.agents.planner.config import PlannerSettings
from backend.agents.planner.server import create_app
from backend.agents.weather import clear_weather_cache, get_ra_coordinates, get_route_weather_forecast
from backend.config import Settings
from backend.contracts import today_local
from backend.main import create_app as create_site_app


PEDIDO = {
    "mensagem": "Quero um passeio cultural para duas pessoas, sem alimentação",
    "origem": "Taguatinga", "data": "2026-11-20", "participantes": 2,
    "orcamento_centavos": 5000, "meio_transporte": "carro", "categorias": ["cultura"],
}


def test_web_e_api_validam_as_mesmas_fontes_e_detalham_sessao_no_horario(monkeypatch):
    monkeypatch.setenv("PLANNER_LLM_MODE", "fake")
    monkeypatch.setenv("PLANNER_MOCK_AGENTS", "clima,transporte")
    monkeypatch.delenv("PLANNER_AGENTS_MODE", raising=False)
    dia = today_local() + timedelta(days=2)
    settings = Settings(supabase_url="https://catalogo.supabase.co", supabase_publishable_key="sb_publishable_test",
                        catalog_table="passeios", catalog_tables=("sessoes_cinema",), auto_index_enabled=False)
    horario = time(16, 30)
    cinema = {
        "id": str(UUID(int=1)), "cinema_nome": "Cine Brasília", "filme": "Filme de Teste",
        "duracao_min": 110, "data": dia.isoformat(), "horario": horario.isoformat(),
        "preco_inteira": 15, "publicado": True, "coletado_em": "2026-11-18T10:00:00Z",
    }
    fontes = []

    def catalogo(request):
        assert request.url.path == "/rest/v1/sessoes_cinema"
        fontes.append(request.url.path)
        rows = [{**cinema, "id": str(UUID(int=2)), "horario": "11:00"}, cinema]
        return httpx.Response(200, json=rows[int(request.url.params["offset"]):])

    pedido = {**PEDIDO, "mensagem": "Quero cinema", "categorias": [], "data": dia.isoformat(),
              "catalog_source": "supabase", "periodos_ocupados": ["manha"], "meio_transporte": "onibus",
              "orcamento_centavos": 20000}
    with TestClient(create_site_app(settings, httpx.MockTransport(catalogo))) as client:
        rota = "/api/agents/planner"
        divergente = client.post(f"{rota}/planejar", json={**pedido, "catalog_tables": ["passeios"]})
        assert divergente.status_code == 409 and "Tabelas da API: sessoes_cinema" in divergente.json()["detail"]
        assert fontes == []
        resposta = client.post(f"{rota}/planejar", json={**pedido, "catalog_tables": ["sessoes_cinema"]})
        assert resposta.status_code == 200, resposta.text
        plano = resposta.json()
        opcao, = plano["sugestoes"]
        assert opcao["codigo"] == f"CIN-{cinema['id']}"
        assert opcao["fonte_url"] == "https://www.ingresso.com/cinemas"
        assert any(agente["agente"] == "eventos" and agente["fonte"] == "real" for agente in plano["agentes"])
        detalhe = {"session_id": plano["session_id"], "opcao": 1}
        resposta = client.post(f"{rota}/detalhar", json=detalhe)
        assert resposta.status_code == 200, resposta.text
        roteiro = resposta.json()
        assert roteiro["llm"] == "deterministico"
        assert [etapa["horario"] for etapa in roteiro["etapas"]] == ["15:50", "16:30", "18:20", "19:00"]
        assert roteiro["etapas"][1]["atividade"].startswith("Início da sessão: Filme de Teste")

        class Relogio(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.combine(dia, time(16, 10), ZoneInfo("America/Sao_Paulo"))

        monkeypatch.setattr(orchestrator, "datetime", Relogio)
        atrasado = client.post(f"{rota}/detalhar", json=detalhe)
        assert atrasado.status_code == 409 and "deslocamento" in atrasado.json()["detail"]


def test_clima_e_restricoes_entram_antes_do_corte_do_catalogo(monkeypatch):
    monkeypatch.setenv("PLANNER_AGENTS_MODE", "real")
    monkeypatch.setenv("PLANNER_LLM_MODE", "fake")
    monkeypatch.setenv("PLANNER_MOCK_AGENTS", "rag,clima,transporte")
    dia = today_local() + timedelta(days=2)
    settings = Settings(supabase_url="https://catalogo.supabase.co", supabase_publishable_key="sb_publishable_test",
                        catalog_tables=("passeios_catalogo",), auto_index_enabled=False)
    base = {"nome": "Passeio cultural", "descricao": "Exposição", "categoria": "cultura",
            "regiao_administrativa": "Plano Piloto", "acessibilidade": "Rampa na entrada",
            "preco_minimo": 0, "preco_maximo": 0, "publicado": True,
            "fonte_url": "https://example.org/catalogo", "verificado_em": "2026-11-18"}
    linhas = [{**base, "codigo": f"01-{i:02}", "ambiente": "ao_ar_livre"} for i in range(25)]
    linhas += [
        {**base, "codigo": "02-sem-rampa", "ambiente": "coberto", "acessibilidade": "Sem rampa"},
        {**base, "codigo": "03-preco-pendente", "ambiente": "coberto", "preco_maximo": None},
        {**base, "codigo": "04-compativel", "ambiente": "coberto"},
    ]

    def catalogo(request):
        assert request.url.path == "/rest/v1/passeios_catalogo"
        return httpx.Response(200, json=linhas[int(request.url.params["offset"]):])

    with TestClient(create_site_app(settings, httpx.MockTransport(catalogo))) as client:
        resposta = client.post("/api/agents/planner/planejar", json={
            **PEDIDO, "mensagem": "Quero um passeio cultural gratuito com rampa, saindo do Lago Sul",
            "categorias": [], "data": dia.isoformat(), "orcamento_centavos": 10000,
        })
    assert resposta.status_code == 200, resposta.text
    plano = resposta.json()
    assert plano["sugestoes"][0]["codigo"] == "04-compativel"
    assert not {"02-sem-rampa", "03-preco-pendente"} & {a["codigo"] for a in plano["avaliacoes_financeiras"]}


def resposta_ollama(conteudo):
    return httpx.Response(200, json={"message": {"content": json.dumps(conteudo)}})


@pytest.mark.parametrize("provider", ["ollama", "deepseek"])
def test_chat_aciona_os_tres_agentes_e_preserva_os_tempos(monkeypatch, caplog, provider):
    monkeypatch.setenv("PLANNER_AGENTS_MODE", "mock")
    monkeypatch.setenv("PLANNER_LLM_MODE", "ollama")
    dia = today_local() + timedelta(days=2)
    chamadas = []

    def resposta_modelo(conteudo):
        if provider == "ollama":
            return resposta_ollama(conteudo)
        return httpx.Response(200, json={
            "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(conteudo)}}],
            "usage": {"prompt_tokens": 600, "completion_tokens": 30},
        })

    def consultar(request):
        if provider == "deepseek":
            assert request.url == "https://api.deepseek.com/chat/completions"
            assert request.headers["Authorization"] == "Bearer chave-ficticia"
            payload = json.loads(request.content)
            assert payload["model"] == "deepseek-flash"
            assert payload["thinking"] == {"type": "disabled"}
            assert payload["response_format"] == {"type": "json_object"}
        else:
            assert request.url.path == "/api/chat"
        corpo = json.loads(request.content)
        prompt = corpo["messages"][0]["content"]
        dados = json.loads(corpo["messages"][1]["content"])
        if "Agente de Eventos" in prompt:
            chamadas.append("eventos")
            assert dados["pedido"]["data"] == dia.isoformat()
            assert dados["pedido"]["orcamento_centavos"] == 10000
            assert dados["pedido"]["meio_transporte"] == "carro"
            return resposta_modelo({"selecao": [{"codigo": "mock-museu", "campo_evidencia": "categoria"}]})
        if "Agente Financeiro" in prompt:
            chamadas.append("financeiro")
            return resposta_modelo({"codigo": "mock-museu", "prioridade": "priorizar_aprovada"})
        assert "Agente Planejador" in prompt
        if "candidatos" in dados:
            chamadas.append("sugestoes")
            return resposta_modelo({"sugestoes": [{"codigo": "mock-museu", "motivo": "Passeio cultural."}]})
        chamadas.append("roteiro")
        horarios = ["09:00", "09:40", "11:40", "12:20"]
        etapas = [{**e, "horario": hora} for e, hora in zip(dados["roteiro_referencia"], horarios)]
        return resposta_modelo({"etapas": etapas, "plano_b": "Coberto"})

    app = create_site_app(Settings(catalog_source="demo", chat_provider=provider, deepseek_api_key="chave-ficticia"),
                          httpx.MockTransport(consultar))
    pedido = {"message": "Quero um roteiro cultural de até R$ 100", "catalog_source": "demo",
              "agent_planning": True, "transport": "carro", "context": {
                  "month": dia.strftime("%Y-%m"), "participants": 2, "available_centavos": 15000,
                  "origin": "Taguatinga", "free_dates": [],
              }}
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), TestClient(app) as client:
        pergunta = client.post("/api/chat", json=pedido).json()
        assert pergunta["message"] == "Para qual dia você quer o roteiro?"
        resposta = client.post("/api/chat", json={**pedido, "message": dia.isoformat(), "history": [
            {"role": "user", "content": pedido["message"]}, {"role": "assistant", "content": pergunta["message"]},
        ]})
        saudacao = client.post("/api/chat", json={**pedido, "message": "Oi"}).json()

    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert chamadas == ["eventos", "financeiro", "sugestoes", "roteiro"]
    assert "Museu Fictício de Arte" in corpo["message"] and "09:00 · Saída" in corpo["message"]
    assert corpo["planner_itinerary"] and not corpo["schedule_requested"]
    assert any("simuladas" in aviso for aviso in corpo["warnings"])
    medidas = corpo["observability"]
    assert medidas["model_called"] and medidas["model_elapsed_ms"] >= 0
    for papel in ("planejador", "eventos", "financeiro"):
        campo = f"{papel}_elapsed_ms"
        assert 0 <= medidas[campo] <= medidas["total_elapsed_ms"]
        assert saudacao["observability"][campo] is None
    logs = [json.loads(msg) for msg in caplog.messages if msg.startswith('{"event": "planner_')]
    eventos = [e for e in logs if e["event"] == f"planner_{provider}"]
    assert len(eventos) == 4 and all(e["request_id"] == medidas["request_id"] for e in eventos)
    if provider == "deepseek":
        assert all(e["usage"] == {"prompt_tokens": 600, "completion_tokens": 30} for e in eventos)
        chamadas.clear()
        with TestClient(app) as client:
            response = client.post("/api/agents/planner/planejar?resposta_rapida=true", json={
                **PEDIDO, "data": dia.isoformat(), "orcamento_centavos": 10000,
            })
        assert response.status_code == 200, response.text
        assert response.json()["llm"] == "deepseek"
        assert response.json()["modelo_planejador"] == "deepseek-flash"
        assert chamadas == ["eventos", "financeiro", "sugestoes"]


def test_chat_avisa_quando_o_horario_do_passeio_nao_pode_ser_confirmado(monkeypatch):
    monkeypatch.setenv("PLANNER_AGENTS_MODE", "mock")
    monkeypatch.setenv("PLANNER_LLM_MODE", "fake")
    dia = today_local() + timedelta(days=2)
    pedido = {"message": "Quero um roteiro cultural à noite", "catalog_source": "demo",
              "agent_planning": True, "context": {
                  "month": dia.strftime("%Y-%m"), "participants": 2, "available_centavos": 15000,
                  "origin": "Taguatinga", "free_dates": [dia.isoformat()],
              }}

    with TestClient(create_site_app(Settings(catalog_source="demo"))) as client:
        resposta = client.post("/api/chat", json=pedido)

    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert "Passeio avaliado" in corpo["message"] and "19:00" not in corpo["message"]
    assert any("Não foi possível confirmar" in aviso for aviso in corpo["warnings"])
    assert not corpo["planner_itinerary"]


@pytest.mark.parametrize("tem_parque,falha_previsao", [(True, False), (True, True), (False, False)])
def test_chat_verifica_chuva_apenas_no_parque_sugerido(monkeypatch, tem_parque, falha_previsao):
    monkeypatch.setenv("PLANNER_AGENTS_MODE", "real")
    monkeypatch.setenv("PLANNER_MOCK_AGENTS", "rag,eventos,transporte")
    monkeypatch.setenv("PLANNER_LLM_MODE", "fake")
    hoje = today_local()
    sabado = hoje + timedelta(days=(5 - hoje.weekday()) % 7 or 7)
    monkeypatch.setattr("backend.assistant.today_local", lambda: sabado - timedelta(days=2))
    parque = mocks.CANDIDATOS_MOCK[0]
    cinema = parque.model_copy(update={
        "codigo": "cinema", "nome": "Sessão de Cinema no Parque", "tipo": "cinema", "ambiente": "coberto",
        "sessao_data": sabado, "sessao_horario": time(15),
    })
    catalogo = [cinema, *mocks.CANDIDATOS_MOCK[1:]]
    if tem_parque:
        catalogo.append(parque)
        catalogo.append(parque.model_copy(update={
            "codigo": "parque-sobradinho", "nome": "Parque Fictício de Sobradinho",
            "regiao_administrativa": "Sobradinho", "preco_minimo_centavos": 9000, "preco_maximo_centavos": 9000,
        }))
    monkeypatch.setattr(mocks, "CANDIDATOS_MOCK", catalogo)

    regioes_consultadas = []

    if falha_previsao:
        async def consultar_clima(*, destino, **kwargs):
            if destino == "Plano Piloto":
                raise TimeoutError("Sem previsão para a região do parque")
            return await get_route_weather_forecast(destino=destino, **kwargs)

        monkeypatch.setattr("backend.agents.weather.get_route_weather_forecast", consultar_clima)

    def clima(request):
        assert request.url.host == "api.open-meteo.com"
        latitude = float(request.url.params["latitude"])
        regioes_consultadas.append(latitude)
        chance = 80 if latitude == get_ra_coordinates("Plano Piloto")[0] else 95
        return httpx.Response(200, json={"daily": {
            "time": [sabado.isoformat()], "weather_code": [81],
            "temperature_2m_max": [27], "temperature_2m_min": [19],
            "precipitation_probability_max": [chance], "precipitation_sum": [6],
        }})

    pedido = {"message": "quero ir a um parque no sabado, verifique a possibilidade de chuva",
              "catalog_source": "demo", "agent_planning": True, "transport": "carro", "context": {
                  "month": sabado.strftime("%Y-%m"), "participants": 2, "available_centavos": 15000,
                  "origin": "Taguatinga",
              }}
    with TestClient(create_site_app(Settings(catalog_source="demo"), httpx.MockTransport(clima))) as client:
        resposta = client.post("/api/chat", json=pedido)

    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert "Sessão de Cinema" not in corpo["message"] and not corpo["cinema_references"]
    assert "Cachoeira" not in corpo["message"]
    assert sabado.strftime("%d/%m/%Y") in corpo["message"]
    texto_exibido = "\n".join([corpo["message"], *corpo["warnings"]])
    assert texto_exibido.count("Open-Meteo") == int(tem_parque and not falha_previsao)
    assert "Atenção ao clima" not in texto_exibido
    assert "previsão de chuva no trajeto" not in texto_exibido
    assert "95%" not in texto_exibido
    if tem_parque:
        assert parque.nome in corpo["message"]
        assert get_ra_coordinates("Sobradinho")[0] in regioes_consultadas
        if falha_previsao:
            assert "previsão indisponível para o local do passeio" in corpo["message"]
        else:
            assert "Previsão de chuva em Plano Piloto" in corpo["message"]
            assert "probabilidade máxima de chuva de 80%" in corpo["message"]
    else:
        assert "Nenhuma opção confirmada" in corpo["message"] and not corpo["planner_itinerary"]
        assert regioes_consultadas == [get_ra_coordinates("Taguatinga")[0]]


@pytest.mark.parametrize("chance_origem,chance_destino,condicao", [
    pytest.param(95, 0, "Verifique a possibilidade de chuva. Se chover, aceito um local coberto.", id="tempo-firme"),
    pytest.param(0, 80, "Aceito um local coberto apenas se chover.", id="chuva"),
    pytest.param(95, None, "Se chover, aceito um local coberto.", id="indisponivel"),
])
def test_chat_so_troca_parque_por_local_coberto_com_chuva_no_destino(
    monkeypatch, request, chance_origem, chance_destino, condicao,
):
    monkeypatch.setenv("PLANNER_AGENTS_MODE", "real")
    monkeypatch.setenv("PLANNER_MOCK_AGENTS", "rag,eventos,transporte")
    monkeypatch.setenv("PLANNER_LLM_MODE", "fake")
    parque, museu = mocks.CANDIDATOS_MOCK[:2]
    monkeypatch.setattr(mocks, "CANDIDATOS_MOCK", [parque, museu])
    clear_weather_cache()
    request.addfinalizer(clear_weather_cache)
    dia = today_local() + timedelta(days=2)
    latitude_destino = get_ra_coordinates(parque.regiao_administrativa)[0]

    def clima(request):
        assert request.url.host == "api.open-meteo.com"
        latitude = float(request.url.params["latitude"])
        chance = chance_destino if latitude == latitude_destino else chance_origem
        if chance is None:
            return httpx.Response(503)
        return httpx.Response(200, json={"daily": {
            "time": [dia.isoformat()], "weather_code": [81 if chance else 0],
            "temperature_2m_max": [27], "temperature_2m_min": [19],
            "precipitation_probability_max": [chance], "precipitation_sum": [6 if chance else 0],
        }})

    pedido = {
        "message": f"Quero ir a um parque no dia {dia:%d/%m/%Y}. {condicao}",
        "catalog_source": "demo", "agent_planning": True, "transport": "carro",
        "context": {"month": dia.strftime("%Y-%m"), "participants": 2,
                    "available_centavos": 15000, "origin": "Taguatinga"},
    }
    with TestClient(create_site_app(Settings(catalog_source="demo"), httpx.MockTransport(clima))) as client:
        resposta = client.post("/api/chat", json=pedido)

    assert resposta.status_code == 200, resposta.text
    mensagem = resposta.json()["message"]
    sugestao = museu if chance_destino == 80 else parque
    assert mensagem.splitlines()[1] == f"{sugestao.nome} · Plano Piloto"
    if chance_destino is None:
        assert "previsão indisponível" in mensagem
    else:
        assert f"probabilidade máxima de chuva de {chance_destino}%" in mensagem
    assert "95%" not in mensagem


@pytest.mark.parametrize("distancia_museu, total_museu", [
    pytest.param(10.0, 3300, id="com-alternativa"),
    pytest.param(30.0, 5900, id="sem-alternativa"),
])
def test_tres_agentes_colaboram_no_planejamento_http(monkeypatch, caplog, distancia_museu, total_museu):
    monkeypatch.setitem(mocks.DISTANCIAS_KM, "Taguatinga", 10.0)
    monkeypatch.setitem(mocks.DISTANCIAS_KM, "Plano Piloto", distancia_museu)
    teto = PEDIDO["orcamento_centavos"]
    grupo = PEDIDO["participantes"]
    alternativa_viavel = total_museu <= teto
    status_museu = "aprovado" if alternativa_viavel else "revisao_necessaria"
    prioridade_museu = "priorizar_aprovada" if alternativa_viavel else "reduzir_transporte"
    chamadas = []

    def ollama(request):
        corpo = json.loads(request.content)
        assert request.url.path == "/api/chat"
        papel = corpo["messages"][0]["content"].split(" do BSBora")[0]
        dados = json.loads(corpo["messages"][1]["content"])
        chamadas.append(papel)
        if papel == "Você é o Agente de Eventos":
            assert corpo["model"] == "eventos:teste"
            assert dados["pedido"]["orcamento_centavos"] == teto
            assert dados["pedido"]["participantes"] == grupo
            if dados["revisao_financeira"] is None:
                assert dados["pedido"]["mensagem"] == PEDIDO["mensagem"]
                return resposta_ollama({"selecao": [{"codigo": "mock-teatro", "campo_evidencia": "descricao"}]})
            revisao = dados["revisao_financeira"]
            assert revisao["codigo_reprovado"] == "mock-teatro"
            assert revisao["prioridade"] == "reduzir_entrada"
            assert revisao["restricoes"]["custo_maximo_total_centavos"] == teto
            assert revisao["restricoes"]["reducao_minima_centavos"] == 2300
            assert revisao["restricoes"]["participantes_a_manter"] == grupo
            assert [c["codigo"] for c in dados["candidatos"]] == ["mock-museu"]
            return resposta_ollama({"selecao": [{"codigo": "mock-museu", "campo_evidencia": "categoria"}]})
        if papel == "Você é o Agente Financeiro":
            assert corpo["model"] == "financeiro:teste"
            assert dados["orcamento_centavos"] == teto
            assert dados["participantes"] == grupo
            avaliacoes = {a["codigo"]: a for a in dados["avaliacoes"]}
            if chamadas.count(papel) == 1:
                assert avaliacoes.keys() == {"mock-teatro"}
                teatro = avaliacoes["mock-teatro"]
                assert teatro["status"] == "revisao_necessaria"
                assert teatro["total_centavos"] == 7300
                assert teatro["reducao_minima_centavos"] == 2300
                return resposta_ollama({"codigo": "mock-teatro", "prioridade": "reduzir_entrada"})

            assert avaliacoes.keys() == ({"mock-museu"} if alternativa_viavel else {"mock-teatro", "mock-museu"})
            museu = avaliacoes["mock-museu"]
            assert museu["status"] == status_museu
            assert museu["total_centavos"] == total_museu
            assert museu["reducao_minima_centavos"] == max(0, total_museu - teto)
            return resposta_ollama({"codigo": "mock-museu", "prioridade": prioridade_museu})

        assert papel == "Você é o Agente Planejador"
        if not alternativa_viavel:
            assert set(dados["acoes_disponiveis"]) == {"buscar_menor_custo"}
            return resposta_ollama({"acao": "buscar_menor_custo"})
        assert dados["prioridade_financeira"] == "mock-museu"
        assert [c["codigo"] for c in dados["candidatos"]] == ["mock-museu"]
        assert dados["evidencias_eventos"]["mock-museu"]["evidencia"] == "cultura"
        return resposta_ollama({"sugestoes": [{"codigo": "mock-museu", "motivo": "Passeio cultural."}]})

    settings = PlannerSettings(llm_mode="ollama", max_revision_rounds=1,
                               events_model="eventos:teste", financial_model="financeiro:teste")
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), TestClient(
        create_app(settings, transport=httpx.MockTransport(ollama))
    ) as client:
        resposta = client.post("/api/agents/planner/planejar", json=PEDIDO)

    assert resposta.status_code == 200, resposta.text
    plano = resposta.json()
    chamadas_esperadas = ["Você é o Agente de Eventos", "Você é o Agente Financeiro"] * 2
    chamadas_esperadas.append("Você é o Agente Planejador")
    assert chamadas == chamadas_esperadas
    eventos = [json.loads(msg) for msg in caplog.messages if msg.startswith('{"event": "planner_')]
    fase, = [e for e in eventos if e["event"] == "planner_fase"]
    consultas = [e for e in eventos if e["event"] == "planner_ollama"]
    papeis = ["eventos", "financeiro"] * 2 + ["planejador"]
    assert [e["agente"] for e in consultas] == papeis
    assert all(e["request_id"] == fase["request_id"] and e["situacao"] == "ok" for e in consultas)
    assert all(0 <= e["duracao_ms"] <= fase["duracao_ms"] for e in consultas)
    medidas = plano["observability"]
    assert medidas["request_id"] == fase["request_id"]
    for papel in ("eventos", "financeiro"):
        assert medidas[f"{papel}_elapsed_ms"] == pytest.approx(sum(
            e["duracao_ms"] for e in eventos if e.get("agente") == papel
        ))
    geracao, = [e for e in eventos if e["event"] == "planner_geracao"]
    assert medidas["planejador_elapsed_ms"] == geracao["duracao_ms"]
    assert [a["tentativa"] for a in plano["analises_eventos"]] == [0, 1]
    assert [o["prioridade"] for o in plano["orientacoes_financeiras"]] == ["reduzir_entrada", prioridade_museu]
    assert plano["revisoes_realizadas"] == 1
    avaliacoes = plano["avaliacoes_financeiras"]
    assert [(a["codigo"], a["tentativa"], a["resultado"]["status"]) for a in avaliacoes] == [
        ("mock-teatro", 0, "revisao_necessaria"),
        ("mock-museu", 1, status_museu),
    ]
    for avaliacao in avaliacoes:
        assert avaliacao["proposta"]["orcamento_disponivel_centavos"] == teto
        assert avaliacao["proposta"]["participantes"] == grupo

    assert plano["llm"] == "ollama" and plano["modelo_planejador"]
    if alternativa_viavel:
        assert [s["codigo"] for s in plano["sugestoes"]] == ["mock-museu"]
    else:
        assert plano["sugestoes"] == []
        assert "menor custo" in plano["avisos"][0]


def test_financeiro_llm_recebe_gastos_pendentes_identificados():
    def ollama(request):
        mensagens = json.loads(request.content)["messages"]
        if "Agente de Eventos" in mensagens[0]["content"]:
            return resposta_ollama({"selecao": [{"codigo": "mock-museu", "campo_evidencia": "categoria"}]})

        if "Agente Planejador" in mensagens[0]["content"]:
            assert set(json.loads(mensagens[1]["content"])["acoes_disponiveis"]) == {"completar_custos"}
            return resposta_ollama({"acao": "completar_custos"})

        assert "Agente Financeiro" in mensagens[0]["content"]
        avaliacao, = json.loads(mensagens[1]["content"])["avaliacoes"]
        assert avaliacao["codigo"] == "mock-museu"
        assert avaliacao["status"] == "dados_insuficientes"
        assert avaliacao["total_centavos"] is None
        assert avaliacao["reducao_minima_centavos"] is None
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
    assert plano["revisoes_realizadas"] == 0
    assert plano["sugestoes"] == []
    assert plano["llm"] == "ollama" and "dados que faltam" in plano["avisos"][0]
    orientacao, = plano["orientacoes_financeiras"]
    assert (orientacao["codigo"], orientacao["prioridade"]) == ("mock-museu", "completar_dados")
    avaliacao, = plano["avaliacoes_financeiras"]
    assert avaliacao["resultado"]["dados_faltantes"] == [
        "custos[3].valor_centavos", "custos[4].valor_centavos", "custos[4].incidencia",
    ]


@pytest.mark.parametrize("acao, origem", [("rever_filtros", "ollama"), ("aprovar_passeio", "deterministico")])
def test_planejador_orienta_busca_sem_candidatos(acao, origem):
    def ollama(request):
        mensagens = json.loads(request.content)["messages"]
        assert "Agente Planejador" in mensagens[0]["content"]
        assert "rever_filtros" in json.loads(mensagens[1]["content"])["acoes_disponiveis"]
        return resposta_ollama({"acao": acao})

    with TestClient(create_app(PlannerSettings(llm_mode="ollama"), transport=httpx.MockTransport(ollama))) as client:
        resposta = client.post("/api/agents/planner/planejar", json={**PEDIDO, "regiao": "Brazlândia"})
    assert resposta.status_code == 200
    plano = resposta.json()
    assert plano["llm"] == origem
    assert plano["sugestoes"] == plano["avaliacoes_financeiras"] == []
    assert plano["observability"]["planejador_elapsed_ms"] is not None
    assert plano["observability"]["financeiro_elapsed_ms"] is None
    if origem == "ollama":
        assert "filtros" in plano["avisos"][0]
    else:
        assert any("regra fixa" in aviso for aviso in plano["avisos"])


@pytest.mark.parametrize("falha, situacao", [("http", "falhou"), ("conteudo", "ok"), ("timeout", "timeout")])
def test_falha_llm_preserva_filtros_e_aprovacao_financeira(caplog, falha, situacao):
    def ollama(request):
        if falha == "http":
            return httpx.Response(503)
        if falha == "timeout":
            raise httpx.ReadTimeout("Ollama demorou", request=request)
        mensagem = json.loads(request.content)["messages"][0]["content"]
        if "Agente de Eventos" in mensagem:
            return resposta_ollama({"selecao": [{"codigo": "inventado", "campo_evidencia": "descricao"}]})
        if "Agente Financeiro" in mensagem:
            return resposta_ollama({"codigo": "mock-teatro", "prioridade": "priorizar_aprovada"})
        return resposta_ollama({"sugestoes": [{"codigo": "mock-teatro", "motivo": "Cabe no orçamento."}]})

    with caplog.at_level(logging.INFO, logger="uvicorn.error"), TestClient(
        create_app(PlannerSettings(llm_mode="ollama"), transport=httpx.MockTransport(ollama))
    ) as client:
        resposta = client.post("/api/agents/planner/planejar", json=PEDIDO)

    assert resposta.status_code == 200, resposta.text
    plano = resposta.json()
    assert not plano["analises_eventos"] and not plano["orientacoes_financeiras"]
    assert [s["codigo"] for s in plano["sugestoes"]] == ["mock-museu"]
    assert any("Eventos selecionou candidatos por regra fixa" in aviso for aviso in plano["avisos"])
    assert any("Financeiro manteve os cálculos" in aviso for aviso in plano["avisos"])
    consultas = [json.loads(msg) for msg in caplog.messages if msg.startswith('{"event": "planner_ollama"')]
    assert consultas and all(e["situacao"] == situacao for e in consultas)
