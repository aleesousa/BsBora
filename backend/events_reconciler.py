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
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .contracts import EventTour, today_local

logger = logging.getLogger("bsbora.events_reconciler")
TZ_BRASILIA = ZoneInfo("America/Sao_Paulo")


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
    evento_catalogo: EventTour | None = None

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


def _tokenizar_texto(texto: str | None) -> set[str]:
    """Extrai conjunto de tokens normalizados sem acentos e stop words para fuzzy match."""
    if not texto:
        return set()
    norm = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("utf-8").lower()
    tokens = re.findall(r"\b[a-z0-9]{3,}\b", norm)
    stop_words = {
        "para", "com", "show", "evento", "festival", "brasilia", "teatro",
        "edicao", "espaco", "cultural", "centro", "sala", "audit", "grande",
    }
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

    # Bônus por coincidência de local
    if cartaz_local and catalogo_local:
        tokens_loc_c = _tokenizar_texto(cartaz_local)
        tokens_loc_k = _tokenizar_texto(catalogo_local)
        if tokens_loc_c & tokens_loc_k:
            score += 0.20

    return min(score, 1.0)


def conciliar_evento_cartaz(
    dados_cartaz: DadosCartaz | dict[str, Any],
    catalogo: list[EventTour] | None = None,
) -> ResultadoConciliacao:
    """Realiza o cruzamento semântico entre dados do cartaz e o catálogo de eventos do DF.

    Gera diagnóstico auditável com procedência de preço e horário, alertas de divergência
    ou ausência e suporte a seleção de sessões.
    """
    if hasattr(dados_cartaz, "to_dados_cartaz"):
        cartaz = DadosCartaz.model_validate(dados_cartaz.to_dados_cartaz())
    elif isinstance(dados_cartaz, dict):
        cartaz = DadosCartaz.model_validate(dados_cartaz)
    elif not isinstance(dados_cartaz, DadosCartaz) and hasattr(dados_cartaz, "model_dump"):
        cartaz = DadosCartaz.model_validate(dados_cartaz.model_dump())
    else:
        cartaz = dados_cartaz

    # Normaliza sessões do cartaz
    sessoes_cartaz: list[time] = []
    for s_raw in cartaz.sessoes:
        t_parsed = parse_horario_sessao(s_raw)
        if t_parsed and t_parsed not in sessoes_cartaz:
            sessoes_cartaz.append(t_parsed)
    sessoes_cartaz.sort()

    preco_cartaz = parse_preco_reais(cartaz.preco_ingresso)

    # Busca melhor correspondência no catálogo
    melhor_evento: EventTour | None = None
    melhor_score = 0.0

    if catalogo:
        for ev in catalogo:
            score = calcular_similaridade(
                cartaz_nome=cartaz.nome_evento,
                catalogo_nome=ev.nome,
                cartaz_local=cartaz.local,
                catalogo_local=ev.local_nome or ev.endereco,
            )
            if score > melhor_score:
                melhor_score = score
                melhor_evento = ev

    limiar_reconhecimento = 0.45
    evento_encontrado = melhor_evento if melhor_score >= limiar_reconhecimento else None

    divergencias: list[DetalheDivergencia] = []
    campos_para_confirmar: list[str] = []

    # =========================================================================
    # CENÁRIO 1 & 2: EVENTO LOCALIZADO NO CATÁLOGO
    # =========================================================================
    if evento_encontrado is not None:
        cat_preco = evento_encontrado.preco_minimo
        cat_horario = evento_encontrado.hora_inicio

        # 1. Análise de Preço
        if cartaz.preco_cortado or preco_cartaz is None:
            if cat_preco is not None:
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
        if cat_horario:
            if sessoes_cartaz:
                if cat_horario in sessoes_cartaz:
                    origem_horario: Literal["catalogo", "cartaz", "divergente", "desconhecido"] = "catalogo"
                else:
                    origem_horario = "divergente"
                    sessoes_disponiveis.append(cat_horario)
                    sessoes_disponiveis.sort()
                    divergencias.append(
                        DetalheDivergencia(
                            campo="horario",
                            valor_cartaz=", ".join(s.strftime("%H:%M") for s in sessoes_cartaz),
                            valor_catalogo=cat_horario.strftime("%H:%M"),
                            mensagem=(
                                f"Sessões do cartaz ({', '.join(s.strftime('%H:%M') for s in sessoes_cartaz)}) "
                                f"não incluem o horário catalogado oficialmente ({cat_horario.strftime('%H:%M')})."
                            ),
                        )
                    )
                    campos_para_confirmar.append("horario")
            else:
                sessoes_disponiveis = [cat_horario]
                origem_horario = "catalogo"
        else:
            origem_horario = "cartaz" if sessoes_cartaz else "desconhecido"

        # 3. Definição do Status Final
        if preco_estimado is None:
            status = StatusConciliacao.PRECO_DESCONHECIDO
            mensagem_status = (
                f"O evento '{evento_encontrado.nome}' foi localizado no catálogo, mas o valor do ingresso "
                "está cortado no cartaz e não informado no catálogo. Por favor, informe o preço para planejar com custos."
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
            campos_para_confirmar=["preco"],
        )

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
            "A programação e os valores aguardam confirmação oficial."
        ),
        precisa_confirmacao=True,
        campos_para_confirmar=["evento_nao_catalogado"],
    )

