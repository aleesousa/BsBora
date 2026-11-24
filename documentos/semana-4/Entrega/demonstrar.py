"""Demonstração reproduzível de reprovação, busca de alternativa e aprovação.

Execute na raiz: .venv/bin/python documentos/semana-4/Entrega/demonstrar.py --ollama
"""

import argparse
import asyncio
from datetime import timedelta
import json
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from backend.agents.contracts import EventsResponse
from backend.agents.planner import AgentGateway, Planner, PlannerLLM, PlannerSettings, SessionStore
from backend.agents.planner import mocks
from backend.agents.planner.schemas import DetailRequest, PlanRequest
from backend.contracts import today_local


async def eventos_controlados(filtros, *, ranking=None, previsao=None):
    codigo = "mock-museu" if "mock-teatro" in filtros.exclude_codigos else "mock-teatro"
    candidato = next(c for c in mocks.CANDIDATOS_MOCK if c.codigo == codigo)
    return EventsResponse(execution_id=filtros.execution_id, total_encontrados=1,
                          candidatos=[candidato], filtros_aplicados=filtros)


async def main(ollama):
    settings = PlannerSettings(
        agents_mode="real", mock_agents=frozenset({"rag", "eventos", "clima"}),
        llm_mode="ollama" if ollama else "fake", max_candidates=3,
        max_revision_rounds=1 if ollama else 2,
    )
    pedido = PlanRequest(
        mensagem="Quero um passeio cultural, sem alimentação" if ollama else
        "Quero um passeio cultural ou na natureza, sem alimentação",
        origem="Taguatinga", data=today_local() + timedelta(days=1), participantes=2,
        orcamento_centavos=5000, meio_transporte="carro",
    )
    planner = Planner(AgentGateway(settings), PlannerLLM(settings), SessionStore())
    inicio = perf_counter()
    # Distância e duração fictícias; os cálculos de Transporte continuam reais.
    with (patch("backend.agents.transport.buscar_rota_api", return_value=(10.0, 20)),
          patch.object(mocks, "eventos", eventos_controlados if ollama else mocks.eventos)):
        plano = await planner.planejar(pedido)
        duracao_planejar = round(perf_counter() - inicio, 1)
        assert plano.sugestoes, "O fluxo precisa produzir uma opção aprovada."
        assert plano.revisoes_realizadas > 0, "O cenário precisa demonstrar revisão."
        assert any(a.resultado and a.resultado.status == "revisao_necessaria"
                   for a in plano.avaliacoes_financeiras)
        assert all(s.status_financeiro == "aprovado" for s in plano.sugestoes)
        assert all(a.proposta.participantes == 2
                   and a.proposta.orcamento_disponivel_centavos == 5000
                   for a in plano.avaliacoes_financeiras)
        detalhe = await planner.detalhar(DetailRequest(session_id=plano.session_id, opcao=1))
        assert detalhe.etapas and detalhe.custos.status == "aprovado"
        assert detalhe.custos.total_centavos <= 5000
        assert all(r.fonte == "real" and r.situacao == "ok" for r in plano.agentes
                   if r.agente in {"transporte", "financeiro"})
        if ollama:
            assert plano.llm == "ollama", plano.avisos
            assert [a.tentativa for a in plano.analises_eventos] == [0, 1], plano.avisos
            assert [o.tentativa for o in plano.orientacoes_financeiras] == [0, 1], plano.avisos

    evidencia = {
        "natureza": "Demonstração controlada com dados fictícios; não valida serviços externos ao vivo.",
        "implementacoes_reais": ["Eventos (LLM)", "Financeiro (LLM e cálculo)", "Planejador (LLM)", "Transporte (cálculo)"]
        if ollama else ["Planejador", "Transporte", "Financeiro"],
        "simulados": ["catálogo de Eventos", "ranking RAG", "clima", "Nominatim/OSRM"] + ([] if ollama else ["LLM"]),
        "entrada": pedido.model_dump(mode="json"),
        "duracao_planejar_segundos": duracao_planejar,
        "fase_1": plano.model_dump(mode="json"),
        "fase_2": detalhe.model_dump(mode="json"),
    }
    destino = ROOT / "output" / "evidencia-tres-agentes-ollama.json" if ollama else Path(__file__).with_name("evidencia-fluxo.json")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(evidencia, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(evidencia["natureza"])
    print("Implementações reais:", ", ".join(evidencia["implementacoes_reais"]))
    for avaliacao in plano.avaliacoes_financeiras:
        resultado = avaliacao.resultado
        print(f"Tentativa {avaliacao.tentativa}: {avaliacao.codigo} -> "
              f"{resultado.status}; total={resultado.total_centavos} centavos")
    print(f"Revisões: {plano.revisoes_realizadas}; sugestões aprovadas: {len(plano.sugestoes)}")
    print(f"Roteiro: {detalhe.passeio.nome}; total={detalhe.custos.total_centavos} centavos; "
          f"saldo={detalhe.custos.saldo_restante_centavos} centavos")
    for etapa in detalhe.etapas:
        print(f"  {etapa.horario}: {etapa.atividade}")
    print(f"Evidência completa: {destino.relative_to(ROOT)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ollama", action="store_true", help="Executa os três agentes LLM no Ollama local.")
    asyncio.run(main(parser.parse_args().ollama))
