"""Horários e disponibilidade dos passeios do Planejador."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, time, timedelta
import re
from zoneinfo import ZoneInfo

from ...contracts import period_for_hour
from ...errors import AssistantError
from ..contracts import EventCandidate
from ..events import normalize_text
from .agents import periodo_pedido
from .llm import EtapaLLM, LLMError, MARCOS_ROTEIRO
from .schemas import ItineraryStep, PlanRequest, TransportEstimate

BRASILIA = ZoneInfo("America/Sao_Paulo")
PERIODOS = {"manha": (0, 12), "tarde": (12, 18), "noite": (18, 24)}
DIAS = ("seg", "ter", "qua", "qui", "sex", "sab", "dom")
DIA_SEMANA = r"\b(seg(?:undas?)?|ter(?:cas?)?|qua(?:rtas?)?|qui(?:ntas?)?|sex(?:tas?)?|sab(?:ados?)?|dom(?:ingos?)?)(?:-feiras?)?\b"
FAIXA_DIAS = re.compile(rf"{DIA_SEMANA}(?:\s+(?:a|ate)\s+{DIA_SEMANA})?")
HORA = r"(?:[01]?\d|2[0-4])(?:h[0-5]\d?|:[0-5]\d|h)"
HORARIO_FUNCIONAMENTO = re.compile(
    rf"(?P<dias>.*?)\b(?P<abre>{HORA})\s*(?:[-–—]|a|as|ate)\s*(?P<fecha>{HORA})"
    rf"(?:\s*(?:\(entrada ate (?P<limite>{HORA})\)|[,;]\s*(?:entrada|bilheteria|entrada e venda de ingressos)"
    rf" ate (?P<limite_avulso>{HORA})))?"
)


@dataclass(frozen=True)
class JanelaVisita:
    saida_minima: int
    chegada_minima: int
    chegada_maxima: int
    fim_visita_maximo: int
    retorno_maximo: int


@dataclass(frozen=True)
class AgendaPasseio:
    deslocamento: int
    duracao: int
    janelas: list[JanelaVisita]


def _minutos(hora: str) -> int:
    horas, minutos = hora.replace("h", ":").split(":")
    return int(horas) * 60 + int(minutos or 0)


def _dias_mencionados(texto: str) -> set[int]:
    dias = set()
    for primeiro, ultimo in FAIXA_DIAS.findall(texto):
        inicio = DIAS.index(primeiro[:3])
        fim = DIAS.index(ultimo[:3]) if ultimo else inicio
        dias.update((inicio + i) % 7 for i in range((fim - inicio) % 7 + 1))
    return dias


def _funcionamento(horarios: str | None, dia_semana: int) -> Iterator[tuple[int, int, int]]:
    texto = normalize_text(horarios)
    if re.search(r"suspens|interditad|temporariamente fechad|agendament|agendad[oa]|"
                 r"reserva obrigatoria|exceto feriado|sem visita durante", texto):
        return
    if re.fullmatch(r"(?:aberto )?24\s*(?:h|horas)(?: todos os dias)?\.?", texto):
        yield 0, 1440, 1440
        return
    trechos = re.split(r"[.\n]|;(?!\s*(?:entrada|bilheteria)\b)", texto)
    faixas = []
    for trecho in filter(None, map(str.strip, trechos)):
        if re.search(r"\bfechad[oa]s?\b", trecho):
            dias_fechados = _dias_mencionados(trecho)
            if not dias_fechados or dia_semana in dias_fechados:
                return
            continue
        faixa = HORARIO_FUNCIONAMENTO.fullmatch(trecho)
        if faixa is None:
            return
        dias = faixa["dias"]
        sobra = FAIXA_DIAS.sub("", dias)
        if re.sub(r"\b(?:de|das|aos|e|feriados?|abre|abert[oa]|diariamente|todos os dias)\b|[\s,]", "", sobra):
            return
        dias_abertos = _dias_mencionados(dias)
        if (dias_abertos and dia_semana not in dias_abertos) or (not dias_abertos and "feriado" in dias):
            continue
        abre, fecha = _minutos(faixa["abre"]), _minutos(faixa["fecha"])
        limite = _minutos(faixa["limite"] or faixa["limite_avulso"] or faixa["fecha"])
        if not 0 <= abre < fecha <= 1440 or not abre <= limite <= fecha:
            return
        faixas.append((abre, fecha, limite))
    yield from faixas


def _janelas_visita(pedido: PlanRequest, agora: datetime, faixas: list[tuple[int, int, int]],
                    deslocamento: int, duracao: int) -> list[JanelaVisita]:
    if pedido.data < agora.date():
        return []
    minuto_atual = 0
    if pedido.data == agora.date():
        minuto_atual = agora.hour * 60 + agora.minute + bool(agora.second or agora.microsecond)
    inicio_periodo, fim_periodo = PERIODOS.get(periodo_pedido(pedido.mensagem), (0, 24))
    duracao_minima = max(duracao, 1)
    ocupados = [(a * 60, b * 60) for periodo, (a, b) in PERIODOS.items() if periodo in pedido.periodos_ocupados]
    limites = [(0, 0), *ocupados, (1440, 1440)]
    janelas = []
    for (_, livre), (ocupado, _) in zip(limites, limites[1:]):
        saida_minima = max(livre, minuto_atual)
        retorno_maximo = min(ocupado, 1439)
        for abre, fecha, limite_entrada in faixas:
            chegada_minima = max(abre, inicio_periodo * 60, saida_minima + deslocamento)
            fim_visita_maximo = min(fecha, retorno_maximo - deslocamento)
            chegada_maxima = min(limite_entrada, fim_periodo * 60 - 1, fim_visita_maximo - duracao_minima)
            if chegada_minima <= chegada_maxima:
                janelas.append(JanelaVisita(saida_minima, chegada_minima, chegada_maxima,
                                           fim_visita_maximo, retorno_maximo))
    return sorted(janelas, key=lambda janela: janela.chegada_minima)


def agenda_passeio(candidato: EventCandidate, transporte: TransportEstimate | None, pedido: PlanRequest,
                   agora: datetime) -> tuple[AgendaPasseio | None, list[str]]:
    prefixo = "Não foi possível confirmar um horário para o passeio."
    if pedido.data < agora.date():
        return None, [f"{prefixo} A data solicitada já passou."]
    if ((candidato.data_inicio and pedido.data < candidato.data_inicio)
            or (candidato.data_fim and pedido.data > candidato.data_fim)):
        return None, [f"{prefixo} A data solicitada está fora da disponibilidade cadastrada."]

    faixas = list(_funcionamento(candidato.horarios, pedido.data.weekday()))
    duracao = candidato.duracao_estimada_minutos
    deslocamento = transporte.tempo_estimado_min if transporte and transporte.meio == pedido.meio_transporte else None
    pendencias = []
    if not faixas:
        pendencias.append("O catálogo não confirma funcionamento na data solicitada.")
    if duracao is None or duracao <= 0:
        pendencias.append("A duração estimada da visita está pendente.")
    if deslocamento is None or deslocamento < 0:
        pendencias.append("O tempo estimado de deslocamento está pendente.")
    if pendencias:
        return None, [" ".join([prefixo, *pendencias])]

    janelas = _janelas_visita(pedido, agora, faixas, deslocamento, duracao)
    if not janelas:
        periodo = {"manha": "da manhã", "tarde": "da tarde", "noite": "da noite"}.get(periodo_pedido(pedido.mensagem))
        recorte = f" com chegada no período {periodo}" if periodo else ""
        return None, [f"{prefixo} Não há uma janela{recorte} que comporte a visita dentro do funcionamento do local "
                      "e os deslocamentos de ida e volta nos períodos livres da agenda."]
    return AgendaPasseio(deslocamento, duracao, janelas), []


def inicio_sessao(candidato: EventCandidate, pedido: PlanRequest, agora: datetime) -> datetime | None:
    if candidato.tipo != "cinema" and candidato.sessao_data is None and candidato.sessao_horario is None:
        return None
    if candidato.sessao_data != pedido.data or candidato.sessao_horario is None:
        raise AssistantError(409, "A sessão não tem data e horário confirmados para o dia do passeio.")
    inicio = datetime.combine(pedido.data, candidato.sessao_horario, BRASILIA)
    periodo = period_for_hour(inicio.hour)
    if periodo in pedido.periodos_ocupados or periodo_pedido(pedido.mensagem) not in (None, periodo):
        raise AssistantError(409, "O horário da sessão não está disponível no período solicitado.")
    if inicio <= agora:
        raise AssistantError(409, "A sessão já começou. Peça novas sugestões para escolher outro horário.")
    return inicio


def horario_plano_chuva(candidato: EventCandidate, pedido: PlanRequest, transporte: TransportEstimate,
                        agora: datetime) -> datetime | None:
    minutos = transporte.tempo_estimado_min
    if minutos is None or minutos < 0 or transporte.meio != pedido.meio_transporte or pedido.data < agora.date():
        return None
    if candidato.data_fim is not None and candidato.data_fim < pedido.data:
        return None
    try:
        sessao = inicio_sessao(candidato, pedido, agora)
    except AssistantError:
        return None

    dia = datetime.combine(pedido.data, time(), BRASILIA)
    duracao = max(0, candidato.duracao_estimada_minutos or 0)
    if sessao is not None:
        ocupados = [(dia + timedelta(hours=a), dia + timedelta(hours=b))
                    for periodo, (a, b) in PERIODOS.items() if periodo in pedido.periodos_ocupados]
        saida, retorno = sessao - timedelta(minutes=minutos), sessao + timedelta(minutes=duracao + minutos)
        cabe_na_agenda = all(retorno <= a or saida >= b for a, b in ocupados)
        if not duracao and any(sessao < a for a, _ in ocupados):
            return None
        return sessao if saida >= max(dia, agora) and cabe_na_agenda else None

    faixas = list(_funcionamento(candidato.horarios, dia.weekday()))
    janelas = _janelas_visita(pedido, agora, faixas, minutos, duracao)
    return dia + timedelta(minutes=janelas[0].chegada_minima) if janelas else None


def roteiro_sessao(candidato: EventCandidate, inicio: datetime, transporte: TransportEstimate | None,
                   agora: datetime, *, margem_chegada_min: int = 0) -> tuple[list[ItineraryStep], list[str]]:
    minutos = transporte.tempo_estimado_min if transporte else None
    duracao = candidato.duracao_estimada_minutos
    etapas, avisos = [], []

    def etapa(instante: datetime, atividade: str, observacao: str | None = None) -> ItineraryStep:
        if instante.date() != inicio.date():
            observacao = f"{instante:%d/%m/%Y}. {observacao or ''}".rstrip()
        return ItineraryStep(horario=instante.strftime("%H:%M"), atividade=atividade, observacao=observacao)

    if minutos is not None and minutos >= 0:
        chegada = inicio - timedelta(minutes=margem_chegada_min)
        saida = chegada - timedelta(minutes=minutos)
        if saida < agora:
            raise AssistantError(409, "O tempo estimado de deslocamento não permite chegar a tempo para a sessão. "
                                 "Peça novas sugestões para escolher outro horário.")
        etapas.append(etapa(saida, f"Saída de {transporte.meio}", f"Deslocamento estimado em {minutos} min."))
        if margem_chegada_min:
            etapas.append(etapa(chegada, "Chegada estimada ao local"))
    else:
        avisos.append("O tempo de deslocamento está pendente. Confirme a hora de saída para chegar a tempo para a sessão.")

    etapas.append(etapa(inicio, f"Início da sessão: {candidato.nome}", "Horário cadastrado na fonte do passeio."))
    if duracao and duracao > 0:
        fim = inicio + timedelta(minutes=duracao)
        etapas.append(etapa(fim, "Fim estimado da sessão e saída para o retorno"))
        if minutos is not None and minutos > 0:
            etapas.append(etapa(fim + timedelta(minutes=minutos), "Chegada estimada à origem",
                                "Deslocamento de volta estimado com o mesmo tempo da ida."))
    else:
        avisos.append("A duração da sessão está pendente. O horário de retorno precisa ser confirmado.")
    return etapas, avisos


def _horario(minutos: int) -> str:
    hora, minuto = divmod(minutos, 60)
    return f"{hora:02d}:{minuto:02d}"


def roteiro_deterministico(candidato: EventCandidate, pedido: PlanRequest, agenda: AgendaPasseio) -> list[ItineraryStep]:
    chegada = agenda.janelas[0].chegada_minima
    saida = chegada - agenda.deslocamento
    fim = chegada + agenda.duracao
    return [
        ItineraryStep(horario=_horario(saida), atividade=f"Saída de {pedido.meio_transporte}",
                      observacao=f"Deslocamento estimado em {agenda.deslocamento} min."),
        ItineraryStep(horario=_horario(chegada), atividade=f"Chegada em {candidato.nome}",
                      observacao=candidato.horarios),
        ItineraryStep(horario=_horario(fim), atividade="Fim estimado da visita e saída para o retorno"),
        ItineraryStep(horario=_horario(fim + agenda.deslocamento), atividade="Chegada estimada à origem",
                      observacao="Deslocamento de volta estimado com o mesmo tempo da ida."),
    ]


def validar_roteiro_passeio(etapas: list[EtapaLLM], agenda: AgendaPasseio) -> list[ItineraryStep]:
    tipos = tuple(e.tipo for e in etapas if e.tipo != "atividade")
    if tipos != MARCOS_ROTEIRO or any(e.tipo == "atividade" for e in (*etapas[:2], *etapas[-2:])):
        raise LLMError("O roteiro precisa informar saída, chegada ao passeio, fim da visita e chegada à origem.")

    saida, chegada, *atividades, fim, retorno = (_minutos(e.horario) for e in etapas)
    visita = [chegada, *atividades, fim]
    if any(a >= b for a, b in zip(visita, visita[1:])):
        raise LLMError("Os horários das etapas da visita estão fora de ordem.")
    if chegada - saida < agenda.deslocamento or retorno - fim < agenda.deslocamento:
        raise LLMError("Os horários propostos não reservam tempo suficiente para os deslocamentos de ida e volta.")
    if fim - chegada < agenda.duracao:
        raise LLMError("O horário proposto não comporta a duração estimada da visita.")
    if not any(j.saida_minima <= saida and j.chegada_minima <= chegada <= j.chegada_maxima
               and fim <= j.fim_visita_maximo and retorno <= j.retorno_maximo for j in agenda.janelas):
        raise LLMError("Os horários propostos ficam fora do funcionamento do local ou dos períodos livres.")
    return [ItineraryStep(**e.model_dump(exclude={"tipo"})) for e in etapas]
