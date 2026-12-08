"""Testes unitários para o Coletor Sênior de Eventos da Sympla (dados/scraper/sympla_eventos.py)."""

import csv
from datetime import datetime
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from dados.scraper import sympla_eventos
from dados.scraper.sympla_eventos import (
    COLUNAS_EVENTOS,
    _FALLBACK_SYMPLA_EVENTS,
    buscar_html_com_retry,
    coletar_eventos_sympla,
    coletar_eventos_sympla_com_metricas,
    consultar_preco_evento_sympla,
    coordenadas_dentro_df,
    enriquecer_precos_sympla,
    extrair_eventos_html_com_estrategia,
    extrair_preco_minimo_tickets,
    inferir_categoria,
    normalizar_evento,
    normalizar_texto_chave,
    resolver_regiao_administrativa,
    salvar_csv,
    salvar_json,
    salvar_metricas,
    sincronizar_supabase,
)


def test_normalizar_texto_chave():
    assert normalizar_texto_chave("Brasília — Asa Sul") == "brasilia - asa sul"
    assert normalizar_texto_chave("  Águas   Claras – DF ") == "aguas claras - df"
    assert normalizar_texto_chave(None) == ""


def test_resolver_regiao_administrativa_bairro_e_especificidade():
    assert resolver_regiao_administrativa("Asa Sul", "Quadra 100") == "Plano Piloto"
    assert resolver_regiao_administrativa("Asa Norte", "CLN 200") == "Plano Piloto"
    assert resolver_regiao_administrativa("Guará II", "QE 15") == "Guará"
    assert resolver_regiao_administrativa("Taguatinga Sul", "Pistão") == "Taguatinga"
    assert resolver_regiao_administrativa("Águas Claras", "Avenida das Castanheiras") == "Águas Claras"
    assert resolver_regiao_administrativa("Ceilândia Norte", "QNM 1") == "Ceilândia"
    # Especificidade: II deve vencer a versão base
    assert resolver_regiao_administrativa(None, "AR 13 Conjunto 2, Sobradinho II") == "Sobradinho II"
    assert resolver_regiao_administrativa(None, "QN 7, Riacho Fundo II") == "Riacho Fundo II"
    # Fronteira de palavra: 'sia' em 'Fantasia' ou 'gama' em 'Amálgama' NÃO devem gerar falso positivo
    assert resolver_regiao_administrativa(None, "Rua da Fantasia 100, Brasília") == "Plano Piloto"
    assert resolver_regiao_administrativa(None, "Espaço Amálgama, Brasília") == "Plano Piloto"


def test_resolver_regiao_administrativa_espacial_e_bounding_box():
    # Coordenadas de Águas Claras (-15.8398, -48.0267) -> deve manter acento oficial
    assert resolver_regiao_administrativa(bairro=None, endereco=None, lat=-15.8398, lon=-48.0267) == "Águas Claras"
    # Coordenadas do SIA (-15.8111, -47.9556) -> deve manter sigla oficial em maiúsculas
    assert resolver_regiao_administrativa(bairro=None, endereco=None, lat=-15.8111, lon=-47.9556) == "SIA"
    # Coordenadas fora do DF (São Paulo) devem ser rejeitadas pelo bounding box
    assert coordenadas_dentro_df(-23.5505, -46.6333) is False
    assert coordenadas_dentro_df(0.0, 0.0) is False
    assert resolver_regiao_administrativa(bairro=None, endereco=None, lat=-23.5505, lon=-46.6333) == "Plano Piloto"


def test_inferir_categoria():
    assert inferir_categoria("Show de Rock ao Vivo", "https://sympla/show-rock") == "Música e Vida Noturna"
    assert inferir_categoria("Stand-up Comedy Show", "https://sympla/standup") == "Teatro e Comédia"
    assert inferir_categoria("Festival Gastronômico do Cerrado", "https://sympla/degustacao") == "Gastronomia"
    assert inferir_categoria("Feira de Artesanato e Moda", "https://sympla/feira") == "Cultura e Feiras"
    assert inferir_categoria("Corrida Noturna do DF", "https://sympla/maratona") == "Esporte e Bem-Estar"
    assert inferir_categoria("Congresso de Tecnologia e IA", "https://sympla/workshop") == "Cursos e Palestras"


def test_extracao_multi_camada_rsc_com_colchetes_em_string():
    payload = [
        {
            "id": 999001,
            "company": "sympla",
            "name": "[LOTE 1] Show de Jazz [Brasília] ] Especial",
            "url": "https://www.sympla.com.br/evento/jazz/999001",
            "start_date": "2026-11-22T22:00:00+00:00",
            "location": {"name": "Clube do Choro", "neighborhood": "Eixo Monumental", "state": "DF"},
        }
    ]
    escaped = json.dumps(payload, ensure_ascii=False).replace('"', '\\"')
    html = f'<script>self.__next_f.push([1,"data:{escaped}"])</script>'

    eventos, estrategia = extrair_eventos_html_com_estrategia(html)
    assert estrategia == "nextjs_rsc"
    assert len(eventos) == 1
    assert eventos[0]["id"] == 999001
    assert "[LOTE 1]" in eventos[0]["name"]


def test_extracao_fallback_next_data():
    next_data = {
        "props": {
            "pageProps": {
                "events": [
                    {
                        "id": 888001,
                        "name": "Mostra de Cinema Brasília",
                        "start_date": "2026-11-25T20:00:00+00:00",
                        "location": {"name": "Cine Brasília", "neighborhood": "Asa Sul", "state": "DF"},
                    }
                ]
            }
        }
    }
    html = f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(next_data)}</script></html>'

    eventos, estrategia = extrair_eventos_html_com_estrategia(html)
    assert estrategia == "next_data"
    assert len(eventos) == 1
    assert eventos[0]["name"] == "Mostra de Cinema Brasília"


def test_extracao_fallback_json_ld():
    ld = {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": "Feira de Vinil do Plano",
        "url": "https://www.sympla.com.br/evento/feira-de-vinil/777001",
        "startDate": "2026-11-28T14:00:00-03:00",
        "location": {
            "@type": "Place",
            "name": "Espaço Cultural",
            "address": {"streetAddress": "Asa Norte", "addressLocality": "Brasília", "addressRegion": "DF"},
        },
    }
    html = f'<html><script type="application/ld+json">{json.dumps(ld)}</script></html>'

    eventos, estrategia = extrair_eventos_html_com_estrategia(html)
    assert estrategia == "json_ld"
    assert len(eventos) == 1
    assert eventos[0]["id"] == 777001


def test_normalizar_evento_completo_e_filtro_uf():
    raw = _FALLBACK_SYMPLA_EVENTS[0]
    ev = normalizar_evento(raw, agora="2026-11-17T15:00:00")
    assert ev is not None
    assert ev["id_evento"] == "SMP-3658237"
    assert ev["fonte"] == "sympla"
    assert ev["nome_evento"] == "Disco Disco"
    assert ev["regiao_administrativa"] == "Plano Piloto"
    assert ev["data_inicio"] == "2026-11-21"
    assert ev["dia_semana"] == "sábado"
    assert ev["hora_inicio"] == "20:00"
    assert ev["publicado"] is True
    assert len(ev["hash_conteudo"]) == 16
    assert ev["coletado_em"] == "2026-11-17T15:00:00"

    # Evento explicitamente de outro estado deve ser descartado
    evento_sp = {
        "id": 12345,
        "name": "Evento em São Paulo",
        "location": {"name": "Allianz", "city": "São Paulo", "state": "SP"},
    }
    assert normalizar_evento(evento_sp, agora="2026-11-17T15:00:00") is None


def test_buscar_html_com_retry_respeita_429():
    resp_429 = MagicMock(status_code=429, headers={"Retry-After": "0.01"}, text="rate limit")
    resp_200 = MagicMock(status_code=200, headers={}, text="<html>ok</html>")

    mock_client = MagicMock()
    mock_client.get.side_effect = [resp_429, resp_200]

    with patch("dados.scraper.sympla_eventos.time.sleep") as mock_sleep:
        html = buscar_html_com_retry("https://www.sympla.com.br/eventos/brasilia-df", max_retries=3, client=mock_client)

    assert html == "<html>ok</html>"
    assert mock_client.get.call_count == 2
    mock_sleep.assert_called_once()


@pytest.fixture
def coleta_sympla_offline(monkeypatch):
    class RelogioDaColeta(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 11, 17, 15, tzinfo=tz)

    monkeypatch.setattr(sympla_eventos, "datetime", RelogioDaColeta)
    monkeypatch.setattr(sympla_eventos, "buscar_html_com_retry", lambda *args, **kwargs: "<html></html>")
    return coletar_eventos_sympla_com_metricas(paginas=1, max_retries=1)


def test_coletar_eventos_sympla_fallback_e_metricas(coleta_sympla_offline):
    eventos, metricas = coleta_sympla_offline
    assert len(eventos) > 0
    assert metricas.usou_fallback
    assert metricas.origem_tipo == "snapshot"
    assert metricas.eventos_validos == len(eventos)
    assert metricas.paginas_solicitadas == 1
    assert metricas.duracao_segundos >= 0.0
    assert "Plano Piloto" in metricas.distribuicao_ra

    primeiro = eventos[0]
    assert primeiro["id_evento"].startswith("SMP-")
    assert primeiro["fonte"] == "sympla"
    for col in COLUNAS_EVENTOS:
        assert col in primeiro


def test_salvar_csv_json_e_metricas_atomico(tmp_path: Path, coleta_sympla_offline):
    eventos, metricas = coleta_sympla_offline
    csv_file = tmp_path / "teste_eventos.csv"
    json_file = tmp_path / "teste_eventos.json"
    met_file = tmp_path / "teste_metricas.json"

    salvar_csv(eventos, destino=csv_file)
    salvar_json(eventos, destino=json_file)
    salvar_metricas(metricas, destino=met_file)

    assert csv_file.exists()
    assert json_file.exists()
    assert met_file.exists()
    # Garante que nenhum arquivo temporário residual ficou no diretório
    assert list(tmp_path.glob("*.tmp")) == []

    with open(csv_file, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = next(reader)
        assert header == COLUNAS_EVENTOS

    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)
        assert len(data) == len(eventos)
        assert data[0]["id_evento"] == eventos[0]["id_evento"]

    with open(met_file, "r", encoding="utf-8") as f:
        met_data = json.load(f)
        assert met_data["eventos_validos"] == len(eventos)


def test_sincronizar_supabase_converte_vazios_e_usa_on_conflict(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "chave-teste")

    registro = normalizar_evento(
        {
            "id": 444555,
            "name": "Evento Sem Data Fim",
            "start_date": "2026-11-22T20:00:00-03:00",
            "location": {"name": "Teatro", "neighborhood": "Asa Sul", "state": "DF"},
        },
        agora="2026-11-17T15:00:00",
    )
    assert registro is not None
    assert registro["data_fim"] == ""

    mock_resp = MagicMock(status_code=201, text="")
    mock_client = MagicMock()
    mock_client.__enter__.return_value.post.return_value = mock_resp

    with patch("dados.scraper.sympla_eventos.httpx.Client", return_value=mock_client):
        total = sincronizar_supabase([registro])

    assert total == 1
    args, kwargs = mock_client.__enter__.return_value.post.call_args
    assert args[0] == "https://exemplo.supabase.co/rest/v1/eventos_sympla?on_conflict=id_evento"
    payload_enviado = kwargs["json"][0]
    assert payload_enviado["data_fim"] is None
    assert payload_enviado["hora_fim"] is None


def test_extrair_preco_minimo_tickets_prioriza_lotes_ativos_e_gratuito():
    tickets = [
        {"name": "Lote Promo Esgotado", "status": "SOLD_OUT", "show": True, "isPrivate": False, "isFree": False, "salePriceMonetary": {"decimal": 20.0}},
        {"name": "2º Lote Meia", "status": "STARTED", "show": True, "isPrivate": False, "isFree": False, "salePriceMonetary": {"decimal": 45.5}},
        {"name": "2º Lote Inteira", "status": "STARTED", "show": True, "isPrivate": False, "isFree": False, "salePriceMonetary": {"decimal": 91.0}},
        {"name": "Cortesia Staff", "status": "STARTED", "show": True, "isPrivate": True, "isFree": True},
    ]
    preco, gratuito = extrair_preco_minimo_tickets(tickets)
    assert preco == 45.5
    assert gratuito is False

    preco_free, is_free = extrair_preco_minimo_tickets([{"name": "Entrada Franca", "status": "STARTED", "show": True, "isPrivate": False, "isFree": True}])
    assert preco_free == 0.0
    assert is_free is True


def test_enriquecer_precos_sympla_via_bff():
    registro = normalizar_evento(
        {
            "id": 3592717,
            "name": "Concerto Especial BSB",
            "url": "https://www.sympla.com.br/evento/concerto-especial/3592717",
            "start_date": "2026-12-05T19:00:00-03:00",
            "location": {"name": "Clube do Choro", "neighborhood": "Asa Sul", "state": "DF"},
        },
        agora="2026-11-24T17:00:00",
    )
    assert registro is not None
    assert registro["preco_minimo"] is None
    hash_antigo = registro["hash_conteudo"]

    mock_client = MagicMock()
    mock_client.get.return_value = MagicMock(
        status_code=200,
        json=lambda: {
            "tickets": [
                {"name": "Meia", "status": "STARTED", "show": True, "isPrivate": False, "isFree": False, "salePriceMonetary": {"decimal": 66.0}},
                {"name": "Inteira", "status": "STARTED", "show": True, "isPrivate": False, "isFree": False, "salePriceMonetary": {"decimal": 132.0}},
            ]
        },
    )

    total = enriquecer_precos_sympla([registro], client=mock_client, max_workers=1)
    assert total == 1
    assert registro["preco_minimo"] == 66.0
    assert registro["gratuito"] is False
    assert registro["hash_conteudo"] == hash_antigo  # Campos estruturais inalterados

    preco_dir, free_dir = consultar_preco_evento_sympla(3592717, client=mock_client)
    assert preco_dir == 66.0
    assert free_dir is False



def test_extrair_preco_json_ld_html_e_fallback_sympla():
    from dados.scraper.sympla_eventos import consultar_preco_evento_sympla, extrair_preco_json_ld_html

    html = """
    <html><head>
    <script type="application/ld+json">
      {"@type": "Event", "name": "Show DF", "offers": {"@type": "AggregateOffer", "lowPrice": "45.00", "highPrice": "90.00"}}
    </script>
    </head></html>
    """
    assert extrair_preco_json_ld_html(html) == (45.0, False)

    class FakeResp:
        def __init__(self, status_code: int, text: str = ""):
            self.status_code = status_code
            self.text = text

        def json(self):
            return {}

    class FakeClient:
        def get(self, url, headers=None, timeout=None):
            if "tickets" in url:
                return FakeResp(403)
            return FakeResp(200, html)

    preco, gratuito = consultar_preco_evento_sympla(
        "123456", client=FakeClient(), url_evento="https://www.sympla.com.br/evento/show-df/123456"
    )
    assert (preco, gratuito) == (45.0, False)
