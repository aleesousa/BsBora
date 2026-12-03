import asyncio
from dataclasses import replace
from datetime import date
from decimal import Decimal
import json

import httpx
import pytest

from backend.assistant import AssistantError, load_catalog, model_catalog
from backend.config import Settings
from backend.contracts import Tour, parse_tour
from backend.search_documents import (
    PROCESSING_VERSION, build_document, build_documents, export_documents, main,
)


SETTINGS = Settings(supabase_url="https://example.supabase.co", supabase_publishable_key="sb_publishable_test")
ROW = {
    "codigo": "BSB-001", "nome": "Museu de arte", "descricao": "Exposições de arte brasileira.",
    "categoria": "cultura", "regiao_administrativa": "Plano Piloto", "publicado": True,
    "endereco": "Setor Cultural, Brasília", "ambiente": "coberto", "adequado_criancas": True,
    "acessibilidade": "Elevador disponível.", "horarios": "Terça a domingo, das 9h às 18h.",
    "preco_minimo": "10.50", "preco_maximo": "20.00", "regras_preco": "Meia-entrada conforme legislação.",
    "duracao_estimada_minutos": 90, "fonte_url": "https://example.org/museu", "verificado_em": "2026-11-05",
}


def tour(**changes):
    return Tour.model_validate({**ROW, **changes})


def export(handler, settings=SETTINGS):
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await export_documents(settings, client)
    return asyncio.run(run())


def test_documento_preserva_condicoes_e_proveniencia_do_passeio():
    document = build_document(tour(), SETTINGS)
    assert document.document_id == "supabase:passeios:BSB-001"
    assert document.processing_version == PROCESSING_VERSION
    assert "Descrição: Exposições de arte brasileira." in document.content
    assert "Região administrativa: Plano Piloto" in document.content
    assert "Endereço: Setor Cultural, Brasília" in document.content
    assert "Ambiente: Coberto" in document.content
    assert "Adequação para crianças: Sim, conforme cadastro." in document.content
    assert "Acessibilidade: Elevador disponível." in document.content
    assert "Terça a domingo, das 9h às 18h." in document.content
    assert "Preço mínimo de entrada por pessoa: R$ 10,50" in document.content
    assert "Preço máximo de entrada por pessoa: R$ 20,00" in document.content
    assert "Meia-entrada conforme legislação." in document.content
    assert "Duração estimada: 90 minutos." in document.content
    assert document.metadata["fonte_url"] == ROW["fonte_url"]
    assert document.metadata["verificado_em"] == "2026-11-05"
    assert document.metadata["preco_minimo"] == "10.50"
    assert SETTINGS.supabase_publishable_key not in document.model_dump_json()


def test_coordenadas_nao_alteram_documento_vetorial_ou_contexto_do_chat():
    com_coordenadas = tour(latitude=-15.7905, longitude=-47.893)
    sem_coordenadas = tour()
    documento = build_document(com_coordenadas, SETTINGS)

    assert documento == build_document(sem_coordenadas, SETTINGS)
    assert documento.metadata == ROW
    assert model_catalog([com_coordenadas]) == model_catalog([sem_coordenadas])
    assert model_catalog([com_coordenadas])[0] == documento.metadata


@pytest.mark.parametrize("campos", [
    {"origem_tabela": "eventos_brasilia"},
    {"origem_tabela": "sessoes_cinema", "cinema_nome": "Cine Brasília",
     "sessao_data": "2026-12-04", "sessao_horario": "19:00"},
])
def test_coordenadas_de_eventos_e_sessoes_continuam_nos_metadados_e_no_chat(campos):
    registro = parse_tour({**ROW, **campos, "latitude": -16.2, "longitude": -47.893})
    metadados = build_document(registro, SETTINGS).metadata
    assert (metadados["latitude"], metadados["longitude"]) == (-16.2, -47.893)
    assert model_catalog([registro])[0] == metadados


def test_informacoes_ausentes_nao_viram_gratuidade_ou_confirmacao_infantil():
    document = build_document(tour(
        preco_minimo=None, preco_maximo=None, adequado_criancas=None, acessibilidade="  ",
        endereco=None, horarios=None, duracao_estimada_minutos=None, regras_preco=None, ambiente=None,
    ), SETTINGS)
    assert "Preço mínimo de entrada por pessoa: Não informado." in document.content
    assert "Preço máximo de entrada por pessoa: Não informado." in document.content
    assert "Adequação para crianças: Não informada; sem confirmação no catálogo." in document.content
    assert "Acessibilidade: Não informado." in document.content
    assert "gratuit" not in document.content.lower()
    assert document.metadata["adequado_criancas"] is None
    assert document.metadata["preco_maximo"] is None


def test_preco_parcial_nao_vira_faixa_completa_e_zero_explicito_e_preservado():
    partial = build_document(tour(preco_minimo=0, preco_maximo=None, adequado_criancas=False), SETTINGS)
    assert "Preço mínimo de entrada por pessoa: R$ 0,00" in partial.content
    assert "Preço máximo de entrada por pessoa: Não informado." in partial.content
    assert "Adequação para crianças: Não, conforme cadastro." in partial.content
    assert partial.metadata["adequado_criancas"] is False


def test_descricao_extensa_e_acentos_nao_sao_truncados():
    description = "Exposição em Brasília. " * 180 + "Informação final preservada."
    document = build_document(tour(descricao=description), SETTINGS)
    assert description in document.content
    assert "texto abreviado" not in document.content


def test_hash_e_exportacao_sao_deterministicos_e_ordem_de_entrada_nao_importa():
    first, second = tour(), tour(codigo="BSB-002")
    documents = build_documents([second, first], SETTINGS)
    assert [doc.model_dump() for doc in documents] == [
        doc.model_dump() for doc in build_documents([first, second], SETTINGS)
    ]
    assert len(documents[0].content_hash) == 64
    assert documents[0].content_hash == build_document(tour(), SETTINGS).content_hash


@pytest.mark.parametrize("changes", [
    {"descricao": "Uma nova exposição."}, {"preco_maximo": Decimal("25.00")},
    {"fonte_url": "https://example.org/outra-fonte"}, {"verificado_em": date(2026, 11, 6)},
    {"adequado_criancas": None},
])
def test_alteracoes_no_catalogo_invalidam_hash(changes):
    assert build_document(tour(), SETTINGS).content_hash != build_document(tour(**changes), SETTINGS).content_hash


def test_tabela_de_origem_distingue_identidade_e_hash():
    first = build_document(tour(), SETTINGS)
    second = build_document(tour(), replace(SETTINGS, catalog_table="passeios_catalogo"))
    assert first.document_id != second.document_id
    assert first.content_hash != second.content_hash


def test_despublicados_sao_excluidos_e_codigo_duplicado_e_rejeitado():
    assert len(build_documents([tour(), tour(codigo="BSB-002", publicado=False)], SETTINGS)) == 1
    with pytest.raises(ValueError, match="não publicado"):
        build_document(tour(publicado=False), SETTINGS)
    with pytest.raises(ValueError, match="duplicados"):
        build_documents([tour(), tour()], SETTINGS)


@pytest.mark.parametrize("changes", [{"preco_minimo": 30}, {"duracao_estimada_minutos": 0}])
def test_condicoes_invalidas_nao_viram_documentos(changes):
    with pytest.raises(ValueError):
        build_document(tour(**changes), SETTINGS)


def test_exportacao_le_todas_as_paginas_mesmo_com_limite_menor_no_servidor():
    rows = [{**ROW, "codigo": f"BSB-{i:03d}"} for i in range(205)]
    seen = []

    def handle(request):
        assert request.method == "GET"
        assert request.url.path == "/rest/v1/passeios_catalogo"
        assert request.url.params["publicado"] == "eq.true"
        assert request.url.params["order"] == "codigo.asc"
        assert request.headers["apikey"] == SETTINGS.supabase_publishable_key
        offset = int(request.url.params["offset"])
        seen.append(offset)
        return httpx.Response(200, json=rows[offset:offset + 100])

    payload = export(handle, replace(SETTINGS, catalog_table="passeios_catalogo"))
    assert payload["document_count"] == 205
    assert payload["documents"][-1]["codigo"] == "BSB-204"
    assert seen == [0, 100, 200, 205]  # Inclui a página vazia que encerra a leitura.


def test_codigo_com_caracteres_reservados_e_preservado():
    code = 'BSB:001,"\\'
    calls = []

    def handle(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(200, json=[{**ROW, "codigo": code}])
        assert request.url.params["offset"] == "1"
        return httpx.Response(200, json=[])

    payload = export(handle)
    assert payload["document_count"] == 1
    assert payload["documents"][0]["codigo"] == code


@pytest.mark.parametrize("page", [{"error": "invalid"}, [{**ROW, "codigo": ""}]])
def test_respostas_invalidas_cancelam_exportacao(page):
    with pytest.raises(AssistantError):
        export(lambda request: httpx.Response(200, json=page))


def test_paginacao_sem_avanco_e_rejeitada():
    with pytest.raises(AssistantError):
        export(lambda request: httpx.Response(200, json=[ROW]))


def test_limite_do_chat_continua_em_200_registros():
    async def run():
        rows = [{**ROW, "codigo": str(i)} for i in range(201)]
        async with httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=rows)
        )) as client:
            await load_catalog(SETTINGS, client)
    with pytest.raises(AssistantError, match="200 registros"):
        asyncio.run(run())


def test_exportacao_vazia_e_explicita_sem_exemplos_ficticios():
    payload = export(lambda request: httpx.Response(200, json=[]))
    assert payload["documents"] == []
    assert payload["document_count"] == 0
    assert payload["catalog_source"] == "supabase"


def test_comando_demo_gera_arquivo_reproduzivel_sem_chamar_servicos(tmp_path, capsys):
    output = tmp_path / "documentos.json"
    args = ["--source", "demo", "--output", str(output)]
    assert main(args) == 0
    original = output.read_bytes()
    payload = json.loads(original)
    assert payload["document_count"] == 6
    assert all(doc["document_id"].startswith("demo:catalogo-demo:") for doc in payload["documents"])
    assert all("DEMONSTRAÇÃO" in doc["content"] for doc in payload["documents"])
    assert main(args) == 0
    assert output.read_bytes() == original
    assert "6 documentos" in capsys.readouterr().out


def test_falha_em_pagina_posterior_preserva_exportacao_anterior(tmp_path, monkeypatch, capsys):
    output = tmp_path / "documentos.json"
    output.write_text("exportação anterior", encoding="utf-8")
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(200, json=[ROW]) if len(calls) == 1 else httpx.Response(500)

    client_factory = httpx.AsyncClient
    monkeypatch.setattr("backend.search_documents.Settings.from_env", lambda: SETTINGS)
    monkeypatch.setattr("backend.search_documents.httpx.AsyncClient", lambda **kwargs: client_factory(
        transport=httpx.MockTransport(handle), **kwargs,
    ))
    assert main(["--output", str(output)]) == 1
    assert len(calls) == 2
    assert output.read_text(encoding="utf-8") == "exportação anterior"
    assert "Falha na exportação" in capsys.readouterr().err
