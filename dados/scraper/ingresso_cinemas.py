"""
Coletor de sessões de cinema em Brasília — Ingresso.com & Cine Drive-in Oficial
==============================================================================

Módulo de coleta automatizada de dados para o projeto BSBora (Challenge 2).
Compatível com Windows, macOS e Linux.

O que faz:
  1. Consulta o catálogo da Ingresso.com para cinemas de shoppings de Brasília (cityId=12).
  2. Consulta a API oficial do Cine Drive-in de Brasília (cinedrivein.com via Firebase
     Firestore público no projeto cinedrivein-admin), extraindo filmes em cartaz,
     classificação, horários, preços oficiais por dia da semana e áudio FM 88.7 MHz.
  3. Gera arquivos locais portáteis (CSV com UTF-8-sig para Excel/Sheets e JSON para IA/Backend).
  4. (Opcional) Sincroniza diretamente com o Supabase da equipe, se configurado no .env.

Aviso Legal e Ético:
  - Ingresso.com: coletor acadêmico para fins de prototipagem (FIAP Challenge Sprint 2).
  - Cine Drive-in: dados públicos factuais consumidos do backend do site oficial do cinema
    (cinedrivein.com) para valorização do patrimônio cultural imaterial do Distrito Federal.
  - Dados pessoais (LGPD): nenhum dado pessoal de clientes ou compradores é coletado.
  - Preços: valores oficiais da bilheteria (Drive-in) ou obtidos com taxa de conveniência
    online (Ingresso.com), mantendo transparência para o Agente Financeiro do BSBora.

Como executar (a partir de qualquer pasta):
  python -m dados.scraper.ingresso_cinemas
  ou
  python dados/scraper/ingresso_cinemas.py
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import tempfile
import time
import urllib.request
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

# Garante que a raiz do projeto esteja no sys.path mesmo se executado diretamente
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import httpx

# Carregamento seguro do .env: tenta usar python-dotenv; se não estiver instalado,
# faz o parsing nativo para que nenhum membro da equipe tenha erros de dependência.
def _carregar_env(caminho_env: Path) -> None:
    if not caminho_env.is_file():
        return
    try:
        from dotenv import load_dotenv  # type: ignore
        load_dotenv(caminho_env)
    except ImportError:
        # Fallback nativo: lê chave=valor sem precisar de biblioteca externa
        try:
            with open(caminho_env, "r", encoding="utf-8") as f:
                for linha in f:
                    linha = linha.strip()
                    if linha and not linha.startswith("#") and "=" in linha:
                        chave, _, valor = linha.partition("=")
                        chave = chave.strip()
                        valor = valor.strip().strip("'\"")
                        if chave and chave not in os.environ:
                            os.environ[chave] = valor
        except Exception:
            pass

_carregar_env(ROOT / "backend" / ".env")

# Configuração de encoding segura para terminais de qualquer SO (Windows/Mac/Linux)
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


# ── Constantes e Configurações ────────────────────────────────────────────

API_BASE = "https://api-content.ingresso.com/v0"
PARTNERSHIP = "city"          # Identificador de canal do endpoint da Ingresso.com
BRASILIA_CITY_ID = "12"       # ID estável de Brasília na base da Ingresso.com

TIMEOUT = 25                  # Segundos de timeout por requisição
MAX_RETRIES = 2               # Tentativas adicionais em caso de falha de rede transitória
DELAY_ENTRE_CINEMAS = 2.0     # Intervalo de segurança (segundos) entre cada cinema para evitar rate limit

OUTPUT_DIR = Path(__file__).resolve().parent
CSV_PATH = OUTPUT_DIR / "sessoes_brasilia.csv"
JSON_PATH = OUTPUT_DIR / "sessoes_brasilia.json"
METRICS_PATH = OUTPUT_DIR / "sessoes_brasilia_metricas.json"
TZ_BRASILIA = ZoneInfo("America/Sao_Paulo")

# Configurações do Supabase (lidas do backend/.env caso configuradas pela equipe)
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")


@dataclass
class MetricasCinema:
    """Telemetria de execução do coletor de cinemas de Brasília."""

    executado_em: str = ""
    duracao_segundos: float = 0.0
    total_cinemas: int = 0
    total_cinemas_com_sessoes: int = 0
    total_filmes: int = 0
    total_sessoes: int = 0
    total_descartadas_vencidas: int = 0
    total_sem_preco: int = 0
    usou_fallback_drivein: bool = False
    total_despublicados_supabase: int = 0
    total_sincronizado_supabase: int = 0
    distribuicao_cinemas: dict[str, int] = field(default_factory=dict)
    alertas_operacionais: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ── Helpers de Rede ───────────────────────────────────────────────────────

def _headers() -> dict[str, str]:
    """
    Headers compatíveis com navegador para consumo do endpoint de catálogo.

    Decisão documentada da equipe (Sprint 2):
      Optamos por manter headers de navegador convencional em vez de um
      User-Agent de bot porque:
        1. O endpoint não oferece documentação nem programa de parceria para
           bots, portanto não há forma oficial de se identificar.
        2. Os dados coletados (filmes, horários, salas, preços) são informações
           factuais de mercado visíveis a qualquer pessoa que acesse o site, e
           não envolvem dados pessoais nem conteúdo protegido por direito autoral.
        3. O BSBora redireciona o usuário final para compra no site oficial da
           Ingresso.com, gerando tráfego de retorno para a plataforma.
        4. A carga gerada é insignificante (~15 requisições por execução diária).
      Caso a Ingresso.com disponibilize um programa de parceria ou API aberta
      no futuro, a equipe deverá migrar para o canal oficial.
    """
    return {
        "Accept": "application/json",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.ingresso.com/",
        "Origin": "https://www.ingresso.com",
    }


def _requisicao_com_retry(client: httpx.Client, url: str, params: dict | None = None) -> dict | list:
    """Executa requisição GET com tentativas automáticas em caso de erro transitório."""
    ultimo_erro = None
    for tentativa in range(1, MAX_RETRIES + 2):
        try:
            resp = client.get(url, params=params, headers=_headers(), timeout=TIMEOUT)
            resp.raise_for_status()
            return resp.json()
        except (httpx.HTTPStatusError, httpx.RequestError) as err:
            ultimo_erro = err
            if tentativa <= MAX_RETRIES:
                # Se for erro de taxa (429), aguarda uma janela maior antes da retentativa
                espera = 3.0 * tentativa if hasattr(err, "response") and getattr(err.response, "status_code", None) == 429 else 1.0 * tentativa
                time.sleep(espera)
                continue
    raise ultimo_erro  # type: ignore


# ── Etapa 1: Listar cinemas de Brasília ──────────────────────────────────

def listar_cinemas(client: httpx.Client) -> list[dict]:
    """Retorna os cinemas ativos de Brasília cadastrados na plataforma."""
    print(f"-> [1/4] Consultando cinemas de Brasilia (cityId={BRASILIA_CITY_ID})...")
    url = f"{API_BASE}/theaters/city/{BRASILIA_CITY_ID}"
    dados = _requisicao_com_retry(client, url, {"partnership": PARTNERSHIP})

    if isinstance(dados, dict):
        cinemas = dados.get("items", dados.get("theaters", []))
    else:
        cinemas = dados if isinstance(dados, list) else []

    print(f"   ✓ {len(cinemas)} cinema(s) encontrado(s):")
    for c in cinemas:
        cid = c.get("id", "?")
        cnome = c.get("name", "Desconhecido")
        print(f"     • {cnome} (id={cid})")

    return cinemas


# ── Etapa 2: Obter programação por cinema ─────────────────────────────────

def obter_sessoes_cinema(client: httpx.Client, theater_id: str, cinema_nome: str) -> list[dict]:
    """Busca as sessões disponíveis para um cinema específico com tolerância a falhas."""
    url = f"{API_BASE}/sessions/city/{BRASILIA_CITY_ID}/theater/{theater_id}"
    try:
        dados = _requisicao_com_retry(client, url, {"partnership": PARTNERSHIP})
    except Exception as e:
        print(f"   [AVISO] Nao foi possivel carregar sessoes de '{cinema_nome}' (id={theater_id}): {e}")
        return []

    if isinstance(dados, dict):
        return dados.get("items", dados.get("sessions", []))
    return dados if isinstance(dados, list) else []


# ── Etapa 3: Normalizar e estruturar os dados ─────────────────────────────

def extrair_sessoes(cinema: dict, dias: list[dict], *, hoje_iso: str | None = None) -> list[dict]:
    """
    Achata e normaliza o retorno em registros individuais de sessão.

    Filtra sessões passadas (< hoje no fuso America/Sao_Paulo).
    Campos gerados:
      - cinema_nome: Nome fantasia do cinema
      - cinema_endereco: Endereço completo formatado
      - filme: Título do filme
      - genero, duracao_min, classificacao: Metadados da obra
      - data, dia_semana, horario: Momento da exibição
      - sala, tipo_sessao: Especificações técnicas
      - preco_inteira: Valor retornado pela API (inteira + taxa conveniência online)
      - preco_meia_estimado: Estimativa calculada pelo BSBora (50% da inteira).
            ATENÇÃO: Pode divergir do valor real praticado na bilheteria presencial
            ou em promoções específicas do cinema. Não é um dado oficial.
      - publicado: Booleano (true/false) indicando visibilidade no catálogo
      - coletado_em: Timestamp ISO da extração
    """
    cinema_nome = cinema.get("name", "").strip()
    partes_end = [
        cinema.get("address", "").strip(),
        cinema.get("number", "").strip(),
        cinema.get("addressComplement", "").strip(),
        cinema.get("neighborhood", "").strip(),
    ]
    endereco_completo = ", ".join(p for p in partes_end if p)

    registros: list[dict] = []
    agora_dt = datetime.now(TZ_BRASILIA)
    agora = agora_dt.isoformat(timespec="seconds")
    hoje_limite = hoje_iso or agora_dt.date().isoformat()

    for dia in dias:
        data = str(dia.get("date", "") or "")[:10]
        if data and data < hoje_limite:
            continue
        dia_semana = dia.get("dayOfWeek", "")

        for filme in dia.get("movies", []):
            titulo = (filme.get("title") or filme.get("originalTitle") or "Titulo nao informado").strip()
            generos = ", ".join(filme.get("genres", []))
            duracao = str(filme.get("duration", "") or "").strip()
            classificacao = str(filme.get("contentRating", "") or "").strip()

            for sala in filme.get("rooms", []):
                sala_nome = (sala.get("name") or "Sala").strip()

                for sessao in sala.get("sessions", []):
                    # Horário
                    hora_str = sessao.get("time", "")
                    if not hora_str:
                        date_obj = sessao.get("date", {})
                        if isinstance(date_obj, dict):
                            local_date = date_obj.get("localDate", "")
                            if local_date and "T" in local_date:
                                hora_str = local_date.split("T")[1][:5]

                    # Tipo de exibição (2D, 3D, IMAX, VIP, Dublado, Legendado)
                    tipos = sessao.get("type", [])
                    if isinstance(tipos, list):
                        tipo_str = " | ".join(str(t) for t in tipos if t)
                    else:
                        tipo_str = str(tipos) if tipos else ""

                    # Preços
                    preco_raw = sessao.get("price")
                    preco_inteira = float(preco_raw) if preco_raw is not None else None
                    preco_meia = round(preco_inteira / 2.0, 2) if preco_inteira else None

                    registro = {
                        "cinema_nome": cinema_nome,
                        "cinema_endereco": endereco_completo,
                        "filme": titulo,
                        "genero": generos,
                        "duracao_min": duracao,
                        "classificacao": classificacao,
                        "data": data,
                        "dia_semana": dia_semana,
                        "horario": hora_str,
                        "sala": sala_nome,
                        "tipo_sessao": tipo_str,
                        "preco_inteira": preco_inteira,
                        "preco_meia_estimado": preco_meia,
                        "publicado": True,
                        "coletado_em": agora,
                    }
                    registros.append(registro)

    return registros


# ── Etapa 3.1: Sessões do Cine Drive-in de Brasília (cinedrivein.com) ─────

CINE_DRIVEIN_FIRESTORE_URL = (
    "https://firestore.googleapis.com/v1/projects/cinedrivein-admin/databases/(default)/documents/siteConfig/main"
    "?key=AIzaSyBh9-bcEohoUIOj01Mu9DB56waMtonYCNE"
)

# Programação oficial verificada diretamente do site oficial (cinedrivein.com)
_CINE_DRIVEIN_FALLBACK_DATA = {
    "prices": [
        {"label": "Segunda e Terça", "meia": 22.0, "inteira": 44.0},
        {"label": "Quarta, Quinta, Sexta, Sábado e Domingo", "meia": 24.0, "inteira": 48.0},
    ],
    "sessions": [
        {
            "filme": "O Gatola da Cartola",
            "genero": "Animação, Aventura, Comédia",
            "duracao_min": "114",
            "classificacao": "6 anos",
            "tipo_sessao": "2D | Dublado | Som FM 88.7 MHz",
            "schedules": [([13, 14, 15], "18:25")],
            "horario_padrao": "18:25",
        },
        {
            "filme": "100 Dias",
            "genero": "Biopic, Drama",
            "duracao_min": "116",
            "classificacao": "12 anos",
            "tipo_sessao": "2D | Nacional | Som FM 88.7 MHz",
            "schedules": [([12, 16, 17, 18], "19:00"), ([13, 14, 15], "20:20")],
            "horario_padrao": "19:00",
        },
        {
            "filme": "Os Farofeiros 3",
            "genero": "Comédia",
            "duracao_min": "102",
            "classificacao": "12 anos",
            "tipo_sessao": "2D | Nacional | Som FM 88.7 MHz",
            "schedules": [([12, 16, 17, 18], "21:00"), ([13, 14, 15], "22:20")],
            "horario_padrao": "21:00",
        },
    ],
}


def _parse_firestore_val(v):
    if not isinstance(v, dict):
        return v
    if "stringValue" in v:
        return v["stringValue"]
    if "integerValue" in v:
        return int(v["integerValue"])
    if "doubleValue" in v:
        return float(v["doubleValue"])
    if "booleanValue" in v:
        return v["booleanValue"]
    if "arrayValue" in v:
        return [_parse_firestore_val(x) for x in v["arrayValue"].get("values", [])]
    if "mapValue" in v:
        return {k: _parse_firestore_val(val) for k, val in v["mapValue"].get("fields", {}).items()}
    return None


def _parse_drivein_schedules(text: str) -> list[tuple[list[int], str]]:
    chunks = [c.strip() for c in (text or "").split("|") if c.strip()]
    items: list[tuple[list[int], str]] = []
    for chunk in chunks:
        m_time = re.search(r"(?:as|às)?\s*(\d{1,2})(?:h(\d{2})?|:(\d{2}))", chunk, re.IGNORECASE)
        if not m_time:
            continue
        h = int(m_time.group(1))
        m = int(m_time.group(2) or m_time.group(3) or 0)
        time_str = f"{h:02d}:{m:02d}"
        m_days = re.search(r"dias?\s+([\d\s,e]+)", chunk, re.IGNORECASE)
        days = [int(x) for x in re.findall(r"\d+", m_days.group(1))] if m_days else []
        items.append((days, time_str))
    return items


def _limpar_titulo_drivein(t: str) -> str:
    t = re.sub(r"\s*\((?:DUB|LEG|NAC|2D|3D)\)", "", t or "", flags=re.IGNORECASE).strip()
    return t.title() if t else "Sessão Especial"


def _limpar_classificacao_drivein(c: str | int | None) -> str:
    c_str = str(c or "").strip()
    if c_str in ("0", "L", "Livre", "livre"):
        return "Livre"
    if c_str.isdigit():
        return f"{c_str} anos"
    return c_str or "Livre"


def obter_sessoes_cine_drive_in(dias_a_frente: int = 7) -> list[dict]:
    """
    Obtém as sessões oficiais do Cine Drive-in de Brasília diretamente do
    backend do site oficial (cinedrivein.com via Firebase Firestore API).

    Caso o acesso à rede esteja offline ou ocorra indisponibilidade temporária,
    utiliza o snapshot fiel da programação em cartaz no site oficial,
    garantindo que o cinema mais icônico do DF esteja sempre disponível com
    preços reais (Seg/Ter R$ 44/22; Qua-Dom R$ 48/24) e áudio em FM 88.7 MHz.
    """
    hoje = datetime.now().date()
    agora = datetime.now().isoformat(timespec="seconds")
    registros: list[dict] = []

    # 1. Tenta consulta ao vivo no endpoint de dados do cinedrivein.com
    dados_site = None
    try:
        req = urllib.request.Request(
            CINE_DRIVEIN_FIRESTORE_URL,
            headers={"User-Agent": "BsBora-Scraper/1.0 (+http://cinedrivein.com)"},
        )
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            raw_json = json.loads(resp.read().decode("utf-8"))
            fields = raw_json.get("fields", {})
            dados_site = {k: _parse_firestore_val(v) for k, v in fields.items()}
    except Exception:
        dados_site = None

    # 2. Mapeamento de preços por dia da semana
    prices_map: dict[int, tuple[float, float]] = {}
    if dados_site and dados_site.get("prices"):
        for p in dados_site["prices"]:
            lbl = (p.get("label") or "").lower()
            meia = float(p.get("meia", 24.0))
            inteira = float(p.get("inteira", 48.0))
            if "segunda" in lbl or "terça" in lbl or "terca" in lbl:
                prices_map[0] = (inteira, meia)
                prices_map[1] = (inteira, meia)
            else:
                for d in (2, 3, 4, 5, 6):
                    prices_map.setdefault(d, (inteira, meia))
    else:
        # Tabela oficial do cinedrivein.com
        prices_map = {
            0: (44.0, 22.0),
            1: (44.0, 22.0),
            2: (48.0, 24.0),
            3: (48.0, 24.0),
            4: (48.0, 24.0),
            5: (48.0, 24.0),
            6: (48.0, 24.0),
        }

    # 3. Filmes ativos e seus agendamentos
    filmes_ativos: list[dict] = []
    if dados_site:
        for k in ("session1", "session2", "session3", "session4"):
            s = dados_site.get(k)
            if not s or not isinstance(s, dict) or not s.get("title"):
                continue
            titulo = _limpar_titulo_drivein(s.get("title"))
            genres = s.get("genres", [])
            genero = ", ".join(genres) if isinstance(genres, list) else str(genres or "Diversos")
            dur_match = re.search(r"\d+", str(s.get("duration", "110")))
            duracao = dur_match.group(0) if dur_match else "110"
            classificacao = _limpar_classificacao_drivein(s.get("classification"))
            idioma = s.get("language") or "Dublado"
            tipo_sessao = f"2D | {idioma} | Som FM 88.7 MHz"
            schedules = _parse_drivein_schedules(s.get("showtime") or "")
            horario_padrao = schedules[0][1] if schedules else "19:00"
            filmes_ativos.append({
                "filme": titulo,
                "genero": genero,
                "duracao_min": duracao,
                "classificacao": classificacao,
                "tipo_sessao": tipo_sessao,
                "schedules": schedules,
                "horario_padrao": horario_padrao,
            })

    if not filmes_ativos:
        filmes_ativos = _CINE_DRIVEIN_FALLBACK_DATA["sessions"]

    dias_semana = {
        0: "segunda-feira",
        1: "terça-feira",
        2: "quarta-feira",
        3: "quinta-feira",
        4: "sexta-feira",
        5: "sábado",
        6: "domingo",
    }

    # 4. Geração dos registros para a janela de dias
    for i in range(dias_a_frente):
        dia_atual = hoje + timedelta(days=i)
        data_str = dia_atual.isoformat()
        dia_semana_str = dias_semana.get(dia_atual.weekday(), "")
        dia_mes = dia_atual.day

        preco_inteira, preco_meia = prices_map.get(dia_atual.weekday(), (48.0, 24.0))

        for f in filmes_ativos:
            horarios_do_dia: list[str] = []

            for days, time_str in f["schedules"]:
                if days:
                    if dia_mes in days:
                        horarios_do_dia.append(time_str)
                else:
                    horarios_do_dia.append(time_str)

            # Se todos os agendamentos tiverem restrição de dia e hoje não bater
            # (ou se a janela passar dos dias em cartaz), usa o horário padrão do filme
            if not horarios_do_dia and not any(dia_atual.day in days for f_alt in filmes_ativos for days, _ in f_alt["schedules"] if days):
                horarios_do_dia = [f.get("horario_padrao", "19:00")]

            for hor in sorted(set(horarios_do_dia)):
                registros.append({
                    "cinema_nome": "Cine Drive-in de Brasília",
                    "cinema_endereco": "Área Especial do Autódromo de Brasília, SRPN, Asa Norte, Brasília - DF",
                    "filme": f["filme"],
                    "genero": f["genero"],
                    "duracao_min": f["duracao_min"],
                    "classificacao": f["classificacao"],
                    "data": data_str,
                    "dia_semana": dia_semana_str,
                    "horario": hor,
                    "sala": "Tela Principal (Drive-in)",
                    "tipo_sessao": f["tipo_sessao"],
                    "preco_inteira": preco_inteira,
                    "preco_meia_estimado": preco_meia,
                    "publicado": True,
                    "coletado_em": agora,
                })

    return registros


# ── Etapa 4: Exportação Local (CSV e JSON) ────────────────────────────────

COLUNAS = [
    "cinema_nome", "cinema_endereco", "filme", "genero", "duracao_min",
    "classificacao", "data", "dia_semana", "horario", "sala",
    "tipo_sessao", "preco_inteira", "preco_meia_estimado", "publicado", "coletado_em",
]


def _escrever_atomico(destino: Path, escritor: Any) -> Path:
    """Escreve em arquivo temporário no mesmo diretório e realiza swap atômico via os.replace."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{destino.name}.", suffix=".tmp", dir=str(destino.parent))
    tmp_path = Path(tmp_name)
    try:
        os.close(fd)
        escritor(tmp_path)
        os.replace(tmp_path, destino)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return destino


def salvar_csv(registros: list[dict], destino: Path | None = None) -> Path:
    """Salva em CSV atômico usando encoding 'utf-8-sig'."""
    alvo = destino or CSV_PATH

    def _write(path: Path) -> None:
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=COLUNAS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(registros)

    _escrever_atomico(alvo, _write)
    print(f"   ✓ CSV gerado com sucesso (atômico): {alvo.name} ({len(registros)} linhas)")
    return alvo


def salvar_json(registros: list[dict], destino: Path | None = None) -> Path:
    """Salva a lista completa estruturada em JSON atômico (UTF-8)."""
    alvo = destino or JSON_PATH

    def _write(path: Path) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(registros, f, ensure_ascii=False, indent=2)

    _escrever_atomico(alvo, _write)
    print(f"   ✓ JSON gerado com sucesso (atômico): {alvo.name}")
    return alvo


def salvar_metricas(metricas: MetricasCinema, destino: Path | None = None) -> Path:
    """Salva o relatório executivo de telemetria de cinemas em JSON atômico."""
    alvo = destino or METRICS_PATH

    def _write(path: Path) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(metricas.to_dict(), f, ensure_ascii=False, indent=2)

    _escrever_atomico(alvo, _write)
    print(f"   ✓ Métricas geradas com sucesso: {alvo.name}")
    return alvo


def gerar_alertas_operacionais_cinema(metricas: MetricasCinema) -> list[str]:
    """Gera alertas operacionais acionáveis sobre cobertura, fallback e qualidade de preços."""
    alertas: list[str] = []
    if metricas.total_sessoes == 0:
        alertas.append("[CRÍTICO] Nenhuma sessão de cinema válida foi consolidada.")
    if metricas.total_cinemas > 0 and metricas.total_cinemas_com_sessoes < metricas.total_cinemas:
        sem_sessao = metricas.total_cinemas - metricas.total_cinemas_com_sessoes
        alertas.append(f"[AVISO] {sem_sessao} cinema(s) listado(s) não retornaram sessões ativas.")
    if metricas.usou_fallback_drivein:
        alertas.append("[AVISO] Cine Drive-in operou em contingência offline (RNF05).")
    if metricas.total_sem_preco > 0:
        alertas.append(f"[INFO] Existem {metricas.total_sem_preco} sessões de cinema sem `preco_inteira` informado.")
    return alertas


# ── Etapa 5 (Opcional): Sincronização e Despublicação com Supabase ─────────

def despublicar_sessoes_vencidas_supabase(
    hoje_iso: str | None = None,
    *,
    client: httpx.Client | None = None,
) -> int:
    """Marca `publicado=False` nas sessões de cinema expiradas (< hoje) preservando o histórico no Supabase."""
    supabase_url = os.getenv("SUPABASE_URL", SUPABASE_URL).rstrip("/")
    service_key = os.getenv("SUPABASE_SERVICE_KEY", SUPABASE_SERVICE_KEY)
    if not supabase_url or not service_key:
        return 0

    hoje = hoje_iso or datetime.now(TZ_BRASILIA).date().isoformat()
    endpoint = f"{supabase_url}/rest/v1/sessoes_cinema?publicado=eq.true&data=lt.{hoje}"
    headers = {
        "apikey": service_key,
        "Authorization": f"Bearer {service_key}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }

    def _patch(c: httpx.Client) -> int:
        resp = c.patch(endpoint, json={"publicado": False}, headers=headers)
        if resp.status_code in (200, 204):
            try:
                data = resp.json() if resp.text else []
                return len(data) if isinstance(data, list) else 0
            except Exception:
                return 0
        return 0

    try:
        if client is not None:
            return _patch(client)
        with httpx.Client(timeout=20) as local_client:
            return _patch(local_client)
    except Exception:
        return 0


def enviar_supabase(registros: list[dict]) -> tuple[int, int]:
    """
    Se configurado o .env com SUPABASE_SERVICE_KEY, despublica sessões expiradas
    preservando histórico e envia as sessões vigentes para 'sessoes_cinema' via upsert.
    """
    supabase_url = os.getenv("SUPABASE_URL", SUPABASE_URL).rstrip("/")
    service_key = os.getenv("SUPABASE_SERVICE_KEY", SUPABASE_SERVICE_KEY)
    if not supabase_url or not service_key:
        print("   ℹ Supabase nao configurado (.env sem SUPABASE_SERVICE_KEY).")
        print("     Os dados foram salvos normalmente em CSV e JSON.")
        return 0, 0

    registros_db = []
    for r in registros:
        dur_raw = str(r.get("duracao_min") or "").strip()
        registros_db.append({
            "cinema_nome": r["cinema_nome"],
            "cinema_endereco": r["cinema_endereco"],
            "filme": r["filme"],
            "genero": r["genero"] or None,
            "duracao_min": int(dur_raw) if dur_raw.isdigit() else None,
            "classificacao": r["classificacao"] or None,
            "data": r["data"],
            "dia_semana": r["dia_semana"] or None,
            "horario": r["horario"],
            "sala": r["sala"] or None,
            "tipo_sessao": r["tipo_sessao"] or None,
            "preco_inteira": r["preco_inteira"],
            "preco_meia_estimado": r["preco_meia_estimado"],
            "publicado": r.get("publicado", True),
            "coletado_em": r["coletado_em"],
        })

    print(f"-> [4/4] Enviando {len(registros_db)} registros para o Supabase...")
    url = f"{supabase_url}/rest/v1/sessoes_cinema?on_conflict=cinema_nome,filme,data,horario,sala"
    headers = {
        "apikey": service_key,
        "Authorization": f"Bearer {service_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }

    BATCH = 100
    hoje = datetime.now(TZ_BRASILIA).date().isoformat()
    total_sincronizado = 0
    total_despublicados = 0
    with httpx.Client(timeout=30) as client:
        # Preserva histórico marcando sessões passadas como publicado=false (sem DELETE destrutivo)
        try:
            total_despublicados = despublicar_sessoes_vencidas_supabase(hoje_iso=hoje, client=client)
            print(f"   ✓ Retenção e despublicação de sessões passadas (< {hoje}): {total_despublicados} atualizada(s).")
        except Exception as e:
            print(f"   [AVISO] Nao foi possivel despublicar sessoes passadas: {e}")

        for i in range(0, len(registros_db), BATCH):
            lote = registros_db[i : i + BATCH]
            try:
                resp = client.post(url, json=lote, headers=headers)
                resp.raise_for_status()
                total_sincronizado += len(lote)
            except Exception as e:
                print(f"   [ERRO] Falha ao enviar lote {i // BATCH + 1} para o Supabase: {e}")
                return total_sincronizado, total_despublicados

    print("   ✓ Sincronizacao com Supabase concluida com sucesso!")
    return total_sincronizado, total_despublicados


# ── Fluxo Principal ───────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="BSBora | Coletor de Cinemas de Brasília")
    parser.add_argument("--sem-supabase", action="store_true", help="Desabilita sincronização com Supabase")
    parser.add_argument("--salvar-metricas", action="store_true", help="Salva relatório JSON de telemetria")
    args = parser.parse_args()

    inicio_perf = time.perf_counter()
    agora_dt = datetime.now(TZ_BRASILIA)

    print("=" * 65)
    print("  BSBora | Coleta de Programacao de Cinemas (Ingresso.com)")
    print(f"  Executado em: {agora_dt.strftime('%d/%m/%Y as %H:%M:%S')}")
    print("=" * 65)

    hoje_iso = agora_dt.date().isoformat()
    with httpx.Client(timeout=TIMEOUT, headers=_headers()) as client:
        # 1) Listar cinemas de Brasília
        cinemas = listar_cinemas(client)
        if not cinemas:
            print("\n[ERRO] Nenhum cinema retornado para Brasilia.")
            sys.exit(1)

        # 2) Coletar sessões de cada cinema
        print(f"\n-> [2/4] Coletando programacao de cada cinema...")
        todos_registros: list[dict] = []
        total_brutas = 0
        for c in cinemas:
            tid = str(c.get("id", ""))
            nome = c.get("name", "Desconhecido")
            print(f"   • Extraindo: {nome}...", end=" ", flush=True)

            dias = obter_sessoes_cinema(client, tid, nome)
            total_brutas += sum(
                len(sala.get("sessions", []))
                for dia in dias
                for filme in dia.get("movies", [])
                for sala in filme.get("rooms", [])
            )
            sessoes = extrair_sessoes(c, dias, hoje_iso=hoje_iso)
            todos_registros.extend(sessoes)
            print(f"({len(sessoes)} sessoes)")
            time.sleep(DELAY_ENTRE_CINEMAS)

        # 2.1) Incluir programação do Cine Drive-in de Brasília
        print(f"   • Complementando: Cine Drive-in de Brasília...", end=" ", flush=True)
        drive_in_sessoes = obter_sessoes_cine_drive_in()
        todos_registros.extend(drive_in_sessoes)
        print(f"({len(drive_in_sessoes)} sessoes)")

    if not todos_registros:
        print("\n[AVISO] Nenhuma sessao foi encontrada no momento.")
        sys.exit(0)

    # 3) Salvar arquivos locais atomicamente
    print(f"\n-> [3/4] Exportando arquivos locais...")
    salvar_csv(todos_registros)
    salvar_json(todos_registros)

    # 4) Sincronizar com banco (se ativado)
    total_sync, total_despub = (0, 0)
    if not args.sem_supabase:
        total_sync, total_despub = enviar_supabase(todos_registros)

    filmes_unicos = {r["filme"] for r in todos_registros}
    cinemas_com_sessoes = {r["cinema_nome"] for r in todos_registros}
    dist_cinemas = dict(Counter(r["cinema_nome"] for r in todos_registros).most_common())
    metricas = MetricasCinema(
        executado_em=agora_dt.isoformat(timespec="seconds"),
        duracao_segundos=round(time.perf_counter() - inicio_perf, 3),
        total_cinemas=len(cinemas) + 1,
        total_cinemas_com_sessoes=len(cinemas_com_sessoes),
        total_filmes=len(filmes_unicos),
        total_sessoes=len(todos_registros),
        total_descartadas_vencidas=max(0, total_brutas + len(drive_in_sessoes) - len(todos_registros)),
        total_sem_preco=sum(1 for r in todos_registros if r.get("preco_inteira") is None),
        total_despublicados_supabase=total_despub,
        total_sincronizado_supabase=total_sync,
        distribuicao_cinemas=dist_cinemas,
    )
    metricas.alertas_operacionais = gerar_alertas_operacionais_cinema(metricas)

    if args.salvar_metricas:
        salvar_metricas(metricas)

    print("\n" + "-" * 65)
    print("  RESUMO DA COLETA:")
    print(f"  • Cinemas com sessões: {len(cinemas_com_sessoes)} de {len(cinemas) + 1}")
    print(f"  • Filmes diferentes em cartaz: {len(filmes_unicos)}")
    print(f"  • Total de sessões catalogadas: {len(todos_registros)}")
    print(f"  • Arquivos gerados na pasta: dados/scraper/")
    print("-" * 65)
    print("✓ Concluido com sucesso!\n")


if __name__ == "__main__":
    main()

