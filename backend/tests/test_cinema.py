import asyncio
from dataclasses import replace
from datetime import timedelta
import json
from uuid import UUID

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.assistant import validate_itinerary
from backend.cinema import CinemaSession, load_cinema
from backend.config import Settings
from backend.contracts import ChatRequest, CinemaTour, Draft, SearchRequest, today_local
from backend.errors import AssistantError
from backend.main import create_app
from backend.retrieval import search

DAY = today_local() + timedelta(days=1)
SETTINGS = Settings(supabase_url="https://example.supabase.co", supabase_publishable_key="sb_publishable_test",
                    catalog_table="sessoes_cinema")
ROW = {"id": str(UUID(int=1)), "cinema_nome": "Cine Brasília", "cinema_endereco": "Asa Sul",
       "filme": "Aventura no Cerrado", "genero": "Comédia", "duracao_min": 100, "classificacao": "Livre",
       "data": DAY.isoformat(), "horario": "19:30:00", "sala": "Sala 1", "tipo_sessao": "Dublado",
       "preco_inteira": 40.50, "preco_meia_estimado": 20.25, "publicado": True,
       "coletado_em": "2026-11-05T13:00:00+00:00"}


def run(handler, task):
    async def execute():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await task(client)
    return asyncio.run(execute())


def pages(rows, calls=None):
    def handle(request):
        assert request.method == "GET"
        assert request.url.path == "/rest/v1/sessoes_cinema"
        assert request.url.params["publicado"] == "eq.true"
        assert request.url.params["data"] == f"gte.{today_local().isoformat()}"
        assert request.url.params["order"] == "data.asc,horario.asc,id.asc"
        assert request.headers["apikey"] == SETTINGS.supabase_publishable_key
        assert "authorization" not in request.headers
        offset = int(request.url.params["offset"])
        if calls is not None:
            calls.append(offset)
        return httpx.Response(200, json=rows[offset:offset + 100])
    return handle


def test_cinema_preserva_identidade_data_preco_inteira_e_incertezas():
    tour = CinemaSession.model_validate(ROW).as_tour()
    assert isinstance(tour, CinemaTour)
    assert tour.codigo == f"CIN-{ROW['id']}"
    assert tour.sessao_periodo == "noite"
    assert tour.sessao_data == DAY
    assert tour.preco_minimo == tour.preco_maximo
    assert float(tour.preco_maximo) == 40.5
    assert "estimada" in tour.regras_preco and "inteira" in tour.regras_preco
    assert tour.adequado_criancas is None  # Classificação Livre não confirma adequação.
    assert tour.regiao_administrativa == "Plano Piloto"
    assert tour.cinema_nome == ROW["cinema_nome"]
    assert tour.fonte_url == "https://www.ingresso.com/cinemas"
    unknown = CinemaSession.model_validate({**ROW, "preco_inteira": None}).as_tour()
    assert unknown.preco_minimo is None and unknown.preco_maximo is None
    assert CinemaSession.model_validate({**ROW, "duracao_min": 0}).as_tour().duracao_estimada_minutos is None


def test_paginacao_le_mais_de_mil_sessoes_mesmo_com_paginas_reduzidas():
    rows = [{**ROW, "id": str(UUID(int=i + 1))} for i in range(1105)]
    calls = []
    tours = run(pages(rows, calls), lambda client: load_cinema(SETTINGS, client))
    assert len(tours) == 1105
    assert calls == [*range(0, 1101, 100), 1105]


def test_inferir_ra_cinema():
    from backend.cinema import _inferir_ra_cinema

    assert _inferir_ra_cinema("Cinesystem Casa Park", "SGCV Sul, Brasília - DF") == "Guará"
    assert _inferir_ra_cinema("Cineflix JK Shopping", "Taguatinga Norte, DF") == "Taguatinga"
    assert _inferir_ra_cinema("Cinema Independente", "Rua Sem Região Conhecida") == "Não informada"


def test_cinema_coordenadas_df_e_desconhecido():
    tour_pier = CinemaSession.model_validate(ROW).as_tour()
    assert tour_pier.latitude is not None and tour_pier.longitude is not None
    assert -16.5 <= tour_pier.latitude <= -15.3
    assert -48.5 <= tour_pier.longitude <= -47.1

    tour_desc = CinemaSession.model_validate(
        {**ROW, "cinema_nome": "Cinema Desconhecido", "cinema_endereco": "Sem endereço"}
    ).as_tour()
    assert tour_desc.latitude is None and tour_desc.longitude is None


def test_ocultos_passados_e_respostas_invalidas_nao_entram_no_catalogo():
    rows = [ROW, {**ROW, "id": str(UUID(int=2)), "publicado": False},
            {**ROW, "id": str(UUID(int=3)), "data": (today_local() - timedelta(days=1)).isoformat()}]
    assert len(run(pages(rows), lambda client: load_cinema(SETTINGS, client))) == 1
    for value in [{}, [{**ROW, "publicado": "true"}], [{**ROW, "id": "invalido"}], [{**ROW, "preco_inteira": -1}]]:
        with pytest.raises(AssistantError):
            run(lambda request: httpx.Response(200, json=value), lambda client: load_cinema(SETTINGS, client))
    with pytest.raises(AssistantError):
        run(lambda request: httpx.Response(200, json=[ROW]), lambda client: load_cinema(SETTINGS, client))


@pytest.mark.parametrize("query,count", [
    ("Quais filmes de comédia amanhã às 19h30?", 1), ("Quero cinema amanhã de manhã", 0),
    ("Quero um parque de natureza", 0), ("Cinema gratuito amanhã", 0),
    (f"Aventura no Cerrado {DAY.isoformat()}", 1), ("Cine Brasília às 18:00", 0),
    ("Quero gastar pouco", 1), ("Quais sessões de cinema são mais baratas?", 1),
])
def test_busca_textual_filtra_filme_genero_data_horario_sem_embeddings(query, count):
    result = run(pages([ROW]), lambda client: search(SearchRequest(message=query), SETTINGS, client))
    assert len(result.matches) == count
    assert result.retrieval_method == "catalog_text"
    assert result.model == "" and result.indexed_count == 0
    if count:
        assert result.matches[0].similarity is None
        assert result.matches[0].catalog_table == "sessoes_cinema"


def chat_body():
    return {"message": "Quero cinema amanhã", "catalog_source": "supabase", "catalog_table": "sessoes_cinema",
            "context": {"month": DAY.strftime("%Y-%m"), "participants": 2, "available_centavos": 10000,
                        "origin": "Plano Piloto", "children": False, "free_dates": [DAY.isoformat()]}}


def test_chat_consulta_tabela_real_e_ollama_sem_indice_vetorial(monkeypatch):
    captured = []
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_test")
    def handle(request):
        if request.url.host == "example.supabase.co":
            return pages([ROW])(request)
        assert request.url.path == "/api/chat"  # Nenhuma chamada de embedding ou índice.
        payload = json.loads(request.content)
        captured.append(payload)
        return httpx.Response(200, json={"done": True, "message": {"content": json.dumps({
            "message": "Programação obtida via Ingresso.com.", "itinerary": [{
                "codigo": f"CIN-{ROW['id']}", "date": DAY.isoformat(), "period": "noite", "motivo": "Cinema no seu dia livre."
            }]
        })}})
    with TestClient(create_app(SETTINGS, httpx.MockTransport(handle))) as client:
        assert client.app.state.index_task is None
        assert client.get('/api/health').json()['retrieval'] == 'catalog_text'
        response = client.post('/api/chat', json=chat_body())
    assert response.status_code == 200, response.text
    data = response.json()
    assert data['total_entradas_centavos'] == 8100
    assert data['itinerary'][0]['horarios'].endswith('19:30')
    assert 'sessao_data' in captured[0]['messages'][0]['content']


@pytest.mark.parametrize("changes", [{"period": "tarde"}, {"date": (DAY + timedelta(days=1)).isoformat()}])
def test_modelo_nao_pode_mudar_data_ou_periodo_da_sessao(changes):
    body = chat_body()
    body['context']['free_dates'].append((DAY + timedelta(days=1)).isoformat())
    # Evita que uma virada do mês invalide o contexto antes da validação da sessão.
    if (DAY + timedelta(days=1)).month != DAY.month:
        body['context']['free_dates'] = [DAY.isoformat()]
    request = ChatRequest.model_validate(body)
    step = {"codigo": f"CIN-{ROW['id']}", "date": DAY.isoformat(), "period": "noite", "motivo": "Cinema.", **changes}
    with pytest.raises(AssistantError):
        validate_itinerary(Draft(message="Sugestão", itinerary=[step]), [CinemaSession.model_validate(ROW).as_tour()], request)


def test_configuracao_por_lista_e_divergencia_de_fontes():
    settings = replace(SETTINGS, catalog_tables=("sessoes_cinema", "passeios"), auto_index_enabled=False)
    settings.validate()
    assert settings.vector_tables == ("passeios",)
    with TestClient(create_app(settings, httpx.MockTransport(lambda request: pytest.fail("Não deve consultar")))) as client:
        assert client.post('/api/chat', json=chat_body()).status_code == 409
    with pytest.raises(ValueError):
        replace(settings, catalog_tables=("sessoes_cinema", "sessoes_cinema")).validate()


def test_consulta_informativa_expoe_sessoes_preenchidas_pelo_servidor():
    tour = CinemaSession.model_validate(ROW).as_tour()
    result = validate_itinerary(Draft(message="Aqui estão as opções.", itinerary=[]), [tour], ChatRequest.model_validate(chat_body()))
    reference = result.cinema_references[0]
    assert reference.codigo == tour.codigo
    assert reference.preco_inteira_centavos == 4050
    assert reference.horarios == tour.horarios
    assert reference.fonte_url == tour.fonte_url
    assert result.itinerary == []


def test_busca_combina_tabelas_preservando_origem_e_tipo_de_pontuacao():
    from backend.tests.test_assistant import retrieval_payload, TOUR
    settings = replace(SETTINGS, catalog_table="passeios", catalog_tables=("passeios", "sessoes_cinema"))
    def handle(request):
        if request.url.path == "/rest/v1/sessoes_cinema":
            return pages([ROW])(request)
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "embeddinggemma:300m", "digest": "a" * 64}]})
        if request.url.path == "/api/embed":
            return httpx.Response(200, json={"embeddings": [[1.0] + [0.0] * 767]})
        assert request.url.path == "/rest/v1/rpc/buscar_passeios"
        assert json.loads(request.content)["p_catalog_table"] == "passeios"
        return httpx.Response(200, json=retrieval_payload([TOUR]))
    result = run(handle, lambda client: search(SearchRequest(message="Cinema"), settings, client))
    assert result.retrieval_method == "hybrid"
    assert result.catalog_tables == ["passeios", "sessoes_cinema"]
    assert [m.catalog_table for m in result.matches] == ["passeios", "sessoes_cinema"]
    assert result.matches[0].similarity is not None
    assert result.matches[1].similarity is None


def test_datas_resolvidas_do_calendario_filtram_as_sessoes_do_chat():
    rows = [ROW, {**ROW, "id": str(UUID(int=2)), "data": (DAY + timedelta(days=1)).isoformat()}]
    request = SearchRequest(message="Cinema depois de amanhã", requested_dates=[DAY + timedelta(days=1)])
    result = run(pages(rows), lambda client: search(request, SETTINGS, client))
    assert len(result.matches) == 1
    assert result.matches[0].metadata['sessao_data'] == (DAY + timedelta(days=1)).isoformat()


def test_sessoes_complementares_cine_drive_in():
    from dados.scraper.ingresso_cinemas import obter_sessoes_cine_drive_in
    sessoes = obter_sessoes_cine_drive_in(dias_a_frente=3)
    assert len(sessoes) > 0
    primeira = sessoes[0]
    assert primeira["cinema_nome"] == "Cine Drive-in de Brasília"
    assert "Autódromo" in primeira["cinema_endereco"]
    assert primeira["preco_inteira"] in (44.0, 48.0)
    assert primeira["preco_meia_estimado"] in (22.0, 24.0)
    assert primeira["preco_meia_estimado"] == round(primeira["preco_inteira"] / 2.0, 2)
    assert "88.7 MHz" in primeira["tipo_sessao"]
    assert primeira["publicado"] is True

    # Valida que os filmes refletem a programação real (ou snapshot oficial) do Cine Drive-in
    filmes_encontrados = {s["filme"] for s in sessoes}
    assert all(isinstance(f, str) and f.strip() and f != "Titulo nao informado" for f in filmes_encontrados)
