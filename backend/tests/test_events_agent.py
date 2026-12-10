from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.agents import CINEMA_REGIONS, EventCandidate, EventsAgent, EventsFilter, EventsResponse, WeatherForecast, get_cinema_regions
from backend.agents.weather import (
    INMET_BRASILIA_CLIMATOLOGY,
    RA_COORDINATES,
    clear_weather_cache,
    find_intermediate_route_ra,
    get_inmet_monthly_reference,
    get_ra_coordinates,
    get_route_weather_forecast,
    get_weather_forecast,
    get_weather_forecasts_for_regions,
    resolve_ra,
)
from backend.config import Settings
from backend.contracts import today_local
from backend.main import create_app

DEMO_SETTINGS = Settings(catalog_source="demo")
DAY = today_local() + timedelta(days=1)


def test_cinema_regions_mapping():
    assert "Plano Piloto" in get_cinema_regions("Cine Brasília")
    assert "Guará" in get_cinema_regions("Kinoplex ParkShopping")
    assert "Lago Sul" in get_cinema_regions("Cinemark Pier 21")
    assert "Taguatinga" in get_cinema_regions("Cinemark Taguatinga")
    assert "Lago Norte" in get_cinema_regions("Cinemark Iguatemi Brasília")
    assert "Plano Piloto" in get_cinema_regions("Cine Drive-in")
    assert "Plano Piloto" in get_cinema_regions("Cine Drive-in de Brasília")
    # Cinema desconhecido com endereço
    assert "Plano Piloto" in get_cinema_regions("Cine Desconhecido", "Asa Norte, Brasília")


@pytest.mark.anyio
async def test_events_agent_demo_discover_sem_filtros():
    agent = EventsAgent(DEMO_SETTINGS)
    async with httpx.AsyncClient() as client:
        response = await agent.discover(EventsFilter(), client)

    assert response.status == "ok"
    assert response.total_encontrados > 0
    assert len(response.candidatos) == response.total_encontrados
    first = response.candidatos[0]
    assert isinstance(first, EventCandidate)
    assert first.codigo
    assert first.nome
    assert first.fonte_url


@pytest.mark.anyio
async def test_events_agent_filtra_por_categoria():
    agent = EventsAgent(DEMO_SETTINGS)
    async with httpx.AsyncClient() as client:
        response = await agent.discover(EventsFilter(categorias=["natureza"]), client)

    assert response.status == "ok"
    assert len(response.candidatos) > 0
    assert all(c.categoria.lower() == "natureza" for c in response.candidatos)


@pytest.mark.anyio
async def test_events_agent_filtra_por_regiao():
    agent = EventsAgent(DEMO_SETTINGS)
    async with httpx.AsyncClient() as client:
        # Busca sem acento para testar normalização
        response = await agent.discover(EventsFilter(regiao="lago sul"), client)

    assert response.status == "ok"
    assert len(response.candidatos) > 0
    assert all("lago sul" in c.regiao_administrativa.lower() for c in response.candidatos)


@pytest.mark.anyio
async def test_events_agent_filtra_por_criancas_estrito():
    agent = EventsAgent(DEMO_SETTINGS)
    async with httpx.AsyncClient() as client:
        response = await agent.discover(EventsFilter(criancas=True), client)

    assert response.status == "ok"
    # Regra estrita: apenas adequado_criancas == True
    assert all(c.adequado_criancas is True for c in response.candidatos)
    assert any("desconsideradas" in aviso for aviso in response.mensagens_aviso)


@pytest.mark.anyio
async def test_events_agent_filtra_por_preco_maximo():
    agent = EventsAgent(DEMO_SETTINGS)
    async with httpx.AsyncClient() as client:
        # Passeios totalmente gratuitos (teto 0)
        response = await agent.discover(EventsFilter(preco_maximo=Decimal("0.00")), client)

    assert response.status == "ok"
    assert len(response.candidatos) > 0
    assert all(c.preco_minimo == Decimal("0") or c.preco_minimo is None for c in response.candidatos)


@pytest.mark.anyio
async def test_events_agent_no_match():
    agent = EventsAgent(DEMO_SETTINGS)
    async with httpx.AsyncClient() as client:
        response = await agent.discover(EventsFilter(regiao="Regiao Inexistente no DF 999"), client)

    assert response.status == "no_match"
    assert response.total_encontrados == 0
    assert len(response.candidatos) == 0
    assert any("Nenhum passeio" in aviso for aviso in response.mensagens_aviso)


@pytest.mark.anyio
async def test_events_agent_com_sessoes_cinema_e_resolucao_de_regiao():
    # Simula mock de retorno do Supabase com sessão de cinema
    cinema_row = {
        "id": str(UUID(int=42)),
        "cinema_nome": "Kinoplex ParkShopping",
        "cinema_endereco": "Guará, Brasília - DF",
        "filme": "Filme de Teste",
        "genero": "Aventura",
        "duracao_min": 120,
        "classificacao": "10 anos",
        "data": DAY.isoformat(),
        "horario": "15:00:00",
        "sala": "Sala 2",
        "tipo_sessao": "2D",
        "preco_inteira": 35.00,
        "preco_meia_estimado": 17.50,
        "publicado": True,
        "coletado_em": "2026-11-17T08:00:00+00:00",
    }

    settings = Settings(
        supabase_url="https://mock.supabase.co",
        supabase_publishable_key="sb_publishable_test",
        catalog_table="passeios",
        catalog_tables=["passeios", "sessoes_cinema"],
    )

    def handler(request: httpx.Request):
        url = str(request.url)
        if "sessoes_cinema" in url:
            offset = int(request.url.params.get("offset", 0))
            rows = [cinema_row]
            return httpx.Response(200, json=rows[offset:offset + 100])
        if "passeios" in url:
            return httpx.Response(200, json=[])
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        agent = EventsAgent(settings)
        # Busca especificando a região do cinema (Guará)
        response = await agent.discover(EventsFilter(regiao="Guará"), client)

    assert response.status == "ok"
    assert response.total_encontrados == 1
    cinema_candidate = response.candidatos[0]
    assert cinema_candidate.tipo == "cinema"
    assert cinema_candidate.cinema_nome == "Kinoplex ParkShopping"
    assert cinema_candidate.regiao_administrativa == "Guará"
    assert cinema_candidate.sessao_data == DAY


@pytest.mark.anyio
async def test_events_agent_substituicao_com_exclude_codigos():
    agent = EventsAgent(DEMO_SETTINGS)
    async with httpx.AsyncClient() as client:
        # Busca inicial
        initial = await agent.discover(EventsFilter(limite=5), client)
        assert initial.status == "ok"
        assert len(initial.candidatos) > 1
        first_code = initial.candidatos[0].codigo

        # Pedido de substituição (excluindo o primeiro código)
        revision = await agent.discover(EventsFilter(exclude_codigos=[first_code], limite=5), client)
        assert revision.status == "ok"
        returned_codes = [c.codigo for c in revision.candidatos]
        assert first_code not in returned_codes


@pytest.mark.anyio
async def test_events_agent_campos_centavos_e_situacao():
    agent = EventsAgent(DEMO_SETTINGS)
    async with httpx.AsyncClient() as client:
        response = await agent.discover(EventsFilter(execution_id="exec-123", limite=2), client)

    assert response.situacao == "ok"
    assert response.status == "ok"
    assert response.execution_id == "exec-123"
    assert response.agente_origem == "eventos"
    assert response.agente_destino == "orquestrador"
    assert response.tarefa == "descobrir_candidatos"

    for candidate in response.candidatos:
        assert candidate.custo_base_tipo == "por_pessoa"
        if candidate.preco_minimo is not None:
            assert candidate.preco_minimo_centavos == int(round(candidate.preco_minimo * 100))
        if candidate.preco_maximo is not None:
            assert candidate.preco_maximo_centavos == int(round(candidate.preco_maximo * 100))


def test_events_agent_api_endpoint():
    app = create_app(DEMO_SETTINGS)
    client = TestClient(app)

    payload = {"regiao": "Plano Piloto", "categorias": ["cultura"], "limite": 5}
    response = client.post("/api/agents/events/discover", json=payload)

    assert response.status_code == 200
    data = response.json()
    assert data["status"] in {"ok", "no_match"}
    assert "candidatos" in data
    assert "filtros_aplicados" in data
    assert data["filtros_aplicados"]["regiao"] == "Plano Piloto"


def test_events_agent_json_serialization_para_orquestrador():
    agent = EventsAgent(DEMO_SETTINGS)

    async def run():
        async with httpx.AsyncClient() as client:
            return await agent.discover(EventsFilter(limite=2), client)

    import asyncio
    resp = asyncio.run(run())
    dumped = resp.model_dump(mode="json")

    # Garante que serializa perfeitamente para JSON nativo (troca de mensagens HTTP/JSON)
    import json
    json_str = json.dumps(dumped)
    assert "candidatos" in json_str
    assert "status" in json_str


def test_ra_coordinates_mapping():
    assert len(RA_COORDINATES) == 37
    # RAs periféricas e centrais possuem coordenadas distintas
    ceilandia = get_ra_coordinates("Ceilândia")
    gama = get_ra_coordinates("Gama")
    plano = get_ra_coordinates("Plano Piloto")
    assert ceilandia != gama
    assert ceilandia != plano

    # RA-36 (26 de Setembro) e RA-37 (Ponte Alta)
    assert get_ra_coordinates("26 de Setembro") == (-15.7889, -48.0650)
    assert get_ra_coordinates("RA-36") == (-15.7889, -48.0650)
    assert get_ra_coordinates("Ponte Alta") == (-15.9889, -48.1028)
    assert get_ra_coordinates("RA-37") == (-15.9889, -48.1028)

    # RA desconhecida cai no fallback de Brasília Centro
    assert get_ra_coordinates("RA Inexistente") == plano


@pytest.mark.anyio
async def test_weather_forecast_mock_chuva():
    mock_data = {
        "daily": {
            "time": [DAY.isoformat()],
            "weather_code": [81],  # Pancadas de chuva moderadas
            "temperature_2m_max": [25.0],
            "temperature_2m_min": [18.0],
            "precipitation_probability_max": [85],
            "precipitation_sum": [12.5],
        }
    }

    def handler(request: httpx.Request):
        return httpx.Response(200, json=mock_data)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        forecast = await get_weather_forecast("Taguatinga", DAY, client)

    assert forecast.status == "disponivel"
    assert forecast.chove is True
    assert forecast.recomendacao_ambiente == "coberto"
    assert forecast.probabilidade_chuva == 85
    assert "Atenção ao clima" in (forecast.aviso or "")


@pytest.mark.anyio
async def test_weather_forecast_mock_ceu_limpo():
    mock_data = {
        "daily": {
            "time": [DAY.isoformat()],
            "weather_code": [0],  # Céu limpo
            "temperature_2m_max": [28.0],
            "temperature_2m_min": [17.0],
            "precipitation_probability_max": [10],
            "precipitation_sum": [0.0],
        }
    }

    def handler(request: httpx.Request):
        return httpx.Response(200, json=mock_data)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        forecast = await get_weather_forecast("Plano Piloto", DAY, client)

    assert forecast.status == "disponivel"
    assert forecast.chove is False
    assert forecast.recomendacao_ambiente == "aberto"
    assert forecast.aviso is None


@pytest.mark.anyio
async def test_weather_forecast_isola_cache_entre_clientes_com_mesmo_transporte():
    def handler(request: httpx.Request):
        chove = request.headers["x-cenario"] == "chuva"
        return httpx.Response(200, json={
            "daily": {
                "time": [DAY.isoformat()],
                "weather_code": [63 if chove else 0],
                "temperature_2m_max": [22.0 if chove else 28.0],
                "temperature_2m_min": [18.0],
                "precipitation_probability_max": [85 if chove else 10],
                "precipitation_sum": [10.0 if chove else 0.0],
            },
        })

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport, headers={"x-cenario": "ceu-limpo"}) as client:
        previsao_ceu_limpo = await get_weather_forecast("Plano Piloto", DAY, client)
    async with httpx.AsyncClient(transport=transport, headers={"x-cenario": "chuva"}) as client:
        previsao_chuva = await get_weather_forecast("Plano Piloto", DAY, client)

    assert previsao_ceu_limpo.chove is False
    assert previsao_chuva.chove is True


@pytest.mark.anyio
async def test_weather_forecast_offline_resiliencia_rnf05():
    def handler(request: httpx.Request):
        return httpx.Response(500)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        forecast = await get_weather_forecast("Guará", DAY, client)

    assert forecast.status == "indisponivel"
    assert "indisponível" in (forecast.aviso or "").lower()


@pytest.mark.anyio
async def test_events_agent_integra_clima_e_alerta_chuva():
    mock_weather = {
        "daily": {
            "time": [DAY.isoformat()],
            "weather_code": [95],  # Tempestade
            "temperature_2m_max": [24.0],
            "temperature_2m_min": [19.0],
            "precipitation_probability_max": [90],
            "precipitation_sum": [15.0],
        }
    }

    def handler(request: httpx.Request):
        if "open-meteo" in str(request.url):
            return httpx.Response(200, json=mock_weather)
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        agent = EventsAgent(DEMO_SETTINGS)
        response = await agent.discover(
            EventsFilter(regiao="Plano Piloto", data_desejada=DAY, checar_clima=True),
            client,
        )

    assert response.status == "ok"
    assert response.previsao_clima is not None
    assert response.previsao_clima.chove is True
    assert any("Atenção ao clima" in aviso for aviso in response.mensagens_aviso)


@pytest.mark.anyio
async def test_events_agent_chuva_com_filtro_ar_livre_emite_alerta_conflito():
    mock_weather = {
        "daily": {
            "time": [DAY.isoformat()],
            "weather_code": [63],  # Chuva moderada
            "temperature_2m_max": [22.0],
            "temperature_2m_min": [18.0],
            "precipitation_probability_max": [85],
            "precipitation_sum": [10.0],
        }
    }

    def handler(request: httpx.Request):
        if "open-meteo" in str(request.url):
            return httpx.Response(200, json=mock_weather)
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        agent = EventsAgent(DEMO_SETTINGS)
        response = await agent.discover(
            EventsFilter(regiao="Plano Piloto", data_desejada=DAY, checar_clima=True, ambiente="aberto"),
            client,
        )

    assert response.previsao_clima is not None
    assert response.previsao_clima.chove is True
    assert any("Alerta de Clima Desfavorável" in aviso for aviso in response.mensagens_aviso)


@pytest.mark.anyio
async def test_events_agent_infere_regiao_da_query_para_clima():
    mock_weather = {
        "daily": {
            "time": [DAY.isoformat()],
            "weather_code": [0],  # Céu limpo
            "temperature_2m_max": [28.0],
            "temperature_2m_min": [20.0],
            "precipitation_probability_max": [10],
            "precipitation_sum": [0.0],
        }
    }

    url_capturada = []

    def handler(request: httpx.Request):
        if "open-meteo" in str(request.url):
            url_capturada.append(str(request.url))
            return httpx.Response(200, json=mock_weather)
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        agent = EventsAgent(DEMO_SETTINGS)
        response = await agent.discover(
            EventsFilter(query="Quero passear em Taguatinga no sábado", data_desejada=DAY, checar_clima=True),
            client,
        )

    assert response.previsao_clima is not None
    assert response.previsao_clima.regiao == "Taguatinga"
    assert len(url_capturada) > 0
    # Coordenadas aproximadas de Taguatinga (-15.8333, -48.0567)
    assert "latitude=-15.8333" in url_capturada[0]


@pytest.mark.anyio
async def test_events_adapter_classifica_esportes_e_eixao_como_ao_ar_livre():
    from backend.events_adapter import EventRecord

    rec_eixao = EventRecord(
        id_evento="teste_eixao",
        nome_evento="Eixão do Lazer — Domingo de Caminhada e Bike",
        local_nome="Eixo Rodoviário DF-002",
        regiao_administrativa="Plano Piloto",
    )
    tour_eixao = rec_eixao.as_tour()
    assert tour_eixao.ambiente == "ao_ar_livre"

    rec_corrida = EventRecord(
        id_evento="teste_corrida",
        nome_evento="Circuito das Estações 2026 — Etapa Brasília",
        local_nome="Esplanada dos Ministérios",
        regiao_administrativa="Plano Piloto",
    )
    tour_corrida = rec_corrida.as_tour()
    assert tour_corrida.ambiente == "ao_ar_livre"

    rec_ccbb = EventRecord(
        id_evento="teste_ccbb",
        nome_evento="Exposição de Arte Contemporânea",
        local_nome="CCBB Brasília (Galeria 1)",
        regiao_administrativa="Plano Piloto",
    )
    tour_ccbb = rec_ccbb.as_tour()
    assert tour_ccbb.ambiente == "coberto"

    rec_poco = EventRecord(
        id_evento="teste_eco",
        nome_evento="Expedição Ecológica às Cachoeiras do Poço Azul",
        local_nome="Complexo Poço Azul",
        regiao_administrativa="Brazlândia",
        categoria="Ecoturismo & Cachoeiras",
    )
    tour_poco = rec_poco.as_tour()
    assert tour_poco.ambiente == "ao_ar_livre"

    rec_zoo = EventRecord(
        id_evento="teste_zoo",
        nome_evento="Circuito Educativo da Fauna no Zoológico de Brasília",
        local_nome="Fundação Jardim Zoológico de Brasília",
        regiao_administrativa="Plano Piloto",
        categoria="Infantil, Família & Natureza",
    )
    tour_zoo = rec_zoo.as_tour()
    assert tour_zoo.ambiente == "ao_ar_livre"
    assert tour_zoo.adequado_criancas is True

    rec_planetario = EventRecord(
        id_evento="teste_planetario",
        nome_evento="Sessão Astronômica Infantil na Cúpula",
        local_nome="Planetário de Brasília Luiz Cruls",
        regiao_administrativa="Plano Piloto",
        categoria="Infantil, Família & Ciência",
    )
    tour_planetario = rec_planetario.as_tour()
    assert tour_planetario.ambiente == "coberto"
    assert tour_planetario.adequado_criancas is True


@pytest.mark.anyio
async def test_events_agent_integra_eventos_sympla_e_brasilia():
    evento_row = {
        "id_evento": "GEEK-x1arena-df",
        "fonte": "start.gg",
        "nome_evento": "Torneio de Tekken 8 e Street Fighter",
        "categoria": "Torneios e eSports",
        "data_inicio": DAY.isoformat(),
        "hora_inicio": "14:00:00",
        "data_fim": DAY.isoformat(),
        "hora_fim": "20:00:00",
        "dia_semana": "sábado",
        "local_nome": "Arena Gamer Brasília",
        "endereco": "CLN 307 Bloco B, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7781,
        "longitude": -47.8872,
        "organizador": "Federação Gamer DF",
        "gratuito": False,
        "preco_minimo": 25.00,
        "imagem_url": "https://img/tekken.jpg",
        "url_evento": "https://start.gg/t1",
        "publicado": True,
    }

    settings = Settings(
        supabase_url="https://mock.supabase.co",
        supabase_publishable_key="sb_publishable_test",
        catalog_table="passeios",
        catalog_tables=["passeios", "eventos_sympla"],
    )

    def handler(request: httpx.Request):
        url = str(request.url)
        if "eventos_sympla" in url or "eventos_brasilia" in url:
            offset = int(request.url.params.get("offset", 0))
            return httpx.Response(200, json=[evento_row][offset:offset + 100])
        if "passeios" in url:
            return httpx.Response(200, json=[])
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        agent = EventsAgent(settings)
        response = await agent.discover(EventsFilter(regiao="Plano Piloto"), client)

    assert response.status == "ok"
    assert response.total_encontrados == 1
    candidato = response.candidatos[0]
    assert candidato.tipo == "evento"
    assert candidato.codigo == "EVT-GEEK-x1arena-df"
    assert "Tekken 8" in candidato.nome
    assert candidato.preco_minimo == Decimal("25.00")
    assert candidato.preco_minimo_centavos == 2500
    assert candidato.fonte == "start.gg"


@pytest.mark.anyio
async def test_events_agent_ambiente_aberto_e_ao_ar_livre():
    agent = EventsAgent(DEMO_SETTINGS)
    async with httpx.AsyncClient() as client:
        # Busca por "aberto" deve encontrar locais com "ao_ar_livre"
        resp_aberto = await agent.discover(EventsFilter(ambiente="aberto"), client)
        resp_coberto = await agent.discover(EventsFilter(ambiente="coberto"), client)

    assert resp_aberto.status == "ok"
    assert len(resp_aberto.candidatos) > 0
    assert all(c.ambiente in ("aberto", "ao_ar_livre") for c in resp_aberto.candidatos)

    assert resp_coberto.status == "ok"
    assert all(c.ambiente == "coberto" or c.tipo == "cinema" for c in resp_coberto.candidatos)


@pytest.mark.anyio
async def test_events_agent_acessibilidade_rejeita_negacoes():
    itens_passeio = [
        {
            "codigo": "PAS-001",
            "nome": "Museu Nacional da República",
            "descricao": "Espaço cultural moderno com exposições e acervo de arte contemporânea.",
            "categoria": "Cultura",
            "regiao_administrativa": "Plano Piloto",
            "acessibilidade": "Possui rampa de acesso e elevador",
            "ambiente": "coberto",
            "preco_minimo": 0.00,
            "fonte_url": "https://cultura.df.gov.br",
            "verificado_em": "2026-11-01",
            "publicado": True,
        },
        {
            "codigo": "PAS-002",
            "nome": "Mirante Antigo",
            "descricao": "Mirante panorâmico no topo do morro.",
            "categoria": "Mirante",
            "regiao_administrativa": "Plano Piloto",
            "acessibilidade": "Atenção: Não possui rampa de acesso para cadeirantes",
            "ambiente": "aberto",
            "preco_minimo": 0.00,
            "fonte_url": "https://turismo.df.gov.br",
            "verificado_em": "2026-11-01",
            "publicado": True,
        },
        {
            "codigo": "PAS-003",
            "nome": "Trilha Histórica",
            "descricao": "Trilha ecológica rústica de pedras irregulares.",
            "categoria": "Natureza",
            "regiao_administrativa": "Plano Piloto",
            "acessibilidade": "Local rústico, sem rampa e com escadaria",
            "ambiente": "ao_ar_livre",
            "preco_minimo": 0.00,
            "fonte_url": "https://turismo.df.gov.br",
            "verificado_em": "2026-11-01",
            "publicado": True,
        },
    ]

    settings = Settings(
        supabase_url="https://mock.supabase.co",
        supabase_publishable_key="sb_publishable_test",
        catalog_table="passeios",
        catalog_tables=["passeios"],
    )

    def handler(request: httpx.Request):
        url = str(request.url)
        if "passeios" in url:
            offset = int(request.url.params.get("offset", 0))
            return httpx.Response(200, json=itens_passeio[offset:])
        return httpx.Response(200, json={})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        agent = EventsAgent(settings)
        response = await agent.discover(EventsFilter(acessibilidade="rampa"), client)

    assert response.status == "ok"
    assert len(response.candidatos) == 1
    assert response.candidatos[0].codigo == "PAS-001"
    assert "Possui rampa" in (response.candidatos[0].acessibilidade or "")


@pytest.mark.anyio
async def test_events_agent_filtro_publico_alvo_geek():
    agent = EventsAgent(DEMO_SETTINGS)
    async with httpx.AsyncClient() as client:
        response = await agent.discover(EventsFilter(publico_alvo="geek"), client)

    # Verifica se os candidatos atendem ao perfil geek ou se lista é consistente
    assert response.situacao in ("ok", "dados_insuficientes")


@pytest.mark.anyio
async def test_events_agent_filtra_evento_por_data_no_periodo():
    dia_inicio = today_local() + timedelta(days=2)
    dia_meio = today_local() + timedelta(days=3)
    dia_fim = today_local() + timedelta(days=5)

    evento_periodo = {
        "id_evento": "CCB-mostra-cinema",
        "fonte": "ccbb_brasilia",
        "nome_evento": "Mostra de Cinema Italiano",
        "categoria": "Cinema e Audiovisual",
        "data_inicio": dia_inicio.isoformat(),
        "hora_inicio": "19:00:00",
        "data_fim": dia_fim.isoformat(),
        "hora_fim": "21:30:00",
        "dia_semana": "quinta-feira",
        "local_nome": "CCBB Brasília",
        "endereco": "SCES Trecho 2",
        "regiao_administrativa": "Plano Piloto",
        "gratuito": False,
        "preco_minimo": 10.00,
        "publicado": True,
    }

    settings = Settings(
        supabase_url="https://mock.supabase.co",
        supabase_publishable_key="sb_publishable_test",
        catalog_table="passeios",
        catalog_tables=["passeios", "eventos_sympla"],
    )

    def handler(request: httpx.Request):
        url = str(request.url)
        if "eventos_sympla" in url:
            return httpx.Response(200, json=[evento_periodo])
        if "open-meteo" in url:
            return httpx.Response(
                200,
                json={
                    "daily": {
                        "time": [dia_meio.isoformat()],
                        "temperature_2m_max": [25.0],
                        "temperature_2m_min": [18.0],
                        "precipitation_probability_max": [10],
                        "precipitation_sum": [0.0],
                        "weather_code": [0],
                    }
                },
            )
        return httpx.Response(200, json=[])

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        agent = EventsAgent(settings)
        # Busca no dia do meio da mostra: deve encontrar com sucesso
        response = await agent.discover(EventsFilter(data_desejada=dia_meio), client)

    assert response.status == "ok"
    assert any("Mostra de Cinema Italiano" in c.nome for c in response.candidatos)


# -----------------------------------------------------------------------------
# Testes da Evolução dos Agentes (Semana 4 - Critérios de Eventos)
# -----------------------------------------------------------------------------

@pytest.mark.anyio
async def test_events_llm_seleciona_passeio_cultural_com_evidencias():
    from backend.agents.planner.eventos_llm import EventosLLM
    from backend.agents.planner.llm import ClienteLLM
    from backend.agents.planner.schemas import PlanRequest
    import json

    candidato_ccbb = EventCandidate(
        codigo="PAS-CCBB",
        nome="Centro Cultural Banco do Brasil",
        descricao="Exposições de artes visuais e cinema.",
        categoria="cultura",
        regiao_administrativa="Plano Piloto",
        ambiente="coberto",
        preco_minimo_centavos=0,
        preco_maximo_centavos=0,
        fonte_url="https://ccbb.com.br",
        verificado_em=date(2026, 11, 1),
    )

    def handle(request: httpx.Request):
        assert request.url.path == "/api/chat"
        corpo = json.loads(request.content)
        assert "Agente de Eventos" in corpo["messages"][0]["content"]
        return httpx.Response(200, json={
            "message": {
                "content": json.dumps({"selecao": [{"codigo": "PAS-CCBB", "campo_evidencia": "categoria"}]})
            }
        })

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        llm = ClienteLLM(client, DEMO_SETTINGS)
        agente_llm = EventosLLM(llm, "eventos:teste")
        pedido = PlanRequest(mensagem="Quero um passeio cultural", origem="Plano Piloto", data=DAY, orcamento_centavos=5000)
        analise = await agente_llm.selecionar(pedido, [candidato_ccbb], clima=None, tentativa=0, limite=3, revisao=None)

    assert analise.tentativa == 0
    assert len(analise.selecao) == 1
    sel = analise.selecao[0]
    assert sel.codigo == "PAS-CCBB"
    assert sel.campo_evidencia == "categoria"
    assert sel.evidencia == "cultura"
    assert sel.fonte_url == "https://ccbb.com.br"


@pytest.mark.anyio
async def test_events_llm_seleciona_cinema_com_horario_e_sala():
    from backend.agents.planner.eventos_llm import EventosLLM
    from backend.agents.planner.llm import ClienteLLM
    from backend.agents.planner.schemas import PlanRequest
    from datetime import time
    import json

    sessao_cinema = EventCandidate(
        codigo="CINE-PIER-01",
        nome="Os Farofeiros 3",
        descricao="Sessão de comédia no Pier 21.",
        categoria="entretenimento",
        regiao_administrativa="Lago Sul",
        tipo="cinema",
        cinema_nome="Cinemark Pier 21",
        sessao_data=DAY,
        sessao_horario=time(17, 0),
        preco_minimo_centavos=2050,
        preco_maximo_centavos=4100,
        ambiente="coberto",
        fonte_url="https://ingresso.com/pier21",
        verificado_em=date(2026, 11, 4),
    )

    def handle(request: httpx.Request):
        assert request.url.path == "/api/chat"
        return httpx.Response(200, json={
            "message": {
                "content": json.dumps({"selecao": [{"codigo": "CINE-PIER-01", "campo_evidencia": "sessao_horario"}]})
            }
        })

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        llm = ClienteLLM(client, DEMO_SETTINGS)
        agente_llm = EventosLLM(llm, "eventos:teste")
        pedido = PlanRequest(mensagem="Quero ver filme no cinema", origem="Lago Sul", data=DAY, orcamento_centavos=5000)
        analise = await agente_llm.selecionar(pedido, [sessao_cinema], clima=None, tentativa=0, limite=2, revisao=None)

    assert len(analise.selecao) == 1
    assert analise.selecao[0].codigo == "CINE-PIER-01"
    assert analise.selecao[0].campo_evidencia == "sessao_horario"
    assert analise.selecao[0].fonte_url == "https://ingresso.com/pier21"


@pytest.mark.anyio
async def test_events_llm_recusa_codigo_repetido_ou_fora_do_catalogo():
    from backend.agents.planner.eventos_llm import EventosLLM
    from backend.agents.planner.llm import LLMError, ClienteLLM
    from backend.agents.planner.schemas import PlanRequest
    import json

    cand = EventCandidate(
        codigo="PAS-01", nome="Museu", descricao="Exposição", categoria="cultura",
        regiao_administrativa="Plano Piloto", ambiente="coberto", fonte_url="https://m.br",
        verificado_em=date(2026, 11, 1),
    )

    def handle_repetido(request: httpx.Request):
        return httpx.Response(200, json={
            "message": {
                "content": json.dumps({"selecao": [
                    {"codigo": "PAS-01", "campo_evidencia": "categoria"},
                    {"codigo": "PAS-01", "campo_evidencia": "categoria"},
                ]})
            }
        })

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle_repetido)) as client:
        agente = EventosLLM(ClienteLLM(client, DEMO_SETTINGS), "teste")
        with pytest.raises(LLMError, match="código repetido ou seleção sem evidência"):
            await agente.selecionar(PlanRequest(mensagem="teste", origem="DF", data=DAY, orcamento_centavos=5000), [cand], None, 0, 5, None)

    def handle_inexistente(request: httpx.Request):
        return httpx.Response(200, json={
            "message": {
                "content": json.dumps({"selecao": [{"codigo": "CODIGO-INVENTADO", "campo_evidencia": "categoria"}]})
            }
        })

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle_inexistente)) as client:
        agente = EventosLLM(ClienteLLM(client, DEMO_SETTINGS), "teste")
        with pytest.raises(LLMError, match="código repetido ou seleção sem evidência"):
            await agente.selecionar(PlanRequest(mensagem="teste", origem="DF", data=DAY, orcamento_centavos=5000), [cand], None, 0, 5, None)


def test_selecao_deterministica_respeita_reduzir_entrada_e_transporte():
    from backend.agents.planner.eventos_llm import selecao_deterministica
    from backend.agents.planner.schemas import PlanRequest

    c_caro_perto = EventCandidate(
        codigo="CARO-TAG", nome="Teatro Caro", descricao="Show em Taguatinga",
        categoria="cultura", regiao_administrativa="Taguatinga", preco_maximo_centavos=10000,
        ambiente="coberto", fonte_url="https://t.br", verificado_em=date(2026, 11, 1),
    )
    c_gratis_longe = EventCandidate(
        codigo="GRATIS-PLANO", nome="Museu Gratuito", descricao="Exposição no Plano Piloto",
        categoria="cultura", regiao_administrativa="Plano Piloto", preco_maximo_centavos=0,
        ambiente="coberto", fonte_url="https://m.br", verificado_em=date(2026, 11, 1),
    )

    pedido = PlanRequest(mensagem="passeio", origem="Taguatinga", data=DAY, orcamento_centavos=5000)

    # 1. Com prioridade "reduzir_entrada": gratuito deve vir primeiro
    sel_entrada = selecao_deterministica(
        [c_caro_perto, c_gratis_longe], pedido, clima=None, limite=2,
        revisao={"prioridade": "reduzir_entrada"},
    )
    assert sel_entrada[0].codigo == "GRATIS-PLANO"
    assert sel_entrada[0].campo_evidencia == "preco_maximo_centavos"
    assert sel_entrada[0].evidencia == 0

    # 2. Com prioridade "reduzir_transporte": candidato de Taguatinga deve vir primeiro
    sel_transp = selecao_deterministica(
        [c_gratis_longe, c_caro_perto], pedido, clima=None, limite=2,
        revisao={"prioridade": "reduzir_transporte"},
    )
    assert sel_transp[0].codigo == "CARO-TAG"
    assert sel_transp[0].campo_evidencia == "regiao_administrativa"
    assert sel_transp[0].evidencia == "Taguatinga"


def test_selecao_deterministica_prioriza_coberto_com_chuva():
    from backend.agents.contracts import WeatherForecast
    from backend.agents.planner.eventos_llm import selecao_deterministica
    from backend.agents.planner.schemas import PlanRequest

    c_aberto = EventCandidate(
        codigo="PARQUE-ABERTO", nome="Parque da Cidade", descricao="Parque amplo ao ar livre",
        categoria="natureza", regiao_administrativa="Plano Piloto", ambiente="aberto",
        fonte_url="https://parque.df.gov.br", verificado_em=date(2026, 11, 1),
    )
    c_coberto = EventCandidate(
        codigo="CCBB-COBERTO", nome="CCBB Brasília", descricao="Centro cultural com galerias cobertas",
        categoria="cultura", regiao_administrativa="Plano Piloto", ambiente="coberto",
        fonte_url="https://ccbb.com.br", verificado_em=date(2026, 11, 1),
    )

    pedido = PlanRequest(mensagem="passeio", origem="Plano Piloto", data=DAY, orcamento_centavos=5000)
    clima_chuva = WeatherForecast(
        regiao="Plano Piloto", data=DAY, status="disponivel",
        chove=True, probabilidade_chuva=85, precipitacao_mm=12.5,
        recomendacao_ambiente="coberto",
    )

    # 1. Com chuva prevista, o coberto deve vir primeiro e ter evidência de ambiente
    sel_chuva = selecao_deterministica(
        [c_aberto, c_coberto], pedido, clima=clima_chuva, limite=2,
    )
    assert sel_chuva[0].codigo == "CCBB-COBERTO"
    assert sel_chuva[0].campo_evidencia == "ambiente"
    assert sel_chuva[0].evidencia == "coberto"

    # 2. Sem chuva (clima bom), mantém ordem estável
    clima_limpo = WeatherForecast(
        regiao="Plano Piloto", data=DAY, status="disponivel",
        chove=False, probabilidade_chuva=10, precipitacao_mm=0.0,
        recomendacao_ambiente="aberto",
    )
    sel_limpo = selecao_deterministica(
        [c_aberto, c_coberto], pedido, clima=clima_limpo, limite=2,
    )
    assert sel_limpo[0].codigo == "PARQUE-ABERTO"

    cinema = c_coberto.model_copy(update={"tipo": "cinema", "ambiente": "misto"})
    selecao, = selecao_deterministica([cinema], pedido, clima=clima_chuva, limite=1)
    assert (selecao.campo_evidencia, selecao.evidencia) == ("tipo", "cinema")


# -----------------------------------------------------------------------------
# Testes de Regressão e Confiabilidade de Clima (C-01 a C-06)
# -----------------------------------------------------------------------------


def test_c04_resolucao_ra_sem_colisao_de_prefixo_e_romanos_exatos():
    # Sobradinho vs Sobradinho II (incluindo prefixo RA e algarismos romanos/arábicos)
    assert get_ra_coordinates("Sobradinho") == RA_COORDINATES["sobradinho"]
    assert get_ra_coordinates("Sobradinho I") == RA_COORDINATES["sobradinho"]
    assert get_ra_coordinates("RA-V") == RA_COORDINATES["sobradinho"]
    assert get_ra_coordinates("Sobradinho II") == RA_COORDINATES["sobradinho ii"]
    assert get_ra_coordinates("RA Sobradinho II") == RA_COORDINATES["sobradinho ii"]
    assert get_ra_coordinates("Sobradinho 2") == RA_COORDINATES["sobradinho ii"]
    assert get_ra_coordinates("RA-XXVI") == RA_COORDINATES["sobradinho ii"]
    assert get_ra_coordinates("Sobradinho") != get_ra_coordinates("RA Sobradinho II")

    # Riacho Fundo vs Riacho Fundo II
    assert get_ra_coordinates("Riacho Fundo") == RA_COORDINATES["riacho fundo"]
    assert get_ra_coordinates("RA-XVII") == RA_COORDINATES["riacho fundo"]
    assert get_ra_coordinates("Riacho Fundo II") == RA_COORDINATES["riacho fundo ii"]
    assert get_ra_coordinates("RA Riacho Fundo II") == RA_COORDINATES["riacho fundo ii"]
    assert get_ra_coordinates("RA-XXI") == RA_COORDINATES["riacho fundo ii"]
    assert get_ra_coordinates("Riacho Fundo") != get_ra_coordinates("RA Riacho Fundo II")

    # RA-XXXVI (26 de Setembro) vs RA-XXXVII (Ponte Alta) sem colisão de substring romana
    assert get_ra_coordinates("RA-XXXVI") == RA_COORDINATES["26 de setembro"]
    assert get_ra_coordinates("RA-XXXVII") == RA_COORDINATES["ponte alta"]
    assert get_ra_coordinates("RA-VI") == RA_COORDINATES["planaltina"]
    assert get_ra_coordinates("RA-VII") == RA_COORDINATES["paranoa"]
    assert get_ra_coordinates("RA-VIII") == RA_COORDINATES["nucleo bandeirante"]

    # Região desconhecida sinaliza fallback explícito
    chave, display, coords, is_fallback = resolve_ra("Bairro Inexistente XYZ")
    assert is_fallback is True
    assert chave == "plano piloto"
    assert coords == RA_COORDINATES["plano piloto"]
    assert display == "Bairro Inexistente XYZ"


@pytest.mark.anyio
@pytest.mark.parametrize("erro_tipo", ["timeout", "connect_error", "http_429", "http_500", "invalid_json"])
async def test_c01_tratamento_excecoes_rede_e_json_invalido(erro_tipo):
    clear_weather_cache()

    def handler(request: httpx.Request):
        if erro_tipo == "timeout":
            raise httpx.ReadTimeout("Timeout Open-Meteo", request=request)
        if erro_tipo == "connect_error":
            raise httpx.ConnectError("Conexão recusada", request=request)
        if erro_tipo == "http_429":
            return httpx.Response(429, text="Too Many Requests")
        if erro_tipo == "http_500":
            return httpx.Response(500, text="Internal Server Error")
        return httpx.Response(200, content=b"{json-corrompido")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        forecast = await get_weather_forecast("Gama", DAY, client)

    assert forecast.status == "indisponivel"
    assert forecast.chove is False
    assert forecast.recomendacao_ambiente == "indiferente"
    assert forecast.aviso is not None and "indisponível" in forecast.aviso.lower()


@pytest.mark.anyio
@pytest.mark.parametrize("payload_daily", [
    # 1. Todos os indicadores nulos
    {
        "time": [DAY.isoformat()],
        "weather_code": [None],
        "temperature_2m_max": [None],
        "temperature_2m_min": [None],
        "precipitation_probability_max": [None],
        "precipitation_sum": [None],
    },
    # 2. Séries curtas ou de tamanhos diferentes (sem provocar IndexError)
    {
        "time": [DAY.isoformat()],
        "weather_code": [],
        "temperature_2m_max": [27.0],
        "precipitation_probability_max": [],
    },
    # 3. Probabilidade desconhecida em dia sem código de chuva (não deve afirmar "aberto")
    {
        "time": [DAY.isoformat()],
        "weather_code": [0],
        "temperature_2m_max": [28.0],
        "temperature_2m_min": [18.0],
        "precipitation_probability_max": [None],
        "precipitation_sum": [0.0],
    },
    # 4. Valores fora dos limites ou inconsistentes (prob > 100, precip < 0, t_max < t_min)
    {
        "time": [DAY.isoformat()],
        "weather_code": [0],
        "temperature_2m_max": [15.0],
        "temperature_2m_min": [22.0],
        "precipitation_probability_max": [130],
        "precipitation_sum": [-1.0],
    },
    # 5. Valores não finitos (NaN / Inf)
    {
        "time": [DAY.isoformat()],
        "weather_code": [0],
        "temperature_2m_max": [float("nan")],
        "temperature_2m_min": [18.0],
        "precipitation_probability_max": [10],
        "precipitation_sum": [0.0],
    },
])
async def test_c02_nao_recomenda_ceu_aberto_com_dados_ausentes_ou_invalidos(payload_daily):
    clear_weather_cache()

    def handler(request: httpx.Request):
        return httpx.Response(200, json={"daily": payload_daily})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        forecast = await get_weather_forecast("Plano Piloto", DAY, client, use_cache=False)

    assert forecast.status == "indisponivel"
    assert forecast.recomendacao_ambiente == "indiferente"
    assert forecast.chove is False
    assert forecast.aviso is not None


@pytest.mark.anyio
async def test_c06_chuva_pelo_codigo_wmo_sem_probabilidade_nao_informa_zero_porcento():
    clear_weather_cache()
    mock_data = {
        "daily": {
            "time": [DAY.isoformat()],
            "weather_code": [63],  # Chuva moderada
            "temperature_2m_max": [23.0],
            "temperature_2m_min": [18.0],
            "precipitation_probability_max": [None],
            "precipitation_sum": [8.4],
        }
    }

    def handler(request: httpx.Request):
        return httpx.Response(200, json=mock_data)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        forecast = await get_weather_forecast("Taguatinga", DAY, client)

    assert forecast.status == "disponivel"
    assert forecast.chove is True
    assert forecast.recomendacao_ambiente == "coberto"
    assert forecast.probabilidade_chuva is None
    assert forecast.aviso is not None
    assert "0%" not in forecast.aviso
    assert "8.4 mm" in forecast.aviso


@pytest.mark.anyio
async def test_c04_regiao_desconhecida_identifica_fallback_para_brasilia_no_aviso():
    clear_weather_cache()
    mock_data = {
        "daily": {
            "time": [DAY.isoformat()],
            "weather_code": [0],
            "temperature_2m_max": [27.0],
            "temperature_2m_min": [16.0],
            "precipitation_probability_max": [5],
            "precipitation_sum": [0.0],
        }
    }

    def handler(request: httpx.Request):
        return httpx.Response(200, json=mock_data)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        forecast = await get_weather_forecast("Setor Desconhecido 99", DAY, client)

    assert forecast.status == "disponivel"
    assert forecast.localizacao_aproximada is True
    assert forecast.aviso is not None
    assert "Plano Piloto" in forecast.aviso


@pytest.mark.anyio
async def test_c05_janela_de_16_dias_data_futura_atendivel_fora_da_cobertura_e_passada():
    clear_weather_cache()
    hoje = today_local()
    dia_10 = hoje + timedelta(days=10)  # Além dos 7 dias padrão, dentro dos 16 dias suportados
    dia_20 = hoje + timedelta(days=20)  # Fora da janela de 16 dias
    dia_passado = hoje - timedelta(days=1)

    urls_chamadas: list[str] = []

    def handler(request: httpx.Request):
        urls_chamadas.append(str(request.url))
        return httpx.Response(200, json={
            "daily": {
                "time": [dia_10.isoformat()],
                "weather_code": [1],
                "temperature_2m_max": [29.0],
                "temperature_2m_min": [18.0],
                "precipitation_probability_max": [15],
                "precipitation_sum": [0.0],
            }
        })

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        prev_10 = await get_weather_forecast("Gama", dia_10, client)
        prev_20 = await get_weather_forecast("Gama", dia_20, client)
        prev_passado = await get_weather_forecast("Gama", dia_passado, client)

    assert prev_10.status == "disponivel"
    assert prev_10.recomendacao_ambiente == "aberto"
    assert len(urls_chamadas) == 1
    assert "forecast_days=16" in urls_chamadas[0]

    assert prev_20.status == "fora_da_cobertura"
    assert prev_20.recomendacao_ambiente == "indiferente"
    assert "16 dias" in (prev_20.aviso or "")

    assert prev_passado.status == "fora_da_cobertura"
    assert prev_passado.recomendacao_ambiente == "indiferente"
    assert "passado" in (prev_passado.aviso or "").lower()


@pytest.mark.anyio
async def test_c03_c06_agrupamento_por_destino_e_cache_evitam_consultas_repetidas():
    clear_weather_cache()
    chamadas_api = 0

    def handler(request: httpx.Request):
        nonlocal chamadas_api
        chamadas_api += 1
        return httpx.Response(200, json={
            "daily": {
                "time": [DAY.isoformat()],
                "weather_code": [0],
                "temperature_2m_max": [28.0],
                "temperature_2m_min": [17.0],
                "precipitation_probability_max": [10],
                "precipitation_sum": [0.0],
            }
        })

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        # 4 variações da mesma RA (Sobradinho II) + 2 de Gama -> apenas 2 chamadas HTTP reais
        mapa = await get_weather_forecasts_for_regions(
            ["Sobradinho II", "RA Sobradinho II", "RA-XXVI", "Sobradinho 2", "Gama", "RA-II"],
            DAY,
            client,
        )
        assert chamadas_api == 2
        assert "sobradinho ii" in mapa and "gama" in mapa

        # Nova chamada para o mesmo destino e data no mesmo cliente reutiliza o cache
        repetida = await get_weather_forecast("Sobradinho II", DAY, client)
        assert chamadas_api == 2
        assert repetida.status == "disponivel"


@pytest.mark.anyio
async def test_c03_planejador_consulta_clima_do_destino_e_nao_da_origem():
    from backend.agents.planner import AgentGateway, Planner, PlannerLLM, PlannerSettings, SessionStore
    from backend.agents.planner.schemas import DetailRequest, PlanRequest, TransportEstimate

    clear_weather_cache()
    regioes_clima_consultadas: list[str] = []

    candidato_gama_aberto = EventCandidate(
        codigo="PARQUE-GAMA",
        nome="Parque Ecológico do Gama",
        descricao="Trilhas e área verde no Gama.",
        categoria="natureza",
        regiao_administrativa="Gama",
        ambiente="aberto",
        preco_minimo_centavos=0,
        preco_maximo_centavos=0,
        horarios="08:00-18:00",
        duracao_estimada_minutos=120,
        fonte_url="https://ibram.df.gov.br/gama",
        verificado_em=date(2026, 11, 1),
    )
    candidato_plano_coberto = EventCandidate(
        codigo="MUSEU-PLANO",
        nome="Museu Coberto do Plano",
        descricao="Exposição coberta no Plano Piloto.",
        categoria="cultura",
        regiao_administrativa="Plano Piloto",
        ambiente="coberto",
        preco_minimo_centavos=0,
        preco_maximo_centavos=0,
        horarios="09:00-18:00",
        duracao_estimada_minutos=120,
        fonte_url="https://cultura.df.gov.br/museu",
        verificado_em=date(2026, 11, 1),
    )

    async def eventos_override(filtros: EventsFilter):
        cands = [candidato_gama_aberto, candidato_plano_coberto]
        if filtros.ambiente == "coberto":
            cands = [candidato_plano_coberto]
        return EventsResponse(
            execution_id=filtros.execution_id,
            total_encontrados=len(cands),
            candidatos=cands,
            filtros_aplicados=filtros,
        )

    async def clima_override(pedido: PlanRequest):
        alvo = pedido.regiao or pedido.origem
        regioes_clima_consultadas.append(alvo)
        # No Gama faz sol; no Plano Piloto chove
        chove = (alvo == "Plano Piloto")
        return WeatherForecast(
            regiao=alvo,
            data=pedido.data,
            status="disponivel",
            temperatura_maxima=28.0,
            temperatura_minima=18.0,
            probabilidade_chuva=80 if chove else 10,
            precipitacao_mm=10.0 if chove else 0.0,
            codigo_clima=63 if chove else 0,
            descricao_clima="Chuva moderada" if chove else "Céu limpo",
            chove=chove,
            recomendacao_ambiente="coberto" if chove else "aberto",
        )

    async def transporte_override(p: PlanRequest, c: EventCandidate):
        return TransportEstimate(meio=p.meio_transporte, tempo_estimado_min=25, custo_trecho_centavos=500)

    settings = PlannerSettings(agents_mode="mock", llm_mode="fake", max_candidates=3)
    gateway = AgentGateway(
        settings,
        overrides={"eventos": eventos_override, "clima": clima_override, "transporte": transporte_override},
    )
    p = Planner(gateway, PlannerLLM(settings), SessionStore())

    pedido = PlanRequest(
        mensagem="Quero passear no fim de semana saindo de Taguatinga",
        origem="Taguatinga",
        data=DAY,
        participantes=2,
        orcamento_centavos=10000,
    )
    plano = await p.planejar(pedido)

    # Origem é Taguatinga, mas os candidatos são no Gama e no Plano Piloto:
    # o Planejador deve consultar o clima apenas dos destinos (Gama e Plano Piloto), nunca Taguatinga!
    assert "Taguatinga" not in regioes_clima_consultadas
    assert set(regioes_clima_consultadas) == {"Gama", "Plano Piloto"}
    assert plano.sugestoes[0].codigo == "PARQUE-GAMA"
    assert plano.clima is not None and plano.clima.regiao == "Gama"

    # No detalhamento da opção 1 (Gama), o Plano B coberto (Plano Piloto) mantém seu próprio contexto climático
    roteiro = await p.detalhar(DetailRequest(session_id=plano.session_id, opcao=1))
    assert roteiro.clima is not None and roteiro.clima.regiao == "Gama"
    assert roteiro.plano_b_chuva.codigo == "MUSEU-PLANO"
    assert roteiro.plano_b_chuva.clima is not None
    assert roteiro.plano_b_chuva.clima.regiao == "Plano Piloto"
    assert roteiro.plano_b_chuva.clima.chove is True


@pytest.mark.anyio
async def test_evolucao1_climatologia_inmet_mes_inteiro_e_protecao_preventiva():
    clear_weather_cache()
    assert len(INMET_BRASILIA_CLIMATOLOGY) == 12
    # Data em mês chuvoso além de 16 dias (ex.: 25 dias à frente ou dezembro)
    data_futura_chuvosa = date(today_local().year, 12, 18)
    if (data_futura_chuvosa - today_local()).days < 16:
        data_futura_chuvosa = date(today_local().year + 1, 1, 25)

    prev_mensal = await get_weather_forecast("Plano Piloto", data_futura_chuvosa, use_cache=False)
    assert prev_mensal.status == "fora_da_cobertura"
    assert prev_mensal.estimativa_sazonal_inmet is True
    assert prev_mensal.chove_preventivo is True
    assert "INMET" in (prev_mensal.aviso or "")

    # Na época seca (julho, além de 16 dias), chove_preventivo é False
    data_futura_seca = date(today_local().year + 1, 7, 15)
    prev_seca = await get_weather_forecast("Plano Piloto", data_futura_seca, use_cache=False)
    assert prev_seca.estimativa_sazonal_inmet is True
    assert prev_seca.chove_preventivo is False


@pytest.mark.anyio
async def test_evolucao2_clima_da_rota_completa_origem_corredor_destino():
    clear_weather_cache()
    # Entre Taguatinga e Gama existe RA intermediária no corredor (ex.: Riacho Fundo II / Recanto das Emas)
    ra_meio = find_intermediate_route_ra("Taguatinga", "Gama")
    assert ra_meio is not None and ra_meio not in ("Taguatinga", "Gama")

    # Simula sol no destino (Gama: lat -16.0178), mas tempestade no corredor da rota ou origem
    def handler(request: httpx.Request):
        url = str(request.url)
        is_gama = "latitude=-16.0178" in url
        return httpx.Response(200, json={
            "daily": {
                "time": [DAY.isoformat()],
                "weather_code": [0 if is_gama else 95],
                "temperature_2m_max": [28.0 if is_gama else 22.0],
                "temperature_2m_min": [18.0],
                "precipitation_probability_max": [10 if is_gama else 90],
                "precipitation_sum": [0.0 if is_gama else 15.0],
            }
        })

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        rota_prev = await get_route_weather_forecast(
            origem="Taguatinga",
            destino="Gama",
            data_consulta=DAY,
            client=client,
            meio_transporte="moto",
        )

    assert rota_prev.regiao == "Gama"
    assert rota_prev.regiao_origem == "Taguatinga"
    assert rota_prev.regiao_rota_intermediaria == ra_meio
    assert rota_prev.chove is False  # No Gama faz sol
    assert rota_prev.chove_no_trajeto is True  # Mas chove forte no caminho!
    assert rota_prev.chove_preventivo is True  # Protege o motociclista/viajante
    assert rota_prev.recomendacao_ambiente == "coberto"
    assert "Alerta de Chuva no Trajeto" in (rota_prev.aviso or "")


@pytest.mark.anyio
async def test_evolucao3_previsao_por_turno_manha_sol_tarde_chuva():
    clear_weather_cache()
    horas = [f"{DAY.isoformat()}T{h:02d}:00" for h in range(24)]
    # Manhã (06-11h): sol (código 0, prob 10%, 0mm); Tarde (12-17h): tempestade (código 81, prob 85%, 4mm/h)
    w_codes = [0 if h < 12 else (81 if h < 18 else 2) for h in range(24)]
    probs = [10 if h < 12 else (85 if h < 18 else 20) for h in range(24)]
    precips = [0.0 if h < 12 else (4.0 if h < 18 else 0.0) for h in range(24)]
    temps = [20.0 + (h * 0.3) for h in range(24)]

    mock_payload = {
        "daily": {
            "time": [DAY.isoformat()],
            "weather_code": [81],
            "temperature_2m_max": [28.0],
            "temperature_2m_min": [18.0],
            "precipitation_probability_max": [85],
            "precipitation_sum": [24.0],
        },
        "hourly": {
            "time": horas,
            "weather_code": w_codes,
            "temperature_2m": temps,
            "precipitation_probability": probs,
            "precipitation": precips,
        },
    }

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=mock_payload))
    ) as client:
        prev_manha = await get_weather_forecast("Plano Piloto", DAY, client, periodo="manha")
        prev_tarde = await get_weather_forecast("Plano Piloto", DAY, client, periodo="tarde")

    assert prev_manha.turno_avaliado == "manha"
    assert prev_manha.chove is False
    assert prev_manha.recomendacao_ambiente == "aberto"
    assert "No turno da manhã o tempo está firme" in (prev_manha.aviso or "")

    assert prev_tarde.turno_avaliado == "tarde"
    assert prev_tarde.chove is True
    assert prev_tarde.recomendacao_ambiente == "coberto"
    assert "no turno da tarde" in (prev_tarde.aviso or "")


@pytest.mark.anyio
@pytest.mark.parametrize("chove, ambiente_explicito, esperado", [
    (True, None, "coberto"),
    (False, None, "aberto"),
    (True, "aberto", "aberto"),
])
async def test_planejador_troca_para_coberto_quando_pedido_aceita_e_ha_previsao_de_chuva(
    monkeypatch, chove, ambiente_explicito, esperado,
):
    from backend.agents.planner import AgentGateway, Planner, PlannerLLM, PlannerSettings, SessionStore, mocks
    from backend.agents.planner.schemas import PlanRequest

    aberto, coberto, _, _, feira = mocks.CANDIDATOS_MOCK
    aberto = aberto.model_copy(update={"categoria": "cultura"})
    coberto_de_outra_categoria = feira.model_copy(
        update={"ambiente": "coberto", "regiao_administrativa": "Plano Piloto"}
    )
    monkeypatch.setattr(mocks, "CANDIDATOS_MOCK", [aberto, coberto_de_outra_categoria, coberto])

    async def clima(pedido):
        previsao = await mocks.clima(pedido)
        return previsao.model_copy(update={"chove": chove, "aviso": previsao.aviso if chove else None})

    settings = PlannerSettings(agents_mode="mock", llm_mode="fake", max_candidates=3)
    gateway = AgentGateway(settings, overrides={"clima": clima})
    p = Planner(gateway, PlannerLLM(settings), SessionStore())

    pedido = PlanRequest(
        mensagem="Quero um passeio cultural ao ar livre. Se houver previsão de chuva, pode sugerir um local coberto?",
        origem="Taguatinga",
        regiao="Plano Piloto",
        categorias=["cultura"],
        ambiente=ambiente_explicito,
        data=DAY,
        participantes=2,
        orcamento_centavos=10000,
    )
    plano = await p.planejar(pedido)

    assert plano.clima is not None and plano.clima.chove is chove
    assert [s.ambiente for s in plano.sugestoes] == [esperado]
    if esperado == "coberto":
        assert plano.sugestoes[0].codigo == coberto.codigo
        assert plano.sugestoes[0].motivo == coberto.descricao
    assert any("aceitou como alternativa" in aviso for aviso in plano.avisos) is (esperado == "coberto")



@pytest.mark.anyio
async def test_events_agent_repassa_coordenadas_do_catalogo_ao_candidato(monkeypatch):
    """Issue #99: o candidato de /planejar leva latitude/longitude do catálogo ao Transporte."""
    from backend.agents import events as events_module

    carregar_original = events_module.load_catalog

    async def catalogo_com_coordenadas(settings, client, **kwargs):
        tours = await carregar_original(settings, client, **kwargs)
        return [tours[0].model_copy(update={"latitude": -15.8211, "longitude": -47.9178}), *tours[1:]]

    monkeypatch.setattr(events_module, "load_catalog", catalogo_com_coordenadas)
    async with httpx.AsyncClient() as client:
        response = await EventsAgent(DEMO_SETTINGS).discover(EventsFilter(), client)

    com_coordenadas = [c for c in response.candidatos if c.latitude is not None]
    assert [(c.latitude, c.longitude) for c in com_coordenadas] == [(-15.8211, -47.9178)]
    assert all(c.longitude is None for c in response.candidatos if c.latitude is None)
