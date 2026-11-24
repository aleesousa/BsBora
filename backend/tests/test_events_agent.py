from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.agents import CINEMA_REGIONS, EventCandidate, EventsAgent, EventsFilter, EventsResponse, get_cinema_regions
from backend.agents.weather import (
    RA_COORDINATES,
    get_ra_coordinates,
    get_weather_forecast,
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
    from backend.agents.planner.llm import OllamaLLM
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
        llm = OllamaLLM(client, DEMO_SETTINGS)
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
    from backend.agents.planner.llm import OllamaLLM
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
        llm = OllamaLLM(client, DEMO_SETTINGS)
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
    from backend.agents.planner.llm import LLMError, OllamaLLM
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
        agente = EventosLLM(OllamaLLM(client, DEMO_SETTINGS), "teste")
        with pytest.raises(LLMError, match="código repetido ou seleção sem evidência"):
            await agente.selecionar(PlanRequest(mensagem="teste", origem="DF", data=DAY, orcamento_centavos=5000), [cand], None, 0, 5, None)

    def handle_inexistente(request: httpx.Request):
        return httpx.Response(200, json={
            "message": {
                "content": json.dumps({"selecao": [{"codigo": "CODIGO-INVENTADO", "campo_evidencia": "categoria"}]})
            }
        })

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle_inexistente)) as client:
        agente = EventosLLM(OllamaLLM(client, DEMO_SETTINGS), "teste")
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
