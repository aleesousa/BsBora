"""Regressões F-01 a F-05, sem catálogo, LLM ou serviços de transporte externos."""

from dataclasses import replace
from datetime import time, timedelta
import importlib

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from backend.agents.contracts import EventsResponse, FinancialCost
from backend.agents.financial import FinancialAgent
from backend.agents.planner import AgentGateway, Planner, PlannerLLM, PlannerSettings, SessionStore
from backend.agents.planner.financial_proposals import proposta_financeira, versao_proposta
from backend.agents.planner.llm import LLMError, SugestoesLLM
from backend.agents.planner.mocks import CANDIDATOS_MOCK
from backend.agents.planner.schemas import DetailRequest, JustificationRequest, PlanRequest, TransportEstimate
from backend.agents.planner.server import create_app
from backend.contracts import today_local
from backend.errors import AssistantError

SETTINGS = PlannerSettings(agents_mode="mock", llm_mode="fake", max_candidates=3)
PEDIDO = dict(mensagem="Quero visitar o parque", origem="Taguatinga", data="2026-11-22",
              participantes=2, orcamento_centavos=5000)


def candidato(codigo="opcao", minimo=0, maximo=0, **campos):
    return CANDIDATOS_MOCK[0].model_copy(update={
        "codigo": codigo, "preco_minimo_centavos": minimo, "preco_maximo_centavos": maximo, **campos,
    })


def pedido(**campos):
    return PlanRequest.model_validate({**PEDIDO, **campos})


def controlado(candidatos, transporte=None, settings=SETTINGS):
    consultas, viagens = [], []

    async def eventos(filtros):
        consultas.append(filtros)
        filtrados = [c for c in candidatos if c.codigo not in filtros.exclude_codigos]
        return EventsResponse(total_encontrados=len(filtrados), candidatos=filtrados,
                              filtros_aplicados=filtros, execution_id=filtros.execution_id)

    async def estimar(p, c):
        viagens.append((p.model_copy(deep=True), c.codigo))
        return (transporte(p, c) if transporte else TransportEstimate(meio=p.meio_transporte,
                custo_trecho_centavos=100, tempo_estimado_min=20))

    async def sem_clima(p):
        return None

    gateway = AgentGateway(settings, overrides={"eventos": eventos, "transporte": estimar, "clima": sem_clima})
    return Planner(gateway, PlannerLLM(settings), SessionStore()), consultas, viagens


@pytest.mark.parametrize("minimo,maximo,valor,status", [
    (1000, 10000, 10000, "revisao_necessaria"),
    (1000, None, None, "dados_insuficientes"),
    (0, None, None, "dados_insuficientes"),
    (None, None, None, "dados_insuficientes"),
    (None, 1000, 1000, "aprovado"),
    (1000, 500, None, "dados_insuficientes"),
    (0, 0, 0, "aprovado"),
])
def test_preco_nao_usa_minimo_ou_gratuidade_sem_confirmacao(minimo, maximo, valor, status):
    proposta = proposta_financeira(pedido(participantes=1, orcamento_centavos=2000, criancas=True),
                                   candidato(minimo=minimo, maximo=maximo),
                                   TransportEstimate(meio="onibus", custo_trecho_centavos=0))
    entrada = proposta.custos[0]
    assert entrada.valor_centavos == valor
    assert FinancialAgent().evaluate(proposta).status == status


@pytest.mark.parametrize("confirmado,esperado", [(False, 10000), (True, 1000)])
def test_tarifa_especifica_exige_confirmacao_para_o_perfil(confirmado, esperado):
    c = candidato(minimo=1000, maximo=10000, preco_aplicavel_centavos=1000,
                  preco_aplicavel_confirmado=confirmado, regras_preco="Meia entrada sujeita a comprovação")
    proposta = proposta_financeira(pedido(criancas=True), c, None)
    assert proposta.custos[0].valor_centavos == esperado
    assert proposta.custos[0].tipo_valor == ("confirmado" if confirmado else "limite_conservador")


@pytest.mark.parametrize("mensagem,prevista", [
    ("Passeio com almoço", True), ("Quero almoçar", True),
    ("Passeio sem alimentação", False), ("Não quero incluir almoço", False),
    ("Sem carro e com almoço", True), ("Não quero museu, quero almoçar", True),
    ("Sem almoço, mas com jantar", True), ("Somente visitar o parque", False),
    ("Passeio com pausa para café", True),
])
def test_alimentacao_prevista_sem_valor_nao_e_omitida(mensagem, prevista):
    proposta = proposta_financeira(pedido(mensagem=mensagem), candidato(),
                                   TransportEstimate(meio="onibus", custo_trecho_centavos=100))
    result = FinancialAgent().evaluate(proposta)
    assert result.total_conhecido_centavos == 200
    assert result.status == ("dados_insuficientes" if prevista else "aprovado")
    assert result.total_centavos == (None if prevista else 200)
    assert result.totais_por_categoria_centavos["alimentacao"] == (None if prevista else 0)


def test_alimentacao_e_extras_informados_nao_sao_duplicados():
    p = pedido(mensagem="Passeio com almoço, estacionamento e aluguel de bicicleta", gastos_adicionais=[
        {"descricao": "Almoço", "categoria": "alimentacao", "valor_centavos": 1000, "incidencia": "por_pessoa"},
        {"descricao": "Estacionamento", "categoria": "outros", "valor_centavos": 500, "incidencia": "grupo"},
        {"descricao": "Aluguel de bicicleta", "categoria": "outros", "valor_centavos": 300, "incidencia": "grupo"},
    ])
    proposta = proposta_financeira(p, candidato(), TransportEstimate(meio="carro", custo_trecho_centavos=100))
    result = FinancialAgent().evaluate(proposta)
    assert result.status == "aprovado"
    assert result.total_centavos == 3000
    assert len(proposta.custos) == 6
    assert len(p.gastos_adicionais) == 3


def test_alimentacao_gratuita_so_e_zero_quando_declarada():
    proposta = proposta_financeira(pedido(alimentacao_prevista=True, gastos_adicionais=[
        {"descricao": "Refeição fornecida sem cobrança", "categoria": "alimentacao",
         "valor_centavos": 0, "incidencia": "grupo", "tipo_valor": "confirmado"},
    ]), candidato(), TransportEstimate(meio="onibus", custo_trecho_centavos=100))
    result = FinancialAgent().evaluate(proposta)
    assert result.status == "aprovado"
    assert result.totais_por_categoria_centavos["alimentacao"] == 0
    assert result.total_centavos == 200


def test_almoco_informado_nao_cobre_jantar_ainda_desconhecido():
    proposta = proposta_financeira(pedido(mensagem="Passeio com almoço e jantar", gastos_adicionais=[
        {"descricao": "Almoço", "categoria": "alimentacao", "valor_centavos": 1000, "incidencia": "por_pessoa"},
    ]), candidato(), TransportEstimate(meio="onibus", custo_trecho_centavos=100))
    result = FinancialAgent().evaluate(proposta)
    assert result.status == "dados_insuficientes"
    assert result.total_conhecido_centavos == 2200
    assert result.total_centavos is None
    assert result.custos_discriminados[-1].descricao == "Jantar"


def test_total_de_alimentacao_explicitamente_declarado_cobre_refeicoes_do_pedido():
    proposta = proposta_financeira(pedido(mensagem="Passeio com almoço e jantar", gastos_adicionais=[
        {"descricao": "Alimentação total", "categoria": "alimentacao", "valor_centavos": 3000, "incidencia": "grupo"},
    ]), candidato(), TransportEstimate(meio="onibus", custo_trecho_centavos=100))
    result = FinancialAgent().evaluate(proposta)
    assert result.status == "aprovado"
    assert result.total_centavos == 3200


@pytest.mark.parametrize("sentidos,esperado,status", [
    ([{"sentido": "ida", "valor_centavos": 2000}, {"sentido": "volta", "valor_centavos": 3000}], 5000, "aprovado"),
    ([{"sentido": "ida_e_volta", "valor_centavos": 5000}], 5000, "aprovado"),
    ([{"sentido": "ida", "valor_centavos": 2000}], 2000, "dados_insuficientes"),
    ([], 0, "dados_insuficientes"),
])
def test_transporte_de_varios_veiculos_e_dois_trechos_sem_duplicacao(sentidos, esperado, status):
    t = TransportEstimate(meio="carro", custo_trecho_centavos=99999, trechos=sentidos)
    proposta = proposta_financeira(pedido(participantes=6, orcamento_centavos=5000), candidato(), t)
    result = FinancialAgent().evaluate(proposta)
    assert result.status == status
    assert result.total_conhecido_centavos == esperado
    if status == "aprovado":
        assert result.saldo_restante_centavos == 0


def test_incidencias_por_pessoa_e_grupo_no_mesmo_transporte():
    t = TransportEstimate(meio="onibus", trechos=[
        {"sentido": "ida", "valor_centavos": 550, "incidencia": "por_pessoa"},
        {"sentido": "volta", "valor_centavos": 1000, "incidencia": "grupo"},
    ])
    result = FinancialAgent().evaluate(proposta_financeira(pedido(participantes=6), candidato(), t))
    assert result.total_centavos == 4300


@pytest.mark.parametrize("trechos", [
    [{"sentido": "ida"}, {"sentido": "ida"}],
    [{"sentido": "ida_e_volta"}, {"sentido": "volta"}],
])
def test_contrato_recusa_trechos_duplicados(trechos):
    with pytest.raises(ValidationError):
        TransportEstimate(meio="onibus", trechos=trechos)


@pytest.mark.anyio
async def test_llm_nao_escolhe_codigo_real_mas_reprovado():
    p, _, _ = controlado([candidato("caro", 1000, 10000), candidato("viavel")])

    async def escolher(tarefa, dados, formato):
        assert [c["codigo"] for c in dados["candidatos"]] == ["viavel"]
        return SugestoesLLM(sugestoes=[{"codigo": "caro", "motivo": "É barato"}]), "fake"

    p.llm.gerar = escolher
    plano = await p.planejar(pedido())
    assert [s.codigo for s in plano.sugestoes] == ["viavel"]
    assert plano.sugestoes[0].custos.status == "aprovado"


@pytest.mark.anyio
@pytest.mark.parametrize("viaveis", [0, 1, 2])
async def test_nao_completa_tres_opcoes_com_propostas_inviaveis(viaveis):
    candidatos = [candidato(str(i), 0, 0 if i < viaveis else 10000) for i in range(3)]
    p, _, _ = controlado(candidatos)
    plano = await p.planejar(pedido())
    assert len(plano.sugestoes) == viaveis
    assert all(s.status_financeiro == "aprovado" for s in plano.sugestoes)


@pytest.mark.anyio
async def test_revisao_busca_substituta_recalcula_transporte_e_preserva_teto_e_grupo():
    candidatos = [candidato(f"caro{i}", 100, 10000) for i in range(3)] + [candidato("alternativa", 100, 100)]
    p, consultas, viagens = controlado(candidatos)
    plano = await p.planejar(pedido())
    assert [s.codigo for s in plano.sugestoes] == ["alternativa"]
    assert plano.sugestoes[0].custo_total_centavos == 400
    assert 1 <= plano.revisoes_realizadas <= 2
    assert set(consultas[1].exclude_codigos) == {f"caro{i}" for i in range(3)}
    assert all(f.preco_maximo == 50 for f in consultas)
    assert all(p.participantes == 2 and p.orcamento_centavos == 5000 for p, _ in viagens)
    assert [codigo for _, codigo in viagens].count("alternativa") == 1
    avaliacoes = {a.codigo: a for a in plano.avaliacoes_financeiras}
    assert avaliacoes["caro0"].resultado.total_centavos == 20200
    assert avaliacoes["alternativa"].resultado.total_centavos == 400
    assert avaliacoes["alternativa"].tentativa == 1
    assert len({a.execution_id for a in avaliacoes.values()}) == 1
    assert len({a.versao_proposta for a in avaliacoes.values()}) == 4


@pytest.mark.anyio
@pytest.mark.parametrize("orcamento,status,saldo,justificativas", [
    (5000, "aprovado", 800, {"alternativa": "Combina com a visita ao parque."}),
    (3000, "revisao_necessaria", -1200, {}),
])
async def test_resposta_rapida_reusa_rota_preserva_os_custos_e_adia_o_ollama(
        orcamento, status, saldo, justificativas, monkeypatch):
    candidatos = [candidato(f"caro{i}", 3000, 3000) for i in range(3)] + [candidato("alternativa", 2000, 2000)]
    p, consultas, viagens = controlado(candidatos, settings=replace(SETTINGS, llm_mode="ollama"))
    chamadas = []

    async def consultar(instrucoes, dados, formato, *, agente, tarefa, num_predict):
        chamadas.append(tarefa)
        assert [c["codigo"] for c in dados["candidatos"]] == ["alternativa"]
        return formato.model_validate({"sugestoes": [
            {"codigo": "caro0", "motivo": "Opção fora do orçamento."},
            {"codigo": "alternativa", "motivo": "Combina com a visita ao parque."},
        ]})

    monkeypatch.setattr(p.llm.provedor, "consultar", consultar)
    plano = await p.planejar(pedido(orcamento_centavos=orcamento), resposta_rapida=True)
    assert plano.llm == "deterministico"
    assert not chamadas
    assert len(viagens) == 1
    assert len(consultas) >= 2
    assert plano.justificativas_pendentes == bool(justificativas)
    assert [s.codigo for s in plano.sugestoes] == list(justificativas)
    resultado = next(a.resultado for a in plano.avaliacoes_financeiras if a.codigo == "alternativa")
    assert resultado.totais_por_categoria_centavos["entradas"] == 4000
    assert resultado.totais_por_categoria_centavos["transporte"] == 200
    assert resultado.total_centavos == 4200
    assert resultado.saldo_restante_centavos == saldo
    assert resultado.status == status
    assert resultado.excedente_orcamento_centavos == max(0, -saldo)

    ids = JustificationRequest(session_id=plano.session_id, execution_id=plano.execution_id)
    assert (await p.justificar(ids)).motivos == justificativas
    assert chamadas == (["justificar"] if justificativas else [])
    with pytest.raises(AssistantError, match="expirado"):
        await p.justificar(ids.model_copy(update={"execution_id": "outro"}))
    await p.planejar(pedido(orcamento_centavos=orcamento), resposta_rapida=True)
    assert len(viagens) == 2


@pytest.mark.anyio
async def test_reuso_separa_enderecos_sem_regiao_e_nao_persiste_falha():
    c1 = candidato("c1", regiao_administrativa="Não informada", endereco="Endereço A")
    c2 = candidato("c2", regiao_administrativa="Não informada", endereco="Endereço B")
    falhas = 0

    def estimar(pedido, c):
        nonlocal falhas
        if c == c1 and falhas == 0:
            falhas += 1
            raise RuntimeError("Falha transitória")
        return TransportEstimate(meio=pedido.meio_transporte, custo_trecho_centavos=100)

    p, _, viagens = controlado([c1, c2], transporte=estimar)
    cache = {}
    inicial, _ = await p._estimar_transportes(pedido(), [c1, c2, c1], cache)
    assert inicial[0] is inicial[2] is None
    assert inicial[1] is not None
    reavaliado, _ = await p._estimar_transportes(pedido(), [c1, c2], cache)
    assert all(t is not None for t in reavaliado)
    assert [codigo for _, codigo in viagens] == ["c1", "c2", "c1"]


@pytest.mark.anyio
async def test_entrada_coletiva_nao_multiplica_grupo_nem_e_excluida_por_teto_por_pessoa():
    p, consultas, _ = controlado([candidato("coletivo", 4500, 4500, custo_base_tipo="grupo")])
    plano = await p.planejar(pedido(participantes=6))
    assert consultas[0].preco_maximo == 50
    assert plano.sugestoes[0].custo_total_centavos == 4700
    assert plano.sugestoes[0].custos.custos_discriminados[0].quantidade == 1


@pytest.mark.anyio
async def test_revisao_termina_no_limite_sem_elevar_orcamento():
    p, consultas, _ = controlado([candidato(str(i), 0, 10000) for i in range(12)])
    plano = await p.planejar(pedido())
    assert plano.sugestoes == []
    assert plano.revisoes_realizadas == 2
    assert len(consultas) == 3
    assert len(plano.avaliacoes_financeiras) == 9
    assert all(a.proposta.orcamento_disponivel_centavos == 5000 for a in plano.avaliacoes_financeiras)
    assert any("limite de 2" in aviso for aviso in plano.avisos)


@pytest.mark.anyio
async def test_dados_insuficientes_pedem_complemento_sem_revisao_por_orcamento():
    p, consultas, _ = controlado([candidato()])
    plano = await p.planejar(pedido(mensagem="Passeio com almoço"))
    assert plano.sugestoes == []
    assert len(consultas) == 1
    avaliacao = plano.avaliacoes_financeiras[0]
    assert avaliacao.resultado.status == "dados_insuficientes"
    assert avaliacao.resultado.total_centavos is None
    assert avaliacao.resultado.total_conhecido_centavos == 200
    assert any("subtotal conhecido" in aviso and "não é o total definitivo" in aviso for aviso in plano.avisos)


@pytest.mark.anyio
async def test_falha_financeira_impede_confirmacao():
    p, _, _ = controlado([candidato()])

    async def falhar(proposta):
        raise RuntimeError("indisponível")

    p.gateway.overrides["financeiro"] = falhar
    plano = await p.planejar(pedido())
    assert plano.sugestoes == []
    assert plano.avaliacoes_financeiras[0].resultado is None
    assert any("sem avaliação financeira" in aviso for aviso in plano.avisos)


@pytest.mark.anyio
@pytest.mark.parametrize("novo_custo", [200, 3000])
async def test_detalhamento_reavalia_custo_alterado_e_bloqueia_reprovacao(novo_custo):
    custo = 100
    p, _, _ = controlado([candidato()], transporte=lambda p, c: TransportEstimate(meio="carro", custo_trecho_centavos=custo))
    plano = await p.planejar(pedido())
    assert plano.sugestoes[0].custo_total_centavos == 200
    custo = novo_custo
    if novo_custo == 3000:
        with pytest.raises(AssistantError) as exc:
            await p.detalhar(DetailRequest(session_id=plano.session_id, opcao=1))
        assert exc.value.status == 409
        assert "aprovação financeira" in exc.value.message
    else:
        roteiro = await p.detalhar(DetailRequest(session_id=plano.session_id, opcao=1))
        assert roteiro.custos.total_centavos == 400
        assert roteiro.passeio.versao_proposta != plano.sugestoes[0].versao_proposta
        assert any("atualizados e reavaliados" in aviso for aviso in roteiro.avisos)


@pytest.mark.anyio
@pytest.mark.parametrize("custo_coberto,esperado", [(3000, None), (800, "coberto")])
async def test_plano_b_tem_transporte_e_avaliacao_proprios(custo_coberto, esperado):
    custo_atual = 800
    p, _, viagens = controlado([candidato("parque"), candidato("coberto", ambiente="coberto")],
        transporte=lambda p, c: TransportEstimate(meio=p.meio_transporte, tempo_estimado_min=20,
                                                    custo_trecho_centavos=custo_atual if c.codigo == "coberto" else 100))
    plano = await p.planejar(pedido(data=today_local() + timedelta(days=1)))
    assert next(s for s in plano.sugestoes if s.codigo == "coberto").status_financeiro == "aprovado"
    opcao = next(s.opcao for s in plano.sugestoes if s.codigo == "parque")
    custo_atual = custo_coberto
    roteiro = await p.detalhar(DetailRequest(session_id=plano.session_id, opcao=opcao))
    assert roteiro.custos.total_centavos == 200
    assert roteiro.plano_b_chuva.codigo == esperado
    assert [codigo for _, codigo in viagens].count("coberto") == 2
    if esperado:
        assert roteiro.plano_b_chuva.custos.total_centavos == 1600
        assert roteiro.plano_b_chuva.transporte.custo_trecho_centavos == 800
        assert roteiro.plano_b_chuva.versao_proposta != roteiro.passeio.versao_proposta
    else:
        assert roteiro.plano_b_chuva.custos is None
        assert "Nenhuma alternativa" in roteiro.plano_b_chuva.descricao


def test_http_pedido_ao_ar_livre_busca_alternativa_coberta_preservando_restricoes():
    filtros = pedido(
        mensagem="Quero um passeio ao ar livre à tarde com crianças e rampa, no Plano Piloto",
        data=today_local() + timedelta(days=1), categorias=["natureza", "cultura"], orcamento_centavos=20000,
    )
    with TestClient(create_app(SETTINGS)) as client:
        rota = "/api/agents/planner"
        resposta = client.post(f"{rota}/planejar", json=filtros.model_dump(mode="json"))
        assert resposta.status_code == 200, resposta.text
        plano = resposta.json()
        assert [s["codigo"] for s in plano["sugestoes"]] == ["mock-parque"]
        resposta = client.post(f"{rota}/detalhar", json={"session_id": plano["session_id"], "opcao": 1})
        assert resposta.status_code == 200, resposta.text

    roteiro = resposta.json()
    alternativa = roteiro["plano_b_chuva"]
    assert alternativa["codigo"] == "mock-museu"
    assert alternativa["nome"] in alternativa["descricao"]
    assert "12:00" in alternativa["descricao"]
    assert alternativa["custos"]["status"] == "aprovado"
    avaliacao = next(a for a in roteiro["avaliacoes_financeiras"] if a["codigo"] == alternativa["codigo"])
    assert avaliacao["versao_proposta"] == alternativa["versao_proposta"]
    assert avaliacao["proposta"]["participantes"] == 2
    assert avaliacao["proposta"]["orcamento_disponivel_centavos"] == 20000


@pytest.mark.anyio
@pytest.mark.parametrize("incompatibilidade", [
    "ambiente_misto", "sem_rampa", "criancas", "outra_regiao", "data", "fechado_a_tarde",
    "fechado_no_dia", "fechamento_explicito", "limite_de_entrada", "sem_horarios", "sem_transporte", "sem_tempo",
    "sessao_inalcancavel", "retorno_em_periodo_ocupado",
])
async def test_plano_b_pula_opcao_incompativel(incompatibilidade):
    dia = today_local() + timedelta(days=1)
    alteracoes = {
        "ambiente_misto": {"ambiente": "misto"},
        "sem_rampa": {"acessibilidade": "Sem rampa"},
        "criancas": {"adequado_criancas": False},
        "outra_regiao": {"regiao_administrativa": "Gama"},
        "data": {"tipo": "evento", "data_inicio": dia + timedelta(days=1)},
        "fechado_a_tarde": {"horarios": "09:00-12:00"},
        "fechado_no_dia": {"horarios": "Segunda a sexta, 9h–18h"},
        "fechamento_explicito": {"horarios": "09:00-18:00; domingos fechado"},
        "limite_de_entrada": {"horarios": "09:00-18:00 (entrada até 11h)"},
        "sem_horarios": {"horarios": None},
        "sessao_inalcancavel": {"tipo": "evento", "sessao_data": dia, "sessao_horario": time(13)},
        "retorno_em_periodo_ocupado": {"tipo": "evento", "sessao_data": dia, "sessao_horario": time(17, 30)},
    }
    if incompatibilidade in ("fechado_no_dia", "fechamento_explicito"):
        dia += timedelta(days=(6 - dia.weekday()) % 7)
    ruim = candidato("incompativel", **({"ambiente": "coberto"} | alteracoes.get(incompatibilidade, {})))
    boa = candidato("valida", ambiente="coberto", nome="Museu acessível",
                    horarios="Segunda a sexta, 9h–18h; sábados, domingos e feriados, 12h–18h.",
                    duracao_estimada_minutos=60)

    def transporte(p, c):
        minutos = 20
        if c.codigo == ruim.codigo:
            if incompatibilidade == "sem_transporte":
                return None
            minutos = {"sem_tempo": None, "sessao_inalcancavel": 1500}.get(incompatibilidade, minutos)
        return TransportEstimate(meio=p.meio_transporte, tempo_estimado_min=minutos, custo_trecho_centavos=100)

    p, _, _ = controlado([candidato("parque"), ruim, boa], transporte=transporte)
    ocupados = ["noite"] if incompatibilidade == "retorno_em_periodo_ocupado" else []
    plano = await p.planejar(pedido(data=dia, mensagem="Quero visitar o parque à tarde",
                                    criancas=True, acessibilidade="rampa", regiao="Plano Piloto",
                                    periodos_ocupados=ocupados))
    opcao = next(s.opcao for s in plano.sugestoes if s.codigo == "parque")
    roteiro = await p.detalhar(DetailRequest(session_id=plano.session_id, opcao=opcao))
    assert roteiro.plano_b_chuva.codigo == boa.codigo
    assert boa.nome in roteiro.plano_b_chuva.descricao


@pytest.mark.anyio
@pytest.mark.parametrize("atividade,origem", [("Saída de casa", "fake"), ("Almoço no restaurante", "deterministico")])
async def test_llm_nao_acrescenta_almoco_nao_orcado_nem_substitui_plano_b(atividade, origem):
    p, _, _ = controlado([candidato("parque"), candidato("museu", ambiente="coberto", nome="Museu validado")])
    plano = await p.planejar(pedido(data=today_local() + timedelta(days=1)))

    async def inventar(tarefa, dados, formato):
        etapas = dados["roteiro_referencia"]
        etapas[0]["atividade"] = atividade
        return formato.model_validate({
            "etapas": etapas,
            "plano_b": "Troque por uma opção cara inventada",
        }), "fake"

    p.llm.gerar = inventar
    opcao = next(s.opcao for s in plano.sugestoes if s.codigo == "parque")
    roteiro = await p.detalhar(DetailRequest(session_id=plano.session_id, opcao=opcao))
    assert roteiro.llm == origem
    assert all("almoço" not in e.atividade.casefold() for e in roteiro.etapas)
    assert any("fora da avaliação financeira" in aviso for aviso in roteiro.avisos) == (origem == "deterministico")
    assert roteiro.plano_b_chuva.codigo == "museu"
    assert "Museu validado" in roteiro.plano_b_chuva.descricao and "inventada" not in roteiro.plano_b_chuva.descricao


def test_http_museu_que_fecha_as_18h_nao_recebe_chegada_as_19h():
    filtros = pedido(mensagem="Quero visitar um museu à noite", data=today_local() + timedelta(days=1),
                     categorias=["cultura"], orcamento_centavos=20000)
    with TestClient(create_app(SETTINGS)) as client:
        rota = "/api/agents/planner"
        resposta = client.post(f"{rota}/planejar", json=filtros.model_dump(mode="json"))
        assert resposta.status_code == 200, resposta.text
        plano = resposta.json()
        opcao = next(s["opcao"] for s in plano["sugestoes"] if s["codigo"] == "mock-museu")
        resposta = client.post(f"{rota}/detalhar", json={"session_id": plano["session_id"], "opcao": opcao})
        assert resposta.status_code == 200, resposta.text

    roteiro = resposta.json()
    assert roteiro["llm"] == "deterministico" and roteiro["etapas"] == []
    assert any("Não foi possível confirmar" in aviso and "noite" in aviso for aviso in roteiro["avisos"])
    assert roteiro["custos"]["status"] == "aprovado"


@pytest.mark.anyio
async def test_roteiro_deterministico_respeita_funcionamento_e_periodos_ocupados():
    museu = candidato("museu", horarios="Diariamente, 13h–17h; bilheteria até 13h30", duracao_estimada_minutos=90)
    p, _, _ = controlado([museu])
    plano = await p.planejar(pedido(data=today_local() + timedelta(days=1), mensagem="Quero visitar o museu à tarde",
                                    periodos_ocupados=["manha", "noite"]))
    roteiro = await p.detalhar(DetailRequest(session_id=plano.session_id, opcao=1))

    assert roteiro.llm == "deterministico"
    assert [e.horario for e in roteiro.etapas] == ["12:40", "13:00", "14:30", "14:50"]


@pytest.mark.anyio
@pytest.mark.parametrize("horarios, aviso", [
    (("18:40", "19:00", "20:30", "20:50"), "funcionamento"),
    (("15:45", "16:05", "17:35", "17:55"), "funcionamento"),
    (("15:40", "16:00", "18:01", "18:21"), "funcionamento"),
    (("09:40", "10:00", "11:29", "11:49"), "duração"),
    (("09:41", "10:00", "11:30", "11:50"), "deslocamentos"),
    (("09:40", "10:00", "11:30", "11:49"), "deslocamentos"),
    (("09:40", "10:00", "11:30", "11:50"), None),
    (("15:40", "16:00", "18:00", "18:20"), None),
])
async def test_roteiro_llm_valida_horarios_mesmo_quando_estao_em_ordem(horarios, aviso):
    museu = candidato("museu", horarios="09:00-18:00 (entrada até 16h)", duracao_estimada_minutos=90)
    p, _, _ = controlado([museu])
    plano = await p.planejar(pedido(data=today_local() + timedelta(days=1)))

    async def propor(tarefa, dados, formato):
        etapas = [{**e, "horario": hora} for e, hora in zip(dados["roteiro_referencia"], horarios)]
        return formato.model_validate({"etapas": etapas}), "ollama"

    p.llm.gerar = propor
    roteiro = await p.detalhar(DetailRequest(session_id=plano.session_id, opcao=1))

    if aviso:
        assert roteiro.llm == "deterministico"
        assert [e.horario for e in roteiro.etapas] == ["08:40", "09:00", "10:30", "10:50"]
        assert any(aviso in a and "regra fixa" in a for a in roteiro.avisos)
    else:
        assert roteiro.llm == "ollama"
        assert tuple(e.horario for e in roteiro.etapas) == horarios


@pytest.mark.anyio
@pytest.mark.parametrize("horarios, duracao, deslocamento, pendencia", [
    (None, 90, 20, "funcionamento"),
    ("09:00-18:00; visitação apenas mediante agendamento", 90, 20, "funcionamento"),
    ("09:00-18:00", None, 20, "duração"),
    ("09:00-18:00", 90, None, "deslocamento"),
])
async def test_roteiro_sem_dados_suficientes_informa_pendencia(horarios, duracao, deslocamento, pendencia):
    museu = candidato("museu", horarios=horarios, duracao_estimada_minutos=duracao)
    p, _, _ = controlado([museu], transporte=lambda p, c: TransportEstimate(
        meio=p.meio_transporte, custo_trecho_centavos=100, tempo_estimado_min=deslocamento))
    plano = await p.planejar(pedido(data=today_local() + timedelta(days=1)))

    async def gerar(*args):
        pytest.fail("O planejador chamou a LLM sem dados para montar um roteiro.")

    p.llm.gerar = gerar
    roteiro = await p.detalhar(DetailRequest(session_id=plano.session_id, opcao=1))
    assert roteiro.etapas == []
    assert any("Não foi possível confirmar" in aviso and pendencia in aviso for aviso in roteiro.avisos)


@pytest.mark.anyio
async def test_ollama_indisponivel_preserva_aprovacao_e_avisos_de_estimativa():
    p, _, _ = controlado([candidato()])
    plano = await p.planejar(pedido(data=today_local() + timedelta(days=1)))

    async def falhar(*args):
        raise LLMError("Ollama indisponível")

    p.llm.gerar = falhar
    roteiro = await p.detalhar(DetailRequest(session_id=plano.session_id, opcao=1))
    assert roteiro.custos.status == "aprovado"
    assert roteiro.custos.total_centavos == 200
    assert roteiro.etapas and roteiro.llm == "deterministico"
    assert any("Ollama indisponível" in aviso for aviso in roteiro.avisos)
    assert all(aviso in roteiro.avisos for aviso in plano.avisos)


def test_versao_muda_apos_alterar_qualquer_parte_financeira():
    p, c = pedido(), candidato()
    t = TransportEstimate(meio="carro", custo_trecho_centavos=100)

    def versao(p, c, t):
        return versao_proposta(p, c, t, proposta_financeira(p, c, t))

    original = versao(p, c, t)
    alteracoes = [
        (p.model_copy(update={"participantes": 3}), c, t),
        (p.model_copy(update={"meio_transporte": "uber"}), c, t),
        (p.model_copy(update={"alimentacao_prevista": True}), c, t),
        (p, c.model_copy(update={"preco_maximo_centavos": 1}), t),
        (p, c.model_copy(update={"codigo": "outro"}), t),
        (p, c, t.model_copy(update={"custo_trecho_centavos": 101})),
    ]
    assert all(versao(*args) != original for args in alteracoes)


def test_http_preserva_pendencias_composicao_e_correlacao(monkeypatch):
    router = importlib.import_module("backend.agents.planner.router")

    p, _, _ = controlado([candidato()])
    monkeypatch.setattr(router, "criar_planner", lambda request: p)
    with TestClient(create_app(SETTINGS)) as client:
        response = client.post("/api/agents/planner/planejar", json={**PEDIDO, "alimentacao_prevista": True})
        assert response.status_code == 200
        data = response.json()
        assert data["sugestoes"] == []
        a = data["avaliacoes_financeiras"][0]
        assert a["execution_id"] == data["execution_id"]
        assert a["resultado"]["status"] == "dados_insuficientes"
        assert a["resultado"]["total_centavos"] is None
        assert a["resultado"]["total_conhecido_centavos"] == 200
        assert a["resultado"]["custos_discriminados"][1]["tipo_valor"] == "estimado"
        assert a["resultado"]["dados_faltantes"] == ["custos[3].valor_centavos"]

        response = client.post("/api/agents/planner/planejar", json=PEDIDO)
        assert response.status_code == 200
        plano = response.json()
        roteiro = client.post("/api/agents/planner/detalhar", json={"session_id": plano["session_id"], "opcao": 1})
        assert roteiro.status_code == 200
        detalhe = roteiro.json()
        assert detalhe["custos"] == detalhe["passeio"]["custos"]
        assert detalhe["passeio"]["status_financeiro"] == "aprovado"
        assert detalhe["avaliacoes_financeiras"][0]["codigo"] == detalhe["passeio"]["codigo"]


def test_http_bloqueia_confirmacao_quando_custo_muda_entre_fases(monkeypatch):
    router = importlib.import_module("backend.agents.planner.router")
    custo = 100
    p, _, _ = controlado([candidato()], transporte=lambda p, c: TransportEstimate(meio="carro", custo_trecho_centavos=custo))
    monkeypatch.setattr(router, "criar_planner", lambda request: p)
    with TestClient(create_app(SETTINGS)) as client:
        plano = client.post("/api/agents/planner/planejar", json=PEDIDO).json()
        custo = 3000
        response = client.post("/api/agents/planner/detalhar", json={"session_id": plano["session_id"], "opcao": 1})
    assert response.status_code == 409
    assert "aprovação financeira" in response.json()["detail"]


def test_configuracao_limita_rodadas_de_revisao():
    for invalido in (-1, 3):
        with pytest.raises(ValueError):
            replace(SETTINGS, max_revision_rounds=invalido).validate()


@pytest.mark.parametrize("categoria", ["entradas", "transporte"])
def test_custos_automaticos_nao_podem_ser_duplicados_pelo_pedido(categoria):
    with pytest.raises(ValidationError):
        pedido(gastos_adicionais=[FinancialCost(descricao="Duplicado", categoria=categoria)])
