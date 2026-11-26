"""Script reproduzível de demonstração e geração de evidências da Semana 5 (Multimodal OCR).

Executa o fluxo completo:
Imagem real do cartaz (PNG em Base64) -> Leitura OCR (`RapidOCR`) ->
Conciliação com Catálogo (`events_reconciler`) -> Seleção de Sessão (`19:00`) ->
Transporte (`R$ 12,00` ida e volta) -> Avaliação Financeira em Centavos.

Cobre os 4 cenários oficiais do aceite (`documentos/semana-5/planejamento.md`):
1. Cartaz completo + R$ 50 + saída após 18h -> Sessão 19h, Total R$ 42, Sobram R$ 8.
2. Cartaz completo + R$ 35 + saída após 18h -> Sessão 19h, Total R$ 42, Faltam R$ 7.
3. Cartaz com preço cortado -> Bloqueia o total e pede confirmação do valor ou imagem nítida.
4. Cartaz completo + origem ausente -> Mostra saldo após o ingresso (R$ 20) e pede a origem.

Uso:
    .venv/bin/python documentos/semana-5/demonstrar_multimodal.py
"""

from __future__ import annotations

import asyncio
import base64
from datetime import date
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.agents.planner import AgentGateway, Planner, PlannerLLM, PlannerSettings, SessionStore
from backend.agents.planner.schemas import PlanRequest

CARTAZ_COMPLETO = ROOT / "documentos" / "semana-5" / "cartazes" / "cartaz_completo.png"
CARTAZ_PRECO_CORTADO = ROOT / "documentos" / "semana-5" / "cartazes" / "cartaz_preco_cortado.png"
OUT_JSON = ROOT / "documentos" / "semana-5" / "evidencia_demonstracao_multimodal.json"


def _to_data_url(path: Path) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


async def executar_demonstracao() -> dict:
    settings = PlannerSettings(agents_mode="mock", llm_mode="fake", agent_timeout_seconds=2.0)
    planner = Planner(AgentGateway(settings), PlannerLLM(settings), SessionStore())

    img_completa = _to_data_url(CARTAZ_COMPLETO)
    img_cortada = _to_data_url(CARTAZ_PRECO_CORTADO)
    data_evento = date(2026, 11, 28)

    cenarios_spec = [
        {
            "cenario": "1_orcamento_r50_saida_apos_18h",
            "imagem_enviada": "documentos/semana-5/cartazes/cartaz_completo.png",
            "pedido": PlanRequest(
                mensagem="Só posso sair depois das 18h e tenho R$ 50. Esse rolê cabe no meu plano?",
                origem="Origem Teste (Semana 5)",
                data=data_evento,
                participantes=1,
                orcamento_centavos=5000,
                meio_transporte="onibus",
                imagem_cartaz_base64=img_completa,
            ),
        },
        {
            "cenario": "2_orcamento_r35_saida_apos_18h",
            "imagem_enviada": "documentos/semana-5/cartazes/cartaz_completo.png",
            "pedido": PlanRequest(
                mensagem="Só posso sair depois das 18h e tenho R$ 35. Esse rolê cabe no meu plano?",
                origem="Origem Teste (Semana 5)",
                data=data_evento,
                participantes=1,
                orcamento_centavos=3500,
                meio_transporte="onibus",
                imagem_cartaz_base64=img_completa,
            ),
        },
        {
            "cenario": "3_cartaz_preco_cortado",
            "imagem_enviada": "documentos/semana-5/cartazes/cartaz_preco_cortado.png",
            "pedido": PlanRequest(
                mensagem="Só posso sair depois das 18h e tenho R$ 50. Esse rolê cabe no meu plano?",
                origem="Origem Teste (Semana 5)",
                data=data_evento,
                participantes=1,
                orcamento_centavos=5000,
                meio_transporte="onibus",
                imagem_cartaz_base64=img_cortada,
            ),
        },
        {
            "cenario": "4_origem_deslocamento_ausente",
            "imagem_enviada": "documentos/semana-5/cartazes/cartaz_completo.png",
            "pedido": PlanRequest(
                mensagem="Só posso sair depois das 18h e tenho R$ 50. Esse rolê cabe no meu plano?",
                origem="",
                data=data_evento,
                participantes=1,
                orcamento_centavos=5000,
                meio_transporte="onibus",
                imagem_cartaz_base64=img_completa,
            ),
        },
    ]

    execucoes = []
    for item in cenarios_spec:
        pedido: PlanRequest = item["pedido"]
        resposta = await planner.planejar(pedido)
        execucoes.append({
            "cenario": item["cenario"],
            "imagem_enviada": item["imagem_enviada"],
            "pergunta": pedido.mensagem,
            "origem": pedido.origem,
            "orcamento_centavos": pedido.orcamento_centavos,
            "campos_extraidos_ocr": (
                resposta.extracao_cartaz.model_dump(mode="json") if resposta.extracao_cartaz else None
            ),
            "resposta": resposta.model_dump(mode="json"),
        })

    pacote = {
        "semana": 5,
        "titulo": "Evidência Reproduzível — Assistente Multimodal (Texto + Cartaz OCR)",
        "configuracao_transporte": {
            "origem_teste": "Origem Teste (Semana 5)",
            "meio_transporte": "onibus",
            "custo_ida_e_volta_centavos": 1200,
            "tempo_estimado_min": 20,
            "observacao": "Deslocamento de ida e volta estimado em R$ 12,00 (R$ 6,00 ida + R$ 6,00 volta), permitindo saída após 18h e chegada antes das 19h.",
        },
        "execucoes": execucoes,
    }
    OUT_JSON.write_text(json.dumps(pacote, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return pacote


def main() -> None:
    pacote = asyncio.run(executar_demonstracao())
    print(f"Evidência salva em: {OUT_JSON}")
    for ex in pacote["execucoes"]:
        sug = ex["resposta"]["sugestoes"][0] if ex["resposta"]["sugestoes"] else None
        motivo = sug["motivo"] if sug else ex["resposta"]["avisos"][0]
        print(f"  - {ex['cenario']}: {motivo}")


if __name__ == "__main__":
    main()
