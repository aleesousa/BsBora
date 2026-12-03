import { upcomingSession } from './cinema.mjs';
import { EVENT_TABLE } from './events.mjs';

export const CATEGORIES = { natureza: 'Natureza', cultura: 'Cultura', gastronomia: 'Gastronomia', esporte: 'Esporte', entretenimento: 'Entretenimento', outros: 'Outros' };
export const SUBCATEGORIES = {
  gastronomia: {
    restaurante: 'Restaurantes',
    pizzaria: 'Pizzarias',
    fast_food: 'Fast Food',
    cafeteria: 'Cafeterias',
    bar: 'Bares',
    padaria: 'Padarias',
    sorveteria: 'Sorveterias',
  },
  lojas: {
    shopping: 'Shoppings',
    moda_beleza: 'Moda e Beleza',
    livraria_papelaria: 'Livrarias e Papelarias',
    arte_presentes: 'Arte e Presentes',
    tecnologia_esporte: 'Tecnologia e Esporte',
    mercado_conveniencia: 'Mercados e Conveniência',
  },
};
export const REGIONS = ['Plano Piloto', 'Águas Claras', 'Arniqueira', 'Brazlândia', 'Candangolândia', 'Ceilândia', 'Cruzeiro', 'Fercal', 'Gama', 'Guará', 'Itapoã', 'Jardim Botânico', 'Lago Norte', 'Lago Sul', 'Núcleo Bandeirante', 'Paranoá', 'Park Way', 'Planaltina', 'Recanto das Emas', 'Riacho Fundo', 'Riacho Fundo II', 'Samambaia', 'Santa Maria', 'São Sebastião', 'SCIA/Estrutural', 'SIA', 'Sobradinho', 'Sobradinho II', 'Sol Nascente/Pôr do Sol', 'Sudoeste/Octogonal', 'Taguatinga', 'Varjão', 'Vicente Pires', 'Arapoanga', 'Água Quente', '26 de Setembro', 'Ponte Alta'];
export const DEFAULT_PROFILE = { name: '', origin: 'Plano Piloto', participants: 2, budget: 35000, reserve: 3000, transport: 'onibus', interests: ['natureza', 'cultura'], children: false };
export const TRANSPORTS = { onibus: 'Ônibus', carro: 'Carro', aplicativo: 'Aplicativo' };
export const money = cents => new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(cents / 100);
export const dateKey = date => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
export function formatDate(key, options = { day: 'numeric', month: 'short' }) { return new Date(`${key}T12:00:00`).toLocaleDateString('pt-BR', options); }
export function demoDistance(trip, origin) {
  // Distâncias sintéticas de demonstração, sem consulta a mapas ou rotas.
  const base = { 'WEB-001': 6, 'WEB-002': 9, 'WEB-003': 14, 'WEB-004': 18, 'WEB-005': 22, 'WEB-006': 12 }[trip.codigo] ?? 10;
  return base + (origin === trip.regiao_administrativa ? 0 : origin === 'Plano Piloto' ? 3 : 12);
}
// Feriados móveis mapeados de 2026 e 2027 no DF (Paixão de Cristo e Corpus Christi)
export const MOBILE_HOLIDAYS_MAP = {
  '2026-04-03': 'Paixão de Cristo',
  '2026-06-04': 'Corpus Christi',
  '2027-03-26': 'Paixão de Cristo',
  '2027-05-27': 'Corpus Christi',
};

// Cálculo do Domingo de Páscoa e feriados móveis derivados (algoritmo Butcher/Meeus)
export function getMobileHolidaysForYear(year) {
  const a = year % 19, b = Math.floor(year / 100), c = year % 100;
  const d = Math.floor(b / 4), e = b % 4, f = Math.floor((b + 8) / 25);
  const g = Math.floor((b - f + 1) / 3), h = (19 * a + b - d - g + 15) % 30;
  const i = Math.floor(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7;
  const m = Math.floor((a + 11 * h + 22 * l) / 451);
  const month = Math.floor((h + l - 7 * m + 114) / 31);
  const day = ((h + l - 7 * m + 114) % 31) + 1;
  const easter = new Date(year, month - 1, day, 12, 0, 0);

  const paixao = new Date(easter.getTime() - 2 * 24 * 60 * 60 * 1000);
  const corpus = new Date(easter.getTime() + 60 * 24 * 60 * 60 * 1000);

  const fmt = dt => `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, '0')}-${String(dt.getDate()).padStart(2, '0')}`;
  return {
    [fmt(paixao)]: 'Paixão de Cristo',
    [fmt(corpus)]: 'Corpus Christi',
  };
}

export const FIXED_HOLIDAYS = [
  [1, 1, 'Confraternização Universal'],
  [4, 21, 'Tiradentes e Aniversário de Brasília'],
  [5, 1, 'Dia Mundial do Trabalho'],
  [9, 7, 'Independência do Brasil'],
  [10, 12, 'Nossa Senhora Aparecida'],
  [11, 2, 'Finados'],
  [11, 15, 'Proclamação da República'],
  [11, 20, 'Dia da Consciência Negra'],
  [11, 30, 'Dia do Evangélico (DF)'],
  [12, 25, 'Natal']
];

export function isSundayOrHoliday(dateStr) {
  if (!dateStr || typeof dateStr !== 'string') return false;
  const d = new Date(`${dateStr}T12:00:00`);
  if (Number.isNaN(d.valueOf())) return false;
  if (d.getDay() === 0) return true; // Domingo

  // Feriados móveis conhecidos (2026, 2027) ou calculados dinamicamente
  if (MOBILE_HOLIDAYS_MAP[dateStr]) return true;
  const year = d.getFullYear();
  const mobileYear = getMobileHolidaysForYear(year);
  if (mobileYear[dateStr]) return true;

  // Feriados fixos anuais
  const m = d.getMonth() + 1;
  const day = d.getDate();
  return FIXED_HOLIDAYS.some(([hm, hd]) => hm === m && hd === day);
}

export function estimateTrip(trip, profile, date = null) {
  if (trip.origem_tabela === EVENT_TABLE) return null;
  if (!Number.isFinite(trip.preco_minimo) || !Number.isFinite(trip.preco_maximo)) return null;
  const entry = Math.round(trip.preco_maximo * 100) * profile.participants;
  const distance = demoDistance(trip, profile.origin);
  let transport;
  if (profile.transport === 'onibus') {
    // RF54 - Programa Vai de Graça do DF: tarifa zero aos domingos e feriados
    transport = (date && isSundayOrHoliday(date)) ? 0 : 500 * 2 * profile.participants;
  }
  else if (profile.transport === 'carro') transport = Math.ceil(((distance * 2 / 10) * 650 + 500) * Math.ceil(profile.participants / 4));
  else transport = Math.ceil((800 + distance * 210) * 2 * Math.ceil(profile.participants / 4));
  return { entry, transport, total: entry + transport, distance };
}
const validDate = d => typeof d === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(d) && !Number.isNaN(new Date(`${d}T12:00:00`).valueOf()) && dateKey(new Date(`${d}T12:00:00`)) === d;
export function planItemTotal(item, trips, profile) {
  if (item.financial) return item.financial.total;
  const trip = trips.find(trip => trip.codigo === item.code);
  return trip ? estimateTrip(trip, profile, item.date)?.total ?? 0 : 0;
}

export function summarize(plan, trips, profile, month = dateKey(new Date()).slice(0, 7)) {
  let total = 0;
  for (const item of plan) {
    if (!item.date.startsWith(month)) continue;
    total += planItemTotal(item, trips, profile);
  }
  return { total, reserve: profile.reserve, available: profile.budget - profile.reserve - total };
}
// O Planejador aprova o custo do grupo inteiro, inclusive alimentação e extras.
export function stageFinancialPlan(item, state, trips, today = dateKey(new Date())) {
  const { code, date, period, financial } = item;
  if (!validDate(date) || date < today) throw new Error('Escolha uma data de hoje em diante.');
  if (typeof code !== 'string' || !code || !financial || typeof financial.name !== 'string' || !financial.name
      || typeof financial.region !== 'string' || !['manha', 'tarde', 'noite', 'a_confirmar'].includes(period)
      || !Number.isSafeInteger(financial.total) || financial.total < 0
      || !Number.isInteger(financial.participants) || financial.participants < 1 || financial.participants > 50
      || !['onibus', 'carro', 'uber', 'moto'].includes(financial.transport)
      || !Array.isArray(financial.steps) || !financial.steps.every(step => step
        && /^(?:[01]\d|2[0-3]):[0-5]\d$/.test(step.horario) && typeof step.atividade === 'string')) {
    throw new Error('Os dados do passeio estão incompletos. Faça uma nova consulta.');
  }
  const plan = state.plan.filter(existing => !(existing.code === code && existing.date === date && existing.period === period));
  if (period !== 'a_confirmar' && plan.some(other => other.date === date && other.period === period)) {
    throw new Error('Você já tem um passeio nesse dia e período. Escolha outro horário.');
  }
  if (financial.total > summarize(plan, trips, state.profile, date.slice(0, 7)).available) {
    throw new Error('O custo aprovado ultrapassa o saldo disponível em Meu mês. Confira o orçamento do mês.');
  }
  return { plan: [...plan, item], freeDates: [...new Set([...state.freeDates, date])].sort() };
}

export function validatePlanItem({ trip, date, period, plan, trips, profile, freeDates, today = dateKey(new Date()) }) {
  if (!trip || !estimateTrip(trip, profile, date)) return 'Este passeio ainda não tem preço confirmado. Escolha outro para planejar o orçamento.';
  if (!date || !/^\d{4}-\d{2}-\d{2}$/.test(date) || Number.isNaN(new Date(`${date}T12:00:00`).valueOf()) || dateKey(new Date(`${date}T12:00:00`)) !== date || date < today) return 'Escolha uma data de hoje em diante.';
  if (!freeDates.includes(date)) return 'Marque esse dia como livre na agenda antes de adicionar o passeio.';
  if (!['manha', 'tarde', 'noite'].includes(period)) return 'Escolha um período para o passeio.';
  if (trip.sessao_data && (date !== trip.sessao_data || period !== trip.sessao_periodo)) return 'Esta sessão tem data e horário fixos. Escolha o dia e o período cadastrados.';
  if (trip.sessao_data && !upcomingSession(trip, new Date(), profile?.origin)) return 'Esta sessão já começou há mais de 15 minutos ou não está próxima da sua região. Atualize o catálogo e escolha outra sessão.';
  if (profile.children && trip.adequado_criancas !== true) return 'A adequação infantil deste passeio ainda não está confirmada.';
  if (plan.some(item => item.date === date && item.period === period)) return 'Você já tem um passeio nesse dia e período. Escolha outro horário.';
  if (summarize(plan, trips, profile, date.slice(0, 7)).available < estimateTrip(trip, profile, date).total) return 'Esse passeio ultrapassa o saldo disponível. Ajuste o transporte, o grupo ou o orçamento.';
  return null;
}
export function planningDates(trip, freeDates, today = dateKey(new Date())) {
  return [...freeDates].filter(date => date >= today && (!trip.sessao_data || date === trip.sessao_data)).sort();
}
export function initialFreeDates(now = new Date()) {
  const dates = [];
  for (let day = now.getDate(); day <= new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate(); day++) {
    const date = new Date(now.getFullYear(), now.getMonth(), day);
    if (date.getDay() === 6) dates.push(dateKey(date));
  }
  return dates.length ? dates : [dateKey(now)];
}
export function normalizeState(raw, trips, now = new Date()) {
  const today = dateKey(now);
  const numeric = (value, fallback, min, max) => Number.isSafeInteger(value) && value >= min && value <= max ? value : fallback;
  const p = raw?.profile ?? {};
  const profile = {
    name: typeof p.name === 'string' ? p.name.slice(0, 40) : '',
    origin: REGIONS.includes(p.origin) ? p.origin : DEFAULT_PROFILE.origin,
    participants: numeric(p.participants, 2, 1, 20),
    budget: numeric(p.budget, 35000, 0, 100000000),
    reserve: numeric(p.reserve, 3000, 0, 100000000),
    transport: Object.hasOwn(TRANSPORTS, p.transport) ? p.transport : 'onibus',
    interests: Array.isArray(p.interests) ? p.interests.filter(c => Object.hasOwn(CATEGORIES, c)) : [...DEFAULT_PROFILE.interests],
    children: p.children === true,
  };
  profile.reserve = Math.min(profile.reserve, profile.budget);
  const freeDates = Array.isArray(raw?.freeDates) ? [...new Set(raw.freeDates.filter(d => validDate(d) && d >= today))] : initialFreeDates(now);
  const favorites = Array.isArray(raw?.favorites) ? [...new Set(raw.favorites.filter(c => trips.some(t => t.codigo === c)))] : [];
  let plan = [];
  for (const item of Array.isArray(raw?.plan) ? raw.plan : []) {
    if (!validDate(item?.date)) continue;
    if (item.financial) {
      try {
        plan = stageFinancialPlan(item, { plan, profile, freeDates }, trips, today).plan;
        if (!freeDates.includes(item.date)) freeDates.push(item.date);
      } catch { /* Descarta registros inválidos do armazenamento local. */ }
      continue;
    }
    const trip = trips.find(t => t.codigo === item.code);
    if (!validatePlanItem({ trip, date: item.date, period: item.period, plan, trips, profile, freeDates, today })) plan.push({ code: item.code, date: item.date, period: item.period });
  }
  return { profile, freeDates, favorites, plan };
}
