// Contrato próprio de sessoes_cinema; não depende do arquivo CSV de coleta.
const DATE_FORMAT = new Intl.DateTimeFormat('sv-SE', { timeZone: 'America/Sao_Paulo' });
const TIME_FORMAT = new Intl.DateTimeFormat('sv-SE', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' });
export const cinemaToday = (now = new Date()) => DATE_FORMAT.format(now);
export function upcomingSession(trip, now = new Date()) {
  const clock = TIME_FORMAT.format(now);
  return trip.sessao_data > cinemaToday(now) || trip.sessao_data === cinemaToday(now) && `${trip.sessao_horario.slice(0, 5)}:00` > clock;
}

export function adaptCinemaSession(row) {
  const validDate = value => typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)
    && !Number.isNaN(Date.parse(value)) && new Date(value).toISOString().slice(0, 10) === value;
  if (!row || typeof row.id !== 'string' || !/^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(row.id)
      || ['cinema_nome', 'filme'].some(key => typeof row[key] !== 'string' || !row[key].trim())
      || !validDate(row.data) || !/^([01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?$/.test(row.horario)
      || typeof row.publicado !== 'boolean' || typeof row.coletado_em !== 'string' || Number.isNaN(Date.parse(row.coletado_em))) {
    throw new Error('A tabela sessoes_cinema não está no formato esperado. Confira id, filme, data, horário e publicado.');
  }
  const price = value => {
    if (value === null || value === undefined) return null;
    if (!['number', 'string'].includes(typeof value) || value === '' || !Number.isFinite(Number(value)) || Number(value) < 0) {
      throw new Error('Preço de sessão fora do formato esperado.');
    }
    return Number(value);
  };
  const full = price(row.preco_inteira), half = price(row.preco_meia_estimado);
  const duration = row.duracao_min === 0 ? null : row.duracao_min ?? null;
  if (duration !== null && (!Number.isInteger(duration) || duration <= 0)) throw new Error('Duração de sessão fora do formato esperado.');
  const time = row.horario.slice(0, 5);
  const period = Number(time.slice(0, 2)) < 12 ? 'manha' : Number(time.slice(0, 2)) < 18 ? 'tarde' : 'noite';
  return {
    codigo: `CIN-${row.id}`, nome: `${row.filme} — ${row.cinema_nome}`,
    descricao: [row.genero, `Classificação: ${row.classificacao || 'não informada'}`, row.sala, row.tipo_sessao].filter(Boolean).join(' · '),
    categoria: 'entretenimento', regiao_administrativa: 'Não informada', endereco: row.cinema_endereco ?? null,
    cinema_nome: row.cinema_nome,
    ambiente: 'coberto', adequado_criancas: null, acessibilidade: null,
    horarios: `${row.data.split('-').reverse().join('/')} às ${time}`,
    preco_minimo: full, preco_maximo: full,
    regras_preco: `Inteira com taxa de conveniência online.${half === null ? '' : ` Meia-entrada estimada pelo BSBora: R$ ${half.toFixed(2)}; não é preço confirmado.`} O orçamento usa a inteira. Confirme preços e condições na Ingresso.com.`,
    duracao_estimada_minutos: duration, fonte_url: 'https://www.ingresso.com/cinemas',
    verificado_em: /(?:Z|[+-]\d{2}:\d{2})$/.test(row.coletado_em) ? cinemaToday(new Date(row.coletado_em)) : row.coletado_em.slice(0, 10), publicado: row.publicado,
    origem_tabela: 'sessoes_cinema', sessao_data: row.data, sessao_horario: time, sessao_periodo: period,
  };
}
