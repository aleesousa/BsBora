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
from backend.contracts import EventTour
from backend.events_adapter import reconcile_poster_event
from backend.events_reconciler import (
    DadosCartaz,
    ResultadoConciliacao,
    StatusConciliacao,
    conciliar_evento_cartaz,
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

