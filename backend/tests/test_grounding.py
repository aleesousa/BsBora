"""Regressões de identidade, contaminação entre locais e campos desconhecidos."""

import pytest

from backend.contracts import Tour
from backend.grounding import factual_answer, select_places


def place(code="PSS-011", name="Museu Nacional da República", **fields):
    return Tour.model_validate({
        "codigo": code, "nome": name, "descricao": "Museu de arte.",
        "categoria": "cultura", "regiao_administrativa": "Plano Piloto",
        "endereco": "Setor Cultural Sul", "preco_minimo": 0, "preco_maximo": 0,
        "fonte_url": "https://exemplo.gov.br/museu", "verificado_em": "2026-11-03",
        "publicado": True, **fields,
    })


@pytest.mark.parametrize("question,name", [
    ("Qual o preço do MAB?", "MAB Museu de Arte de Brasília"),
    ("Qual o horário da Água Mineral?", "Parque Nacional de Brasília (Água Mineral)"),
    ("Onde fica o CCBB?", "Centro Cultural Banco do Brasil Brasília"),
    ("Qual o horário da Catedral de Brasília?", "Catedral Metropolitana de Brasília"),
    ("Qual o horário da FEIRA DO GUARÁ?", "Feira do Guará"),
])
def test_seleciona_nome_sigla_ou_alias_mesmo_fora_do_primeiro_hit(question, name):
    tours = [place(), place("PSS-OUTRO", name)]
    selection = select_places(question, tours)
    assert selection.status == "named"
    assert selection.codes == ["PSS-OUTRO"]


@pytest.mark.parametrize("question", [
    "Quero opções culturais gratuitas no Plano Piloto",
    "Qual o horário do Museu do Amanhã em Brasília?",
    "Qual o horário do Museu Nacional do Amanhã?",
    "Qual o horário da Catedral Santa de Brasília?",
    "Em Brasília, qual o horário da Catedral?",
    "Quero locais parecidos com o Museu Nacional da República",
    "Qual o horário de Mabana?",
])
def test_nao_confunde_similaridade_com_identidade_ou_restringe_recomendacoes(question):
    tours = [place(), place("PSS-017", "MAB Museu de Arte de Brasília"),
             place("PSS-002", "Catedral Metropolitana de Brasília")]
    selection = select_places(question, tours)
    assert selection.status == "retrieval"
    assert selection.tours == tours
    assert factual_answer(question, selection) is None


def test_dois_locais_nomeados_preservam_seus_campos_separados():
    tours = [place(), place("PSS-016", "Cine Brasília", preco_minimo=20, preco_maximo=20),
             place("PSS-008", "Jardim Botânico de Brasília", preco_minimo=5, preco_maximo=5)]
    question = "Quanto custa a entrada no Museu Nacional da República e no Cine Brasília?"
    selection = select_places(question, tours)
    assert selection.codes == ["PSS-011", "PSS-016"]
    answer = factual_answer(question, selection)
    assert "Museu Nacional da República\nEntrada gratuita" in answer
    assert "Cine Brasília\nEntrada cadastrada por pessoa: R$ 20,00" in answer
    assert "5,00" not in answer


def test_nome_ambiguo_pede_identificacao_em_vez_de_escolher_por_ranking():
    tours = [place("A", "Museu Nacional (Arte)"), place("B", "Museu Nacional (História)")]
    question = "Qual o horário do Museu Nacional?"
    selection = select_places(question, tours)
    assert selection.status == "ambiguous"
    assert "Qual deles" in factual_answer(question, selection)
    # Um nome completo resolve a ambiguidade.
    assert select_places("Horário do Museu Nacional (Arte)", tours).codes == ["A"]


def test_filiais_com_mesmo_nome_e_enderecos_distintos_sao_ambiguas():
    tours = [place("A", endereco="Rua A"), place("B", endereco="Rua B")]
    assert select_places("Preço do Museu Nacional da República", tours).status == "ambiguous"


def test_duracao_ausente_nao_usa_duracao_de_outro_museu():
    tours = [place(), place("OUTRO", "Museu de Valores", duracao_estimada_minutos=60)]
    question = "Qual a duração da visita ao Museu Nacional da República?"
    answer = factual_answer(question, select_places(question, tours))
    assert "não está informada" in answer
    assert "60" not in answer


@pytest.mark.parametrize("field,value,question,expected", [
    ("horarios", "Qua a dom, 08:00 às 18:00", "Em quais dias da semana o Museu Nacional da República funciona?", "Qua a dom, 08:00 às 18:00"),
    ("endereco", "Rua do Museu, 10", "Onde fica o Museu Nacional da República?", "Rua do Museu, 10"),
    ("acessibilidade", "Rampas e elevadores", "Qual a acessibilidade do Museu Nacional da República?", "Rampas e elevadores"),
    ("adequado_criancas", None, "O Museu Nacional da República é adequado para crianças?", "não está confirmada"),
    ("adequado_criancas", False, "O Museu Nacional da República é adequado para crianças?", "não é adequado"),
    ("adequado_criancas", True, "O Museu Nacional da República é adequado para crianças?", "confirma a adequação"),
])
def test_campos_confirmados_e_desconhecidos_permanecem_fieis(field, value, question, expected):
    tour = place(**{field: value})
    answer = factual_answer(question, select_places(question, [tour]))
    assert expected in answer
    assert tour.fonte_url in answer


def test_preco_parcial_nao_confirma_gratuidade_e_maximo_ausente_nao_e_zero():
    tour = place(preco_maximo=None)
    question = "O Museu Nacional da República é gratuito?"
    answer = factual_answer(question, select_places(question, [tour]))
    assert "não está confirmado" in answer
    assert "Entrada gratuita" not in answer
    question = "Qual o preço máximo do Museu Nacional da República?"
    assert "não está informado" in factual_answer(question, select_places(question, [tour]))


def test_faixa_de_precos_inconsistente_nao_e_publicada_como_valida():
    tour = place(preco_minimo=20, preco_maximo=10)
    question = "Quanto custa o ingresso do Museu Nacional da República?"
    assert "inconsistentes" in factual_answer(question, select_places(question, [tour]))


@pytest.mark.parametrize("question", [
    "Qual o preço médio do prato de almoço no Museu Nacional da República?",
    "O Museu Nacional da República tem intérprete de Libras?",
    "Qual o horário da sessão das 20h no Museu Nacional da República?",
    "Recomende um roteiro gratuito no Museu Nacional da República",
])
def test_nao_substitui_pedidos_fora_do_escopo_por_dados_de_entrada_ou_funcionamento(question):
    assert factual_answer(question, select_places(question, [place()])) is None
