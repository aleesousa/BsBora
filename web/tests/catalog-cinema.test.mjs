import test from 'node:test';
import assert from 'node:assert/strict';
import { adaptCinemaSession, cinemaToday } from '../dist/cinema.mjs';
import { loadCatalog } from '../dist/catalog.mjs';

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
