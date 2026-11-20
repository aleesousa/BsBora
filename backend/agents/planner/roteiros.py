"""Horários confirmados para atividades com início fixo e fallback do planejador."""

from collections.abc import Iterator
from datetime import datetime, time, timedelta
import re
from zoneinfo import ZoneInfo

from ...contracts import period_for_hour
from ...errors import AssistantError
from ..contracts import EventCandidate
from ..events import normalize_text
from .agents import periodo_pedido
from .schemas import ItineraryStep, PlanRequest, TransportEstimate

BRASILIA = ZoneInfo("America/Sao_Paulo")
PERIODOS = {"manha": (0, 12), "tarde": (12, 18), "noite": (18, 24)}
DIAS = ("seg", "ter", "qua", "qui", "sex", "sab", "dom")
DIA_SEMANA = r"\b(seg(?:undas?)?|ter(?:cas?)?|qua(?:rtas?)?|qui(?:ntas?)?|sex(?:tas?)?|sab(?:ados?)?|dom(?:ingos?)?)(?:-feiras?)?\b"
FAIXA_DIAS = re.compile(rf"{DIA_SEMANA}(?:\s+(?:a|ate)\s+{DIA_SEMANA})?")
HORA = r"(?:[01]?\d|2[0-4])(?:h[0-5]\d?|:[0-5]\d|h)"
HORARIO_FUNCIONAMENTO = re.compile(
    rf"(?P<dias>.*?)\b(?P<abre>{HORA})\s*(?:[-–—]|a|as|ate)\s*(?P<fecha>{HORA})"
    rf"(?:\s*(?:\(entrada ate (?P<limite>{HORA})\)|,\s*entrada ate (?P<limite_virgula>{HORA})))?"
)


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
    if re.search(r"suspens|interditad|temporariamente fechad|(?:com|por|mediante) agendamento|"
                 r"agendamento (?:obrigatorio|previo)|reserva obrigatoria|exceto feriado|sem visita durante", texto):
        return
    if re.fullmatch(r"(?:aberto )?24\s*(?:h|horas)(?: todos os dias)?\.?", texto):
        yield 0, 1440, 1440
        return
    trechos = re.split(r"[;.\n]", texto)
    for trecho in trechos:
        if re.search(r"\bfechad[oa]s?\b", trecho):
            dias_fechados = _dias_mencionados(trecho)
            if not dias_fechados or dia_semana in dias_fechados:
                return
    for trecho in trechos:
        faixa = HORARIO_FUNCIONAMENTO.fullmatch(trecho.strip())
        if faixa is None:
            continue
        dias = faixa["dias"]
        sobra = FAIXA_DIAS.sub("", dias)
        if re.sub(r"\b(?:de|das|e|feriados?|aberto|diariamente|todos os dias)\b|[\s,]", "", sobra):
            continue
        dias_abertos = _dias_mencionados(dias)
        if (dias_abertos and dia_semana not in dias_abertos) or (not dias_abertos and "feriado" in dias):
            continue
        abre, fecha = _minutos(faixa["abre"]), _minutos(faixa["fecha"])
        limite = faixa["limite"] or faixa["limite_virgula"]
        if 0 <= abre < fecha <= 1440:
            yield abre, fecha, min(fecha, _minutos(limite)) if limite else fecha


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
    fim_dia = dia + timedelta(days=1)
    ida = timedelta(minutes=minutos)
    duracao = timedelta(minutes=max(0, candidato.duracao_estimada_minutos or 0))
    ocupados = [(dia + timedelta(hours=a), dia + timedelta(hours=b))
                for periodo, (a, b) in PERIODOS.items() if periodo in pedido.periodos_ocupados]
    if sessao is not None:
        saida, retorno = sessao - ida, sessao + duracao + ida
        cabe_na_agenda = all(retorno <= a or saida >= b for a, b in ocupados)
        if not duracao and any(sessao < a for a, _ in ocupados):
            return None
        return sessao if saida >= max(dia, agora) and cabe_na_agenda else None

    a, b = PERIODOS.get(periodo_pedido(pedido.mensagem), (0, 24))
    inicio_periodo, fim_periodo = dia + timedelta(hours=a), dia + timedelta(hours=b)
    limites = [(dia, dia), *ocupados, (fim_dia, fim_dia)]
    janelas = [(livre, ocupado) for (_, livre), (ocupado, _) in zip(limites, limites[1:]) if livre < ocupado]
    chegadas = []
    for abre, fecha, limite in _funcionamento(candidato.horarios, dia.weekday()):
        abertura, fechamento = dia + timedelta(minutes=abre), dia + timedelta(minutes=fecha)
        limite_entrada = dia + timedelta(minutes=limite)
        for livre, ocupado in janelas:
            chegada = max(abertura, inicio_periodo, max(agora, livre) + ida)
            if chegada.second or chegada.microsecond:
                chegada = chegada.replace(second=0, microsecond=0) + timedelta(minutes=1)
            fim = min(fechamento, ocupado - ida)
            if chegada < min(fim, fim_periodo) and chegada <= limite_entrada and chegada + duracao <= fim:
                chegadas.append(chegada)
    return min(chegadas, default=None)


def roteiro_sessao(candidato: EventCandidate, inicio: datetime, transporte: TransportEstimate | None,
                   agora: datetime) -> tuple[list[ItineraryStep], list[str]]:
    minutos = transporte.tempo_estimado_min if transporte else None
    duracao = candidato.duracao_estimada_minutos
    etapas, avisos = [], []

    def etapa(instante: datetime, atividade: str, observacao: str | None = None) -> ItineraryStep:
        if instante.date() != inicio.date():
            observacao = f"{instante:%d/%m/%Y}. {observacao or ''}".rstrip()
        return ItineraryStep(horario=instante.strftime("%H:%M"), atividade=atividade, observacao=observacao)

    if minutos is not None and minutos >= 0:
        saida = inicio - timedelta(minutes=minutos)
        if saida < agora:
            raise AssistantError(409, "O tempo estimado de deslocamento não permite chegar a tempo para a sessão. "
                                 "Peça novas sugestões para escolher outro horário.")
        etapas.append(etapa(saida, f"Saída de {transporte.meio}", f"Deslocamento estimado em {minutos} min."))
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


def roteiro_deterministico(candidato: EventCandidate, transporte: TransportEstimate | None,
                           pedido: PlanRequest) -> list[ItineraryStep]:
    horarios = {"manha": 9, "tarde": 14, "noite": 19}
    preferido = periodo_pedido(pedido.mensagem)
    periodo = preferido or next((p for p in horarios if p not in pedido.periodos_ocupados), "manha")
    deslocamento = transporte.tempo_estimado_min if transporte else None
    deslocamento = deslocamento if deslocamento is not None and deslocamento >= 0 else 30
    base = datetime.combine(pedido.data, time(horarios[periodo]))
    if preferido or pedido.periodos_ocupados:
        chegada, saida = base, base - timedelta(minutes=deslocamento)
    else:
        saida, chegada = base, base + timedelta(minutes=deslocamento)
    fim = chegada + timedelta(minutes=candidato.duracao_estimada_minutos or 120)
    meio = f" de {transporte.meio}" if transporte else ""
    return [
        ItineraryStep(horario=saida.strftime("%H:%M"), atividade=f"Saída{meio}",
                      observacao=f"Cerca de {deslocamento} min de deslocamento."),
        ItineraryStep(horario=chegada.strftime("%H:%M"), atividade=f"Chegada em {candidato.nome}",
                      observacao=candidato.horarios),
        ItineraryStep(horario=fim.strftime("%H:%M"), atividade="Retorno para casa"),
    ]
