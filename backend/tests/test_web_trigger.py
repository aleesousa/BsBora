"""Etapa 2 do ADR-003: gatilho "o catálogo basta?" em modo sombra."""

import asyncio
import json
import logging
from time import perf_counter
from types import SimpleNamespace

import pytest

from backend.experiments.gatilho_web_sombra import carregar_catalogo, executar
from backend.web_trigger import ConfigGatilho, avaliar, campo_vazio, registrar_sombra, taxa_de_acionamento

CATALOGO = carregar_catalogo()
JARDIM = CATALOGO["PSS-008"]   # horário, preço e acessibilidade preenchidos; duração vazia
CATETINHO = CATALOGO["PSS-024"]


def com(tour, **campos):
    return tour.model_copy(update=campos)


def test_local_e_campo_preenchidos_bastam():
    d = avaliar("Qual o horário do Jardim Botânico de Brasília?", [(JARDIM, 0.72)], "ok")
    assert (d.iria_para_web, d.sinal_decisivo, d.motivo) == (False, "campo", "catalogo_responde")
    assert d.consulta is None


def test_campo_buscavel_vazio_iria_a_web():
    sem_horario = com(JARDIM, horarios="Não informado")
    d = avaliar("Qual o horário do Jardim Botânico de Brasília?", [(sem_horario, 0.72)], "ok")
    assert (d.iria_para_web, d.sinal_decisivo, d.motivo) == (True, "campo", "campo_vazio")
    assert d.campos_vazios == ["horarios"]
    assert d.consulta.texto() == "Jardim Botânico de Brasília horário de funcionamento Distrito Federal"


def test_campo_vazio_nao_buscavel_nao_vai_a_web():
    d = avaliar("Quanto tempo dura a visita ao Catetinho?", [(CATETINHO, 0.57)], "ok")
    assert (d.iria_para_web, d.motivo) == (False, "campo_vazio_nao_buscavel")


def test_dado_fora_do_esquema_iria_a_web():
    d = avaliar("O Catetinho tem serviço de valet?", [(CATETINHO, 0.6)], "ok")
    assert (d.iria_para_web, d.motivo) == (True, "campo_fora_do_esquema")


def test_local_do_df_nao_recuperado_iria_a_web_mesmo_com_similaridade_alta():
    # Museu da Imprensa Nacional existe no DF, mas não no catálogo (similaridade 0,50 na reprodução).
    d = avaliar("Onde fica o Museu da Imprensa Nacional?", [(CATALOGO["PSS-125"], 0.50)], "ok")
    assert (d.iria_para_web, d.sinal_decisivo, d.motivo) == (True, "local", "local_nao_recuperado")


@pytest.mark.parametrize("mensagem", [
    "Qual o valor da entrada do Museu do Amanhã em Brasília?",   # FIN-17, similaridade 0,59
    "Qual é o horário de visitação do Masp em Brasília?",         # AJU-09
    "O que fazer em Pirenópolis no domingo?",
    "O que visitar em Niterói?",
    "quais museus visitar em niterói?",
    "Quais parques há perto de São Carlos?",
    "Quais passeios há em Taguatinga, Tocantins?",
])
def test_fora_do_df_nunca_vai_a_web(mensagem):
    d = avaliar(mensagem, [(CATALOGO["PSS-125"], 0.59)], "ok")
    assert (d.iria_para_web, d.sinal_decisivo, d.motivo) == (False, "escopo", "fora_do_escopo_df")
    assert d.consulta is None


def test_destino_fora_do_df_prevalece_sobre_local_recuperado():
    catetinho = com(CATETINHO, horarios=None)
    d = avaliar("Qual o horário do Catetinho em Goiânia?", [(catetinho, 0.8)], "ok")
    assert (d.iria_para_web, d.motivo, d.consulta) == (False, "fora_do_escopo_df", None)


def test_local_confirmado_fornece_nome_do_inventario():
    d = avaliar("Moro em Goiânia. Onde fica o Museu da Imprensa Nacional?", [], "no_match")
    assert d.iria_para_web
    assert d.consulta.local == "Museu da Imprensa"


def test_local_sem_escopo_confirmado_nao_gera_consulta():
    d = avaliar("Qual o horário do Museu do Louvre em Brasília?", [], "no_match")
    assert (d.iria_para_web, d.motivo, d.consulta) == (False, "local_sem_escopo_confirmado", None)


def test_recomendacao_sem_tipo_ou_local_nao_gera_consulta():
    d = avaliar("O que visitar em Brasília?", [], "no_match")
    assert (d.iria_para_web, d.motivo, d.consulta) == (False, "criterios_insuficientes", None)


def test_local_ambiguo_pede_esclarecimento_e_nao_vai_a_web():
    outro = com(CATETINHO, codigo="PSS-999", endereco="Outro endereço")
    d = avaliar("Qual o horário do Catetinho?", [(CATETINHO, 0.7), (outro, 0.7)], "ok")
    assert (d.iria_para_web, d.motivo) == (False, "local_ambiguo_pede_esclarecimento")


@pytest.mark.parametrize("resultados, status, motivo, web", [
    ([], "no_match", "sem_resultado_rag", True),
    ([(JARDIM, 0.31)], "ok", "similaridade_baixa", True),
    ([(JARDIM, 0.40)], "ok", "similaridade_suficiente", False),
])
def test_recomendacao_usa_similaridade(resultados, status, motivo, web):
    d = avaliar("Quero um passeio na natureza", resultados, status)
    assert (d.iria_para_web, d.sinal_decisivo, d.motivo) == (web, "similaridade", motivo)


def test_limiar_configuravel():
    d = avaliar("Quero um passeio na natureza", [(JARDIM, 0.40)], "ok", ConfigGatilho(limiar_similaridade=0.45))
    assert d.motivo == "similaridade_baixa"


def test_eventos_e_outros_nao_se_aplicam():
    for mensagem in ("Quais shows tem no Mané Garrincha sábado?", "Bom dia"):
        d = avaliar(mensagem, [(CATALOGO["PSS-030"], 0.5)], "ok")
        assert not d.iria_para_web and d.sinal_decisivo == "intencao"


def test_campo_vazio_reconhece_preco_por_regra():
    assert not campo_vazio(com(JARDIM, preco_minimo=None, preco_maximo=None, regras_preco="Entrada gratuita."),
                           "preco_entrada")
    assert campo_vazio(com(JARDIM, preco_minimo=None, preco_maximo=None, regras_preco=None), "preco_entrada")
    assert campo_vazio(com(JARDIM, adequado_criancas=None), "adequado_criancas")
    assert not campo_vazio(com(JARDIM, adequado_criancas=False), "adequado_criancas")


def test_relatorio_so_conta_adequacao_infantil_desconhecida():
    relatorio = asyncio.run(executar(SimpleNamespace(sem_ollama=True, limiar=0.35)))
    assert any(t.adequado_criancas is False for t in CATALOGO.values())
    assert relatorio["campos_vazios_catalogo"]["adequado_criancas"] == sum(
        t.adequado_criancas is None for t in CATALOGO.values()
    )


# --- Modo sombra: só registra, nunca muda a resposta ----------------------------

def busca(*resultados, status="ok"):
    return SimpleNamespace(status=status, matches=[
        SimpleNamespace(metadata=t.model_dump(mode="json"), similarity=s) for t, s in resultados])


def test_registrar_sombra_loga_sem_mensagem_nem_consulta(caplog):
    mensagem = "Sou a Ana da 308 Sul: qual o horário do Museu da Imprensa Nacional?"
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        decisao = registrar_sombra(mensagem, busca((CATALOGO["PSS-125"], 0.59)), ConfigGatilho(),
                                   request_id="abc123")
    assert decisao.iria_para_web
    registro = next(json.loads(r.message) for r in caplog.records if "web_trigger_shadow" in r.message)
    assert registro["event"] == "web_trigger_shadow" and registro["sinal_decisivo"] == "local"
    assert registro["request_id"] == "abc123" and registro["com_busca"] is True
    assert "consulta_externa" not in registro
    for trecho in ("Ana", "308", "Sou a", "Museu da Imprensa"):
        assert trecho not in caplog.text


def test_registrar_sombra_nunca_levanta_excecao(caplog):
    quebrado = SimpleNamespace(status="ok", matches=[SimpleNamespace(metadata={"lixo": 1}, similarity=0.5)])
    with caplog.at_level(logging.WARNING, logger="uvicorn.error"):
        assert registrar_sombra("Qual o horário do Catetinho?", quebrado, ConfigGatilho()) is None
    assert "web_trigger_shadow_error" in caplog.text


def test_registrar_sombra_desligado_ou_sem_busca():
    assert registrar_sombra("Qual o horário do Catetinho?", busca((CATETINHO, 0.7)),
                            ConfigGatilho(sombra=False)) is None
    assert registrar_sombra("Qual o horário do Catetinho?", None, ConfigGatilho()) is None


def test_config_do_ambiente(monkeypatch):
    monkeypatch.delenv("WEB_FALLBACK_ENABLED", raising=False)
    monkeypatch.setenv("WEB_TRIGGER_MIN_SIMILARITY", "0.4")
    config = ConfigGatilho.from_env()
    assert config.sombra and not config.web_fallback_enabled and config.limiar_similaridade == 0.4
    monkeypatch.setenv("WEB_TRIGGER_MIN_SIMILARITY", "2")
    with pytest.raises(ValueError):
        ConfigGatilho.from_env()


def test_gatilho_e_rapido_o_suficiente_para_nao_afetar_a_latencia():
    resultados = [(JARDIM, 0.72), (CATETINHO, 0.5), (CATALOGO["PSS-011"], 0.45)]
    inicio = perf_counter()
    for _ in range(100):
        avaliar("Qual o horário e o preço do Jardim Botânico de Brasília?", resultados, "ok")
    media_ms = (perf_counter() - inicio) * 1000 / 100
    assert media_ms < 20, media_ms  # Ordem de grandeza: ~1 ms contra ~3.660 ms da LLM.


def test_nada_aqui_faz_chamada_de_rede(monkeypatch):
    import httpx

    def proibido(*args, **kwargs):
        raise AssertionError("chamada de rede no gatilho")

    monkeypatch.setattr(httpx.Client, "send", proibido)
    monkeypatch.setattr(httpx.AsyncClient, "send", proibido)
    assert registrar_sombra("Qual o horário do Museu da Imprensa Nacional?", busca((JARDIM, 0.5)),
                            ConfigGatilho()).iria_para_web


def test_com_web_trigger_shadow_false_nada_e_registrado(monkeypatch, caplog):
    monkeypatch.setenv("WEB_TRIGGER_SHADOW", "false")
    with caplog.at_level(logging.DEBUG, logger="uvicorn.error"):
        assert registrar_sombra("Onde fica o Museu da Imprensa Nacional?", busca((JARDIM, 0.5))) is None
    assert "web_trigger_shadow" not in caplog.text


def test_taxa_de_acionamento_a_partir_dos_logs(caplog):
    perguntas = ["Onde fica o Museu da Imprensa Nacional?",       # iria à web
                 "Qual o horário do Jardim Botânico de Brasília?",  # catálogo responde
                 "Quais shows tem no Mané Garrincha sábado?",       # evento
                 "Qual o horário do Masp em Brasília?",            # fora do DF
                 "Qual o horário do Museu do Louvre em Brasília?"] # sem escopo confirmado
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        for pergunta in perguntas:
            registrar_sombra(pergunta, busca((JARDIM, 0.72)), ConfigGatilho())
    linhas = ["INFO:     " + r.message for r in caplog.records] + ["linha qualquer", '{"event": "chat_response"}']
    taxa = taxa_de_acionamento(linhas)
    assert taxa["perguntas_com_busca"] == 5 and taxa["iriam_a_web"] == 1 and taxa["taxa"] == 0.2
    assert taxa["taxa_entre_passeios_fixos"] == 0.3333 and taxa["fora_do_escopo_df"] == 1
    assert taxa["locais_sem_escopo_confirmado"] == 1


# --- Integração com o chat (/api/chat) ------------------------------------------

def _conversar(caplog, mensagem="Quero um roteiro cultural"):
    from backend.tests.test_assistant import BODY, client_for

    with caplog.at_level(logging.INFO, logger="uvicorn.error"), client_for() as client:
        resposta = client.post("/api/chat", json={**BODY, "message": mensagem})
    assert resposta.status_code == 200, resposta.text
    eventos = [json.loads(r.message) for r in caplog.records if r.message.startswith("{")]
    return resposta.json(), eventos


def test_chat_registra_sombra_ligada_ao_chat_response_sem_a_mensagem(monkeypatch, caplog):
    monkeypatch.delenv("WEB_TRIGGER_SHADOW", raising=False)
    mensagem = "Meu nome é Ana Maria da Silva. Qual o horário do Catetinho?"
    corpo, eventos = _conversar(caplog, mensagem)
    sombra = [e for e in eventos if e["event"] == "web_trigger_shadow"]
    chat = [e for e in eventos if e["event"] == "chat_response"]
    assert len(sombra) == 1 and len(chat) == 1
    assert sombra[0]["request_id"] == chat[0]["request_id"] == corpo["observability"]["request_id"]
    assert sombra[0]["com_busca"] is True
    assert "consulta_externa" not in sombra[0]
    for trecho in ("Ana Maria da Silva", mensagem):
        assert trecho not in caplog.text


def test_chat_com_sombra_desligada_nao_registra_e_responde_igual(monkeypatch, caplog):
    monkeypatch.setenv("WEB_TRIGGER_SHADOW", "false")
    desligada, eventos = _conversar(caplog)
    assert not any(e["event"] == "web_trigger_shadow" for e in eventos)
    caplog.clear()
    monkeypatch.setenv("WEB_TRIGGER_SHADOW", "true")
    ligada, _ = _conversar(caplog)
    ignorar = {"observability"}
    assert {k: v for k, v in ligada.items() if k not in ignorar} == \
           {k: v for k, v in desligada.items() if k not in ignorar}


def test_falha_no_modo_sombra_nao_afeta_o_chat(monkeypatch, caplog):
    from backend import assistant

    def quebrado(*args, **kwargs):
        raise RuntimeError("bug no gatilho")

    monkeypatch.setattr(assistant, "registrar_sombra", quebrado)
    corpo, _ = _conversar(caplog)
    assert corpo["itinerary"]
