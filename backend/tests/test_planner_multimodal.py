"""Testes da integração multimodal do Agente Planejador (Semana 5 — BSBora).

Valida os critérios de aceite definidos em documentos/semana-5/planejamento.md:
1. Pergunta "Só posso sair depois das 18h e tenho R$ 50", cartaz com sessões às 16h e 19h
   e ingresso de R$ 30, transporte de ida e volta R$ 12:
   - Seleciona a sessão das 19h.
   - Total estimado de R$ 42,00.
   - Mostra que sobram R$ 8,00.
2. Mesma pergunta com orçamento de R$ 35:
   - Seleciona a sessão das 19h.
   - Mostra que faltam R$ 7,00 para o orçamento.
3. Preço cortado no cartaz e indisponível no catálogo:
   - Pede o valor ou imagem mais legível antes de apresentar o total.
4. Origem do deslocamento ausente:
   - Informa saldo após ingresso e solicita origem para estimar custo total.
5. Divergência entre cartaz e catálogo:
   - Reporta divergência detalhada com fontes e pede confirmação.
6. Evento ausente do catálogo:
   - Realiza avaliação preliminar com base nos dados do cartaz.
7. Teste de API REST (POST /api/agents/planner/plan com payload multimodal).
"""

import base64
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from backend.agents import transport
from backend.agents.planner import AgentGateway, Planner, PlannerLLM, PlannerSettings, SessionStore
from backend.agents.planner import orchestrator
from backend.agents.planner.schemas import PlanRequest, TransportEstimate, TransportLeg
from backend.agents.planner.server import create_app
from backend.config import Settings
from backend.contracts import today_local
from backend.events_reconciler import DadosCartaz, StatusConciliacao

MOCK_SETTINGS = PlannerSettings(agents_mode="mock", llm_mode="fake", agent_timeout_seconds=0.5)
HOJE = today_local()
DATA_TESTE = HOJE + timedelta(days=2)


def make_planner(overrides=None) -> Planner:
    return Planner(
        AgentGateway(MOCK_SETTINGS, overrides=overrides),
        PlannerLLM(MOCK_SETTINGS),
        SessionStore(),
    )


# =============================================================================
# CRITÉRIO DE ACEITE 1: Orçamento R$ 50, saída após 18h -> Sessão 19h, Total R$ 42, Sobram R$ 8
# =============================================================================

@pytest.mark.anyio
async def test_planejador_multimodal_orcamento_50_sessao_19h_sobra_8():
    """Critério 1: Cartaz R$ 30 (16h e 19h), transporte R$ 12, orçamento R$ 50 -> sobra R$ 8."""
    p = make_planner()

    cartaz = DadosCartaz(
        nome_evento="Peça Teatral Experimental Fictícia",
        data=DATA_TESTE,
        local="Teatro dos Bancários",
        sessoes=["16:00", "19:00"],
        preco_ingresso="30.00",
    )

    pedido = PlanRequest(
        mensagem="Só posso sair depois das 18h e tenho R$ 50. Esse rolê cabe no meu plano?",
        origem="Origem Teste (Semana 5)",  # Configuração testada com ida e volta R$ 12 (600 + 600 centavos)
        data=DATA_TESTE,
        participantes=1,
        orcamento_centavos=5000,
        meio_transporte="onibus",
        cartaz=cartaz,
    )

    resposta = await p.planejar(pedido)

    # 1. Deve retornar exatamente 1 sugestão conciliada do cartaz
    assert len(resposta.sugestoes) == 1
    sugestao = resposta.sugestoes[0]

    # 2. Sessão selecionada deve ser estritamente após 18h -> 19h
    assert sugestao.sessao_horario == time(19, 0)

    # 3. Custos: ingresso R$ 30 (3000 centavos) + transporte R$ 12 (1200 centavos) = R$ 42 (4200 centavos)
    assert sugestao.preco_entrada_centavos == 3000
    assert sugestao.custo_total_centavos == 4200

    # 4. Saldo financeiro: sobra de R$ 8 (800 centavos)
    assert sugestao.status_financeiro == "aprovado"
    assert sugestao.custos is not None
    assert sugestao.custos.saldo_restante_centavos == 800

    # 5. Motivo e avisos devem deixar claro o total e a sobra
    assert "19:00" in sugestao.motivo
    assert "42.00" in sugestao.motivo
    assert "8.00" in sugestao.motivo

    # 6. Metadados multimodais de conciliação
    assert resposta.conciliacao_cartaz is not None
    assert sugestao.origem_preco in ("cartaz", "catalogo")


# =============================================================================
# CRITÉRIO DE ACEITE 2: Orçamento R$ 35, saída após 18h -> Sessão 19h, Faltam R$ 7
# =============================================================================

@pytest.mark.anyio
async def test_planejador_multimodal_orcamento_35_sessao_19h_faltam_7():
    """Critério 2: Cartaz R$ 30 (16h e 19h), transporte R$ 12, orçamento R$ 35 -> faltam R$ 7."""
    p = make_planner()

    cartaz = DadosCartaz(
        nome_evento="Peça Teatral Experimental Fictícia",
        data=DATA_TESTE,
        local="Teatro dos Bancários",
        sessoes=["16:00", "19:00"],
        preco_ingresso="30.00",
    )

    pedido = PlanRequest(
        mensagem="Só posso sair depois das 18h e tenho R$ 35. Esse rolê cabe no meu plano?",
        origem="Origem Teste (Semana 5)",
        data=DATA_TESTE,
        participantes=1,
        orcamento_centavos=3500,
        meio_transporte="onibus",
        cartaz=cartaz,
    )

    resposta = await p.planejar(pedido)

    # 1. Sugestão da sessão das 19h é apresentada para transparência com o usuário
    assert len(resposta.sugestoes) == 1
    sugestao = resposta.sugestoes[0]

    # 2. Sessão selecionada deve ser a das 19h
    assert sugestao.sessao_horario == time(19, 0)

    # 3. Total estimado continua sendo R$ 42 (4200 centavos)
    assert sugestao.custo_total_centavos == 4200

    # 4. Status financeiro indica necessidade de revisão/ajuste
    assert sugestao.status_financeiro == "revisao_necessaria"
    assert sugestao.custos is not None
    assert sugestao.custos.excedente_orcamento_centavos == 700

    # 5. Motivo e avisos informam expressamente que faltam R$ 7,00
    assert "19:00" in sugestao.motivo
    assert "Faltam R$ 7.00" in sugestao.motivo or "7.00" in sugestao.motivo
    assert any("faltam R$ 7.00" in a for a in resposta.avisos)


# =============================================================================
# CRITÉRIO DE ACEITE 3: Preço cortado no cartaz e indisponível no catálogo
# =============================================================================

@pytest.mark.anyio
async def test_planejador_multimodal_preco_cortado_pede_confirmacao():
    """Critério 3: Preço cortado/ilegível sem catálogo pede confirmação antes de apresentar total."""
    p = make_planner()

    cartaz_cortado = DadosCartaz(
        nome_evento="Festival de Música Independente Desconhecido",
        data=DATA_TESTE,
        local="Teatro dos Bancários",
        sessoes=["16:00", "19:00"],
        preco_ingresso=None,
        preco_cortado=True,
    )

    pedido = PlanRequest(
        mensagem="Esse rolê cabe no meu orçamento de R$ 50?",
        origem="Origem Teste (Semana 5)",
        data=DATA_TESTE,
        participantes=1,
        orcamento_centavos=5000,
        cartaz=cartaz_cortado,
    )

    resposta = await p.planejar(pedido)

    # Não apresenta total se o preço não puder ser determinado
    assert len(resposta.sugestoes) == 0
    assert resposta.conciliacao_cartaz is not None
    assert resposta.conciliacao_cartaz.status == StatusConciliacao.PRECO_DESCONHECIDO
    assert resposta.conciliacao_cartaz.precisa_confirmacao is True

    # Avisos orientam a confirmar o valor ou enviar imagem mais legível
    assert any("mais legível" in a or "informe o valor" in a or "confirme o valor" in a for a in resposta.avisos)


# =============================================================================
# CRITÉRIO DE ACEITE 4: Origem do deslocamento ausente
# =============================================================================

@pytest.mark.anyio
async def test_planejador_multimodal_origem_ausente():
    """Origem ausente: mostra saldo pós-ingresso e pede a origem para estimar transporte."""
    p = make_planner()

    cartaz = DadosCartaz(
        nome_evento="Peça Teatral Experimental Fictícia",
        data=DATA_TESTE,
        local="Teatro dos Bancários",
        sessoes=["19:00"],
        preco_ingresso="30.00",
    )

    pedido = PlanRequest(
        mensagem="Tenho R$ 50 para gastar nesse evento.",
        origem="",  # Origem não informada
        data=DATA_TESTE,
        participantes=1,
        orcamento_centavos=5000,
        cartaz=cartaz,
    )

    resposta = await p.planejar(pedido)

    assert len(resposta.sugestoes) == 1
    sugestao = resposta.sugestoes[0]
    assert sugestao.status_financeiro == "dados_insuficientes"
    assert sugestao.transporte is None
    assert sugestao.preco_entrada_centavos == 3000

    # Aviso destaca saldo pós-ingresso (50 - 30 = 20) e solicita a origem
    assert any("Origem do deslocamento não informada" in a and "R$ 20.00" in a for a in resposta.avisos)


# =============================================================================
# CRITÉRIO DE ACEITE 5: Divergência de dados entre cartaz e catálogo
# =============================================================================

@pytest.mark.anyio
async def test_planejador_multimodal_divergencia_horario():
    """Divergência: cartaz anuncia 22h enquanto catálogo tem 19h; alerta ambas as fontes."""
    from unittest.mock import patch
    from backend.agents.planner.schemas import DetailRequest
    from backend.contracts import EventTour
    from backend.errors import AssistantError

    catalogo_mock = [
        EventTour(
            id_evento="teatro-bancarios-1",
            codigo="teatro-bancarios-1",
            nome="Peça Teatral Oficial",
            descricao="Apresentação Teatral",
            categoria="cultura",
            regiao_administrativa="Plano Piloto",
            endereco="EQS 314/315",
            preco_minimo=Decimal("30.00"),
            preco_maximo=Decimal("30.00"),
            hora_inicio=time(19, 0),
            data_inicio=DATA_TESTE,
            data_fim=DATA_TESTE,
            fonte_url="https://exemplo.invalid/teatro",
            verificado_em=HOJE,
            publicado=True,
        )
    ]

    p = make_planner()

    cartaz = DadosCartaz(
        nome_evento="Peça Teatral Oficial",
        data=DATA_TESTE,
        local="Plano Piloto",
        sessoes=["22:00"],  # Divergente do catálogo (19:00)
        preco_ingresso="35.00",  # Divergente do catálogo (R$ 30).
    )

    pedido = PlanRequest(
        mensagem="Consigo ir?",
        origem="Origem Teste (Semana 5)",
        data=DATA_TESTE,
        participantes=1,
        orcamento_centavos=5000,
        cartaz=cartaz,
    )

    with patch("backend.agents.planner.orchestrator.load_events", return_value=catalogo_mock):
        resposta = await p.planejar(pedido)

    assert resposta.conciliacao_cartaz is not None
    assert resposta.conciliacao_cartaz.status == StatusConciliacao.DIVERGENCIA
    assert {d.campo for d in resposta.conciliacao_cartaz.divergencias} == {"preco", "horario"}
    assert resposta.sugestoes[0].status_financeiro == "aprovado"
    entrada = resposta.sugestoes[0].custos.custos_discriminados[0]
    assert entrada.tipo_valor == "estimado"
    assert entrada.fonte == "Cartaz enviado."
    assert any("divergência" in a.lower() or "divergencia" in a.lower() or "horário" in a.lower() or "sessões" in a.lower() for a in resposta.avisos)
    with pytest.raises(AssistantError, match="conciliação do cartaz") as erro:
        await p.detalhar(DetailRequest(session_id=resposta.session_id, opcao=1))
    assert erro.value.status == 409


# =============================================================================
# CRITÉRIO DE ACEITE 6: Evento ausente do catálogo (avaliação preliminar)
# =============================================================================

@pytest.mark.anyio
async def test_planejador_multimodal_evento_ausente_catalogo():
    """Evento ausente: realiza avaliação preliminar e avisa que aguarda confirmação."""
    p = make_planner()

    cartaz = DadosCartaz(
        nome_evento="Sarau Alternativo Inédito de Brasília",
        data=DATA_TESTE,
        local="Taguatinga",
        sessoes=["19:30"],
        preco_ingresso="25.00",
    )

    pedido = PlanRequest(
        mensagem="Quero ir a esse sarau, tenho R$ 40.",
        origem="Origem Teste (Semana 5)",
        data=DATA_TESTE,
        participantes=1,
        orcamento_centavos=4000,
        cartaz=cartaz,
    )

    resposta = await p.planejar(pedido)

    assert len(resposta.sugestoes) == 1
    assert resposta.conciliacao_cartaz is not None
    assert resposta.conciliacao_cartaz.status == StatusConciliacao.AUSENTE_NO_CATALOGO
    assert any("não consta no catálogo oficial" in a or "aguardam confirmação" in a for a in resposta.avisos)


# =============================================================================
# CRITÉRIO 7: Endpoint HTTP /api/agents/planner/planejar com payload multimodal
# =============================================================================

@pytest.mark.parametrize("imagem,orcamento,tempo,status,saldo", [
    ("cartaz_completo.png", 50, 50, "aprovado", 800),
    ("cartaz_completo.png", 35, 40, "revisao_necessaria", -700),
    ("cartaz_completo.png", 50, 51, None, None),
    ("cartaz_completo.png", 50, None, "dados_insuficientes", None),
    ("cartaz_preco_cortado.png", 50, 40, None, None),
])
def test_api_planner_plan_com_cartaz(monkeypatch, imagem, orcamento, tempo, status, saldo):
    """Exercita o envio do formulário com OCR real e duração de viagem controlada."""
    class RelogioTeste(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 11, 27, 12, tzinfo=tz)

    async def rota(*args):
        if tempo is None:
            raise TimeoutError
        return 9.0, tempo

    monkeypatch.setattr(orchestrator, "datetime", RelogioTeste)
    monkeypatch.setattr(transport.MapasTransporte, "buscar_rota_api", rota)
    app = create_app(PlannerSettings(
        agents_mode="real", llm_mode="fake", mock_agents=frozenset({"rag", "eventos", "clima"}),
    ))
    app.state.settings = Settings(catalog_source="demo")
    data_tarifada = "2026-11-28"
    arquivo = Path("documentos/semana-5/cartazes") / imagem

    payload = {
        "mensagem": f"Só posso sair depois das 18h e tenho R$ {orcamento}. Esse rolê cabe no meu plano?",
        "origem": "Origem Teste (Semana 5)",
        "data": data_tarifada,
        "participantes": 1,
        "orcamento_centavos": 10000,
        "meio_transporte": "onibus",
        "imagem_cartaz_base64": base64.b64encode(arquivo.read_bytes()).decode("ascii"),
    }

    with TestClient(app) as client:
        resp = client.post("/api/agents/planner/planejar", json=payload)
        assert resp.status_code == 200, resp.text
        if status is not None:
            selecao = {"session_id": resp.json()["session_id"], "opcao": 1}
            roteiro = client.post("/api/agents/planner/detalhar", json=selecao)
            if status == "aprovado":
                assert roteiro.status_code == 200, roteiro.text
                assert roteiro.json()["custos"]["saldo_restante_centavos"] == saldo
                assert [etapa["horario"] for etapa in roteiro.json()["etapas"][:3]] == ["18:00", "18:50", "19:00"]
                tempo = 51
                roteiro = client.post("/api/agents/planner/detalhar", json=selecao)
                assert "tempo de deslocamento atualizado" in roteiro.json()["detail"]
            assert roteiro.status_code == 409, roteiro.text
    data = resp.json()

    assert data["extracao_cartaz"]["motor_ocr"] == "rapidocr"
    assert data["conciliacao_cartaz"] is not None
    if status is None:
        assert data["sugestoes"] == []
        if imagem == "cartaz_preco_cortado.png":
            assert data["extracao_cartaz"]["preco_ingresso_centavos"] is None
            assert any("confirme o valor do ingresso" in aviso for aviso in data["avisos"])
        else:
            assert any("não sobram 10 minutos" in aviso for aviso in data["avisos"])
        return

    assert len(data["sugestoes"]) == 1
    sug = data["sugestoes"][0]
    assert sug["sessao_horario"] == "19:00:00"
    assert sug["status_financeiro"] == status
    assert sug["custos"]["saldo_restante_centavos"] == saldo
    if tempo is None:
        assert sug["transporte"] is None and sug["custo_total_centavos"] is None
        assert sug["custos"]["total_conhecido_centavos"] == 3000
        assert any("Agente Transporte indisponível" in aviso for aviso in data["avisos"])
    else:
        assert sug["custo_total_centavos"] == 4200
    assert data["avaliacoes_financeiras"][0]["proposta"]["orcamento_disponivel_centavos"] == orcamento * 100


# =============================================================================
# CRITÉRIO 8: Integração direta com PosterExtraction gerado pelo OCR da Eduarda
# =============================================================================

@pytest.mark.anyio
async def test_planejador_multimodal_integracao_direta_poster_extraction():
    """Valida que o PosterExtraction de Eduarda integra diretamente no PlanRequest do Planejador."""
    from pathlib import Path
    from backend.agents.poster_reader import read_poster

    cartaz_path = Path("documentos/semana-5/cartazes/cartaz_completo.png")
    extracao = read_poster(cartaz_path)
    p = make_planner()

    pedido = PlanRequest(
        mensagem="Só posso sair depois das 18h e tenho R$ 50. Esse rolê cabe no meu plano?",
        origem="Origem Teste (Semana 5)",
        data=extracao.data or DATA_TESTE,
        participantes=1,
        orcamento_centavos=5000,
        meio_transporte="onibus",
        cartaz=extracao,
    )

    resposta = await p.planejar(pedido)

    assert len(resposta.sugestoes) == 1
    sugestao = resposta.sugestoes[0]
    assert sugestao.sessao_horario == time(19, 0)
    assert sugestao.custo_total_centavos == 4200
    assert sugestao.status_financeiro == "aprovado"
    assert sugestao.custos.saldo_restante_centavos == 800
    assert resposta.conciliacao_cartaz is not None


@pytest.mark.anyio
async def test_planejador_multimodal_recebe_imagem_cartaz_base64_e_aciona_ocr():
    """Critério 9: PlanRequest recebe `imagem_cartaz_base64` diretamente e executa o OCR automaticamente."""
    import base64
    from pathlib import Path

    b64 = base64.b64encode(Path("documentos/semana-5/cartazes/cartaz_completo.png").read_bytes()).decode("ascii")
    p = make_planner()

    pedido = PlanRequest(
        mensagem="Só posso sair depois das 18h e tenho R$ 50. Esse rolê cabe no meu plano?",
        origem="Origem Teste (Semana 5)",
        data=DATA_TESTE,
        participantes=1,
        orcamento_centavos=5000,
        meio_transporte="onibus",
        imagem_cartaz_base64=f"data:image/png;base64,{b64}",
    )

    resposta = await p.planejar(pedido)
    assert resposta.extracao_cartaz is not None
    assert resposta.extracao_cartaz.status == "completa"
    assert resposta.extracao_cartaz.horarios_sessoes == ["16:00", "19:00"]
    assert resposta.extracao_cartaz.preco_ingresso_centavos == 3000
    assert len(resposta.sugestoes) == 1
    assert resposta.sugestoes[0].sessao_horario == time(19, 0)
    assert resposta.sugestoes[0].custo_total_centavos == 4200
    assert resposta.sugestoes[0].custos.saldo_restante_centavos == 800


# =============================================================================
# CRITÉRIO 10: Horário cortado (CTZ-07), Local ausente (CTZ-08) e lote dos 10 cartazes
# =============================================================================

@pytest.mark.anyio
async def test_planejador_multimodal_horario_cortado_ctz07():
    """CTZ-07: Horário cortado com restrição de horário pede confirmação e não inventa sessão."""
    import base64
    from pathlib import Path

    b64 = base64.b64encode(Path("documentos/semana-5/cartazes/cartaz_07_horario_cortado.png").read_bytes()).decode("ascii")
    p = make_planner()

    # Com restrição de horário -> bloqueia confirmação de disponibilidade
    pedido_restrito = PlanRequest(
        mensagem="Só posso sair depois das 18h e tenho R$ 60. Esse rolê cabe no meu plano?",
        origem="Origem Teste (Semana 5)",
        data=DATA_TESTE,
        participantes=1,
        orcamento_centavos=6000,
        meio_transporte="onibus",
        imagem_cartaz_base64=f"data:image/png;base64,{b64}",
    )
    resp_restrita = await p.planejar(pedido_restrito)
    assert resp_restrita.extracao_cartaz is not None
    assert resp_restrita.extracao_cartaz.status == "incompleta"
    assert resp_restrita.sugestoes == []
    assert resp_restrita.conciliacao_cartaz is not None
    assert "horario" in resp_restrita.conciliacao_cartaz.campos_para_confirmar
    assert all("()" not in a for a in resp_restrita.avisos)
    assert any("horário" in a.lower() or "horarios" in a.lower() for a in resp_restrita.avisos)

    # Sem restrição de horário -> permite estimativa preliminar financeira avisando do horário ausente
    pedido_aberto = PlanRequest(
        mensagem="Esse evento cabe no meu orçamento de R$ 60?",
        origem="Origem Teste (Semana 5)",
        data=DATA_TESTE,
        participantes=1,
        orcamento_centavos=6000,
        meio_transporte="onibus",
        imagem_cartaz_base64=f"data:image/png;base64,{b64}",
    )
    resp_aberta = await p.planejar(pedido_aberto)
    assert len(resp_aberta.sugestoes) == 1
    assert resp_aberta.sugestoes[0].sessao_horario is None
    assert any("horários das sessões ausentes ou cortados" in a.lower() for a in resp_aberta.avisos)


@pytest.mark.anyio
async def test_planejador_multimodal_local_ausente_ctz08():
    """CTZ-08: Local ausente no cartaz e catálogo não assume destino nem estima transporte fictício."""
    import base64
    from pathlib import Path

    b64 = base64.b64encode(Path("documentos/semana-5/cartazes/cartaz_08_local_ausente.png").read_bytes()).decode("ascii")
    p = make_planner()

    pedido = PlanRequest(
        mensagem="Tenho R$ 60 e saio da Asa Sul.",
        origem="Asa Sul",
        data=DATA_TESTE,
        participantes=1,
        orcamento_centavos=6000,
        meio_transporte="onibus",
        imagem_cartaz_base64=f"data:image/png;base64,{b64}",
    )
    resposta = await p.planejar(pedido)
    assert len(resposta.sugestoes) == 1
    sug = resposta.sugestoes[0]
    assert sug.transporte is None
    assert sug.status_financeiro == "dados_insuficientes"
    assert sug.regiao_administrativa == "Não informada"
    assert sug.preco_entrada_centavos == 3500
    assert any("Local do evento não identificado" in a for a in resposta.avisos)


@pytest.mark.anyio
async def test_planejador_multimodal_todos_10_cartazes_duda():
    """Executa fluxo multimodal completo contra todos os 10 cartazes reais de documentos/semana-5/cartazes/."""
    import base64
    from pathlib import Path

    p = make_planner()
    cartazes = sorted(Path("documentos/semana-5/cartazes").glob("*.png"))
    assert len(cartazes) == 10

    for path in cartazes:
        b64 = base64.b64encode(path.read_bytes()).decode("ascii")
        pedido = PlanRequest(
            mensagem="Só posso sair depois das 18h e tenho R$ 60.",
            origem="Origem Teste (Semana 5)",
            data=DATA_TESTE,
            participantes=1,
            orcamento_centavos=6000,
            meio_transporte="onibus",
            imagem_cartaz_base64=f"data:image/png;base64,{b64}",
        )
        resp = await p.planejar(pedido)
        assert resp.extracao_cartaz is not None, path.name
        if path.name in ("cartaz_preco_cortado.png", "cartaz_07_horario_cortado.png", "cartaz_10_ilegivel_borrado.png"):
            assert resp.sugestoes == [], f"{path.name} deveria bloquear sugestão incompleta"
        elif path.name in ("cartaz_04_gratuito_taguatinga.png", "cartaz_06_exposicao_museu.png"):
            assert resp.sugestoes == [], f"{path.name} tem apenas sessões antes das 18h"
            assert any("Nenhuma sessão do cartaz é compatível" in aviso for aviso in resp.avisos)
        else:
            assert len(resp.sugestoes) == 1, f"{path.name} deveria gerar 1 sugestão"
            if path.name == "cartaz_08_local_ausente.png":
                assert resp.sugestoes[0].status_financeiro == "dados_insuficientes"
            else:
                assert resp.sugestoes[0].status_financeiro == "aprovado"


@pytest.mark.anyio
async def test_planejador_multimodal_concilia_cinema_catalogo():
    """Planejador reconhece e concilia cartaz de cinema com sessoes_cinema no catálogo unificado."""
    from unittest.mock import patch
    from backend.contracts import CinemaTour

    sessao_cinema = CinemaTour(
        codigo="CIN-teste-1",
        nome="Ainda Estou Aqui — Cine Brasília",
        descricao="Drama nacional em cartaz",
        categoria="entretenimento",
        regiao_administrativa="Plano Piloto",
        endereco="EQS 106/107, Asa Sul",
        cinema_nome="Cine Brasília",
        horarios=f"{DATA_TESTE.strftime('%d/%m/%Y')} às 19:00",
        preco_minimo=Decimal("30.00"),
        preco_maximo=Decimal("30.00"),
        fonte_url="https://www.ingresso.com/cinemas",
        verificado_em=HOJE,
        publicado=True,
        sessao_data=DATA_TESTE,
        sessao_horario=time(19, 0),
    )

    p = make_planner()
    cartaz = DadosCartaz(
        nome_evento="Ainda Estou Aqui",
        data=DATA_TESTE,
        local="Cine Brasília",
        sessoes=["16:00", "19:00"],
        preco_ingresso="30.00",
    )
    pedido = PlanRequest(
        mensagem="Só posso sair depois das 18h e tenho R$ 50.",
        origem="Origem Teste (Semana 5)",
        data=DATA_TESTE,
        participantes=1,
        orcamento_centavos=5000,
        meio_transporte="onibus",
        cartaz=cartaz,
    )

    with (
        patch("backend.agents.planner.orchestrator.load_events", return_value=[]),
        patch("backend.agents.planner.orchestrator.load_reconciliation_catalog", return_value=[sessao_cinema]),
    ):
        resp = await p.planejar(pedido)

    assert resp.conciliacao_cartaz is not None
    assert resp.conciliacao_cartaz.status == StatusConciliacao.CONFIRMADO
    assert len(resp.sugestoes) == 1
    assert resp.sugestoes[0].sessao_horario == time(19, 0)
    assert resp.sugestoes[0].custo_total_centavos == 4200
    assert resp.sugestoes[0].origem_preco == "catalogo"




@pytest.mark.anyio
async def test_planejador_multimodal_cartaz_conciliado_leva_coordenadas_ao_transporte():
    """Issue #99: no cartaz enviado em JSON, o Transporte recebe o ponto do teatro, não a RA."""
    from unittest.mock import patch
    from backend.contracts import EventTour

    catalogo_mock = [EventTour(
        id_evento="teatro-sesc-garagem", codigo="teatro-sesc-garagem", nome="Peça no Teatro Sesc Garagem",
        descricao="Apresentação teatral", categoria="cultura", regiao_administrativa="Plano Piloto",
        endereco="SEPS 713/913, Lote E", local_nome="Teatro Sesc Garagem",
        preco_minimo=Decimal("20.00"), preco_maximo=Decimal("20.00"), hora_inicio=time(20, 0),
        data_inicio=DATA_TESTE, data_fim=DATA_TESTE, fonte_url="https://exemplo.invalid/teatro",
        verificado_em=HOJE, publicado=True, latitude=-15.8211, longitude=-47.9178,
    )]
    candidatos = []

    async def transporte(pedido, candidato):
        candidatos.append(candidato)
        return TransportEstimate(meio="onibus", tempo_estimado_min=30, trechos=[TransportLeg(
            sentido="ida_e_volta", valor_centavos=1200, incidencia="grupo", tipo_valor="estimado",
            fonte="Teste.")])

    pedido = PlanRequest(
        mensagem="Consigo ir?", origem="Taguatinga", data=DATA_TESTE, participantes=1,
        orcamento_centavos=8000, meio_transporte="onibus",
        cartaz=DadosCartaz(nome_evento="Peça no Teatro Sesc Garagem", data=DATA_TESTE,
                           local="Teatro Sesc Garagem", sessoes=["20:00"], preco_ingresso="20.00"),
    )
    with patch("backend.agents.planner.orchestrator.load_events", return_value=catalogo_mock):
        resposta = await make_planner({"transporte": transporte}).planejar(pedido)

    assert resposta.conciliacao_cartaz.status == StatusConciliacao.CONFIRMADO
    assert candidatos and all((c.latitude, c.longitude) == (-15.8211, -47.9178) for c in candidatos)


@pytest.mark.anyio
async def test_planejador_multimodal_coordenadas_bastam_sem_ra_nem_local_no_cartaz():
    """Revisão do PR #123 (P2): sem RA no catálogo e sem local no cartaz, as coordenadas do evento
    conciliado bastam para calcular o transporte, sem pedir endereço."""
    from unittest.mock import patch
    from backend.contracts import EventTour

    catalogo_mock = [EventTour(
        id_evento="teatro-sem-ra", codigo="teatro-sem-ra", nome="Peça no Teatro Sesc Garagem",
        descricao="Apresentação teatral", categoria="cultura", regiao_administrativa="Não informada",
        preco_minimo=Decimal("20.00"), preco_maximo=Decimal("20.00"), hora_inicio=time(20, 0),
        data_inicio=DATA_TESTE, data_fim=DATA_TESTE, fonte_url="https://exemplo.invalid/teatro",
        verificado_em=HOJE, publicado=True, latitude=-15.8211, longitude=-47.9178,
    )]
    candidatos = []

    async def transporte(pedido, candidato):
        candidatos.append(candidato)
        return TransportEstimate(meio="onibus", tempo_estimado_min=30, trechos=[TransportLeg(
            sentido="ida_e_volta", valor_centavos=1200, incidencia="grupo", tipo_valor="estimado",
            fonte="Teste.")])

    pedido = PlanRequest(
        mensagem="Consigo ir?", origem="Taguatinga", data=DATA_TESTE, participantes=1,
        orcamento_centavos=8000, meio_transporte="onibus",
        cartaz=DadosCartaz(nome_evento="Peça no Teatro Sesc Garagem", data=DATA_TESTE,
                           sessoes=["20:00"], preco_ingresso="20.00"),
    )
    with patch("backend.agents.planner.orchestrator.load_events", return_value=catalogo_mock):
        resposta = await make_planner({"transporte": transporte}).planejar(pedido)

    assert resposta.conciliacao_cartaz.status == StatusConciliacao.CONFIRMADO
    assert candidatos and (candidatos[0].latitude, candidatos[0].longitude) == (-15.8211, -47.9178)
    assert candidatos[0].regiao_administrativa == "Não informada"
    sugestao, = resposta.sugestoes
    assert sugestao.transporte is not None and sugestao.status_financeiro == "aprovado"
