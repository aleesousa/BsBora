import test from 'node:test';
import assert from 'node:assert/strict';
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

test('consulta somente publicados com chave pública no cabeçalho e preserva preços desconhecidos', async () => {
  const result = await loadCatalog(config, async (url, options) => {
    const request = new URL(url);
    assert.equal(request.pathname, '/rest/v1/passeios');
    assert.equal(request.searchParams.get('publicado'), 'eq.true');
    assert.equal(request.searchParams.get('order'), 'nome.asc,codigo.asc');
    assert.equal(request.searchParams.get('limit'), '6');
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

test('Todos é a união de até seis por vibe, com páginas só dessa amostra', async () => {
  const sizes = { natureza: 14, cultura: 2, gastronomia: 0, esporte: 1, entretenimento: 1105, outros: 8 };
  const data = Object.fromEntries(Object.entries(sizes).map(([categoria, size]) => [categoria,
    Array.from({ length: size }, (_, i) => ({ ...published, categoria, codigo: `${categoria}-${i}` }))]));
  const getCalls = [];
  const fetcher = async (url, options) => {
    const params = new URL(url).searchParams, category = params.get('categoria').slice(3);
    const rows = data[category], offset = Number(params.get('offset')), limit = Number(params.get('limit'));
    if (options.method === 'HEAD') return new Response(null, { headers: { 'Content-Range': `*/${rows.length}` } });
    assert.ok(limit > 0 && limit <= 6);
    assert.ok(offset + limit <= 6, 'não consulta além dos seis demonstrativos da vibe');
    getCalls.push({ category, offset, limit });
    return Response.json(rows.slice(offset, offset + limit), { headers: { 'Content-Range': `${offset}-${offset + limit - 1}/${rows.length}` } });
  };
  const first = await loadCatalog(config, fetcher);
  assert.equal(first.total, 21);
  assert.equal(first.pageCount, 4);
  assert.equal(first.trips.length, 6);
  assert.deepEqual(getCalls, [{ category: 'natureza', offset: 0, limit: 6 }]);
  const pages = [first];
  for (let page = 2; page <= first.pageCount; page++) {
    const before = getCalls.length;
    const result = await loadCatalog(config, fetcher, { page });
    assert.ok(getCalls.slice(before).reduce((sum, call) => sum + call.limit, 0) <= 6);
    pages.push(result);
  }
  assert.equal(pages.at(-1).trips.length, 3);
  const all = pages.flatMap(result => result.trips.map(trip => trip.codigo));
  const categories = [];
  for (const category of Object.keys(sizes)) {
    const result = await loadCatalog(config, fetcher, { category });
    assert.equal(result.total, Math.min(6, sizes[category]));
    categories.push(...result.trips.map(trip => trip.codigo));
  }
  assert.deepEqual(all, categories);
  assert.equal(new Set(all).size, 21);
  assert.deepEqual((await loadCatalog(config, fetcher, { page: 5 })).trips, []);
});

test('cada vibe consulta até seis e envia busca e filtros ao banco antes de limitar', async () => {
  for (const category of ['natureza', 'cultura', 'gastronomia', 'esporte', 'entretenimento', 'outros']) {
    const result = await loadCatalog(config, async url => {
      const params = new URL(url).searchParams;
      assert.equal(params.get('limit'), '6');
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
    assert.equal(result.total, 6);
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

test('modo demo respeita seis por vibe, menos opções e páginas de seis', async () => {
  const data = ['natureza', 'cultura', 'gastronomia'].flatMap((categoria, group) =>
    Array.from({ length: group === 2 ? 3 : 8 }, (_, i) => ({ ...published, codigo: `${categoria}-${i}`, categoria })));
  const fetcher = async () => Response.json(data);
  for (const category of ['natureza', 'cultura']) {
    const result = await loadCatalog({ catalogSource: 'demo' }, fetcher, { category });
    assert.equal(result.trips.length, 6);
    assert.ok(result.trips.every(trip => trip.categoria === category));
    assert.equal(result.pageCount, 1);
  }
  const food = await loadCatalog({ catalogSource: 'demo' }, fetcher, { category: 'gastronomia' });
  assert.equal(food.trips.length, 3);
  const last = await loadCatalog({ catalogSource: 'demo' }, fetcher, { page: 3 });
  assert.equal(last.trips.length, 3);
  assert.equal(last.total, 15);
  assert.equal(last.pageCount, 3);
});

test('o limite de seis da vibe é compartilhado entre fontes, inclusive nas páginas de Todos', async () => {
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
  assert.equal(first.total, 7);
  assert.equal(first.pageCount, 2);
  assert.equal(first.trips.length, 6);
  assert.equal(second.trips.length, 1);
  assert.deepEqual(calls, [
    { table: 'passeios', category: 'natureza', offset: 0, limit: 1 },
    { table: 'passeios', category: 'cultura', offset: 0, limit: 4 },
    { table: 'passeios_catalogo', category: 'cultura', offset: 0, limit: 1 },
    { table: 'passeios_catalogo', category: 'cultura', offset: 1, limit: 1 },
  ]);
  const culture = await loadCatalog(mixed, fetcher, { category: 'cultura' });
  assert.equal(culture.total, 6);
  assert.deepEqual([...first.trips.slice(1), ...second.trips], culture.trips);
});
