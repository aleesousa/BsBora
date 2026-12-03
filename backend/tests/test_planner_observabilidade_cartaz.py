"""Semana 6: logs do fluxo com cartaz (request_id, duração, status e privacidade)."""

from datetime import time
import json
import logging

from fastapi.testclient import TestClient
import pytest

from backend.agents.planner.leitura_cartaz import LIMITE_BYTES, LeituraCartaz
from backend.agents.planner.server import create_app
from backend.tests.test_planner_agent import MOCK, PEDIDO
from backend.tests.test_planner_cartaz import PNG, enviar

TEXTO_DO_CARTAZ = "SEGREDO DO CARTAZ 123"
NOME_DO_ARQUIVO = "foto-pessoal-da-maria.png"


def eventos(caplog) -> list[dict]:
    lidos = []
    for registro in caplog.records:
        try:
            lidos.append(json.loads(registro.getMessage()))
        except (json.JSONDecodeError, TypeError):
            continue
    return [e for e in lidos if isinstance(e, dict) and str(e.get("event", "")).startswith("planner_")]


def um(lista: list[dict], nome: str) -> dict:
    achados = [e for e in lista if e["event"] == nome]
    assert len(achados) == 1, f"esperava um {nome}, veio {achados}"
    return achados[0]


def leitor_ok(conteudo, mime):
    return LeituraCartaz(sessoes=[time(19)], sessoes_status="lido", preco_centavos=3000, preco_status="lido",
                         texto_bruto=TEXTO_DO_CARTAZ, fonte="ocr")


def chamar(caplog, arquivo, leitor=None, pedido=PEDIDO):
    app = create_app(MOCK)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), TestClient(app) as client:
        if leitor is not None:
            app.state.leitor_cartaz = leitor
        resposta = enviar(client, pedido=pedido, arquivo=arquivo)
    return resposta, eventos(caplog)


def test_cartaz_valido_registra_leitura_com_o_mesmo_request_id_da_resposta(caplog):
    resposta, logs = chamar(caplog, (NOME_DO_ARQUIVO, PNG, "image/png"), leitor_ok)
    assert resposta.status_code == 200, resposta.text

    cartaz, fase = um(logs, "planner_cartaz"), um(logs, "planner_fase")
    request_id = resposta.json()["observability"]["request_id"]
    assert cartaz["request_id"] == fase["request_id"] == request_id
    assert cartaz["situacao"] == "ok" and cartaz["rota"] == "multipart" and cartaz["fonte"] == "ocr"
    assert cartaz["mime"] == "image/png" and cartaz["tamanho_bytes"] == len(PNG)
    assert cartaz["duracao_ms"] >= 0
    assert cartaz["campos"] == {"evento": "desconhecido", "data": "desconhecido", "local": "desconhecido",
                                "sessoes": "lido", "preco": "lido"}
    assert fase["fase"] == "planejar_com_cartaz" and fase["status_code"] == 200


@pytest.mark.parametrize("arquivo, status", [
    (("cartaz.png", b"%PDF-1.7 nao e imagem", "image/png"), 415),
    (("cartaz.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * LIMITE_BYTES, "image/png"), 413),
    (("cartaz.png", b"", "image/png"), 422),
])
def test_imagem_invalida_fica_registrada_com_o_status_da_resposta(caplog, arquivo, status):
    resposta, logs = chamar(caplog, arquivo)
    assert resposta.status_code == status

    cartaz, fase = um(logs, "planner_cartaz"), um(logs, "planner_fase")
    assert cartaz["situacao"] == "falhou" and cartaz["erro_tipo"] == "AssistantError"
    assert fase["status_code"] == status and fase["situacao"] == "falhou"
    assert cartaz["request_id"] == fase["request_id"]


def test_falha_no_ocr_fica_registrada_com_o_tipo_do_erro(caplog):
    def leitor_quebrado(conteudo, mime):
        raise RuntimeError("motor de OCR indisponível")

    with pytest.raises(RuntimeError):
        chamar(caplog, ("cartaz.png", PNG, "image/png"), leitor_quebrado)
    logs = eventos(caplog)
    cartaz, fase = um(logs, "planner_cartaz"), um(logs, "planner_fase")
    assert cartaz["situacao"] == "falhou" and cartaz["erro_tipo"] == "RuntimeError"
    assert cartaz["mime"] == "image/png"  # a validação passou; a falha foi na leitura
    assert fase["status_code"] == 500


def test_pedido_malformado_registra_422_e_nao_500(caplog):
    app = create_app(MOCK)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), TestClient(app) as client:
        resposta = client.post("/api/agents/planner/planejar-com-cartaz", data={"pedido": "{nao e json"})
    assert resposta.status_code == 422
    assert um(eventos(caplog), "planner_fase")["status_code"] == 422


def test_logs_nao_guardam_pergunta_texto_do_cartaz_nem_nome_do_arquivo(caplog):
    resposta, _ = chamar(caplog, (NOME_DO_ARQUIVO, PNG, "image/png"), leitor_ok)
    assert resposta.status_code == 200, resposta.text
    tudo = "\n".join(r.getMessage() for r in caplog.records)
    for proibido in (PEDIDO["mensagem"], TEXTO_DO_CARTAZ, NOME_DO_ARQUIVO, "sha256"):
        assert proibido not in tudo, f"{proibido!r} apareceu no log"


def test_sem_cartaz_nao_registra_leitura(caplog):
    resposta, logs = chamar(caplog, None)
    assert resposta.status_code == 200, resposta.text
    assert not [e for e in logs if e["event"] == "planner_cartaz"]
    assert um(logs, "planner_fase")["fase"] == "planejar"


# ---------------------------------------------------------------- Fase 2: catálogo e conciliação

import httpx  # noqa: E402

from backend.agents.planner import orchestrator  # noqa: E402
from backend.agents.planner.config import AGENTES, PlannerSettings  # noqa: E402
from backend.tests.test_planner_cartaz import evento_catalogo  # noqa: E402

# Eventos em modo real; os demais agentes seguem simulados para o teste não usar a rede.
EVENTOS_REAL = PlannerSettings(agents_mode="real", mock_agents=frozenset(set(AGENTES) - {"eventos"}),
                               llm_mode="fake", agent_timeout_seconds=0.5)


def supabase(monkeypatch, *, eventos=None, catalogo=None):
    """Simula o Supabase: uma lista devolve itens; None simula a conexão recusada."""
    def carregador(itens):
        async def carregar(*args, **kwargs):
            if itens is None:
                raise httpx.ConnectError("conexão recusada em https://SEGREDO.supabase.co?apikey=CHAVE")
            return list(itens)
        return carregar
    monkeypatch.setattr(orchestrator, "load_events", carregador(eventos))
    monkeypatch.setattr(orchestrator, "load_reconciliation_catalog", carregador(catalogo))


def planejar_cartaz(caplog, settings):
    app = create_app(settings)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), TestClient(app) as client:
        app.state.leitor_cartaz = leitor_ok
        resposta = enviar(client, arquivo=("cartaz.png", PNG, "image/png"))
    assert resposta.status_code == 200, resposta.text
    return resposta.json(), eventos(caplog)


def test_supabase_fora_do_ar_no_modo_real_nao_usa_lugares_ficticios_e_avisa(monkeypatch, caplog):
    supabase(monkeypatch, eventos=None, catalogo=None)
    corpo, logs = planejar_cartaz(caplog, EVENTOS_REAL)

    assert "Fictíci" not in json.dumps(corpo, ensure_ascii=False)
    assert orchestrator.AVISO_CATALOGO_INDISPONIVEL in corpo["avisos"]
    assert corpo["conciliacao_cartaz"]["status"] == "ausente"

    catalogo = um(logs, "planner_catalogo")
    assert catalogo["origem"] == "indisponivel" and catalogo["itens"] == 0
    assert catalogo["falhas"] == ["eventos:ConnectError", "catalogo:ConnectError"]
    assert catalogo["request_id"] == corpo["observability"]["request_id"]
    # Só o tipo do erro vai para o log: nada da URL nem da chave.
    tudo = "\n".join(r.getMessage() for r in caplog.records)
    assert "SEGREDO" not in tudo and "CHAVE" not in tudo


def test_supabase_parcial_avisa_que_a_conferencia_pode_estar_incompleta(monkeypatch, caplog):
    supabase(monkeypatch, eventos=[evento_catalogo("30.00")], catalogo=None)
    corpo, logs = planejar_cartaz(caplog, EVENTOS_REAL)
    assert orchestrator.AVISO_CATALOGO_PARCIAL in corpo["avisos"]
    catalogo = um(logs, "planner_catalogo")
    assert catalogo["origem"] == "parcial" and catalogo["itens"] == 1
    assert catalogo["falhas"] == ["catalogo:ConnectError"]


def test_supabase_ok_registra_origem_sem_aviso(monkeypatch, caplog):
    supabase(monkeypatch, eventos=[], catalogo=[evento_catalogo("30.00")])
    corpo, logs = planejar_cartaz(caplog, EVENTOS_REAL)
    assert orchestrator.AVISO_CATALOGO_INDISPONIVEL not in corpo["avisos"]
    assert orchestrator.AVISO_CATALOGO_PARCIAL not in corpo["avisos"]
    catalogo = um(logs, "planner_catalogo")
    assert catalogo["origem"] == "completo" and catalogo["falhas"] == []


def test_modo_mock_continua_usando_os_lugares_ficticios(monkeypatch, caplog):
    supabase(monkeypatch, eventos=None, catalogo=None)
    corpo, logs = planejar_cartaz(caplog, MOCK)
    assert um(logs, "planner_catalogo")["origem"] == "exemplos"
    assert orchestrator.AVISO_CATALOGO_INDISPONIVEL not in corpo["avisos"]


def test_conciliacao_fica_no_log_com_resultado_duracao_e_request_id(monkeypatch, caplog):
    supabase(monkeypatch, eventos=[], catalogo=[evento_catalogo("30.00")])
    corpo, logs = planejar_cartaz(caplog, EVENTOS_REAL)
    conciliacao = [e for e in logs if e["event"] == "planner_agente" and e.get("tarefa") == "conciliacao"]
    assert len(conciliacao) == 1
    registro = conciliacao[0]
    assert registro["agente"] == "eventos" and registro["situacao"] == "ok" and registro["fonte"] == "real"
    assert registro["resultado"] == corpo["conciliacao_cartaz"]["status"]
    assert registro["catalogo"] == "completo" and registro["duracao_ms"] >= 0
    assert registro["request_id"] == corpo["observability"]["request_id"]
    # A duração da conciliação passa a entrar no tempo de Eventos devolvido na resposta.
    assert corpo["observability"]["eventos_elapsed_ms"] is not None


# ---------------------------------------------------------------- Fase 3: request_id nas respostas

def request_id_do_log(caplog) -> str:
    return um(eventos(caplog), "planner_fase")["request_id"]


def test_sucesso_traz_o_mesmo_request_id_no_cabecalho_no_corpo_e_no_log(caplog):
    resposta, _ = chamar(caplog, ("cartaz.png", PNG, "image/png"), leitor_ok)
    assert resposta.status_code == 200, resposta.text
    request_id = resposta.headers["X-Request-ID"]
    assert request_id == resposta.json()["observability"]["request_id"] == request_id_do_log(caplog)


@pytest.mark.parametrize("arquivo, status", [
    (("cartaz.png", b"%PDF-1.7 nao e imagem", "image/png"), 415),
    (("cartaz.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * LIMITE_BYTES, "image/png"), 413),
])
def test_erro_de_imagem_devolve_o_request_id_do_log(caplog, arquivo, status):
    resposta, _ = chamar(caplog, arquivo)
    assert resposta.status_code == status
    corpo = resposta.json()
    assert corpo["detail"]  # a mensagem para a pessoa continua igual
    assert corpo["request_id"] == resposta.headers["X-Request-ID"] == request_id_do_log(caplog)


def test_pedido_malformado_devolve_request_id_e_os_erros_de_validacao(caplog):
    app = create_app(MOCK)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), TestClient(app) as client:
        resposta = client.post("/api/agents/planner/planejar-com-cartaz", data={"pedido": "{nao e json"})
    assert resposta.status_code == 422
    corpo = resposta.json()
    assert isinstance(corpo["detail"], list) and corpo["detail"]
    assert corpo["request_id"] == resposta.headers["X-Request-ID"] == request_id_do_log(caplog)


def test_erro_interno_responde_500_generico_com_request_id(caplog):
    def leitor_quebrado(conteudo, mime):
        raise RuntimeError("motor de OCR indisponível em /caminho/interno")

    app = create_app(MOCK)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), \
            TestClient(app, raise_server_exceptions=False) as client:
        app.state.leitor_cartaz = leitor_quebrado
        resposta = enviar(client, arquivo=("cartaz.png", PNG, "image/png"))
    assert resposta.status_code == 500
    corpo = resposta.json()
    assert "motor de OCR" not in resposta.text and "/caminho/interno" not in resposta.text
    assert corpo["request_id"] == resposta.headers["X-Request-ID"] == request_id_do_log(caplog)


def test_rotas_fora_do_planejador_mantem_o_formato_de_erro():
    from backend.main import create_app as criar_api_principal

    resposta = TestClient(criar_api_principal()).post(
        "/api/agents/financial/evaluate", content=b"{nao e json", headers={"Content-Type": "application/json"})
    assert resposta.status_code == 422
    assert "request_id" not in resposta.json() and "X-Request-ID" not in resposta.headers


# ---------------------------------------------------------------- Falha de agente sem vazar a mensagem

ENDERECO_DO_CARTAZ = "Teatro dos Bancarios (EQS 314/315 Sul)"


@pytest.mark.anyio
async def test_falha_de_agente_registra_so_o_tipo_do_erro_com_request_id(caplog):
    from backend.agents.planner.observability import medir_fase
    from backend.tests.test_planner_agent import planner as planner_base
    from backend.tests.test_planner_cartaz import cartaz, pedido_cartaz

    async def transporte_quebrado(pedido, candidato):
        raise RuntimeError(f"Endereço não encontrado: {ENDERECO_DO_CARTAZ}")

    planner = planner_base({"transporte": transporte_quebrado})
    with caplog.at_level(logging.DEBUG):
        with medir_fase("planejar_com_cartaz", request_id="req-teste") as (_, medicao):
            resposta = await planner.planejar_com_cartaz(
                pedido_cartaz("Só posso sair depois das 18h e tenho R$ 50"), cartaz())

    # A pessoa recebe o aviso e o tipo do erro, nunca a mensagem.
    transporte = [a for a in resposta.agentes if a.agente == "transporte"]
    assert transporte and transporte[0].situacao == "falhou" and transporte[0].detalhe == "RuntimeError"

    registro, = [e for e in eventos(caplog) if e["event"] == "planner_agente" and e["agente"] == "transporte"]
    assert registro["situacao"] == "falhou" and registro["erro_tipo"] == "RuntimeError"
    assert registro["request_id"] == "req-teste"
    # Em nenhum nível de log, nem em DEBUG, aparece o texto lido do cartaz.
    tudo = "\n".join(r.getMessage() for r in caplog.records)
    assert ENDERECO_DO_CARTAZ not in tudo and "Endereço não encontrado" not in tudo
