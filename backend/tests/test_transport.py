"""Testes unitários do Agente de Transporte (Issue #96).

Valida:
- Remoção de origem, destino e endereços dos prints e mensagens de erro;
- Uso direto de ``coord_destino`` dentro do DF sem consultar Nominatim para o destino;
- Fallback para busca por texto quando ``coord_destino`` estiver ausente, fora do DF ou inválido;
- Registro explícito na estimativa (``destino_origem`` e ``destino_por_coordenadas``).
"""

from __future__ import annotations

import pytest

from backend.agents import transport


class _RespostaOSRM:
    def __init__(self, distance_m: float = 14500.0, duration_s: float = 1260.0):
        self._distance_m = distance_m
        self._duration_s = duration_s

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {
            "code": "Ok",
            "routes": [{"distance": self._distance_m, "duration": self._duration_s}],
        }


def test_com_coordenadas_validas_nao_consulta_nominatim_para_destino_e_nao_vaza_endereco(
    monkeypatch, capsys
):
    enderecos_consultados: list[str] = []
    urls_osrm: list[str] = []

    def fake_obter_coordenadas(endereco: str) -> str:
        enderecos_consultados.append(endereco)
        return "-48.0567,-15.8333"

    def fake_requests_get(url: str, timeout: int = 20):
        urls_osrm.append(url)
        return _RespostaOSRM(distance_m=18200.0, duration_s=1500.0)

    monkeypatch.setattr(transport, "obter_coordenadas", fake_obter_coordenadas)
    monkeypatch.setattr(transport.requests, "get", fake_requests_get)

    origem_sensivel = "QNA 12 Casa 5, Taguatinga Norte"
    destino_sensivel = "Teatro Sesc Garagem, 913 Sul"
    coord_destino = (-15.8211, -47.9178)

    estimativa = transport.calcular_transporte(
        "carro",
        2,
        origem_sensivel,
        destino_sensivel,
        "2026-12-12",
        coord_destino=coord_destino,
    )

    saida = capsys.readouterr().out
    assert origem_sensivel not in saida
    assert destino_sensivel not in saida
    assert "Taguatinga" not in saida
    assert "Garagem" not in saida
    assert "-15.8211" not in saida

    # Apenas a origem foi geocodificada; o destino foi direto pelas coordenadas ao OSRM
    assert enderecos_consultados == [origem_sensivel]
    assert len(urls_osrm) == 1
    assert ";-47.9178,-15.8211?overview=false" in urls_osrm[0]

    assert estimativa["destino_origem"] == "coordenadas"
    assert estimativa["destino_por_coordenadas"] is True
    assert estimativa["distancia_ida_km"] == 18.2
    assert estimativa["tempo_estimado_min"] == 25


@pytest.mark.parametrize(
    "coord_invalida",
    [
        None,
        (-23.5505, -46.6333),  # São Paulo (fora do DF)
        (-15.0, -47.9),        # Latitude ao norte do limite do DF
        (-15.8, -49.0),        # Longitude a oeste do limite do DF
        (None, -47.9178),
        ("invalido", -47.9178),
        (float("nan"), -47.9178),
        (True, False),
    ],
)
def test_sem_coordenadas_ou_fora_do_df_faz_fallback_para_texto(
    monkeypatch, capsys, coord_invalida
):
    enderecos_consultados: list[str] = []

    def fake_obter_coordenadas(endereco: str) -> str:
        enderecos_consultados.append(endereco)
        return "-47.9,-15.8"

    monkeypatch.setattr(transport, "obter_coordenadas", fake_obter_coordenadas)
    monkeypatch.setattr(transport.requests, "get", lambda url, timeout=20: _RespostaOSRM())

    origem = "Águas Claras"
    destino = "Plano Piloto"

    estimativa = transport.calcular_transporte(
        "carro",
        2,
        origem,
        destino,
        "2026-12-12",
        coord_destino=coord_invalida,
    )

    saida = capsys.readouterr().out
    assert origem not in saida
    assert destino not in saida

    assert enderecos_consultados == [origem, destino]
    assert estimativa["destino_origem"] == "texto"
    assert estimativa["destino_por_coordenadas"] is False


def test_obter_coordenadas_sem_resultado_nao_expoe_endereco(monkeypatch):
    class _RespostaVazia:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> list:
            return []

    monkeypatch.setattr(transport, "_CACHE_COORDENADAS", {})
    monkeypatch.setattr(transport.time, "sleep", lambda _: None)
    monkeypatch.setattr(transport.requests, "get", lambda url, headers=None, timeout=20: _RespostaVazia())

    texto_cartaz = "Teatro dcs Bancarics, Quadra 314"
    with pytest.raises(Exception) as exc_info:
        transport.obter_coordenadas(texto_cartaz)

    assert texto_cartaz not in str(exc_info.value)
    assert "Bancarics" not in str(exc_info.value)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "coordenadas,origem_esperada,por_coord_esperado",
    [
        ((-15.8211, -47.9178), "coordenadas", True),
        ((None, None), "texto", False),
        ((-23.5505, -46.6333), "texto", False),  # Fora do DF: fallback para texto no log e na estimativa
    ],
)
async def test_planejador_recebe_e_registra_destino_origem_na_estimativa(
    monkeypatch, caplog, coordenadas, origem_esperada, por_coord_esperado
):
    import json
    import logging

    from backend.agents.planner.agents import AgentGateway
    from backend.agents.planner.config import PlannerSettings
    from backend.agents.planner.mocks import CANDIDATOS_MOCK
    from backend.agents.planner.schemas import PlanRequest

    monkeypatch.setattr(transport, "obter_coordenadas", lambda _: "-47.9,-15.8")
    monkeypatch.setattr(transport.requests, "get", lambda url, timeout=20: _RespostaOSRM())

    lat, lon = coordenadas
    candidato = CANDIDATOS_MOCK[0].model_copy(update={"latitude": lat, "longitude": lon})
    pedido = PlanRequest(
        mensagem="Visitar parque",
        origem="Taguatinga",
        data="2026-12-12",
        participantes=2,
        orcamento_centavos=10000,
        meio_transporte="carro",
    )
    settings = PlannerSettings(
        agents_mode="real",
        mock_agents=frozenset({"rag", "eventos", "clima"}),
        llm_mode="fake",
    )
    gateway = AgentGateway(settings)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        (estimativa,), (status,) = await gateway.em_paralelo(
            [gateway.transporte(pedido, candidato)]
        )

    assert status.situacao == "ok"
    assert estimativa.destino_origem == origem_esperada
    eventos = [
        json.loads(r.message)
        for r in caplog.records
        if r.name == "uvicorn.error" and '"planner_agente"' in r.message
    ]
    assert len(eventos) == 1
    assert eventos[0]["destino_origem"] == origem_esperada
    assert eventos[0]["destino_por_coordenadas"] is por_coord_esperado


