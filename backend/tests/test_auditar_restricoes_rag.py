from datetime import date
from decimal import Decimal

from backend.experiments.auditar_fidelidade_rag import REPORT, load_claims
from backend.experiments.auditar_restricoes_rag import date_verdict, evaluate, money_range, price_verdict, requested_dates


def test_preco_inicial_compativel_nao_confirma_teto():
    missing = (None, None)
    assert price_verdict(Decimal("50"), money_range("50+"), missing, "opcao") == "indeterminado"
    assert price_verdict(Decimal("50"), money_range("50,01+"), missing, "opcao") == "fora_do_teto"
    assert price_verdict(Decimal(0), money_range("0"), money_range("50"), "opcao") == "fora_do_teto"


def test_calendario_usa_data_da_coleta_e_semana_de_segunda_a_domingo():
    anchor = date(2026, 12, 8)
    days = requested_dates("Quais eventos ocorrem esta semana?", anchor)
    assert days[0] == date(2026, 12, 7)
    assert days[-1] == date(2026, 12, 13)
    assert date_verdict(days, "2026-12-13") == "compativel_so_no_texto"
    assert date_verdict(days, "2026-12-14") == "fora_da_janela"
    assert requested_dates("Tem sessões hoje?", anchor) == [anchor]


def test_evidencias_arquivadas_revelam_conflitos_de_preco_e_horario():
    data = evaluate(REPORT / "recomendacoes-restricoes.tsv")
    rows = {(r["semana"], r["pergunta"], r["modelo"], r["modo"]): r for r in data["respostas"]}
    deepseek = rows["3", "FIN-08", "D", "rag"]["opcoes"]
    assert deepseek[0]["outros_passeios_recuperados_na_categoria_dentro_do_teto"] == ["PSS-008"]
    assert deepseek[1]["orcamento"] == "exclusao_incorreta"
    assert deepseek[2]["orcamento"] == "exclusao_correta"
    assert rows["3", "FIN-08", "Q", "rag"]["opcoes"][0]["preco_declarado_divergente"]
    baseline = rows["3", "FIN-08", "Q", "sem_rag"]["opcoes"]
    assert sum(r["orcamento"] == "fora_do_teto" for r in baseline) == 2
    assert all(r["orcamento"] == "indeterminado" for r in rows["7", "EV-04", "D", "rag"]["opcoes"])
    for case in ("EV-01", "CN-01", "CN-02"):
        dated = rows["7", case, "D", "rag"]["opcoes"]
        assert all(r["calendario"] == "compativel_no_snapshot" and r["hora_confere_no_snapshot"] for r in dated)
    assert rows["7", "S3-03", "Q", "rag"]["cobertura"] == "sem_resposta"
    assert data["horario_recorrente"]["dias_divergentes"] == [0, 5, 6]


def test_afirmacoes_usam_trechos_presentes_no_prompt_arquivado():
    claims = load_claims(REPORT / "afirmacoes-fidelidade.tsv")
    assert len(claims) == 125
    assert sum(c.trecho is None for c in claims) == 3
    price = next(c for c in claims if c.modelo == "Q" and c.pergunta == "FIN-08")
    assert "R$ 15,00" in price.afirmacao
    assert "R$ 0,00" in price.trecho
