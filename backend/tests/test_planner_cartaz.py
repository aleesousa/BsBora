"""Semana 5: rota do Planejador que recebe a pergunta e a imagem de um cartaz."""

from datetime import date, time, timedelta
import json

from fastapi.testclient import TestClient
import pytest

from backend.agents.planner.agents import (
    Disponibilidade, extrair_disponibilidade, orcamento_da_mensagem, orcamento_efetivo,
)
from backend.agents.planner.leitura_cartaz import (
    LIMITE_BYTES, CartazRecebido, ImagemRecebida, LeituraCartaz, detectar_mime, ler_cartaz_simulado,
)
from backend.agents.planner.schemas import PedidoComCartaz, PlanRequest, TransportEstimate, TransportLeg
from backend.agents.planner.server import create_app
from backend.tests.test_planner_agent import MOCK, PEDIDO, planner as planner_base

ROTA = "/api/agents/planner/planejar-com-cartaz"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 64


def enviar(client, pedido=PEDIDO, arquivo=None):
    files = {"cartaz": arquivo} if arquivo is not None else None
    return client.post(ROTA, data={"pedido": json.dumps(pedido)}, files=files)


def comparavel(corpo):
    """Remove o que muda a cada execução para comparar duas respostas."""
    if isinstance(corpo, list):
        return [comparavel(item) for item in corpo]
    if not isinstance(corpo, dict):
        return corpo
    return {k: comparavel(v) for k, v in corpo.items() if k not in {"session_id", "execution_id", "observability"}}


def test_sem_anexo_responde_igual_a_rota_so_com_texto():
    with TestClient(create_app(MOCK)) as client:
        so_texto = client.post("/api/agents/planner/planejar", json=PEDIDO)
        sem_anexo = enviar(client)
        campo_vazio = enviar(client, arquivo=("", b"", "application/octet-stream"))
    for resposta in (so_texto, sem_anexo, campo_vazio):
        assert resposta.status_code == 200, resposta.text
    assert sem_anexo.json()["cartaz"] is None
    assert comparavel(sem_anexo.json()) == comparavel(so_texto.json())
    assert comparavel(campo_vazio.json()) == comparavel(so_texto.json())


@pytest.mark.parametrize("conteudo, mime", [(PNG, "image/png"), (JPEG, "image/jpeg"), (WEBP, "image/webp")])
def test_com_cartaz_devolve_a_leitura_e_os_dados_da_imagem(conteudo, mime):
    with TestClient(create_app(MOCK)) as client:
        resposta = enviar(client, arquivo=("cartaz.bin", conteudo, "application/octet-stream"))
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    imagem, leitura = corpo["cartaz"]["imagem"], corpo["cartaz"]["leitura"]
    assert imagem["mime"] == mime and imagem["tamanho_bytes"] == len(conteudo) and len(imagem["sha256"]) == 64
    assert leitura["sessoes"] == ["16:00:00", "19:00:00"] and leitura["preco_centavos"] == 3000
    assert leitura["fonte"] == "simulada"
    assert any("simulada" in aviso for aviso in corpo["avisos"])
    # Com cartaz o passeio já está definido: uma sugestão, com a análise da combinação.
    assert [s["nome"] for s in corpo["sugestoes"]] == ["Show de demonstração BsBora"]
    assert corpo["analise_cartaz"]["sessao_selecionada"] is not None


def test_leitor_pode_ser_trocado_pela_leitura_real():
    app = create_app(MOCK)
    recebidos = []

    def leitor(conteudo, mime):
        recebidos.append((conteudo, mime))
        return LeituraCartaz(sessoes=[time(19)], sessoes_status="lido", fonte="ocr")

    with TestClient(app) as client:
        app.state.leitor_cartaz = leitor
        resposta = enviar(client, arquivo=("cartaz.png", PNG, "image/png"))
    assert resposta.status_code == 200, resposta.text
    assert recebidos == [(PNG, "image/png")]
    leitura = resposta.json()["cartaz"]["leitura"]
    assert leitura["preco_centavos"] is None and leitura["preco_status"] == "desconhecido"
    assert not any("simulada" in aviso for aviso in resposta.json()["avisos"])


@pytest.mark.parametrize("arquivo, status", [
    (("cartaz.png", b"%PDF-1.7 nao e imagem", "image/png"), 415),
    (("cartaz.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * LIMITE_BYTES, "image/png"), 413),
    (("cartaz.png", b"", "image/png"), 422),
])
def test_arquivo_invalido_e_recusado_com_mensagem(arquivo, status):
    with TestClient(create_app(MOCK)) as client:
        resposta = enviar(client, arquivo=arquivo)
    assert resposta.status_code == status
    assert resposta.json()["detail"]


def test_pedido_invalido_ou_ausente_retorna_422():
    with TestClient(create_app(MOCK)) as client:
        sem_mensagem = enviar(client, pedido={k: v for k, v in PEDIDO.items() if k != "mensagem"})
        json_quebrado = client.post(ROTA, data={"pedido": "{nao e json"})
        sem_pedido = client.post(ROTA, files={"cartaz": ("cartaz.png", PNG, "image/png")})
    assert [r.status_code for r in (sem_mensagem, json_quebrado, sem_pedido)] == [422, 422, 422]


def test_contrato_exige_valor_nulo_para_campo_desconhecido():
    with pytest.raises(ValueError):
        LeituraCartaz(preco_centavos=0, preco_status="desconhecido", fonte="ocr")
    with pytest.raises(ValueError):
        LeituraCartaz(preco_status="lido", fonte="ocr")
    assert LeituraCartaz(preco_centavos=3000, preco_status="ambiguo", fonte="ocr").preco_centavos == 3000
    assert detectar_mime(b"GIF89a") is None


# ---------------------------------------------------------------- Passo 2: disponibilidade e orçamento

PERGUNTA_50 = "Só posso sair depois das 18h e tenho R$ 50. Esse rolê cabe no meu plano?"
PERGUNTA_50_INVERTIDA = "Tenho R$ 50 e só posso sair depois das 18h. Esse rolê cabe no meu plano?"


@pytest.mark.parametrize("mensagem, sair_apos, voltar_ate", [
    (PERGUNTA_50, time(18), None),
    (PERGUNTA_50_INVERTIDA, time(18), None),
    ("Só posso sair depois das 18h e tenho R$ 35. Esse rolê cabe no meu plano?", time(18), None),
    ("A partir das 18:30 estou livre", time(18, 30), None),
    ("Após as 18h, preciso voltar até 22h", time(18), time(22)),
    ("Posso sair 18h30", time(18, 30), None),
    ("Saio às 18 horas e volto antes das 23h", time(18), time(23)),
    ("Depois das 18h ou depois das 20h", None, None),   # ambíguo: não escolhe
    ("Quero um passeio cultural no domingo", None, None),
])
def test_extrai_disponibilidade_da_pergunta(mensagem, sair_apos, voltar_ate):
    assert extrair_disponibilidade(mensagem) == Disponibilidade(sair_apos, voltar_ate)


@pytest.mark.parametrize("mensagem, centavos", [
    (PERGUNTA_50, 5000),
    (PERGUNTA_50_INVERTIDA, 5000),
    ("Tenho 35 reais", 3500),
    ("Tenho R$35,50", 3550),
    ("Tenho R$ 1.200,00 no mês", 120000),
    ("Posso sair 18h", None),            # horário não é dinheiro
    ("Entre R$ 30 e R$ 50", None),       # ambíguo: não escolhe
    ("Quero um passeio", None),
])
def test_extrai_orcamento_da_pergunta(mensagem, centavos):
    assert orcamento_da_mensagem(mensagem) == centavos


@pytest.mark.parametrize("enviado, mensagem, esperado", [
    (10000, PERGUNTA_50, 5000),          # saldo do mês maior: vale a pergunta
    (10000, PERGUNTA_50.replace("50", "35"), 3500),
    (4000, PERGUNTA_50, 4000),           # saldo do mês menor: vale o saldo
    (10000, "Quero um passeio", 10000),  # sem valor na pergunta: vale o saldo
])
def test_orcamento_efetivo_usa_o_menor_valor(enviado, mensagem, esperado):
    pedido = PlanRequest.model_validate({**PEDIDO, "mensagem": mensagem, "orcamento_centavos": enviado})
    assert orcamento_efetivo(pedido) == esperado


# ---------------------------------------------------------------- Passo 3: sessão, agentes e critérios de aceite

# Configuração de transporte da demonstração: ida e volta estimada em R$ 12, 40 min de ida.
TRANSPORTE_DEMO = TransportEstimate(meio="onibus", tempo_estimado_min=40, trechos=[TransportLeg(
    sentido="ida_e_volta", valor_centavos=1200, incidencia="grupo", tipo_valor="estimado",
    fonte="Configuração de demonstração: ida e volta estimada em R$ 12.")])
IMAGEM = ImagemRecebida(mime="image/png", tamanho_bytes=len(PNG), sha256="a" * 64)


async def transporte_demo(pedido, candidato):
    return TRANSPORTE_DEMO


def cartaz(**campos):
    leitura = ler_cartaz_simulado(PNG, "image/png").model_dump()
    return CartazRecebido(imagem=IMAGEM, leitura=LeituraCartaz.model_validate({**leitura, **campos}))


def pedido_cartaz(mensagem, **campos):
    return PedidoComCartaz.model_validate({**PEDIDO, "participantes": 1, "orcamento_centavos": 10000,
                                          "mensagem": mensagem, **campos})


async def planejar(mensagem, leitura=None, transporte=transporte_demo, **campos):
    planner = planner_base({"transporte": transporte})
    return await planner.planejar_com_cartaz(pedido_cartaz(mensagem, **campos), leitura or cartaz())


@pytest.mark.anyio
@pytest.mark.parametrize("mensagem", [PERGUNTA_50, PERGUNTA_50_INVERTIDA])
async def test_aceite_r50_seleciona_19h_total_42_sobram_8(mensagem):
    plano = await planejar(mensagem)
    analise = plano.analise_cartaz
    assert analise.sessao_selecionada == time(19)
    assert [(s.horario, s.compativel) for s in analise.sessoes_avaliadas] == [(time(16), False), (time(19), True)]
    assert (analise.ingresso_centavos, analise.transporte_centavos) == (3000, 1200)
    assert (analise.total_estimado_centavos, analise.saldo_centavos) == (4200, 800)
    assert "R$ 42,00" in analise.resumo and "Sobram R$ 8,00" in analise.resumo
    sugestao, = plano.sugestoes
    assert sugestao.sessao_horario == time(19) and sugestao.status_financeiro == "aprovado"
    assert sugestao.custo_total_centavos == 4200
    assert analise.origem_dados == {"evento": "cartaz", "local": "cartaz", "data": "pedido",
                                    "preco": "cartaz", "sessoes": "cartaz", "transporte": "estimativa"}
    assert analise.pendencias == []


@pytest.mark.anyio
async def test_aceite_r35_mesma_sessao_faltam_7():
    plano = await planejar(PERGUNTA_50.replace("R$ 50", "R$ 35"))
    analise = plano.analise_cartaz
    assert analise.sessao_selecionada == time(19)
    assert analise.orcamento_considerado_centavos == 3500
    assert (analise.total_estimado_centavos, analise.saldo_centavos) == (4200, -700)
    assert "Faltam R$ 7,00" in analise.resumo
    assert plano.sugestoes[0].status_financeiro == "revisao_necessaria"


@pytest.mark.anyio
async def test_aceite_preco_cortado_pede_o_valor_antes_do_total():
    plano = await planejar(PERGUNTA_50, cartaz(preco_centavos=None, preco_status="desconhecido"))
    analise = plano.analise_cartaz
    assert analise.sessao_selecionada == time(19)
    assert analise.total_estimado_centavos is None and analise.saldo_centavos is None
    assert analise.origem_dados["preco"] == "indisponivel"
    assert any("Informe o valor ou envie uma imagem mais legível" in p for p in analise.pendencias)
    assert "falta o preço do ingresso" in analise.resumo
    assert plano.sugestoes[0].status_financeiro == "dados_insuficientes"


@pytest.mark.anyio
async def test_preco_ambiguo_pede_confirmacao():
    plano = await planejar(PERGUNTA_50, cartaz(preco_status="ambiguo"))
    assert plano.analise_cartaz.total_estimado_centavos is None
    assert any("Confirme o preço do ingresso" in p and "R$ 30,00" in p for p in plano.analise_cartaz.pendencias)


@pytest.mark.anyio
async def test_deslocamento_longo_descarta_a_sessao_das_19h():
    async def longe(pedido, candidato):
        return TRANSPORTE_DEMO.model_copy(update={"tempo_estimado_min": 55})
    analise = (await planejar(PERGUNTA_50, transporte=longe)).analise_cartaz
    assert analise.sessao_selecionada is None
    assert "não sobram 10 minutos" in analise.sessoes_avaliadas[1].motivo
    assert any("Nenhuma sessão" in p for p in analise.pendencias)


@pytest.mark.anyio
async def test_so_sessao_das_16h_nao_tem_sessao_compativel():
    plano = await planejar(PERGUNTA_50, cartaz(sessoes=[time(16)]))
    assert plano.analise_cartaz.sessao_selecionada is None and plano.sugestoes == []


@pytest.mark.anyio
async def test_origem_ausente_mostra_saldo_so_com_ingresso_e_pede_a_origem():
    chamadas = []

    async def transporte(pedido, candidato):
        chamadas.append(pedido)
        return TRANSPORTE_DEMO
    plano = await planejar(PERGUNTA_50, transporte=transporte, origem=None)
    analise = plano.analise_cartaz
    assert chamadas == []                       # Transporte não é chamado sem origem
    assert analise.ingresso_centavos == 3000 and analise.total_estimado_centavos is None
    assert analise.origem_dados["transporte"] == "indisponivel"
    assert any("Informe a origem" in p for p in analise.pendencias)
    assert "restam R$ 20,00" in analise.resumo


@pytest.mark.anyio
async def test_data_do_cartaz_divergente_vira_pendencia():
    data_cartaz = date.fromisoformat(PEDIDO["data"]) + timedelta(days=1)
    plano = await planejar(PERGUNTA_50, cartaz(data=data_cartaz, data_status="lido"))
    analise = plano.analise_cartaz
    assert analise.origem_dados["data"] == "cartaz"
    assert plano.sugestoes[0].sessao_data == data_cartaz
    assert any("Confirme a data" in p for p in analise.pendencias)


@pytest.mark.anyio
async def test_sessoes_ilegiveis_pedem_confirmacao():
    plano = await planejar(PERGUNTA_50, cartaz(sessoes=[], sessoes_status="desconhecido"))
    assert plano.analise_cartaz.sessao_selecionada is None
    assert any("horários das sessões" in p for p in plano.analise_cartaz.pendencias)


def test_rota_com_cartaz_e_origem_vazia_nao_recusa_o_pedido():
    with TestClient(create_app(MOCK)) as client:
        resposta = enviar(client, {**PEDIDO, "mensagem": PERGUNTA_50, "origem": ""}, ("cartaz.png", PNG, "image/png"))
        sem_cartaz = enviar(client, {**PEDIDO, "origem": ""})
    assert resposta.status_code == 200, resposta.text
    assert any("Informe a origem" in p for p in resposta.json()["analise_cartaz"]["pendencias"])
    # Sem cartaz, segue o contrato atual de /planejar (PlanRequest aceita origem vazia na main).
    assert sem_cartaz.status_code == 200
    assert sem_cartaz.json()["analise_cartaz"] is None
