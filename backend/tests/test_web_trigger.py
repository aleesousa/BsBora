"""Etapa 2 do ADR-003: gatilho "o catálogo basta?" em modo sombra."""

import json
import logging
from time import perf_counter
from types import SimpleNamespace

import pytest

from backend.experiments.gatilho_web_sombra import carregar_catalogo
from backend.web_trigger import ConfigGatilho, avaliar, campo_vazio, registrar_sombra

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


def test_local_nao_recuperado_iria_a_web_mesmo_com_similaridade_alta():
    # FIN-17 da semana 3: similaridade 0,59, mas o Museu do Amanhã não está no catálogo.
    d = avaliar("Qual o valor da entrada do Museu do Amanhã em Brasília?", [(CATALOGO["PSS-125"], 0.59)], "ok")
    assert (d.iria_para_web, d.sinal_decisivo, d.motivo) == (True, "local", "local_nao_recuperado")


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


# --- Modo sombra: só registra, nunca muda a resposta ----------------------------

def busca(*resultados, status="ok"):
    return SimpleNamespace(status=status, matches=[
        SimpleNamespace(metadata=t.model_dump(mode="json"), similarity=s) for t, s in resultados])


def test_registrar_sombra_loga_sem_a_mensagem(caplog):
    mensagem = "Sou a Ana da 308 Sul: qual o horário do Museu do Amanhã?"
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        decisao = registrar_sombra(mensagem, busca((CATALOGO["PSS-125"], 0.59)), ConfigGatilho())
    assert decisao.iria_para_web
    registro = next(json.loads(r.message) for r in caplog.records if "web_trigger_shadow" in r.message)
    assert registro["event"] == "web_trigger_shadow" and registro["sinal_decisivo"] == "local"
    assert registro["consulta_externa"] == "Museu do Amanhã horário de funcionamento Distrito Federal"
    for trecho in ("Ana", "308", "Sou a"):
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
    assert registrar_sombra("Qual o horário do Masp?", busca((JARDIM, 0.5)), ConfigGatilho()).iria_para_web
