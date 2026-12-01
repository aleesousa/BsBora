import test from 'node:test';
import assert from 'node:assert/strict';
import siteConfig, { catalogSelection } from '../dist/config.mjs';
import { loadCatalog, loadPlannedTrips, loadTripDetails } from '../dist/catalog.mjs';

const config = {
  catalogSource: 'supabase', supabaseUrl: 'https://example.supabase.co',
  supabasePublishableKey: 'sb_publishable_test',
};
const published = { codigo: 'REAL-001', nome: 'Passeio', descricao: 'Descrição', categoria: 'outros', regiao_administrativa: 'Guará', publicado: true, preco_minimo: null, preco_maximo: null };

test('detalhes consultam o código independentemente da página e respeitam a publicação', async () => {
  const code = 'PASSEIO-"ESPECIAL"';
  const trip = { ...published, codigo: code };
  const result = await loadTripDetails(config, code, async url => {
    const params = new URL(url).searchParams;
    assert.equal(params.get('publicado'), 'eq.true');
    assert.equal(params.get('codigo'), 'in.("PASSEIO-\\"ESPECIAL\\"")');
    assert.equal(params.get('offset'), '0');
    return Response.json([trip]);
  });
  assert.deepEqual(result, trip);
  assert.equal(await loadTripDetails(config, code, async () => Response.json([{ ...trip, publicado: false }])), null);
  assert.equal(await loadTripDetails(config, '', async () => assert.fail('código ausente')), null);
});

test('link de detalhes recupera sessão publicada após o horário, preservando o filtro da vitrine', async () => {
  const cinemaConfig = { ...config, catalogTable: 'sessoes_cinema' };
  const row = {
    id: '00000000-0000-4000-8000-000000000001', cinema_nome: 'Cinema', filme: 'Filme',
    data: '2020-01-01', horario: '15:00', publicado: true, coletado_em: '2020-01-01T12:00:00Z',
  };
  const code = `CIN-${row.id}`;
  const trip = await loadTripDetails(cinemaConfig, code, async url => {
    const params = new URL(url).searchParams;
    assert.equal(params.get('id'), `in.("${row.id}")`);
    assert.equal(params.get('publicado'), 'eq.true');
    assert.equal(params.has('data'), false);
    assert.equal(params.has('and'), false);
    return Response.json([row]);
  });
  assert.equal(trip.codigo, code);
  const catalog = await loadCatalog(cinemaConfig, async url => {
    assert.ok(new URL(url).searchParams.get('data').startsWith('gte.'));
    return Response.json([row]);
  }, { category: 'entretenimento' });
  assert.deepEqual(catalog.trips, []);
});

test('Eventos pagina apenas registros publicados de eventos_brasilia com busca e gratuidade', async () => {
  const eventConfig = { ...config, catalogEventTable: 'eventos_brasilia' };
  const row = {
    id_evento: 'EV-01', nome_evento: 'Festival de música', local_nome: 'Teatro', regiao_administrativa: 'Guará',
    publicado: true, gratuito: true, data_inicio: '2099-06-04', hora_inicio: '10:00:00',
    data_fim: '2099-06-04', hora_fim: '14:30:00',
  };
  const result = await loadCatalog(eventConfig, async url => {
    const { pathname, searchParams } = new URL(url);
    assert.equal(pathname, '/rest/v1/eventos_brasilia');
    assert.equal(searchParams.get('publicado'), 'eq.true');
    assert.equal(searchParams.get('gratuito'), 'eq.true');
    assert.match(searchParams.get('and'), /data_fim\.gte\.\d{4}-\d{2}-\d{2}/);
    assert.match(searchParams.get('or'), /nome_evento\.imatch/);
    assert.match(searchParams.get('or'), /local_nome\.imatch/);
    assert.match(searchParams.get('regiao_administrativa'), /g\[uúùûü\]/);
    assert.equal(searchParams.get('order'), 'data_inicio.asc.nullslast,hora_inicio.asc.nullslast,id_evento.asc');
    assert.equal(searchParams.get('limit'), '6');
    assert.equal(searchParams.get('offset'), '6');
    return Response.json([row], { headers: { 'Content-Range': '6-6/14' } });
  }, { category: 'eventos', page: 2, freeOnly: true, search: 'Música', region: 'Guará' });
  assert.equal(result.page, 2);
  assert.equal(result.pageCount, 3);
  assert.equal(result.trips[0].codigo, 'EVT-EV-01');
  assert.equal(result.trips[0].horarios, '04/06/2099 às 10:00 até 14:30');
  assert.equal(result.trips[0].preco_maximo, 0);
});

test('Todos inclui até dez eventos publicados na paginação dos passeios', async () => {
  const eventConfig = { ...config, catalogEventTable: 'eventos_brasilia' };
  const fetcher = async (url, { method }) => {
    const { pathname, searchParams } = new URL(url);
    const events = pathname === '/rest/v1/eventos_brasilia';
    const category = searchParams.get('categoria');
    const total = events ? 581 : ['eq.natureza', 'eq.outros'].includes(category) ? 1 : 0;
    if (method === 'HEAD') return new Response(null, { headers: { 'Content-Range': `*/${total}` } });
    if (!events) return Response.json([{ ...published, codigo: category, categoria: category.slice(3) }]);
    assert.equal(searchParams.get('publicado'), 'eq.true');
    assert.match(searchParams.get('or'), /nome_evento\.imatch/);
    const limit = Number(searchParams.get('limit')), offset = Number(searchParams.get('offset'));
    assert.ok(offset + limit <= 10);
    return Response.json(Array.from({ length: limit }, (_, index) => ({
      id_evento: `EV-${offset + index}`, nome_evento: 'Festival', publicado: true,
    })));
  };
  const first = await loadCatalog(eventConfig, fetcher, { search: 'Festival' });
  const second = await loadCatalog(eventConfig, fetcher, { search: 'Festival', page: 2 });
  assert.equal(first.total, 12);
  assert.equal(first.pageCount, 2);
  assert.deepEqual(first.trips.map(trip => trip.codigo), ['eq.natureza', 'EVT-EV-0', 'EVT-EV-1', 'EVT-EV-2', 'EVT-EV-3', 'EVT-EV-4']);
  assert.deepEqual(second.trips.map(trip => trip.codigo), ['EVT-EV-5', 'EVT-EV-6', 'EVT-EV-7', 'EVT-EV-8', 'EVT-EV-9', 'eq.outros']);
});

test('Eventos limita a consulta e a paginação aos primeiros 60 registros', async () => {
  const eventConfig = { ...config, catalogEventTable: 'eventos_brasilia' };
  const result = await loadCatalog(eventConfig, async url => {
    const { pathname, searchParams } = new URL(url);
    assert.equal(pathname, '/rest/v1/eventos_brasilia');
    assert.equal(searchParams.get('offset'), '54');
    assert.equal(searchParams.get('limit'), '6');
    const rows = Array.from({ length: 6 }, (_, index) => ({
      id_evento: `EV-${55 + index}`, nome_evento: `Evento ${55 + index}`, publicado: true,
    }));
    return Response.json(rows, { headers: { 'Content-Range': '54-59/581' } });
  }, { category: 'eventos', page: 11 });
  assert.equal(result.page, 10);
  assert.equal(result.pageCount, 10);
  assert.equal(result.total, 60);
  assert.equal(result.trips.length, 6);
});

test('detalhes e favoritos recuperam eventos pelo código e preservam o menor preço anunciado', async () => {
  const eventConfig = { ...config, catalogEventTable: 'eventos_brasilia' };
  const row = { id_evento: 'EV-02', nome_evento: 'Show', publicado: true, preco_minimo: '25.00' };
  const fetchEvent = (past, available = true) => async url => {
    const { pathname, searchParams } = new URL(url);
    assert.equal(pathname, '/rest/v1/eventos_brasilia');
    assert.equal(searchParams.get('id_evento'), 'in.("EV-02")');
    assert.equal(searchParams.has('and'), !past);
    return Response.json([{ ...row, publicado: available }]);
  };
  const trip = await loadTripDetails(eventConfig, 'EVT-EV-02', fetchEvent(true));
  assert.equal(trip.preco_minimo, 25);
  assert.equal(trip.preco_maximo, null);
  assert.equal(await loadTripDetails(eventConfig, trip.codigo, fetchEvent(true, false)), null);
  const favorites = await loadCatalog(eventConfig, fetchEvent(false), { codes: [trip.codigo] });
  assert.deepEqual(favorites.trips, [trip]);
  const ordinary = await loadCatalog(eventConfig, async url => {
    assert.equal(new URL(url).pathname, '/rest/v1/passeios');
    return Response.json([published]);
  }, { category: 'outros' });
  assert.equal(ordinary.storageKey, favorites.storageKey);
});

test('consulta somente publicados com chave pública no cabeçalho e preserva preços desconhecidos', async () => {
  const result = await loadCatalog(config, async (url, options) => {
    const request = new URL(url);
    assert.equal(request.pathname, '/rest/v1/passeios');
    assert.equal(request.searchParams.get('publicado'), 'eq.true');
    assert.equal(request.searchParams.get('order'), 'nome.asc,codigo.asc');
    assert.equal(request.searchParams.get('limit'), '10');
    assert.equal(request.searchParams.get('offset'), '0');
    assert.equal(options.headers.Prefer, 'count=exact');
    assert.equal(options.headers.apikey, config.supabasePublishableKey);
    assert.equal(options.headers.Authorization, undefined);
    assert.ok(!url.includes(config.supabasePublishableKey));
    return Response.json([published, { ...published, codigo: 'RASCUNHO', publicado: false }]);
  }, { category: 'outros' });
  assert.deepEqual(result.trips, [published]);
  assert.equal(result.source, 'supabase');
});

test('catálogo remoto vazio permanece vazio sem carregar exemplos fictícios', async () => {
  let calls = 0;
  const result = await loadCatalog(config, async () => { calls++; return Response.json([], { headers: { 'Content-Range': '*/0' } }); });
  assert.equal(calls, 6);
  assert.equal(result.total, 0);
  assert.deepEqual(result.trips, []);
});

test('tabela ausente, chave recusada e falha de rede têm mensagens úteis sem fallback', async () => {
  for (const [status, expected] of [[404, /SQL Editor/], [401, /recusou/], [403, /recusou/], [500, /Tente novamente/]]) {
    let calls = 0;
    await assert.rejects(loadCatalog(config, async () => { calls++; return new Response('', { status }); }, { category: 'outros' }), expected);
    assert.equal(calls, 1);
  }
  await assert.rejects(loadCatalog(config, async () => { throw new TypeError('Failed to fetch'); }), /conexão/);
});

test('rejeita chaves privadas e configuração inválida antes de enviar requisições', async () => {
  const fetcher = async () => { assert.fail('não deve enviar uma requisição'); };
  for (const key of ['sb_secret_private', 'eyJservice_role', '', undefined]) {
    await assert.rejects(loadCatalog({ ...config, supabasePublishableKey: key }, fetcher), /Publishable/);
  }
  for (const url of ['', 'http://example.supabase.co', 'https://example.supabase.co/rest/v1', 'https://user:password@example.supabase.co']) {
    await assert.rejects(loadCatalog({ ...config, supabaseUrl: url }, fetcher), /URL/);
  }
  await assert.rejects(loadCatalog({ ...config, catalogSource: 'unknown' }, fetcher), /demo ou supabase/);
});

test('separa escolhas de demonstração e de projetos Supabase distintos', async () => {
  const fetcher = async () => Response.json([], { headers: { 'Content-Range': '*/0' } });
  const live = await loadCatalog(config, fetcher);
  const other = await loadCatalog({ ...config, supabaseUrl: 'https://other.supabase.co' }, fetcher);
  const demo = await loadCatalog({ catalogSource: 'demo' }, async (url, options) => {
    assert.equal(url, './catalogo-demo.json');
    assert.equal(options.headers, undefined);
    return Response.json([published]);
  });
  assert.equal(demo.storageKey, 'bsbora.web.prototype.v1');
  assert.notEqual(live.storageKey, demo.storageKey);
  assert.notEqual(live.storageKey, other.storageKey);
});

test('resposta fora do contrato ou JSON inválido é recusado', async () => {
  for (const data of [{ message: 'erro' }, [null], [{ codigo: 1 }]]) {
    await assert.rejects(loadCatalog(config, async () => Response.json(data), { category: 'outros' }), /formato esperado/);
  }
  await assert.rejects(loadCatalog(config, async () => new Response('<html>'), { category: 'outros' }), /resposta inválida/);
});

test('permite o catálogo completo com armazenamento separado e recusa outros nomes de tabela', async () => {
  const result = await loadCatalog({ ...config, catalogTable: 'passeios_catalogo' }, async url => {
    assert.equal(new URL(url).pathname, '/rest/v1/passeios_catalogo');
    return Response.json([published]);
  }, { category: 'outros' });
  const original = await loadCatalog(config, async () => Response.json([]), { category: 'outros' });
  assert.notEqual(result.storageKey, original.storageKey);
  await assert.rejects(loadCatalog({ ...config, catalogTable: '../outro' }, async () => assert.fail()), /catalogTable/);
});

test('Todos é a união de até dez por vibe, com páginas só dessa amostra', async () => {
  const sizes = { natureza: 14, cultura: 2, gastronomia: 0, esporte: 1, entretenimento: 1105, outros: 8 };
  const data = Object.fromEntries(Object.entries(sizes).map(([categoria, size]) => [categoria,
    Array.from({ length: size }, (_, i) => ({ ...published, categoria, codigo: `${categoria}-${i}` }))]));
  const getCalls = [];
  const fetcher = async (url, options) => {
    const params = new URL(url).searchParams, category = params.get('categoria').slice(3);
    const rows = data[category], offset = Number(params.get('offset')), limit = Number(params.get('limit'));
    if (options.method === 'HEAD') return new Response(null, { headers: { 'Content-Range': `*/${rows.length}` } });
    assert.ok(limit > 0 && limit <= 10);
    assert.ok(offset + limit <= 10, 'não consulta além dos dez demonstrativos da vibe');
    getCalls.push({ category, offset, limit });
    return Response.json(rows.slice(offset, offset + limit), { headers: { 'Content-Range': `${offset}-${offset + limit - 1}/${rows.length}` } });
  };
  const first = await loadCatalog(config, fetcher);
  assert.equal(first.total, 31);
  assert.equal(first.pageCount, 6);
  assert.equal(first.trips.length, 6);
  assert.deepEqual(getCalls, [{ category: 'natureza', offset: 0, limit: 6 }]);
  const pages = [first];
  for (let page = 2; page <= first.pageCount; page++) {
    const before = getCalls.length;
    const result = await loadCatalog(config, fetcher, { page });
    assert.ok(getCalls.slice(before).reduce((sum, call) => sum + call.limit, 0) <= 6);
    pages.push(result);
  }
  assert.equal(pages.at(-1).trips.length, 1);
  const all = pages.flatMap(result => result.trips.map(trip => trip.codigo));
  const categories = [];
  for (const category of Object.keys(sizes)) {
    const result = await loadCatalog(config, fetcher, { category });
    assert.equal(result.total, Math.min(10, sizes[category]));
    categories.push(...result.trips.map(trip => trip.codigo));
  }
  assert.deepEqual(all, categories);
  assert.equal(new Set(all).size, 31);
  assert.deepEqual((await loadCatalog(config, fetcher, { page: 7 })).trips, []);
});

test('cada vibe consulta até dez e envia busca e filtros ao banco antes de limitar', async () => {
  for (const category of ['natureza', 'cultura', 'gastronomia', 'esporte', 'entretenimento', 'outros']) {
    const result = await loadCatalog(config, async url => {
      const params = new URL(url).searchParams;
      assert.equal(params.get('limit'), '10');
      assert.equal(params.get('offset'), '0');
      assert.equal(params.get('categoria'), `eq.${category}`);
      assert.equal(params.get('adequado_criancas'), 'eq.true');
      assert.equal(params.get('ambiente'), 'eq.ao_ar_livre');
      assert.equal(params.get('preco_minimo'), 'eq.0');
      assert.equal(params.get('preco_maximo'), 'eq.0');
      assert.match(params.get('or'), /nome.imatch/);
      assert.equal(params.get('regiao_administrativa'), 'imatch."g[uúùûü][aáàâãä]r[aáàâãä]"');
      return Response.json([{ ...published, categoria: category }], { headers: { 'Content-Range': '0-0/31' } });
    }, { category, page: 8, search: 'Arte, cultura', region: 'Guará', freeOnly: true, childrenOnly: true, environment: 'ao_ar_livre' });
    assert.equal(result.trips.length, 1);
    assert.equal(result.pageCount, 1);
    assert.equal(result.total, 10);
    assert.equal(result.page, 1);
  }
});

test('favoritos filtram por códigos e lista vazia não consulta o banco', async () => {
  const empty = await loadCatalog(config, async () => assert.fail('favoritos vazios'), { codes: [] });
  assert.equal(empty.total, 0);
  await loadCatalog(config, async url => {
    assert.equal(new URL(url).searchParams.get('codigo'), 'in.("REAL-001","OUTRO")');
    return Response.json([published]);
  }, { codes: ['REAL-001', 'OUTRO'] });
});

test('restaura apenas códigos da agenda em lotes limitados', async () => {
  let calls = 0;
  const codes = Array.from({ length: 8 }, (_, i) => `P-${i}`);
  const result = await loadPlannedTrips(config, [...codes, codes[0], null], async url => {
    const params = new URL(url).searchParams;
    const batch = JSON.parse(`[${params.get('codigo').slice(4, -1)}]`);
    assert.ok(batch.length <= 6);
    assert.equal(params.get('limit'), '6');
    calls++;
    return Response.json(batch.map(codigo => ({ ...published, codigo })));
  });
  assert.equal(calls, 2);
  assert.deepEqual(result.map(trip => trip.codigo), codes);
});

test('busca remota preserva acentos e trata pontuação como texto literal', async () => {
  await loadCatalog(config, async url => {
    const params = new URL(url).searchParams;
    assert.match(params.get('or'), /\[aáàâãä\]/);
    assert.match(params.get('or'), /\[iíìîï\]/);
    assert.ok(params.get('or').includes('\\\\('));
    return Response.json([]);
  }, { category: 'cultura', search: 'Brasília (arte)' });
});

test('modo demo mostra no máximo 60 passeios e dez por vibe', async () => {
  const categories = ['natureza', 'cultura', 'gastronomia', 'esporte', 'entretenimento', 'outros'];
  const data = categories.flatMap(categoria => Array.from({ length: 12 }, (_, i) =>
    ({ ...published, codigo: `${categoria}-${i}`, categoria })));
  const demo = { catalogSource: 'demo' };
  const fetcher = async () => Response.json(data);
  const selected = [];
  for (const category of categories) {
    const result = await loadCatalog(demo, fetcher, { category });
    assert.equal(result.trips.length, 10);
    assert.ok(result.trips.every(trip => trip.categoria === category));
    selected.push(...result.trips);
  }
  const all = [];
  for (let page = 1; page <= 10; page++) {
    const result = await loadCatalog(demo, fetcher, { page });
    assert.equal(result.total, 60);
    assert.equal(result.pageCount, 10);
    assert.equal(result.trips.length, 6);
    all.push(...result.trips);
  }
  assert.deepEqual(all, selected);
  assert.deepEqual((await loadCatalog(demo, fetcher, { page: 11 })).trips, []);
  assert.deepEqual(await loadTripDetails(demo, data[11].codigo, fetcher), data[11]);
});

test('o limite de dez da vibe é compartilhado entre fontes, inclusive nas páginas de Todos', async () => {
  const calls = [];
  const mixed = { ...config, catalogTables: ['passeios', 'passeios_catalogo'] };
  const fetcher = async (url, options) => {
    const request = new URL(url), params = request.searchParams;
    const table = request.pathname.split('/').at(-1), category = params.get('categoria').slice(3);
    const size = category === 'cultura' ? table === 'passeios' ? 4 : 8 : category === 'natureza' && table === 'passeios' ? 1 : 0;
    if (options.method === 'HEAD') return new Response(null, { headers: { 'Content-Range': `*/${size}` } });
    const offset = Number(params.get('offset')), limit = Number(params.get('limit'));
    calls.push({ table, category, offset, limit });
    return Response.json(Array.from({ length: Math.min(limit, size - offset) }, (_, i) =>
      ({ ...published, categoria: category, codigo: `${table}-${category}-${offset + i}` })), { headers: { 'Content-Range': `${offset}-${offset + limit - 1}/${size}` } });
  };
  const first = await loadCatalog(mixed, fetcher);
  const second = await loadCatalog(mixed, fetcher, { page: 2 });
  assert.equal(first.total, 11);
  assert.equal(first.pageCount, 2);
  assert.equal(first.trips.length, 6);
  assert.equal(second.trips.length, 5);
  assert.deepEqual(calls, [
    { table: 'passeios', category: 'natureza', offset: 0, limit: 1 },
    { table: 'passeios', category: 'cultura', offset: 0, limit: 4 },
    { table: 'passeios_catalogo', category: 'cultura', offset: 0, limit: 1 },
    { table: 'passeios_catalogo', category: 'cultura', offset: 1, limit: 5 },
  ]);
  const culture = await loadCatalog(mixed, fetcher, { category: 'cultura' });
  assert.equal(culture.total, 10);
  assert.deepEqual([...first.trips.slice(1), ...second.trips], culture.trips);
});

test('usa a fonte de eventos habilitada em Explorar no catálogo do chat', () => {
  assert.deepEqual(catalogSelection(siteConfig).catalog_tables, ['passeios', 'sessoes_cinema', 'eventos_brasilia']);
  assert.deepEqual(catalogSelection({ ...siteConfig, catalogSource: 'demo' }).catalog_tables, siteConfig.catalogTables);
});
