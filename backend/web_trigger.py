"""Gatilho "o catálogo basta?" em MODO SOMBRA (etapa 2 do ADR-003).

Decide se uma pergunta sobre passeio fixo IRIA à busca web, combinando três
sinais — nunca só a similaridade:

1. local: o local citado foi identificado entre os passeios recuperados?
2. campo: o campo pedido (preço, horário...) está preenchido no cadastro?
3. similaridade: o melhor resultado do RAG passa do limiar do gatilho?

Nesta fase o gatilho só registra a decisão em log JSON. Não chama rede, não
altera a resposta e não envia nada para fora (WEB_FALLBACK_ENABLED continua
false e não tem efeito). Os logs contêm somente a decisão e suas métricas.

Pontos de extensão para as etapas bloqueadas (cache e gravação no RAG):
`DecisaoGatilho.consulta` é o objeto que um provedor de busca receberia; um
cache futuro pode usar `consulta.texto()` como chave sem mudar este módulo.
"""

from __future__ import annotations

from collections.abc import Sequence
import csv
from dataclasses import dataclass
from functools import lru_cache
import json
import logging
import os
from time import perf_counter
from typing import Literal

from pydantic import BaseModel, Field

from .config import ROOT
from .contracts import Tour
from .grounding import normalized
from .intent import ConsultaExterna, ResultadoIntencao, classificar

logger = logging.getLogger("uvicorn.error")

# A web só ajuda com dados que sites oficiais costumam publicar. Duração e
# adequação infantil não entram: o projeto não infere esses campos (ADR-002).
CAMPOS_BUSCAVEIS = {"preco_entrada", "preco_minimo", "preco_maximo", "horarios", "endereco", "acessibilidade"}
SEM_COBERTURA_BUSCAVEIS = {"alimentacao", "servicos_no_local", "libras", "programacao_permanente"}
VAZIOS = {"", "nao informado", "nao informada", "desconhecido", "desconhecida", "null", "none",
          "nao confirmado", "nao confirmada"}

# Calibrado com a semana 3: a menor similaridade do primeiro resultado numa
# pergunta que o catálogo responde foi 0,397 (AJU-05). Abaixo de 0,35, nenhuma.
LIMIAR_PADRAO = 0.35

Sinal = Literal["escopo", "local", "campo", "similaridade", "intencao"]


@dataclass(frozen=True)
class ConfigGatilho:
    sombra: bool = True
    limiar_similaridade: float = LIMIAR_PADRAO
    # Reservado para a etapa 6. Hoje não tem efeito: nada vai à web.
    web_fallback_enabled: bool = False

    @classmethod
    def from_env(cls) -> ConfigGatilho:
        def flag(nome, padrao):
            return os.getenv(nome, padrao).strip().lower() in {"1", "true", "sim", "yes"}

        limiar = float(os.getenv("WEB_TRIGGER_MIN_SIMILARITY", str(LIMIAR_PADRAO)))
        if not 0 <= limiar <= 1:
            raise ValueError("WEB_TRIGGER_MIN_SIMILARITY deve ficar entre 0 e 1.")
        return cls(sombra=flag("WEB_TRIGGER_SHADOW", "true"), limiar_similaridade=limiar,
                   web_fallback_enabled=flag("WEB_FALLBACK_ENABLED", "false"))


class DecisaoGatilho(BaseModel):
    iria_para_web: bool
    sinal_decisivo: Sinal
    motivo: str
    intencao: str
    motivo_intencao: str
    local_status: str | None = None
    campos_pedidos: list[str] = Field(default_factory=list)
    campos_vazios: list[str] = Field(default_factory=list)
    campos_sem_cobertura: list[str] = Field(default_factory=list)
    similaridade_max: float | None = None
    limiar: float
    consulta: ConsultaExterna | None = None

    def para_log(self) -> dict:
        """Registra apenas sinais, sem nomes extraídos ou texto da consulta."""
        return self.model_dump(exclude={"consulta"})


@lru_cache(maxsize=1)
def _nomes_de_locais_do_df() -> dict[str, str]:
    caminho = ROOT / "dados/catalogo/locais-fixos/catalogo_locais_fixos.csv"
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        nomes = {normalized(linha["nome"]): linha["nome"] for linha in csv.DictReader(arquivo)}
    # Formas usuais dos nomes do inventário, com o cadastro como referência.
    for variante, chave in (("museu da imprensa nacional", "museu da imprensa"),
                            ("parque saburo onoyama", "parque ecologico saburo onoyama")):
        if chave in nomes:
            nomes[variante] = nomes[chave]
    return nomes


def campo_vazio(tour: Tour, campo: str) -> bool:
    if campo in {"preco_entrada", "preco_minimo", "preco_maximo"}:
        regra = normalized(tour.regras_preco or "")
        if campo == "preco_entrada":
            return tour.preco_minimo is None and tour.preco_maximo is None and regra in VAZIOS
        return getattr(tour, campo) is None and regra in VAZIOS
    if campo == "duracao_estimada_minutos":
        return not tour.duracao_estimada_minutos or tour.duracao_estimada_minutos <= 0
    if campo == "adequado_criancas":
        return tour.adequado_criancas is None
    valor = getattr(tour, campo, None)
    return valor is None or normalized(str(valor)) in VAZIOS


def avaliar(mensagem: str, resultados: Sequence[tuple[Tour, float | None]], status_busca: str,
            config: ConfigGatilho = ConfigGatilho(), *,
            intencao: ResultadoIntencao | None = None) -> DecisaoGatilho:
    """Decide (sem efeitos colaterais) se o catálogo basta para a pergunta.

    `resultados` são os passeios recuperados pelo RAG, com a similaridade de cada um.
    """
    tours = [tour for tour, _ in resultados]
    intencao = intencao or classificar(mensagem, tours)
    similaridades = [s for _, s in resultados if s is not None]
    sim_max = max(similaridades) if similaridades else None
    base = dict(intencao=intencao.intencao, motivo_intencao=intencao.motivo,
                similaridade_max=None if sim_max is None else round(sim_max, 4),
                limiar=config.limiar_similaridade)

    if intencao.motivo == "fora_do_df":
        # Guardrail de escopo: o BSBora só cobre o Distrito Federal. Nunca vai à web.
        return DecisaoGatilho(iria_para_web=False, sinal_decisivo="escopo",
                              motivo="fora_do_escopo_df", **base)
    if intencao.intencao != "passeio_fixo" or intencao.criterios is None:
        return DecisaoGatilho(iria_para_web=False, sinal_decisivo="intencao",
                              motivo=f"nao_aplicavel_{intencao.intencao}", **base)

    criterios = intencao.criterios
    base.update(local_status=criterios.local_status, campos_pedidos=list(criterios.campos),
                campos_sem_cobertura=list(criterios.campos_sem_cobertura))

    def decisao(iria: bool, sinal: Sinal, motivo: str, **extra) -> DecisaoGatilho:
        consulta = ConsultaExterna.de_criterios(criterios) if iria else None
        if iria and consulta is None:
            return DecisaoGatilho(iria_para_web=False, sinal_decisivo=sinal,
                                  motivo="criterios_insuficientes", **base, **extra)
        return DecisaoGatilho(iria_para_web=iria, sinal_decisivo=sinal, motivo=motivo, consulta=consulta,
                              **base, **extra)

    # Sinal 1: local.
    if criterios.local_status == "ambiguo":
        return decisao(False, "local", "local_ambiguo_pede_esclarecimento")
    if criterios.local_status == "mencionado_nao_recuperado":
        nome = _nomes_de_locais_do_df().get(normalized(criterios.local or ""))
        if nome is None:
            return decisao(False, "escopo", "local_sem_escopo_confirmado")
        criterios = criterios.model_copy(update={"local": nome})
        return decisao(True, "local", "local_nao_recuperado")
    if criterios.local_status == "identificado":
        # Sinal 2: campo, conferido no cadastro do local identificado.
        selecionados = [t for t in tours if t.codigo in criterios.local_codigos]
        vazios = [c for c in criterios.campos if any(campo_vazio(t, c) for t in selecionados)]
        sem_cobertura = [c for c in criterios.campos_sem_cobertura if c in SEM_COBERTURA_BUSCAVEIS]
        if sem_cobertura:
            return decisao(True, "campo", "campo_fora_do_esquema", campos_vazios=vazios)
        if any(c in CAMPOS_BUSCAVEIS for c in vazios):
            return decisao(True, "campo", "campo_vazio", campos_vazios=vazios)
        if vazios:
            return decisao(False, "campo", "campo_vazio_nao_buscavel", campos_vazios=vazios)
        return decisao(False, "campo", "catalogo_responde")

    # Sem local citado (recomendação): o sinal 3 decide, junto com o status da busca.
    if status_busca != "ok" or sim_max is None:
        return decisao(True, "similaridade", "sem_resultado_rag")
    if sim_max < config.limiar_similaridade:
        return decisao(True, "similaridade", "similaridade_baixa")
    return decisao(False, "similaridade", "similaridade_suficiente")


def registrar_sombra(mensagem: str, retrieval, config: ConfigGatilho | None = None, *,
                     request_id: str | None = None) -> DecisaoGatilho | None:
    """Ponto único de chamada para o assistant.py. Nunca levanta exceção.

    `retrieval` é o SearchResult guardado no ReplyTrace (None quando não houve
    busca: catálogo demo, saudação, calendário, agendamento). A mensagem é usada
    só para classificar, em memória; o log omite a mensagem e a consulta.

    Cada pergunta com busca gera exatamente uma linha "web_trigger_shadow", com
    "com_busca": true, então a taxa real de acionamento sai só desses logs (ver
    taxa_de_acionamento). O request_id liga a linha ao log "chat_response".
    """
    try:
        config = config or ConfigGatilho.from_env()
        if not config.sombra or retrieval is None:
            return None
        from .contracts import parse_tour

        inicio = perf_counter()
        resultados = [(parse_tour(m.metadata), m.similarity) for m in retrieval.matches]
        decisao = avaliar(mensagem, resultados, retrieval.status, config)
        logger.info(json.dumps({"event": "web_trigger_shadow", "request_id": request_id, "com_busca": True,
                                **decisao.para_log(),
                                "elapsed_ms": round((perf_counter() - inicio) * 1000, 2)},
                               ensure_ascii=False))
        return decisao
    except Exception as exc:  # O modo sombra não pode afetar a resposta ao usuário.
        logger.warning(json.dumps({"event": "web_trigger_shadow_error", "error": type(exc).__name__}))
        return None


def taxa_de_acionamento(linhas) -> dict:
    """Taxa real = perguntas que iriam à web / perguntas com busca, a partir dos logs.

    Aceita linhas de texto do log (ignora o que não for JSON "web_trigger_shadow").
    """
    eventos = []
    for linha in linhas:
        inicio = linha.find("{")
        if inicio < 0:
            continue
        try:
            dados = json.loads(linha[inicio:])
        except ValueError:
            continue
        if isinstance(dados, dict) and dados.get("event") == "web_trigger_shadow":
            eventos.append(dados)
    web = [e for e in eventos if e.get("iria_para_web")]
    passeios = [e for e in eventos if e.get("intencao") == "passeio_fixo"]
    contar = lambda chave, itens: dict(sorted(  # noqa: E731
        ((k, sum(1 for e in itens if e.get(chave) == k)) for k in {e.get(chave) for e in itens}),
        key=lambda kv: -kv[1]))
    return {
        "perguntas_com_busca": len(eventos),
        "iriam_a_web": len(web),
        "taxa": round(len(web) / len(eventos), 4) if eventos else None,
        "taxa_entre_passeios_fixos": round(len(web) / len(passeios), 4) if passeios else None,
        "por_intencao": contar("intencao", eventos),
        "por_motivo_web": contar("motivo", web),
        "fora_do_escopo_df": sum(1 for e in eventos if e.get("motivo") == "fora_do_escopo_df"),
        "locais_sem_escopo_confirmado": sum(1 for e in eventos if e.get("motivo") == "local_sem_escopo_confirmado"),
    }
