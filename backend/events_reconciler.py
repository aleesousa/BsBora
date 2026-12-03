"""Módulo de Conciliação de Eventos Multimodal (Semana 5 — BSBora).

Cruza dados estruturados extraídos de cartazes e prints de eventos (via OCR)
com o catálogo unificado de eventos de Brasília (Supabase e snapshots locais).

Identifica procedência de horários e preços, tratando os 4 cenários canônicos:
1. Evento confirmado (dados do cartaz e catálogo compatíveis/validados).
2. Divergência detectada (preço ou horário diferente entre cartaz e catálogo).
3. Evento ausente no catálogo (avaliação preliminar baseada no cartaz).
4. Preço cortado / desconhecido (requer confirmação explícita ou imagem nítida).
"""

from __future__ import annotations

import logging
import re
import unicodedata
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from typing import Any, Literal, Union
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .contracts import CinemaTour, EventTour, Tour, today_local

logger = logging.getLogger("bsbora.events_reconciler")
TZ_BRASILIA = ZoneInfo("America/Sao_Paulo")

CatalogItem = Union[CinemaTour, EventTour, Tour]

ALIAS_LOCAIS_RECONCILIACAO: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ccbb", ("ccbb", "centro cultural banco do brasil")),
    ("caixa-cultural", ("caixa cultural", "teatro da caixa")),
    ("renato-russo", ("renato russo", "espaco cultural 508 sul")),
    ("cine-brasilia", ("cine brasilia", "cinema brasilia")),
    ("cine-cultura-liberty", ("cine cultura", "liberty mall")),
    ("cine-drive-in", ("cine drive in", "cine drive-in", "autodromo")),
    ("ulysses-guimaraes", ("ulysses guimaraes", "centro de convencoes")),
    ("mane-garrincha", ("mane garrincha", "arena brb", "estadio nacional")),
    ("museu-nacional", ("museu nacional", "museu da republica")),
    ("teatro-nacional", ("teatro nacional", "claudio santoro")),
    ("teatro-bancarios", ("teatro dos bancarios",)),
    ("sesi-lab", ("sesi lab", "sesilab")),
    ("planetario", ("planetario",)),
    ("quituart", ("quituart",)),
    ("kinoplex-parkshopping", ("kinoplex parkshopping", "parkshopping")),
    ("kinoplex-boulevard", ("kinoplex boulevard", "boulevard shopping")),
    ("kinoplex-patio", ("kinoplex patio", "patio brasil")),
    ("cinemark-pier-21", ("cinemark pier", "pier 21")),
    ("cinemark-taguatinga", ("cinemark taguatinga", "taguatinga shopping")),
    ("cine-araujo", ("cine araujo", "venancio shopping")),
    ("cinesystem", ("cinesystem", "casa park", "casapark")),
    ("cineflix-jk", ("cineflix", "jk shopping")),
)


class StatusConciliacao(str, Enum):
    """Classificação do resultado do cruzamento entre cartaz e catálogo."""

    CONFIRMADO = "confirmado"
    DIVERGENCIA = "divergencia"
    AUSENTE_NO_CATALOGO = "ausente"
    PRECO_DESCONHECIDO = "preco_desconhecido"


class DadosCartaz(BaseModel):
    """Dados estruturados de um evento extraídos do cartaz via OCR."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    nome_evento: str
    data: date | str | None = None
    local: str | None = None
    sessoes: list[str | time] = Field(default_factory=list)
    preco_ingresso: Decimal | float | int | str | None = None
    preco_cortado: bool = False
    texto_bruto_ocr: str | None = None

    @model_validator(mode="before")
    @classmethod
    def preparar_dados(cls, data: Any) -> Any:
        if hasattr(data, "to_dados_cartaz"):
            return data.to_dados_cartaz()
        return data


class DetalheDivergencia(BaseModel):
    """Especificação de um ponto de divergência entre o anúncio do cartaz e o catálogo."""

    campo: Literal["preco", "horario", "data", "local"]
    valor_cartaz: str
    valor_catalogo: str
    mensagem: str


class ResultadoConciliacao(BaseModel):
    """Resultado final da conciliação para consumo do Agente Planejador e UI."""

    model_config = ConfigDict(str_strip_whitespace=True)

    status: StatusConciliacao
    evento_cartaz: DadosCartaz
    evento_catalogo: CatalogItem | None = Field(default=None, union_mode="smart")

    # Preço conciliado e procedência
    preco_estimado: Decimal | None = None
    origem_preco: Literal["catalogo", "cartaz", "divergente", "desconhecido"]

    # Sessões/Horários disponíveis e procedência
    sessoes_disponiveis: list[time] = Field(default_factory=list)
    origem_horario: Literal["catalogo", "cartaz", "divergente", "desconhecido"]

    # Divergências detalhadas
    divergencias: list[DetalheDivergencia] = Field(default_factory=list)

    # Comunicação transparente e orientações ao usuário
    mensagem_status: str
    precisa_confirmacao: bool = False
    campos_para_confirmar: list[str] = Field(default_factory=list)

    @property
    def preco_formatado(self) -> str:
        if self.preco_estimado is not None:
            return f"R$ {self.preco_estimado:.2f}"
        return "Valor sob consulta"

    def selecionar_sessao_apos(self, limite_horario: time) -> time | None:
        """Retorna a primeira sessão disponível estritamente igual ou posterior ao horário informado."""
        for s in sorted(self.sessoes_disponiveis):
            if s >= limite_horario:
                return s
        return None


def parse_data_cartaz(raw: Any) -> date | None:
    """Normaliza datas em string ISO ou DD/MM/YYYY para datetime.date."""
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    if isinstance(raw, str):
        s = raw.strip()
        if not s:
            return None
        try:
            return date.fromisoformat(s[:10])
        except ValueError:
            pass
        m = re.search(r"\b([0-3]?\d)[/-]([01]?\d)[/-](20\d{2}|\d{2})\b", s)
        if m:
            dia, mes, ano_raw = int(m.group(1)), int(m.group(2)), int(m.group(3))
            ano = ano_raw + 2000 if ano_raw < 100 else ano_raw
            try:
                return date(ano, mes, dia)
            except ValueError:
                return None
    return None


def parse_horario_sessao(raw: Any) -> time | None:
    """Normaliza expressões de horários comuns em cartazes para datetime.time."""
    if isinstance(raw, time):
        return raw
    if not raw or not isinstance(raw, str):
        return None

    s = raw.strip().lower()
    # Padrões: '16h', '19h', '16:00', '19:30', '16h30', '20:15'
    m = re.search(r"(\d{1,2})(?:h|:)?(\d{2})?", s)
    if m:
        h = int(m.group(1))
        minuto = int(m.group(2) or 0)
        if 0 <= h <= 23 and 0 <= minuto <= 59:
            return time(h, minuto)
    return None


def parse_preco_reais(raw: Any) -> Decimal | None:
    """Converte números, strings com 'R$', vírgulas e pontos em Decimal monetário."""
    if raw is None:
        return None
    if isinstance(raw, (int, float, Decimal)):
        try:
            val = Decimal(str(raw))
            if val >= 0:
                return val.quantize(Decimal("0.01"))
        except Exception:
            return None
    if isinstance(raw, str):
        s = raw.strip().replace("R$", "").replace("r$", "").replace(" ", "")
        # Troca separador brasileiro para decimal
        if "," in s and "." in s:
            s = s.replace(".", "").replace(",", ".")
        elif "," in s:
            s = s.replace(",", ".")
        try:
            val = Decimal(s)
            if val >= 0:
                return val.quantize(Decimal("0.01"))
        except Exception:
            return None
    return None


def _normalizar_sem_acento(texto: str | None) -> str:
    if not texto:
        return ""
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("utf-8").lower().strip()


def _chave_titulo(texto: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", _normalizar_sem_acento(texto)))


def _normalizar_local_canonico(texto: str | None) -> str | None:
    norm = re.sub(r"[^a-z0-9\s-]", " ", _normalizar_sem_acento(texto))
    norm = re.sub(r"\s+", " ", norm).strip()
    if not norm:
        return None
    for canone, variantes in ALIAS_LOCAIS_RECONCILIACAO:
        if any(var in norm for var in variantes):
            return canone
    return None


def _tokenizar_texto(texto: str | None) -> set[str]:
    """Extrai conjunto de tokens normalizados sem acentos e stop words para fuzzy match."""
    if not texto:
        return set()
    norm = _normalizar_sem_acento(texto)
    tokens = re.findall(r"\b[a-z0-9]{3,}\b", norm)
    stop_words = {
        "para", "com", "show", "evento", "festival", "brasilia",
        "edicao", "espaco", "cultural", "centro", "sala", "audit", "grande",
    }
    return {t for t in tokens if t not in stop_words}


def _tokenizar_local(texto: str | None) -> set[str]:
    """Extrai tokens significativos de endereço/local preservando termos como teatro/museu/ccbb."""
    if not texto:
        return set()
    norm = _normalizar_sem_acento(texto)
    tokens = re.findall(r"\b[a-z0-9]{2,}\b", norm)
    stop_words = {"de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas", "df", "brasilia"}
    return {t for t in tokens if t not in stop_words}


def calcular_similaridade(cartaz_nome: str, catalogo_nome: str, cartaz_local: str | None = None, catalogo_local: str | None = None) -> float:
    """Calcula score de similaridade Jaccard ponderado entre nome e local do evento."""
    tokens_cartaz = _tokenizar_texto(cartaz_nome)
    tokens_cat = _tokenizar_texto(catalogo_nome)

    if not tokens_cartaz or not tokens_cat:
        return 0.0

    intersecao = tokens_cartaz & tokens_cat
    uniao = tokens_cartaz | tokens_cat
    score = len(intersecao) / len(uniao)

    # Substring exata de título (com pelo menos 2 tokens significativos) confere pontuação alta
    norm_c = " ".join(sorted(tokens_cartaz))
    norm_k = " ".join(sorted(tokens_cat))
    if len(tokens_cartaz) >= 2 and len(tokens_cat) >= 2 and (norm_c in norm_k or norm_k in norm_c):
        score = max(score, 0.75)

    # Bônus por coincidência de local apenas quando há aderência relevante de título (>= 0.34)
    if score >= 0.34 and cartaz_local and catalogo_local:
        canon_c = _normalizar_local_canonico(cartaz_local)
        canon_k = _normalizar_local_canonico(catalogo_local)
        tokens_loc_c = _tokenizar_local(cartaz_local)
        tokens_loc_k = _tokenizar_local(catalogo_local)
        if (canon_c and canon_k and canon_c == canon_k) or (tokens_loc_c & tokens_loc_k):
            score += 0.20

    return min(score, 1.0)


def _extrair_metadados_item(ev: CatalogItem) -> dict[str, Any]:
    """Normaliza título, local, datas, horário e preço de EventTour, CinemaTour ou Tour."""
    if isinstance(ev, CinemaTour):
        titulo_match = ev.nome.split(" — ", 1)[0].strip() if " — " in ev.nome else ev.nome
        return {
            "titulo_match": titulo_match,
            "local_nome": ev.cinema_nome,
            "endereco": ev.endereco,
            "ra": ev.regiao_administrativa,
            "data_inicio": ev.sessao_data,
            "data_fim": ev.sessao_data,
            "horario": ev.sessao_horario,
            "preco": ev.preco_minimo,
        }
    return {
        "titulo_match": ev.nome,
        "local_nome": getattr(ev, "local_nome", None),
        "endereco": ev.endereco,
        "ra": ev.regiao_administrativa,
        "data_inicio": getattr(ev, "data_inicio", None),
        "data_fim": getattr(ev, "data_fim", None),
        "horario": getattr(ev, "hora_inicio", None),
        "preco": ev.preco_minimo,
    }


def _compatibilidade_data(cartaz_data: date | None, data_ini: date | None, data_fim: date | None) -> bool | None:
    if cartaz_data is None or data_ini is None:
        return None
    fim = data_fim or data_ini
    return data_ini <= cartaz_data <= fim


def _locais_compativeis(
    cartaz_local: str | None,
    cat_local: str | None,
    cat_endereco: str | None,
    cat_ra: str | None,
) -> bool:
    """Verifica se o local do cartaz é compatível com o local/endereço/RA do catálogo."""
    if not cartaz_local or not cartaz_local.strip():
        return True

    local_catalogo_completo = " ".join(p for p in (cat_local, cat_endereco, cat_ra) if p and p != "Não informada")
    canon_c = _normalizar_local_canonico(cartaz_local)
    canon_k_local = _normalizar_local_canonico(cat_local)
    if canon_c and canon_k_local:
        return canon_c == canon_k_local

    tokens_c = _tokenizar_local(cartaz_local)
    tokens_k = _tokenizar_local(local_catalogo_completo)
    if tokens_c & tokens_k:
        return True

    # Verifica conflito explícito de Região Administrativa (ex.: Taguatinga vs Plano Piloto)
    from .agents.weather import resolve_ra

    _, ra_c_display, _, fb_c = resolve_ra(cartaz_local)
    ra_c_norm = _normalizar_sem_acento(ra_c_display)
    ra_cat_display = cat_ra if cat_ra and cat_ra != "Não informada" else ""
    _, ra_k_display, _, fb_k = resolve_ra(ra_cat_display) if ra_cat_display else ("", "", None, True)

    if not fb_c and not fb_k and ra_c_display != ra_k_display:
        return False

    # Se o cartaz apenas nomeou a RA que coincide com a RA do catálogo, não há divergência
    tokens_ra_c = _tokenizar_local(ra_c_norm)
    if not fb_c and tokens_c and tokens_c <= tokens_ra_c:
        return True

    # Se ambos trazem nomes de estabelecimentos concretos sem intersecção, indica divergência de local
    if cat_local and _normalizar_sem_acento(cat_local) != _normalizar_sem_acento(cat_ra):
        return False

    return True


def _mesmo_local_identificado(cartaz_local: str | None, *locais_catalogo: str | None) -> bool:
    canon_cartaz = _normalizar_local_canonico(cartaz_local)
    tokens_cartaz = _tokenizar_local(cartaz_local)
    genericos = {"teatro", "cinema", "cine", "museu", "espaco", "centro", "cultural", "sala"}
    for local in locais_catalogo:
        if canon_cartaz and canon_cartaz == _normalizar_local_canonico(local):
            return True
        tokens_catalogo = _tokenizar_local(local)
        if (tokens_cartaz & tokens_catalogo) - genericos and (
            tokens_cartaz <= tokens_catalogo or tokens_catalogo <= tokens_cartaz
        ):
            return True
    return False


def _coletar_sessoes_e_preco_equivalentes(
    evento_base: CatalogItem,
    catalogo: list[CatalogItem],
    cartaz_data: date | None,
    preco_cartaz: Decimal | None,
) -> tuple[list[time], Decimal | None]:
    """Agrega sessões irmãs (ex.: múltiplas sessões de um mesmo filme no mesmo cinema/data)."""
    meta_base = _extrair_metadados_item(evento_base)
    titulo_base = _normalizar_sem_acento(meta_base["titulo_match"])
    local_base = _normalizar_sem_acento(meta_base["local_nome"] or meta_base["endereco"] or meta_base["ra"])
    data_alvo = cartaz_data if _compatibilidade_data(cartaz_data, meta_base["data_inicio"], meta_base["data_fim"]) else meta_base["data_inicio"]

    sessoes: list[time] = []
    precos_irmaos: list[Decimal] = []

    for ev in catalogo:
        meta = _extrair_metadados_item(ev)
        if _normalizar_sem_acento(meta["titulo_match"]) != titulo_base:
            continue
        local_ev = _normalizar_sem_acento(meta["local_nome"] or meta["endereco"] or meta["ra"])
        if local_base and local_ev and local_ev != local_base:
            continue
        if data_alvo is not None and meta["data_inicio"] is not None:
            if not _compatibilidade_data(data_alvo, meta["data_inicio"], meta["data_fim"]):
                continue
        if meta["horario"] is not None and meta["horario"] not in sessoes:
            sessoes.append(meta["horario"])
        if meta["preco"] is not None and meta["preco"] not in precos_irmaos:
            precos_irmaos.append(meta["preco"])

    sessoes.sort()
    cat_preco = meta_base["preco"]
    if preco_cartaz is not None and precos_irmaos:
        for p in precos_irmaos:
            if abs(preco_cartaz - p) <= Decimal("0.01"):
                cat_preco = p
                break
    return sessoes, cat_preco


def conciliar_evento_cartaz(
    dados_cartaz: DadosCartaz | dict[str, Any],
    catalogo: list[CatalogItem] | None = None,
) -> ResultadoConciliacao:
    """Realiza o cruzamento semântico entre dados do cartaz e o catálogo de eventos, cinemas e passeios do DF.

    Gera diagnóstico auditável com procedência de preço e horário, alertas de divergência
    (preço, horário, data e local) ou ausência e suporte a seleção de sessões.
    """
    if hasattr(dados_cartaz, "to_dados_cartaz"):
        cartaz = DadosCartaz.model_validate(dados_cartaz.to_dados_cartaz())
    elif isinstance(dados_cartaz, dict):
        cartaz = DadosCartaz.model_validate(dados_cartaz)
    elif not isinstance(dados_cartaz, DadosCartaz) and hasattr(dados_cartaz, "model_dump"):
        cartaz = DadosCartaz.model_validate(dados_cartaz.model_dump())
    else:
        cartaz = dados_cartaz

    cartaz_data = parse_data_cartaz(cartaz.data)

    # Normaliza sessões do cartaz
    sessoes_cartaz: list[time] = []
    for s_raw in cartaz.sessoes:
        t_parsed = parse_horario_sessao(s_raw)
        if t_parsed and t_parsed not in sessoes_cartaz:
            sessoes_cartaz.append(t_parsed)
    sessoes_cartaz.sort()

    preco_cartaz = parse_preco_reais(cartaz.preco_ingresso)

    evento_encontrado: CatalogItem | None = None
    melhor_rank: tuple[bool, bool, bool, bool, float] | None = None
    titulo_cartaz = _chave_titulo(cartaz.nome_evento)
    tokens_cartaz = _tokenizar_texto(cartaz.nome_evento)
    for ev in catalogo or ():
        meta = _extrair_metadados_item(ev)
        titulo = meta["titulo_match"]
        titulo_exato = bool(titulo_cartaz) and titulo_cartaz in {_chave_titulo(titulo), _chave_titulo(ev.nome)}
        score_titulo = calcular_similaridade(cartaz.nome_evento, titulo)
        if not titulo_exato and (score_titulo < 0.45 or len(tokens_cartaz & _tokenizar_texto(titulo)) < 2):
            continue
        mesmo_local = _mesmo_local_identificado(cartaz.local, meta["local_nome"], meta["endereco"])
        compat_local = mesmo_local or _locais_compativeis(cartaz.local, meta["local_nome"], meta["endereco"], meta["ra"])
        compat_data = _compatibilidade_data(cartaz_data, meta["data_inicio"], meta["data_fim"])
        # Uma leitura parcial de título exige confirmação independente do local.
        if not titulo_exato and (not mesmo_local or compat_data is False):
            continue

        rank = (compat_local and compat_data is not False, titulo_exato, mesmo_local, compat_data is True, score_titulo)
        if melhor_rank is None or rank > melhor_rank:
            melhor_rank, evento_encontrado = rank, ev

    divergencias: list[DetalheDivergencia] = []
    campos_para_confirmar: list[str] = []

    # =========================================================================
    # CENÁRIO 1 & 2: EVENTO LOCALIZADO NO CATÁLOGO
    # =========================================================================
    if evento_encontrado is not None:
        meta_ev = _extrair_metadados_item(evento_encontrado)
        mesmo_local = _mesmo_local_identificado(cartaz.local, meta_ev["local_nome"], meta_ev["endereco"])
        compat_local = mesmo_local or _locais_compativeis(
            cartaz.local, meta_ev["local_nome"], meta_ev["endereco"], meta_ev["ra"],
        )
        compat_data = _compatibilidade_data(cartaz_data, meta_ev["data_inicio"], meta_ev["data_fim"])
        pode_completar_cartaz = mesmo_local and compat_data is not False
        sessoes_catalogo, cat_preco = _coletar_sessoes_e_preco_equivalentes(
            evento_encontrado,
            catalogo or [evento_encontrado],
            cartaz_data,
            preco_cartaz,
        )

        # 1. Análise de Preço
        if cartaz.preco_cortado or preco_cartaz is None:
            if cat_preco is not None and pode_completar_cartaz:
                preco_estimado = cat_preco
                origem_preco: Literal["catalogo", "cartaz", "divergente", "desconhecido"] = "catalogo"
            else:
                preco_estimado = None
                origem_preco = "desconhecido"
                campos_para_confirmar.append("preco")
        else:
            if cat_preco is not None:
                # Compara os dois preços (tolerância de R$ 0.01)
                if abs(preco_cartaz - cat_preco) <= Decimal("0.01"):
                    preco_estimado = preco_cartaz
                    origem_preco = "catalogo"
                else:
                    preco_estimado = preco_cartaz
                    origem_preco = "divergente"
                    divergencias.append(
                        DetalheDivergencia(
                            campo="preco",
                            valor_cartaz=f"R$ {preco_cartaz:.2f}",
                            valor_catalogo=f"R$ {cat_preco:.2f}",
                            mensagem=(
                                f"Preço do ingresso no cartaz (R$ {preco_cartaz:.2f}) difere do "
                                f"catálogo oficial do BSBora (R$ {cat_preco:.2f})."
                            ),
                        )
                    )
                    campos_para_confirmar.append("preco")
            else:
                preco_estimado = preco_cartaz
                origem_preco = "cartaz"

        # 2. Análise de Sessões / Horários
        sessoes_disponiveis = list(sessoes_cartaz)
        if sessoes_catalogo:
            if sessoes_cartaz:
                compativel_horario = (
                    sessoes_catalogo[0] in sessoes_cartaz
                    if len(sessoes_catalogo) == 1
                    else all(s in sessoes_catalogo for s in sessoes_cartaz)
                )
                if compativel_horario:
                    origem_horario: Literal["catalogo", "cartaz", "divergente", "desconhecido"] = "catalogo"
                else:
                    origem_horario = "divergente"
                    if compat_local and compat_data is not False:
                        sessoes_disponiveis = sorted(set(sessoes_cartaz) | set(sessoes_catalogo))
                    cat_str = ", ".join(h.strftime("%H:%M") for h in sessoes_catalogo)
                    msg_horario = (
                        f"Sessões do cartaz ({', '.join(s.strftime('%H:%M') for s in sessoes_cartaz)}) "
                        f"não incluem o horário catalogado oficialmente ({cat_str})."
                        if len(sessoes_catalogo) == 1
                        else f"Sessões do cartaz ({', '.join(s.strftime('%H:%M') for s in sessoes_cartaz)}) "
                        f"divergem dos horários catalogados oficialmente ({cat_str})."
                    )
                    divergencias.append(
                        DetalheDivergencia(
                            campo="horario",
                            valor_cartaz=", ".join(s.strftime("%H:%M") for s in sessoes_cartaz),
                            valor_catalogo=cat_str,
                            mensagem=msg_horario,
                        )
                    )
                    campos_para_confirmar.append("horario")
            elif pode_completar_cartaz:
                sessoes_disponiveis = list(sessoes_catalogo)
                origem_horario = "catalogo"
            else:
                origem_horario = "desconhecido"
                campos_para_confirmar.append("horario")
        else:
            origem_horario = "cartaz" if sessoes_cartaz else "desconhecido"
            if not sessoes_cartaz:
                campos_para_confirmar.append("horario")

        # 3. Análise de Data
        cat_data_ini: date | None = meta_ev["data_inicio"]
        cat_data_fim: date | None = meta_ev["data_fim"]
        if cartaz_data is not None and cat_data_ini is not None:
            fim_efetivo = cat_data_fim or cat_data_ini
            if not (cat_data_ini <= cartaz_data <= fim_efetivo):
                data_cat_fmt = (
                    cat_data_ini.strftime("%d/%m/%Y")
                    if fim_efetivo == cat_data_ini
                    else f"{cat_data_ini.strftime('%d/%m/%Y')} a {fim_efetivo.strftime('%d/%m/%Y')}"
                )
                divergencias.append(
                    DetalheDivergencia(
                        campo="data",
                        valor_cartaz=cartaz_data.strftime("%d/%m/%Y"),
                        valor_catalogo=data_cat_fmt,
                        mensagem=(
                            f"Data informada no cartaz ({cartaz_data.strftime('%d/%m/%Y')}) "
                            f"difere do período catalogado ({data_cat_fmt})."
                        ),
                    )
                )
                campos_para_confirmar.append("data")

        # 4. Análise de Local
        if not compat_local:
            local_cat_str = meta_ev["local_nome"] or meta_ev["endereco"] or meta_ev["ra"] or "Não informado"
            divergencias.append(
                DetalheDivergencia(
                    campo="local",
                    valor_cartaz=cartaz.local,
                    valor_catalogo=local_cat_str,
                    mensagem=(
                        f"Local informado no cartaz ('{cartaz.local}') difere do "
                        f"local oficial catalogado ('{local_cat_str}')."
                    ),
                )
            )
            campos_para_confirmar.append("local")

        # 5. Definição do Status Final
        if preco_estimado is None:
            status = StatusConciliacao.PRECO_DESCONHECIDO
            mensagem_status = (
                f"O evento '{evento_encontrado.nome}' foi localizado no catálogo, mas o valor do ingresso "
                "não está legível no cartaz e não pôde ser confirmado para essa sessão. "
                "Informe o preço ou envie uma imagem mais legível."
            )
            precisa_confirmacao = True
        elif divergencias:
            status = StatusConciliacao.DIVERGENCIA
            divergencias_txt = "; ".join(d.mensagem for d in divergencias)
            mensagem_status = (
                f"Evento '{evento_encontrado.nome}' localizado com divergências: {divergencias_txt} "
                "Confirme os dados antes da finalização."
            )
            precisa_confirmacao = True
        elif not sessoes_disponiveis:
            status = StatusConciliacao.CONFIRMADO
            mensagem_status = (
                f"Evento '{evento_encontrado.nome}' localizado no catálogo, porém sem horários de sessão definidos "
                "no cartaz nem no catálogo. Confirme o horário antes de escolher sua saída."
            )
            precisa_confirmacao = True
        else:
            status = StatusConciliacao.CONFIRMADO
            mensagem_status = (
                f"Evento '{evento_encontrado.nome}' confirmado no catálogo oficial do BSBora. "
                "Programação, horários e valores validados."
            )
            precisa_confirmacao = False

        return ResultadoConciliacao(
            status=status,
            evento_cartaz=cartaz,
            evento_catalogo=evento_encontrado,
            preco_estimado=preco_estimado,
            origem_preco=origem_preco,
            sessoes_disponiveis=sessoes_disponiveis,
            origem_horario=origem_horario,
            divergencias=divergencias,
            mensagem_status=mensagem_status,
            precisa_confirmacao=precisa_confirmacao,
            campos_para_confirmar=campos_para_confirmar,
        )

    # =========================================================================
    # CENÁRIO 3 & 4: EVENTO AUSENTE DO CATÁLOGO
    # =========================================================================
    if not sessoes_cartaz:
        campos_para_confirmar.append("horario")
    if not cartaz.local or not str(cartaz.local).strip():
        campos_para_confirmar.append("local")

    if cartaz.preco_cortado or preco_cartaz is None:
        return ResultadoConciliacao(
            status=StatusConciliacao.PRECO_DESCONHECIDO,
            evento_cartaz=cartaz,
            evento_catalogo=None,
            preco_estimado=None,
            origem_preco="desconhecido",
            sessoes_disponiveis=sessoes_cartaz,
            origem_horario="cartaz" if sessoes_cartaz else "desconhecido",
            divergencias=[],
            mensagem_status=(
                f"O evento '{cartaz.nome_evento}' não foi encontrado no catálogo oficial e o preço do ingresso "
                "está cortado ou ilegível no cartaz. Por favor, envie uma imagem mais nítida ou informe o valor do ingresso."
            ),
            precisa_confirmacao=True,
            campos_para_confirmar=["preco", *campos_para_confirmar],
        )

    pendencias_extras = ""
    if not sessoes_cartaz:
        pendencias_extras += " Os horários das sessões não estão legíveis no cartaz; confirme o horário desejado."
    if not cartaz.local or not str(cartaz.local).strip():
        pendencias_extras += " O local não foi identificado no cartaz; informe o endereço/local para estimar o transporte."

    return ResultadoConciliacao(
        status=StatusConciliacao.AUSENTE_NO_CATALOGO,
        evento_cartaz=cartaz,
        evento_catalogo=None,
        preco_estimado=preco_cartaz,
        origem_preco="cartaz",
        sessoes_disponiveis=sessoes_cartaz,
        origem_horario="cartaz" if sessoes_cartaz else "desconhecido",
        divergencias=[],
        mensagem_status=(
            f"Evento '{cartaz.nome_evento}' não consta no catálogo oficial do BSBora. "
            "Avaliação preliminar realizada com base exclusiva nos dados do cartaz. "
            f"A programação e os valores aguardam confirmação oficial.{pendencias_extras}"
        ),
        precisa_confirmacao=True,
        campos_para_confirmar=["evento_nao_catalogado", *campos_para_confirmar],
    )


def locais_osm_para_catalog_items(docs: list[dict[str, Any]]) -> list[CatalogItem]:
    """Converte registros de `locais_osm` (ou `stores.py`) em `CatalogItem` para conciliação de cartazes."""
    itens: list[CatalogItem] = []
    for doc in docs:
        meta = doc.get("metadata") if isinstance(doc.get("metadata"), dict) else doc
        codigo = str(meta.get("codigo") or meta.get("id_evento") or "").strip()
        nome = str(meta.get("nome") or meta.get("nome_evento") or doc.get("title") or "").strip()
        if not codigo or not nome:
            continue
        itens.append(
            CatalogItem(
                codigo=codigo,
                nome=nome,
                descricao=str(meta.get("categoria") or meta.get("subcategoria") or "Local OSM").strip(),
                categoria=str(meta.get("categoria") or "Lazer e Gastronomia").strip(),
                regiao_administrativa=str(meta.get("regiao_administrativa") or "Plano Piloto").strip(),
                endereco=meta.get("endereco") or None,
                horarios=str(meta.get("horarios") or meta.get("horario_funcionamento") or "Horário sob consulta").strip(),
                preco_minimo=None,
                fonte_url=str(meta.get("url_evento") or f"https://www.openstreetmap.org/").strip(),
                origem_tabela="locais_osm",
                fonte="osm_overpass",
                local_nome=nome,
                gratuito=bool(meta.get("gratuito", False)),
            )
        )
    return itens

