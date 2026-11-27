"""Testes unitários para o Módulo de Conciliação de Eventos Multimodal (Semana 5 — BSBora).

Valida os 4 cenários essenciais do cruzamento entre cartazes (OCR) e o catálogo do DF:
1. Evento confirmado (coincidência de horários e valores).
2. Divergência de preço ou de sessão (cartaz vs. catálogo).
3. Evento ausente no catálogo (avaliação preliminar baseada no cartaz).
4. Preço cortado / ilegível (solicitação de confirmação ou imagem nítida).
E o critério de demonstração: seleção da sessão das 19h quando o usuário só pode após as 18h.
"""

from __future__ import annotations

from datetime import date, time
from decimal import Decimal
import pytest

from backend.config import Settings
from backend.contracts import CinemaTour, EventTour, Tour
from backend.events_adapter import reconcile_poster_event
from backend.events_reconciler import (
    DadosCartaz,
    ResultadoConciliacao,
    StatusConciliacao,
    calcular_similaridade,
    conciliar_evento_cartaz,
    parse_data_cartaz,
    parse_horario_sessao,
    parse_preco_reais,
)


@pytest.fixture
def catalogo_mock() -> list[EventTour]:
    """Catálogo mínimo de teste com eventos representativos de Brasília."""
    return [
        EventTour(
            codigo="EVT-001",
            nome="Grande Concerto no Ulysses Guimarães",
            descricao="Espetáculo sinfônico ao vivo no Auditório Master.",
            categoria="Música e Shows",
            regiao_administrativa="Plano Piloto",
            local_nome="Centro de Convenções Ulysses Guimarães",
            data_inicio=date(2026, 11, 28),
            hora_inicio=time(19, 0),
            preco_minimo=Decimal("30.00"),
            preco_maximo=Decimal("30.00"),
            fonte_url="https://sympla.com.br/concerto-ulysses",
            verificado_em=date(2026, 11, 24),
            publicado=True,
        ),
        EventTour(
            codigo="EVT-002",
            nome="Festival Gastronômico Quituart",
            descricao="Sabores e cervejas artesanais no Lago Norte.",
            categoria="Gastronomia",
            regiao_administrativa="Lago Norte",
            local_nome="Quituart",
            data_inicio=date(2026, 11, 28),
            hora_inicio=time(12, 0),
            preco_minimo=Decimal("45.00"),  # Catálogo indica R$ 45.00
            fonte_url="https://quituart.com.br",
            verificado_em=date(2026, 11, 24),
            publicado=True,
        ),
        EventTour(
            codigo="EVT-003",
            nome="Exposição Terra Conectada no CCBB",
            descricao="Mostra interativa de arte e tecnologia.",
            categoria="Exposições",
            regiao_administrativa="Plano Piloto",
            local_nome="CCBB Brasília",
            data_inicio=date(2026, 11, 28),
            hora_inicio=time(10, 0),
            preco_minimo=None,  # Preço não informado no catálogo
            gratuito=True,
            fonte_url="https://ccbb.com.br",
            verificado_em=date(2026, 11, 24),
            publicado=True,
        ),
    ]


def test_conciliacao_evento_confirmado_sem_divergencia(catalogo_mock):
    """Cenário 1: Evento do cartaz bate com o catálogo (preço R$ 30, sessões 16h e 19h)."""
    cartaz = DadosCartaz(
        nome_evento="Concerto no Ulysses Guimarães",
        local="Centro de Convenções Ulysses",
        data="2026-11-28",
        sessoes=["16h", "19h"],
        preco_ingresso=30.00,
    )

    resultado = conciliar_evento_cartaz(cartaz, catalogo=catalogo_mock)

    assert resultado.status == StatusConciliacao.CONFIRMADO
    assert resultado.evento_catalogo is not None
    assert resultado.evento_catalogo.codigo == "EVT-001"
    assert resultado.preco_estimado == Decimal("30.00")
    assert resultado.origem_preco == "catalogo"
    assert resultado.sessoes_disponiveis == [time(16, 0), time(19, 0)]
    assert resultado.origem_horario == "catalogo"
    assert resultado.precisa_confirmacao is False
    assert len(resultado.divergencias) == 0


def test_conciliacao_evento_com_divergencia_de_preco(catalogo_mock):
    """Cenário 2A: Cartaz anuncia ingresso de R$ 30, mas o catálogo registra R$ 45."""
    cartaz = DadosCartaz(
        nome_evento="Festival Gastronômico Quituart",
        local="Quituart Lago Norte",
        sessoes=["12h"],
        preco_ingresso="R$ 30,00",  # Divergência proposital
    )

    resultado = conciliar_evento_cartaz(cartaz, catalogo=catalogo_mock)

    assert resultado.status == StatusConciliacao.DIVERGENCIA
    assert resultado.origem_preco == "divergente"
    assert resultado.precisa_confirmacao is True
    assert "preco" in resultado.campos_para_confirmar
    assert any("R$ 30.00" in d.valor_cartaz and "R$ 45.00" in d.valor_catalogo for d in resultado.divergencias)


def test_conciliacao_evento_com_divergencia_de_sessao(catalogo_mock):
    """Cenário 2B: Cartaz traz horários que não incluem o horário do catálogo."""
    cartaz = DadosCartaz(
        nome_evento="Grande Concerto no Ulysses Guimarães",
        local="Centro de Convenções Ulysses",
        sessoes=["14h", "17h"],  # Catálogo tem sessão às 19h
        preco_ingresso=30.0,
    )

    resultado = conciliar_evento_cartaz(cartaz, catalogo=catalogo_mock)

    assert resultado.status == StatusConciliacao.DIVERGENCIA
    assert resultado.origem_horario == "divergente"
    assert resultado.precisa_confirmacao is True
    assert "horario" in resultado.campos_para_confirmar


def test_conciliacao_evento_ausente_no_catalogo(catalogo_mock):
    """Cenário 3: Evento não catalogado deve permitir avaliação preliminar baseada no cartaz."""
    cartaz = DadosCartaz(
        nome_evento="Show de Jazz Independente na Colina",
        local="Espaço Secreto Asa Norte",
        sessoes=["20h"],
        preco_ingresso=25.0,
    )

    resultado = conciliar_evento_cartaz(cartaz, catalogo=catalogo_mock)

    assert resultado.status == StatusConciliacao.AUSENTE_NO_CATALOGO
    assert resultado.evento_catalogo is None
    assert resultado.preco_estimado == Decimal("25.00")
    assert resultado.origem_preco == "cartaz"
    assert resultado.sessoes_disponiveis == [time(20, 0)]
    assert resultado.origem_horario == "cartaz"
    assert resultado.precisa_confirmacao is True
    assert "não consta no catálogo oficial" in resultado.mensagem_status


def test_conciliacao_preco_cortado_resolvido_pelo_catalogo(catalogo_mock):
    """Cenário 4A: Preço cortado no cartaz é preenchido pelo catálogo oficial."""
    cartaz = DadosCartaz(
        nome_evento="Grande Concerto no Ulysses Guimarães",
        local="Centro de Convenções Ulysses",
        sessoes=["19h"],
        preco_ingresso=None,
        preco_cortado=True,
    )

    resultado = conciliar_evento_cartaz(cartaz, catalogo=catalogo_mock)

    assert resultado.status == StatusConciliacao.CONFIRMADO
    assert resultado.preco_estimado == Decimal("30.00")
    assert resultado.origem_preco == "catalogo"
    assert resultado.precisa_confirmacao is False


def test_conciliacao_preco_cortado_e_catalogo_sem_preco(catalogo_mock):
    """Cenário 4B: Preço cortado no cartaz e ausente no catálogo exige confirmação do usuário."""
    cartaz = DadosCartaz(
        nome_evento="Show Novo Sem Preço em Lugar Nenhum",
        sessoes=["21h"],
        preco_ingresso=None,
        preco_cortado=True,
    )

    resultado = conciliar_evento_cartaz(cartaz, catalogo=catalogo_mock)

    assert resultado.status == StatusConciliacao.PRECO_DESCONHECIDO
    assert resultado.preco_estimado is None
    assert resultado.origem_preco == "desconhecido"
    assert resultado.precisa_confirmacao is True
    assert "preco" in resultado.campos_para_confirmar
    assert "cortado ou ilegível" in resultado.mensagem_status


@pytest.mark.parametrize("preco", [None, Decimal("30.00")])
def test_conciliacao_nao_confunde_festival_com_outro_teatro(catalogo_mock, preco):
    teatro = catalogo_mock[0].model_copy(update={
        "nome": "Teatro Oi Brasília", "local_nome": "Teatro Oi Brasília",
        "regiao_administrativa": "Paranoá", "preco_minimo": Decimal("0.00"),
    })
    cartaz = DadosCartaz(
        nome_evento="Festival de Teatro e Cinema de Brasília",
        local="Cine Brasília",
        data=teatro.data_inicio,
        sessoes=["16h", "19h"],
        preco_ingresso=preco,
        preco_cortado=preco is None,
    )

    resultado = conciliar_evento_cartaz(cartaz, catalogo=[teatro])

    assert resultado.evento_catalogo is None
    assert resultado.preco_estimado == preco
    assert resultado.status == (
        StatusConciliacao.PRECO_DESCONHECIDO if preco is None else StatusConciliacao.AUSENTE_NO_CATALOGO
    )


@pytest.mark.parametrize("dado_divergente", ["data", "local"])
def test_conciliacao_nao_completa_preco_e_horario_de_outra_ocorrencia(catalogo_mock, dado_divergente):
    evento = catalogo_mock[0]
    dados = {"nome_evento": evento.nome, "data": evento.data_inicio, "local": evento.local_nome, "preco_cortado": True}
    dados[dado_divergente] = date(2026, 12, 5) if dado_divergente == "data" else "Teatro Nacional"

    resultado = conciliar_evento_cartaz(dados, catalogo=catalogo_mock)

    assert resultado.evento_catalogo == evento
    assert resultado.status == StatusConciliacao.PRECO_DESCONHECIDO
    assert resultado.preco_estimado is None
    assert resultado.sessoes_disponiveis == []
    assert resultado.campos_para_confirmar == ["preco", "horario", dado_divergente]


def test_selecao_sessao_compativel_demonstracao_semana_5():
    """Critério de Aceite da Semana 5: Sessões às 16h e 19h; após as 18h escolhe 19h."""
    cartaz = DadosCartaz(
        nome_evento="Concerto Fictício de Demonstração",
        sessoes=["16h", "19h"],
        preco_ingresso=30.0,
    )
    resultado = conciliar_evento_cartaz(cartaz, catalogo=[])

    # Pergunta da demo: "Só posso sair depois das 18h..."
    sessao_escolhida = resultado.selecionar_sessao_apos(time(18, 0))
    assert sessao_escolhida == time(19, 0)

    # Se a pessoa só pudesse após as 19h30, nenhuma sessão estaria disponível
    sessao_tardia = resultado.selecionar_sessao_apos(time(19, 30))
    assert sessao_tardia is None


def test_parsing_horarios_e_precos_robustez():
    """Valida o parser tolerante a variações comuns em cartazes."""
    assert parse_horario_sessao("16h") == time(16, 0)
    assert parse_horario_sessao("19h30") == time(19, 30)
    assert parse_horario_sessao("20:45") == time(20, 45)
    assert parse_horario_sessao("09:00:00") == time(9, 0)
    assert parse_horario_sessao("invalido") is None
    assert parse_horario_sessao(None) is None

    assert parse_preco_reais("R$ 30,00") == Decimal("30.00")
    assert parse_preco_reais("R$ 45") == Decimal("45.00")
    assert parse_preco_reais(30) == Decimal("30.00")
    assert parse_preco_reais(35.5) == Decimal("35.50")
    assert parse_preco_reais("1.250,50") == Decimal("1250.50")
    assert parse_preco_reais(None) is None


@pytest.mark.anyio
async def test_reconcile_poster_event_integracao_catalogo_real():
    """Valida a integração ponta a ponta com o catálogo consolidado em disco."""
    settings = Settings(catalog_source="demo")

    # Testa busca de um evento real existente no catálogo consolidado
    cartaz = {
        "nome_evento": "Cúpula do Planetário de Brasília",
        "local": "Planetário de Brasília",
        "sessoes": ["10:30"],
        "preco_ingresso": 0.0,
    }

    resultado = await reconcile_poster_event(cartaz, settings)

    assert resultado.status in (StatusConciliacao.CONFIRMADO, StatusConciliacao.AUSENTE_NO_CATALOGO)
    if resultado.evento_catalogo:
        assert "planetario" in resultado.evento_catalogo.codigo.lower() or "planetário" in resultado.evento_catalogo.nome.lower()
        assert resultado.preco_estimado == Decimal("0.00")


def test_api_endpoint_reconcile_events():
    """Valida o endpoint POST /api/agents/events/reconcile servido pelo FastAPI."""
    from fastapi.testclient import TestClient
    from backend.main import create_app

    settings = Settings(catalog_source="demo")
    app = create_app(settings)

    with TestClient(app) as client:
        payload = {
            "nome_evento": "Concerto Fictício no Ulysses",
            "local": "Centro de Convenções Ulysses",
            "sessoes": ["16h", "19h"],
            "preco_ingresso": 30.0,
        }
        resp = client.post("/api/agents/events/reconcile", json=payload)
        assert resp.status_code == 200
        dados = resp.json()
        assert "status" in dados
        assert dados["preco_estimado"] == "30.00" or dados["preco_estimado"] == 30.0 or float(dados["preco_estimado"]) == 30.0
        assert "19:00:00" in dados["sessoes_disponiveis"] or "19:00" in str(dados["sessoes_disponiveis"])


def test_conciliacao_divergencia_de_data_e_local(catalogo_mock):
    """Divergências de data e local são reportadas explicitamente em campos_para_confirmar."""
    cartaz = DadosCartaz(
        nome_evento="Grande Concerto no Ulysses Guimarães",
        local="Teatro Nacional Cláudio Santoro",
        data="2026-12-05",
        sessoes=["19:00"],
        preco_ingresso=30.00,
    )
    resultado = conciliar_evento_cartaz(cartaz, catalogo=catalogo_mock)
    assert resultado.status == StatusConciliacao.DIVERGENCIA
    assert resultado.precisa_confirmacao is True
    campos = {d.campo for d in resultado.divergencias}
    assert campos == {"data", "local"}
    assert "data" in resultado.campos_para_confirmar
    assert "local" in resultado.campos_para_confirmar


def test_conciliacao_alias_canonico_local_sem_falsa_divergencia(catalogo_mock):
    """Alias canônico ('Centro Cultural Banco do Brasil' vs 'CCBB Brasília') confirma sem erro de local."""
    cartaz = DadosCartaz(
        nome_evento="Exposição Terra Conectada",
        local="Centro Cultural Banco do Brasil",
        data="2026-11-28",
        sessoes=["10:00"],
        preco_ingresso=0.0,
    )
    resultado = conciliar_evento_cartaz(cartaz, catalogo=catalogo_mock)
    assert resultado.status == StatusConciliacao.CONFIRMADO
    assert resultado.evento_catalogo is not None
    assert resultado.evento_catalogo.codigo == "EVT-003"
    assert resultado.divergencias == []


def test_conciliacao_desambiguacao_por_data_entre_multiplas_datas():
    """Quando o mesmo evento ocorre em várias datas, a data do cartaz desambigua o registro correto."""
    eventos = [
        EventTour(
            codigo="EVT-DATA-1",
            nome="Mostra Sinergia BSB",
            descricao="Sessão de novembro",
            categoria="Cultura",
            regiao_administrativa="Plano Piloto",
            local_nome="Museu Nacional da República",
            data_inicio=date(2026, 11, 28),
            hora_inicio=time(16, 0),
            preco_minimo=Decimal("20.00"),
            fonte_url="https://exemplo.invalid/1",
            verificado_em=date(2026, 11, 24),
            publicado=True,
        ),
        EventTour(
            codigo="EVT-DATA-2",
            nome="Mostra Sinergia BSB",
            descricao="Sessão de dezembro",
            categoria="Cultura",
            regiao_administrativa="Plano Piloto",
            local_nome="Museu Nacional da República",
            data_inicio=date(2026, 12, 5),
            hora_inicio=time(19, 0),
            preco_minimo=Decimal("25.00"),
            fonte_url="https://exemplo.invalid/2",
            verificado_em=date(2026, 11, 24),
            publicado=True,
        ),
    ]
    cartaz = DadosCartaz(
        nome_evento="Mostra Sinergia BSB",
        local="Museu Nacional",
        data="2026-12-05",
        sessoes=["19:00"],
        preco_ingresso=25.0,
    )
    resultado = conciliar_evento_cartaz(cartaz, catalogo=eventos)
    assert resultado.status == StatusConciliacao.CONFIRMADO
    assert resultado.evento_catalogo is not None
    assert resultado.evento_catalogo.codigo == "EVT-DATA-2"
    assert resultado.preco_estimado == Decimal("25.00")


def test_conciliacao_cinema_multiplas_sessoes_agrupadas_e_titulo_curto():
    """Agrupa múltiplas sessões de um filme no mesmo cinema e reconhece título curto como 'Duna'."""
    catalogo_cinemas = [
        CinemaTour(
            codigo="CIN-1",
            nome="Duna — Cine Brasília",
            descricao="Ficção científica",
            categoria="entretenimento",
            regiao_administrativa="Plano Piloto",
            endereco="EQS 106/107, Asa Sul",
            cinema_nome="Cine Brasília",
            preco_minimo=Decimal("32.00"),
            preco_maximo=Decimal("32.00"),
            fonte_url="https://www.ingresso.com/cinemas",
            verificado_em=date(2026, 11, 24),
            publicado=True,
            sessao_data=date(2026, 11, 28),
            sessao_horario=time(16, 0),
        ),
        CinemaTour(
            codigo="CIN-2",
            nome="Duna — Cine Brasília",
            descricao="Ficção científica",
            categoria="entretenimento",
            regiao_administrativa="Plano Piloto",
            endereco="EQS 106/107, Asa Sul",
            cinema_nome="Cine Brasília",
            preco_minimo=Decimal("32.00"),
            preco_maximo=Decimal("32.00"),
            fonte_url="https://www.ingresso.com/cinemas",
            verificado_em=date(2026, 11, 24),
            publicado=True,
            sessao_data=date(2026, 11, 28),
            sessao_horario=time(19, 0),
        ),
        CinemaTour(
            codigo="CIN-3",
            nome="Duna — Cinemark Pier 21",
            descricao="Ficção científica VIP",
            categoria="entretenimento",
            regiao_administrativa="Lago Sul",
            endereco="SCES Trecho 2",
            cinema_nome="Cinemark Pier 21",
            preco_minimo=Decimal("78.00"),
            preco_maximo=Decimal("78.00"),
            fonte_url="https://www.ingresso.com/cinemas",
            verificado_em=date(2026, 11, 24),
            publicado=True,
            sessao_data=date(2026, 11, 28),
            sessao_horario=time(20, 0),
        ),
    ]

    cartaz = DadosCartaz(
        nome_evento="Duna",
        local="Cine Brasília",
        data="28/11/2026",
        sessoes=["16:00", "19:00"],
        preco_ingresso="R$ 32,00",
    )
    resultado = conciliar_evento_cartaz(cartaz, catalogo=list(reversed(catalogo_cinemas)))
    assert resultado.status == StatusConciliacao.CONFIRMADO
    assert isinstance(resultado.evento_catalogo, CinemaTour)
    assert resultado.evento_catalogo.cinema_nome == "Cine Brasília"
    assert resultado.sessoes_disponiveis == [time(16, 0), time(19, 0)]
    assert resultado.origem_horario == "catalogo"
    assert resultado.preco_estimado == Decimal("32.00")


def test_conciliacao_catalogo_permanente_tour_e_nao_colisao_mesmo_local():
    """Suporta Tour permanente e garante que eventos de nomes distintos no mesmo local não colidem."""
    passeio = Tour(
        codigo="WEB-002",
        nome="Galeria Horizontes",
        descricao="Arte contemporânea",
        categoria="cultura",
        regiao_administrativa="Plano Piloto",
        endereco="Asa Norte",
        preco_minimo=Decimal("15.00"),
        preco_maximo=Decimal("20.00"),
        fonte_url="https://example.org/web-002",
        verificado_em=date(2026, 11, 24),
        publicado=True,
    )
    cartaz = DadosCartaz(
        nome_evento="Galeria Horizontes",
        local="Plano Piloto",
        sessoes=["14:00"],
        preco_ingresso="15.00",
    )
    res = conciliar_evento_cartaz(cartaz, catalogo=[passeio])
    assert res.status == StatusConciliacao.CONFIRMADO
    validado = ResultadoConciliacao.model_validate_json(res.model_dump_json())
    assert validado.evento_catalogo is not None
    assert validado.evento_catalogo.codigo == "WEB-002"

    assert calcular_similaridade(
        "Festival Totalmente Diferente",
        "Outro Espetáculo Distinto",
        cartaz_local="Cine Brasília",
        catalogo_local="Cine Brasília",
    ) == 0.0
    assert parse_data_cartaz("28/11/2026") == date(2026, 11, 28)


@pytest.mark.anyio
async def test_reconcile_poster_event_carrega_cinema_snapshot_offline(monkeypatch, tmp_path):
    """Em modo offline, reconcile_poster_event carrega sessoes_brasilia.json e enriquece RA do cinema."""
    import json
    from datetime import timedelta
    from backend.contracts import today_local

    amanha = (today_local() + timedelta(days=1)).isoformat()
    monkeypatch.setattr("backend.events_adapter.ROOT", tmp_path)
    scraper_dir = tmp_path / "dados" / "scraper"
    scraper_dir.mkdir(parents=True)
    (scraper_dir / "eventos_consolidados_brasilia.json").write_text("[]", encoding="utf-8")
    (scraper_dir / "sessoes_brasilia.json").write_text(
        json.dumps([
            {
                "cinema_nome": "Cine Brasilia",
                "cinema_endereco": "EQS 106/107, Asa Sul",
                "filme": "O Auto da Compadecida Especial",
                "genero": "Comédia",
                "duracao_min": "110",
                "classificacao": "12 anos",
                "data": amanha,
                "horario": "19:00",
                "sala": "Sala 1",
                "tipo_sessao": "Nacional",
                "preco_inteira": 28.00,
                "preco_meia_estimado": 14.00,
                "publicado": True,
                "coletado_em": f"{amanha}T10:00:00",
            },
            {
                "cinema_nome": "Cine Brasilia",
                "cinema_endereco": "EQS 106/107, Asa Sul",
                "filme": "O Auto da Compadecida Especial",
                "genero": "Comédia",
                "duracao_min": "",
                "classificacao": "12 anos",
                "data": amanha,
                "horario": "21:30",
                "sala": "Sala 1",
                "tipo_sessao": "Nacional",
                "preco_inteira": 28.00,
                "preco_meia_estimado": 14.00,
                "publicado": True,
                "coletado_em": f"{amanha}T10:00:00",
            },
        ]),
        encoding="utf-8",
    )

    cartaz = {
        "nome_evento": "O Auto da Compadecida Especial",
        "local": "Cine Brasília",
        "data": amanha,
        "sessoes": [],  # Horário cortado no cartaz é preenchido pelo catálogo!
        "preco_ingresso": 28.00,
    }
    res = await reconcile_poster_event(cartaz, Settings(catalog_source="demo"))
    assert res.status == StatusConciliacao.CONFIRMADO
    assert isinstance(res.evento_catalogo, CinemaTour)
    assert res.evento_catalogo.regiao_administrativa == "Plano Piloto"
    assert res.sessoes_disponiveis == [time(19, 0), time(21, 30)]
    assert res.origem_horario == "catalogo"


