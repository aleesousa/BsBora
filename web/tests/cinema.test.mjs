import test from 'node:test';
import assert from 'node:assert/strict';
import { adaptCinemaSession, cinemaToday, upcomingSession, sessionStatus, sessionMinutesDiff, isCinemaNear, nextSessionForFilm, getCinemaRegions } from '../dist/cinema.mjs';
import { loadCatalog } from '../dist/catalog.mjs';
import { DEFAULT_PROFILE, planningDates, validatePlanItem } from '../dist/model.mjs';
import { buildChatRequest, formatAssistantResponse, requestAssistant } from '../dist/assistant.mjs';

const day = '2099-11-05';
const row = {
  id: '00000000-0000-0000-0000-000000000001', cinema_nome: 'Cine Brasília', cinema_endereco: 'Asa Sul',
  filme: 'Aventura no Cerrado', genero: 'Comédia', duracao_min: 100, classificacao: 'Livre', data: day,
  horario: '19:30:00', sala: 'Sala 1', tipo_sessao: 'Dublado', preco_inteira: 40.50,
  preco_meia_estimado: 20.25, publicado: true, coletado_em: '2026-11-05T13:00:00+00:00',
};
const config = { catalogSource: 'supabase', catalogTable: 'sessoes_cinema',
  supabaseUrl: 'https://example.supabase.co', supabasePublishableKey: 'sb_publishable_test' };

test('adapta sessões com preço de inteira, data fixa e informações desconhecidas', () => {
  const tour = adaptCinemaSession(row);
  assert.equal(tour.codigo, `CIN-${row.id}`);
  assert.equal(tour.preco_minimo, 40.5);
  assert.equal(tour.preco_maximo, 40.5);
  assert.equal(tour.sessao_periodo, 'noite');
  assert.equal(tour.adequado_criancas, null);
  assert.equal(tour.regiao_administrativa, 'Não informada');
  assert.equal(tour.cinema_nome, row.cinema_nome);
  assert.match(tour.regras_preco, /Meia-entrada estimada/);
  assert.equal(adaptCinemaSession({ ...row, preco_inteira: null }).preco_maximo, null);
  assert.equal(adaptCinemaSession({ ...row, duracao_min: 0 }).duracao_estimada_minutos, null);
  assert.equal(cinemaToday(new Date('2026-11-06T01:00:00Z')), '2026-11-05');
});

test('cinema limita Todos a seis sessões mesmo com milhares no banco', async () => {
  const rows = Array.from({ length: 1105 }, (_, index) => ({ ...row,
    id: `00000000-0000-0000-0000-${String(index + 1).padStart(12, '0')}` }));
  const offsets = [];
  const result = await loadCatalog(config, async (url, options) => {
    const query = new URL(url);
    assert.equal(query.pathname, '/rest/v1/sessoes_cinema');
    assert.equal(query.searchParams.get('publicado'), 'eq.true');
    assert.equal(query.searchParams.get('data'), `gte.${cinemaToday()}`);
    assert.match(query.searchParams.get('and'), /horario.gt/);
    assert.equal(query.searchParams.get('order'), 'data.asc,horario.asc,id.asc');
    assert.equal(options.headers.apikey, config.supabasePublishableKey);
    const offset = Number(query.searchParams.get('offset'));
    if (options.method === 'HEAD') return new Response(null, { headers: { 'Content-Range': '*/1105' } });
    offsets.push(offset);
    assert.equal(query.searchParams.get('limit'), '6');
    return Response.json(rows.slice(offset, offset + 6), { headers: { 'Content-Range': `${offset}-${offset + 5}/1105` } });
  });
  assert.equal(result.trips.length, 6);
  assert.equal(result.total, 6);
  assert.equal(result.pageCount, 1);
  assert.deepEqual(offsets, [0]);
  const beyond = await loadCatalog(config, async () => new Response(null, { headers: { 'Content-Range': '*/1105' } }), { page: 2 });
  assert.deepEqual(beyond.trips, []);
});

test('ocultos e passados não são utilizáveis; falhas da página são informadas', async () => {
  const rows = [row, { ...row, id: '00000000-0000-0000-0000-000000000002', publicado: false },
    { ...row, id: '00000000-0000-0000-0000-000000000003', data: '2020-01-01' }];
  const result = await loadCatalog(config, async () => Response.json(rows), { category: 'entretenimento' });
  assert.equal(result.trips.length, 1);
  for (const invalid of [{ ...row, publicado: 'true' }, { ...row, id: 'x' }, { ...row, preco_inteira: -1 }, { ...row, data: '2099-02-30' }]) {
    assert.throws(() => adaptCinemaSession(invalid), /formato esperado/);
  }
  await assert.rejects(loadCatalog(config, async () => new Response('', { status: 500 })), /carregar o catálogo/);
});

test('vibe de cinema limita a seis e outras vibes não buscam sessões', async () => {
  const result = await loadCatalog(config, async url => {
    assert.equal(new URL(url).searchParams.get('limit'), '6');
    return Response.json([row]);
  }, { category: 'entretenimento' });
  assert.equal(result.trips.length, 1);
  for (const query of [{ category: 'natureza' }, { childrenOnly: true }, { environment: 'ao_ar_livre' }]) {
    assert.equal((await loadCatalog(config, async () => assert.fail('cinema incompatível'), query)).total, 0);
  }
});

test('agenda respeita a sessão e nunca transfere seu horário para outro dia ou período', () => {
  const trip = adaptCinemaSession(row), profile = { ...DEFAULT_PROFILE, budget: 100000 };
  const base = { trip, date: day, period: 'noite', plan: [], trips: [trip], profile, freeDates: [day, '2099-11-06'], today: '2099-11-01' };
  assert.equal(validatePlanItem(base), null);
  assert.match(validatePlanItem({ ...base, date: '2099-11-06' }), /fixos/);
  assert.match(validatePlanItem({ ...base, period: 'tarde' }), /fixos/);
  assert.match(validatePlanItem({ ...base, profile: { ...profile, children: true } }), /infantil/);
  assert.deepEqual(planningDates(trip, base.freeDates, base.today), [day]);
  assert.deepEqual(planningDates(trip, ['2099-11-06'], base.today), []);
});

test('combina tabelas habilitadas e envia as mesmas fontes ao assistente', async () => {
  const mixed = { ...config, catalogTables: ['passeios', 'sessoes_cinema'] };
  const result = await loadCatalog(mixed, async (url, options) => {
    const query = new URL(url), tourTable = query.pathname.endsWith('/passeios');
    const culture = query.searchParams.get('categoria') === 'eq.cultura';
    if (options.method === 'HEAD') return new Response(null, { headers: { 'Content-Range': `*/${tourTable ? Number(culture) : 1}` } });
    if (tourTable) return Response.json(culture ? [{ codigo: 'P-001', nome: 'Museu', descricao: 'Arte', categoria: 'cultura', regiao_administrativa: 'Plano Piloto', publicado: true }] : []);
    return Response.json([row]);
  });
  assert.equal(result.trips.length, 2);
  const body = buildChatRequest('Cinema', [], { profile: DEFAULT_PROFILE, plan: [], freeDates: [] }, result.trips, '2099-11', mixed);
  assert.deepEqual(body.catalog_tables, mixed.catalogTables);
  assert.ok(result.storageKey.endsWith('passeios,sessoes_cinema'));
  await assert.rejects(loadCatalog({ ...config, catalogTables: ['sessoes_cinema', 'sessoes_cinema'] }), /únicas/);
});

test('sessões consultadas permanecem disponíveis quando o modelo retorna só uma introdução', async () => {
  const reference = { codigo: 'CIN-1', nome: 'Filme — Cinema', descricao: 'Comédia', horarios: '05/11/2099 às 19:30',
    preco_inteira_centavos: 4050, regras_preco: 'Meia estimada.', fonte_url: 'https://www.ingresso.com/cinemas', verificado_em: day };
  const data = { message: 'Aqui estão as opções.', itinerary: [], warnings: [], total_entradas_centavos: 0,
    catalog_source: 'supabase', cinema_references: [reference] };
  const result = await requestAssistant('/api/chat', { catalog_source: 'supabase' }, async () => Response.json(data));
  assert.match(formatAssistantResponse(result), /Filme — Cinema/);
  assert.match(formatAssistantResponse(result), /19:30/);
  assert.match(formatAssistantResponse(result), /40,50/);
  await assert.rejects(requestAssistant('/api/chat', { catalog_source: 'supabase' }, async () => Response.json({
    ...data, cinema_references: [{ ...reference, preco_inteira_centavos: -1 }],
  })), /resposta inválida/);
});

test('proximidade regional mapeia cinemas para RAs do DF corretamente', () => {
  const tripBrasilia = adaptCinemaSession(row); // Cine Brasília -> Plano Piloto
  assert.ok(isCinemaNear(tripBrasilia, 'Plano Piloto'));
  assert.ok(!isCinemaNear(tripBrasilia, 'Ceilândia'));

  const tripParkShopping = adaptCinemaSession({
    ...row, cinema_nome: 'Kinoplex ParkShopping', cinema_endereco: 'SAI/SO, 6580, CCCV Cine 1, Guará',
  });
  assert.ok(isCinemaNear(tripParkShopping, 'Guará'));
  assert.ok(!isCinemaNear(tripParkShopping, 'Planaltina'));

  const tripPier21 = adaptCinemaSession({
    ...row, cinema_nome: 'Cinemark Pier 21', cinema_endereco: 'Setor de Clubes Esportivos Sul, Trecho 2 - Cj. 32, Lago Sul',
  });
  assert.ok(isCinemaNear(tripPier21, 'Lago Sul'));
  assert.ok(isCinemaNear(tripPier21, 'Plano Piloto'));
});

test('janela de tolerância de 15 minutos: exibe com aviso se na mesma região e oculta após 15-20 min', () => {
  const todayStr = '2026-11-12';
  const sessionTrip = adaptCinemaSession({
    ...row, data: todayStr, horario: '19:30:00', cinema_nome: 'Kinoplex ParkShopping',
  });

  // Caso 1: Antes do início (19:20) -> upcoming (válida para qualquer região)
  const beforeTime = new Date(`${todayStr}T19:20:00-03:00`);
  assert.equal(sessionStatus(sessionTrip, beforeTime, 'Guará'), 'upcoming');
  assert.equal(sessionStatus(sessionTrip, beforeTime, 'Ceilândia'), 'upcoming');
  assert.equal(upcomingSession(sessionTrip, beforeTime), true);
  assert.equal(upcomingSession(sessionTrip, beforeTime, 'Ceilândia'), true);

  // Caso 2: 10 minutos após início (19:40) com usuário no Guará (mesma RA do cinema) -> started
  const tenMinAfter = new Date(`${todayStr}T19:40:00-03:00`);
  assert.equal(sessionStatus(sessionTrip, tenMinAfter, 'Guará'), 'started');
  assert.equal(upcomingSession(sessionTrip, tenMinAfter, 'Guará'), true);

  // Caso 3: 10 minutos após início (19:40) com usuário em Ceilândia (outra RA) -> expired (oculta)
  assert.equal(sessionStatus(sessionTrip, tenMinAfter, 'Ceilândia'), 'expired');
  assert.equal(upcomingSession(sessionTrip, tenMinAfter, 'Ceilândia'), false);

  // Caso 4: 10 minutos após início sem informar região -> expired (comportamento estrito legado)
  assert.equal(upcomingSession(sessionTrip, tenMinAfter), false);

  // Caso 5: 16 minutos após início (19:46) no Guará -> expired (> 15 min, oculta)
  const sixteenMinAfter = new Date(`${todayStr}T19:46:00-03:00`);
  assert.equal(sessionStatus(sessionTrip, sixteenMinAfter, 'Guará'), 'expired');
  assert.equal(upcomingSession(sessionTrip, sixteenMinAfter, 'Guará'), false);

  // Caso 6: 25 minutos após início (19:55) -> expired (> 20 min, oculta)
  const twentyFiveMinAfter = new Date(`${todayStr}T19:55:00-03:00`);
  assert.equal(sessionStatus(sessionTrip, twentyFiveMinAfter, 'Guará'), 'expired');
  assert.equal(upcomingSession(sessionTrip, twentyFiveMinAfter, 'Guará'), false);
});

test('nextSessionForFilm localiza a próxima sessão do mesmo filme no mesmo cinema', () => {
  const todayStr = '2026-11-12';
  const sess1 = adaptCinemaSession({
    ...row, id: '00000000-0000-0000-0000-000000000010', filme: 'Duna 2',
    cinema_nome: 'Kinoplex ParkShopping', data: todayStr, horario: '16:00:00',
  });
  const sess2 = adaptCinemaSession({
    ...row, id: '00000000-0000-0000-0000-000000000011', filme: 'Duna 2',
    cinema_nome: 'Kinoplex ParkShopping', data: todayStr, horario: '18:30:00',
  });
  const sess3 = adaptCinemaSession({
    ...row, id: '00000000-0000-0000-0000-000000000012', filme: 'Outro Filme',
    cinema_nome: 'Kinoplex ParkShopping', data: todayStr, horario: '17:00:00',
  });
  const sessOtherCinema = adaptCinemaSession({
    ...row, id: '00000000-0000-0000-0000-000000000013', filme: 'Duna 2',
    cinema_nome: 'Cine Brasília', data: todayStr, horario: '16:30:00',
  });

  const all = [sess1, sess2, sess3, sessOtherCinema];
  const now = new Date(`${todayStr}T16:10:00-03:00`);

  const next = nextSessionForFilm(sess1, all, now);
  assert.ok(next);
  assert.equal(next.codigo, sess2.codigo);
  assert.equal(next.sessao_horario, '18:30');

  assert.equal(nextSessionForFilm(sess2, all, now), null);
});
