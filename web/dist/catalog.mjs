// Consultas limitadas pela Data API; cada navegação busca somente a página pedida.
import { adaptCinemaSession, cinemaToday, upcomingSession } from './cinema.mjs';
import { CATEGORIES } from './model.mjs';

const quote = value => `"${String(value).replace(/\\/g, '\\\\').replace(/"/g, '\\"')}"`;
const fold = value => String(value ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('pt-BR');
// Mantém a busca sem distinção de acentos, agora executada no banco.
const searchPattern = value => fold(value).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  .replace(/[aceinouy]/g, char => ({ a: '[aáàâãä]', c: '[cç]', e: '[eéèêë]', i: '[iíìîï]', n: '[nñ]', o: '[oóòôõö]', u: '[uúùûü]', y: '[yýÿ]' }[char]));
export const catalogPageSize = () => 6;
const sampleLimit = 10;
const pageNumber = query => query.category ? 1 : Math.max(1, Number.isSafeInteger(query.page) ? query.page : 1);

export async function loadCatalog(config, fetcher = fetch, query = {}) {
  if (query.category || query.codes || config.catalogSource === 'demo') {
    const limit = query.category && !query.codes ? sampleLimit : catalogPageSize();
    const result = await loadCatalogPage(config, fetcher, query, { limit });
    if (query.category) result.total = Math.min(limit, result.total);
    return result;
  }
  // “Todos” reúne as amostras por vibe em páginas de seis cards.
  // Só as contagens são consultadas antecipadamente; os cards vêm por página.
  const categories = Object.keys(CATEGORIES);
  const counts = await Promise.all(categories.map(category =>
    loadCatalogPage(config, fetcher, { ...query, category }, { countOnly: true })));
  const sizes = counts.map(result => Math.min(sampleLimit, result.total));
  const total = sizes.reduce((sum, size) => sum + size, 0);
  const pageSize = catalogPageSize(), page = pageNumber(query), trips = [];
  let skip = (page - 1) * pageSize;
  for (let i = 0; i < categories.length && trips.length < pageSize; i++) {
    if (skip >= sizes[i]) { skip -= sizes[i]; continue; }
    const take = Math.min(pageSize - trips.length, sizes[i] - skip);
    const result = await loadCatalogPage(config, fetcher, { ...query, category: categories[i] }, { offset: skip, limit: take });
    trips.push(...result.trips);
    skip = 0;
  }
  if (new Set(trips.map(trip => trip.codigo)).size !== trips.length) throw new Error('Códigos duplicados entre tabelas do catálogo. Revise os códigos.');
  return { trips, total, page, pageSize, pageCount: Math.ceil(total / pageSize),
    source: 'supabase', storageKey: counts[0].storageKey };
}

async function loadCatalogPage(config, fetcher, query = {}, window = {}) {
  const demo = config.catalogSource === 'demo';
  const tables = config.catalogTables ?? [config.catalogTable ?? 'passeios'];
  if (!Array.isArray(tables) || !tables.length || new Set(tables).size !== tables.length
      || tables.some(name => !['passeios', 'passeios_catalogo', 'sessoes_cinema'].includes(name))) {
    throw new Error('Escolha tabelas únicas em catalogTables / catalogTable: passeios, passeios_catalogo ou sessoes_cinema.');
  }
  const limit = window.limit ?? catalogPageSize();
  const page = pageNumber(query);
  const offset = window.offset ?? (page - 1) * limit;
  async function request(url, method = 'GET') {
    let response;
    try {
      response = await fetcher(url, { method, signal: AbortSignal.timeout(12000),
        ...(!demo ? { headers: { apikey: config.supabasePublishableKey, Prefer: 'count=exact' } } : {}) });
    } catch { throw new Error('Não foi possível acessar o catálogo. Confira sua conexão e tente novamente.'); }
    if (!response.ok) {
      if (!demo && response.status === 404) throw new Error('O catálogo ainda não está disponível. Confira a tabela e sua migração no SQL Editor do Supabase; veja supabase/README.md.');
      if (!demo && [401, 403].includes(response.status)) throw new Error('O Supabase recusou a consulta. Confira a chave Publishable, as permissões e a política de leitura da tabela.');
      throw new Error('Não foi possível carregar o catálogo. Tente novamente.');
    }
    return response;
  }
  async function rows(response, cinema = false) {
    let data;
    try { data = await response.json(); } catch { throw new Error('O catálogo retornou uma resposta inválida.'); }
    if (!Array.isArray(data)) throw new Error('O catálogo não está no formato esperado.');
    if (cinema) return data.map(adaptCinemaSession).filter(trip => trip.publicado && (window.includePastSessions || upcomingSession(trip, new Date(), query.userRegion)));
    if (data.some(trip => !trip || ['codigo', 'nome', 'descricao', 'categoria', 'regiao_administrativa'].some(field => typeof trip[field] !== 'string'))) {
      throw new Error('O catálogo não está no formato esperado. Confira a estrutura da tabela passeios.');
    }
    return demo ? data : data.filter(trip => trip.publicado === true);
  }
  const result = (trips, total, storageKey) => ({ trips, total, page, pageSize: limit,
    pageCount: query.category ? 1 : Math.ceil(total / limit), source: demo ? 'demo' : 'supabase', storageKey });
  if (demo) {
    // Este arquivo contém apenas os seis exemplos fictícios, nunca o banco remoto.
    const trips = (await rows(await request('./catalogo-demo.json'))).filter(trip =>
      (!query.category || trip.categoria === query.category)
      && (!query.search || fold(`${trip.nome} ${trip.descricao} ${trip.horarios ?? ''} ${trip.regiao_administrativa} ${trip.categoria}`).includes(fold(query.search)))
      && (!query.region || fold(trip.cinema_nome || trip.regiao_administrativa).includes(fold(query.region)))
      && (!query.freeOnly || trip.preco_minimo === 0 && trip.preco_maximo === 0)
      && (!query.childrenOnly || trip.adequado_criancas === true)
      && (!query.environment || trip.ambiente === query.environment)
      && (!query.codes || query.codes.includes(trip.codigo)));
    const sample = query.category || query.codes ? trips.slice(0, query.category ? sampleLimit : trips.length)
      : Object.keys(CATEGORIES).flatMap(category => trips.filter(trip => trip.categoria === category).slice(0, sampleLimit));
    return result(sample.slice(offset, offset + limit), sample.length, 'bsbora.web.prototype.v1');
  }
  if (config.catalogSource !== 'supabase') throw new Error('Escolha demo ou supabase em config.mjs.');
  let project;
  try { project = new URL(config.supabaseUrl); } catch { throw new Error('Confira a URL do projeto em config.mjs.'); }
  if (project.protocol !== 'https:' || project.username || project.password || project.pathname !== '/' || project.search || project.hash) {
    throw new Error('Use a URL HTTPS do projeto, sem caminhos, em config.mjs.');
  }
  if (!/^sb_publishable_[A-Za-z0-9_-]+$/.test(config.supabasePublishableKey ?? '')) {
    throw new Error('Configure a chave pública Publishable em config.mjs. Chaves Secret e service_role não pertencem ao navegador.');
  }
  const storageKey = `bsbora.web.supabase.v1:${project.origin}${tables.length > 1 ? `:${[...tables].sort().join(',')}` : tables[0] === 'passeios' ? '' : `:${tables[0]}`}`;
  const sources = [];
  for (const table of tables) {
    const cinema = table === 'sessoes_cinema';
    if (cinema && (query.category && query.category !== 'entretenimento' || query.childrenOnly || query.environment && query.environment !== 'coberto')) continue;
    const url = new URL(`${project.origin}/rest/v1/${table}`);
    const params = url.searchParams;
    params.set('select', '*'); params.set('publicado', 'eq.true');
    params.set('order', cinema ? 'data.asc,horario.asc,id.asc' : 'nome.asc,codigo.asc');
    if (cinema && !window.includePastSessions) {
      const now = new Date(), day = cinemaToday(now);
      const toleranceMs = 20 * 60 * 1000;
      const thresholdTime = new Date(now.getTime() - toleranceMs);
      const thresholdDay = cinemaToday(thresholdTime);
      const clock = new Intl.DateTimeFormat('sv-SE', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' }).format(thresholdTime);
      params.set('data', `gte.${thresholdDay}`);
      params.append('and', `(or(data.gt.${day},and(data.eq.${day},horario.gt.${clock})))`);
    } else if (!cinema) {
      if (query.category) params.set('categoria', `eq.${query.category}`);
      if (query.childrenOnly) params.set('adequado_criancas', 'eq.true');
      if (query.environment) params.set('ambiente', `eq.${query.environment}`);
    }
    if (query.freeOnly) {
      if (cinema) params.set('preco_inteira', 'eq.0');
      else { params.set('preco_minimo', 'eq.0'); params.set('preco_maximo', 'eq.0'); }
    }
    if (query.region) params.set(cinema ? 'cinema_nome' : 'regiao_administrativa', `imatch.${quote(searchPattern(query.region))}`);
    if (query.search?.trim()) {
      const fields = cinema ? ['filme', 'cinema_nome', 'genero'] : ['nome', 'descricao', 'horarios', 'regiao_administrativa', 'categoria'];
      const pattern = quote(searchPattern(query.search.trim()));
      const clauses = fields.map(field => `${field}.imatch.${pattern}`);
      if (cinema && /^([01]\d|2[0-3]):[0-5]\d$/.test(query.search.trim())) clauses.push(`horario.eq.${query.search.trim()}`);
      params.set('or', `(${clauses.join(',')})`);
    }
    if (query.codes) {
      const codes = cinema ? query.codes.filter(code => /^CIN-[\da-f-]{36}$/i.test(code)).map(code => code.slice(4)) : query.codes;
      if (!codes.length) continue;
      params.set(cinema ? 'id' : 'codigo', `in.(${codes.map(quote).join(',')})`);
    }
    sources.push({ url, cinema });
  }
  const count = response => {
    const total = response.headers.get('content-range')?.split('/')[1];
    return /^\d+$/.test(total ?? '') ? Number(total) : null;
  };
  if (!sources.length) return result([], 0, storageKey);
  if (sources.length === 1) {
    const { url, cinema } = sources[0];
    url.searchParams.set('limit', String(window.countOnly ? 0 : limit)); url.searchParams.set('offset', String(window.countOnly ? 0 : offset));
    const response = await request(url.href, window.countOnly ? 'HEAD' : 'GET');
    if (window.countOnly) {
      const total = count(response);
      if (total === null) throw new Error('O catálogo não informou a contagem para a paginação. Tente novamente.');
      return result([], total, storageKey);
    }
    const trips = (await rows(response, cinema)).slice(0, limit);
    return result(trips, count(response) ?? offset + trips.length, storageKey);
  }
  // Conta fontes sem transferir registros e busca apenas as fatias da página global.
  const totals = await Promise.all(sources.map(async ({ url }) => {
    const head = new URL(url); head.searchParams.set('limit', '0');
    const total = count(await request(head.href, 'HEAD'));
    if (total === null) throw new Error('O catálogo não informou a contagem para a paginação. Tente novamente.');
    return total;
  }));
  if (window.countOnly) return result([], totals.reduce((sum, total) => sum + total, 0), storageKey);
  let skip = offset;
  const trips = [];
  for (let i = 0; i < sources.length && trips.length < limit; i++) {
    if (skip >= totals[i]) { skip -= totals[i]; continue; }
    const { url, cinema } = sources[i];
    const take = Math.min(limit - trips.length, totals[i] - skip);
    url.searchParams.set('limit', String(take)); url.searchParams.set('offset', String(skip));
    trips.push(...(await rows(await request(url.href), cinema)).slice(0, take));
    skip = 0;
  }
  if (new Set(trips.map(trip => trip.codigo)).size !== trips.length) throw new Error('Códigos duplicados entre tabelas do catálogo. Revise os códigos.');
  return result(trips, totals.reduce((sum, total) => sum + total, 0), storageKey);
}

// A ficha continua consultável pelo link enquanto o registro estiver publicado.
export async function loadTripDetails(config, code, fetcher = fetch) {
  if (!code) return null;
  const result = await loadCatalogPage(config, fetcher, { codes: [code] }, { includePastSessions: true });
  return result.trips.find(trip => trip.codigo === code) ?? null;
}

// Restaura somente os passeios já usados na agenda, em consultas de até seis registros.
export async function loadPlannedTrips(config, codes, fetcher = fetch) {
  const unique = [...new Set(codes.filter(code => typeof code === 'string' && code.length <= 200))];
  const trips = [];
  for (let start = 0; start < unique.length; start += 6) {
    const batch = unique.slice(start, start + 6);
    trips.push(...(await loadCatalog(config, fetcher, { codes: batch })).trips);
  }
  return trips;
}
