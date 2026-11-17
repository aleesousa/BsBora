// Contrato próprio de sessoes_cinema; não depende do arquivo CSV de coleta.
const DATE_FORMAT = new Intl.DateTimeFormat('sv-SE', { timeZone: 'America/Sao_Paulo' });
const TIME_FORMAT = new Intl.DateTimeFormat('sv-SE', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' });
export const cinemaToday = (now = new Date()) => DATE_FORMAT.format(now);

// Mapeamento de cinemas do DF para suas respectivas Regiões Administrativas (RAs)
export const CINEMA_REGIONS = {
  'Cine Araújo Lago Sul': ['Lago Sul'],
  'Cine Brasilia': ['Plano Piloto'],
  'Cine Brasília': ['Plano Piloto'],
  'Cine Cultura Liberty Mall': ['Plano Piloto'],
  'Cine Drive-in': ['Plano Piloto'],
  'Cine Drive-In': ['Plano Piloto'],
  'Cine Drive-in de Brasília': ['Plano Piloto'],
  'Cine Drive-In de Brasília': ['Plano Piloto'],
  'Cineflix JK Shopping (Brasília)': ['Taguatinga', 'Ceilândia'],
  'Cinemark Iguatemi Brasília': ['Lago Norte'],
  'Cinemark Pier 21': ['Lago Sul', 'Plano Piloto'],
  'Cinemark Taguatinga': ['Taguatinga', 'Águas Claras'],
  'Cinesystem Caixa Brasília': ['Guará'],
  'Kinoplex Boulevard': ['Plano Piloto'],
  'Kinoplex ParkShopping': ['Guará'],
  'Kinoplex Pátio Brasil': ['Plano Piloto'],
};

export function getCinemaRegions(trip) {
  const name = trip?.cinema_nome || '';
  if (name && CINEMA_REGIONS[name]) return CINEMA_REGIONS[name];
  for (const [key, regions] of Object.entries(CINEMA_REGIONS)) {
    if (name.toLowerCase().includes(key.toLowerCase()) || key.toLowerCase().includes(name.toLowerCase())) {
      return regions;
    }
  }
  const text = `${name} ${trip?.endereco || ''} ${trip?.cinema_endereco || ''}`;
  const found = [];
  if (/Asa Sul|Asa Norte|Setor Comercial|Plano Piloto/i.test(text)) found.push('Plano Piloto');
  if (/Guará|Guara/i.test(text)) found.push('Guará');
  if (/Taguatinga|Areal/i.test(text)) found.push('Taguatinga');
  if (/Lago Sul/i.test(text)) found.push('Lago Sul');
  if (/Lago Norte/i.test(text)) found.push('Lago Norte');
  if (/Ceilândia|Ceilandia/i.test(text)) found.push('Ceilândia');
  if (/Águas Claras|Aguas Claras/i.test(text)) found.push('Águas Claras');
  return found.length ? found : [trip?.regiao_administrativa || 'Não informada'];
}

export function isCinemaNear(trip, userRegion) {
  if (!userRegion || !trip) return false;
  const regions = getCinemaRegions(trip);
  return regions.some(r => r.localeCompare(userRegion, 'pt-BR', { sensitivity: 'base' }) === 0);
}

export function sessionMinutesDiff(trip, now = new Date()) {
  if (!trip?.sessao_data || !trip?.sessao_horario) return null;
  const today = cinemaToday(now);
  if (trip.sessao_data > today) return -Infinity;
  if (trip.sessao_data < today) return Infinity;
  const clock = TIME_FORMAT.format(now);
  const [nowH, nowM, nowS = 0] = clock.split(':').map(Number);
  const [sessH, sessM] = trip.sessao_horario.slice(0, 5).split(':').map(Number);
  const nowTotalMinutes = nowH * 60 + nowM + (nowS / 60);
  const sessTotalMinutes = sessH * 60 + sessM;
  return nowTotalMinutes - sessTotalMinutes;
}

export function sessionStatus(trip, now = new Date(), userRegion = null) {
  if (!trip?.sessao_data || !trip?.sessao_horario) return 'unknown';
  const diff = sessionMinutesDiff(trip, now);
  if (diff === null) return 'unknown';
  if (diff <= 0) return 'upcoming';
  if (diff <= 15 && isCinemaNear(trip, userRegion)) return 'started';
  return 'expired';
}

export function upcomingSession(trip, now = new Date(), userRegion = null) {
  const status = sessionStatus(trip, now, userRegion);
  return status === 'upcoming' || status === 'started';
}

export function nextSessionForFilm(currentTrip, allTrips = [], now = new Date()) {
  if (!currentTrip || !Array.isArray(allTrips)) return null;
  const filmName = (currentTrip.filme || currentTrip.nome?.split(' — ')[0] || '').trim().toLowerCase();
  const cinemaName = (currentTrip.cinema_nome || '').trim().toLowerCase();
  if (!filmName || !cinemaName) return null;

  const currentDay = currentTrip.sessao_data;
  const currentTime = currentTrip.sessao_horario?.slice(0, 5);

  const candidates = allTrips.filter(t => {
    if (t.codigo === currentTrip.codigo) return false;
    const sameCinema = (t.cinema_nome || '').trim().toLowerCase() === cinemaName;
    const tFilm = (t.filme || t.nome?.split(' — ')[0] || '').trim().toLowerCase();
    const sameFilm = tFilm === filmName;
    if (!sameCinema || !sameFilm || !t.sessao_data || !t.sessao_horario) return false;

    // Sessão deve ser posterior à sessão atual
    const isLater = t.sessao_data > currentDay ||
      (t.sessao_data === currentDay && t.sessao_horario.slice(0, 5) > currentTime);
    if (!isLater) return false;

    // Deve ser uma sessão futura (ainda não iniciada)
    return sessionStatus(t, now) === 'upcoming';
  });

  if (!candidates.length) return null;

  candidates.sort((a, b) => {
    if (a.sessao_data !== b.sessao_data) return a.sessao_data.localeCompare(b.sessao_data);
    return a.sessao_horario.localeCompare(b.sessao_horario);
  });

  return candidates[0];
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
    filme: row.filme,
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