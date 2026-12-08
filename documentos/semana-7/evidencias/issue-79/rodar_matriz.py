"""Roda os cenários de API da matriz da issue #79 e grava resposta, status, request_id e tempo.

Uso (com as APIs no ar, ver evidencia_issue_79.md, seção Ambiente):
    .venv/bin/python documentos/semana-7/evidencias/issue-79/rodar_matriz.py [cenario ...]

Portas: 8000 normal; 8001 Supabase indisponível; 8002 Ollama indisponível; 8003 rotas indisponíveis.
Cada cenário grava respostas/<id>.json. Os logs são recortados depois pelo request_id.
"""

from __future__ import annotations

from io import BytesIO
import json
from pathlib import Path
import sys
import time

import httpx
from PIL import Image

AQUI = Path(__file__).resolve().parent
CARTAZES = AQUI / "cartazes"
RESPOSTAS = AQUI / "respostas"
DATA = "2026-12-12"
PLANNER = "/api/agents/planner"


def pedido(**campos):
    base = {"origem": "Taguatinga", "data": DATA, "participantes": 1,
            "mensagem": "Só posso sair depois das 18h e tenho R$ 80", "orcamento_centavos": 8000}
    return {**base, **campos}


def chat(**contexto):
    ctx = {"month": "2026-12", "participants": 1, "available_centavos": 8000, "origin": "Taguatinga",
           "interests": ["cultura"], "children": False, "free_dates": [DATA], "occupied_slots": []}
    return {"message": "Quero uma sugestão de teatro ou música para sábado à noite, com a fonte.",
            "history": [], "agent_planning": False, "transport": "onibus", "catalog_source": "supabase",
            "catalog_tables": ["passeios", "sessoes_cinema", "eventos_brasilia"], "context": {**ctx, **contexto}}


def png_em_branco() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (600, 400), "white").save(buffer, format="PNG")
    return buffer.getvalue()


# id: (porta, rota, json | (pedido, nome_do_cartaz | bytes))
CENARIOS = {
    # Jornada principal
    "A1_chat_recomendacao": (8000, "/api/chat", chat()),
    "A2_planejar_texto": (8000, f"{PLANNER}/planejar", pedido(
        mensagem="Quero um programa cultural à noite no sábado, saio depois das 18h e tenho R$ 80")),
    "A3_planejar_cartaz": (8000, f"{PLANNER}/planejar-com-cartaz", (pedido(), "cartaz_12dez_completo.png")),
    # Casos de borda
    "B1_orcamento_insuficiente": (8000, f"{PLANNER}/planejar-com-cartaz", (pedido(
        mensagem="Só posso sair depois das 18h e tenho R$ 25", orcamento_centavos=2500), "cartaz_12dez_completo.png")),
    "B2_horario_conflitante": (8000, f"{PLANNER}/planejar-com-cartaz", (pedido(
        mensagem="Só posso sair depois das 21h e tenho R$ 80"), "cartaz_12dez_completo.png")),
    "B3_dia_conflitante": (8000, f"{PLANNER}/planejar-com-cartaz", (pedido(data="2026-12-13"),
                                                                   "cartaz_12dez_completo.png")),
    "B4_origem_ausente": (8000, f"{PLANNER}/planejar-com-cartaz", (pedido(origem=""), "cartaz_12dez_completo.png")),
    "B5_cartaz_invalido": (8000, f"{PLANNER}/planejar-com-cartaz", (pedido(), b"%PDF-1.4 nao e imagem")),
    "B6_cartaz_ilegivel": (8000, f"{PLANNER}/planejar-com-cartaz", (pedido(), png_em_branco())),
    "B7_divergente_catalogo": (8000, f"{PLANNER}/planejar-com-cartaz", (pedido(), "cartaz_12dez_divergente.png")),
    "B8_ausente_catalogo": (8000, f"{PLANNER}/planejar-com-cartaz", (pedido(), "cartaz_12dez_ausente.png")),
    "B9_preco_cortado": (8000, f"{PLANNER}/planejar-com-cartaz", (pedido(), "cartaz_12dez_preco_cortado.png")),
    # Falhas e nova tentativa (a nova tentativa repete o pedido na porta 8000, já com o serviço de volta)
    "C1_supabase_indisponivel_cartaz": (8001, f"{PLANNER}/planejar-com-cartaz", (pedido(), "cartaz_12dez_completo.png")),
    "C1_supabase_indisponivel_chat": (8001, "/api/chat", chat()),
    "C2_ollama_indisponivel_texto": (8002, f"{PLANNER}/planejar", pedido(
        mensagem="Quero um programa cultural à noite no sábado, saio depois das 18h e tenho R$ 80")),
    "C2_ollama_indisponivel_chat": (8002, "/api/chat", chat()),
    "C3_rotas_indisponiveis_cartaz": (8003, f"{PLANNER}/planejar-com-cartaz", (pedido(), "cartaz_12dez_completo.png")),
    "C1_nova_tentativa_chat": (8000, "/api/chat", chat()),
    "C3_nova_tentativa_cartaz": (8000, f"{PLANNER}/planejar-com-cartaz", (pedido(), "cartaz_12dez_completo.png")),
}

# Detalhamento: abre a opção 1 do plano indicado e confere se a /detalhar aceita ou recusa.
DETALHAR = {"A4_detalhar_aprovado": "A3_planejar_cartaz", "B7b_detalhar_divergente": "B7_divergente_catalogo",
            "A2b_detalhar_texto": "A2_planejar_texto"}


def enviar(cliente: httpx.Client, porta: int, rota: str, carga) -> httpx.Response:
    url = f"http://127.0.0.1:{porta}{rota}"
    if isinstance(carga, tuple):
        dados, cartaz = carga
        conteudo = (CARTAZES / cartaz).read_bytes() if isinstance(cartaz, str) else cartaz
        nome = cartaz if isinstance(cartaz, str) else "cartaz_teste.png"
        return cliente.post(url, data={"pedido": json.dumps(dados, ensure_ascii=False)},
                            files={"cartaz": (nome, conteudo, "image/png")})
    return cliente.post(url, json=carga)


def gravar(cenario: str, porta: int, rota: str, carga, resposta: httpx.Response, tempo: float) -> dict:
    try:
        corpo = resposta.json()
    except ValueError:
        corpo = {"texto": resposta.text[:2000]}
    pedido_salvo = carga[0] if isinstance(carga, tuple) else carga
    cartaz = carga[1] if isinstance(carga, tuple) and isinstance(carga[1], str) else (
        "bytes gerados no script" if isinstance(carga, tuple) else None)
    registro = {"cenario": cenario, "porta": porta, "rota": rota, "pedido": pedido_salvo, "cartaz": cartaz,
                "status_code": resposta.status_code, "x_request_id": resposta.headers.get("x-request-id"),
                "tempo_cliente_s": round(tempo, 1), "resposta": corpo}
    (RESPOSTAS / f"{cenario}.json").write_text(json.dumps(registro, ensure_ascii=False, indent=2))
    rid = registro["x_request_id"] or (corpo.get("observability") or {}).get("request_id") if isinstance(corpo, dict) else None
    print(f"{cenario}: HTTP {resposta.status_code} em {tempo:.1f} s, request_id {rid}", flush=True)
    return registro


def main(escolhidos: list[str]) -> None:
    RESPOSTAS.mkdir(exist_ok=True)
    with httpx.Client(timeout=300, trust_env=False) as cliente:
        for cenario, (porta, rota, carga) in CENARIOS.items():
            if escolhidos and cenario not in escolhidos:
                continue
            inicio = time.perf_counter()
            try:
                resposta = enviar(cliente, porta, rota, carga)
            except httpx.HTTPError as exc:
                print(f"{cenario}: sem resposta ({type(exc).__name__})", flush=True)
                continue
            gravar(cenario, porta, rota, carga, resposta, time.perf_counter() - inicio)
        for cenario, origem in DETALHAR.items():
            if escolhidos and cenario not in escolhidos:
                continue
            arquivo = RESPOSTAS / f"{origem}.json"
            if not arquivo.exists():
                continue
            sessao = json.loads(arquivo.read_text())["resposta"].get("session_id")
            carga = {"session_id": sessao, "opcao": 1}
            inicio = time.perf_counter()
            resposta = cliente.post(f"http://127.0.0.1:8000{PLANNER}/detalhar", json=carga)
            gravar(cenario, 8000, f"{PLANNER}/detalhar", carga, resposta, time.perf_counter() - inicio)


if __name__ == "__main__":
    main(sys.argv[1:])
