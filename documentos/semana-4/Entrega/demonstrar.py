"""Demonstração reproduzível: Planejador, Transporte e Financeiro reais.

Catálogo/Eventos, ranking RAG, clima, mapas e LLM são simulados explicitamente.
Execute na raiz: .venv/bin/python documentos/semana-4/Entrega/demonstrar.py
"""

import asyncio
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from backend.agents.planner import AgentGateway, Planner, PlannerLLM, PlannerSettings, SessionStore
from backend.agents.planner.schemas import DetailRequest, PlanRequest


async def main():
    settings = PlannerSettings(
        agents_mode="real", mock_agents=frozenset({"rag", "eventos", "clima"}),
        llm_mode="fake", max_candidates=3, max_revision_rounds=2,
    )
    pedido = PlanRequest(
        mensagem="Quero um passeio cultural ou na natureza, sem alimentação",
        origem="Taguatinga", data="2026-11-19", participantes=2,
        orcamento_centavos=5000, meio_transporte="carro",
    )
    planner = Planner(AgentGateway(settings), PlannerLLM(settings), SessionStore())
    # Distância e duração fictícias; os cálculos de Transporte continuam reais.
    with patch("backend.agents.transport.buscar_rota_api", return_value=(10.0, 20)):
        plano = await planner.planejar(pedido)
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

    evidencia = {
        "natureza": "Demonstração controlada com dados fictícios; não valida serviços externos ao vivo.",
        "implementacoes_reais": ["Planejador", "Transporte", "Financeiro"],
        "simulados": ["Eventos/catálogo", "ranking RAG", "clima", "Nominatim/OSRM", "LLM"],
        "entrada": pedido.model_dump(mode="json"),
        "fase_1": plano.model_dump(mode="json"),
        "fase_2": detalhe.model_dump(mode="json"),
    }
    destino = Path(__file__).with_name("evidencia-fluxo.json")
    destino.write_text(json.dumps(evidencia, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(evidencia["natureza"])
    print("Implementações reais: Planejador, Transporte e Financeiro.")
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
    asyncio.run(main())
