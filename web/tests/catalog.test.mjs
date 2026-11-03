import test from 'node:test';
import assert from 'node:assert/strict';
import { loadCatalog } from '../dist/catalog.mjs';

const config = {
  catalogSource: 'supabase', supabaseUrl: 'https://example.supabase.co',
  supabasePublishableKey: 'sb_publishable_test',
};
const published = { codigo: 'REAL-001', nome: 'Passeio', descricao: 'Descrição', categoria: 'outros', regiao_administrativa: 'Guará', publicado: true, preco_minimo: null, preco_maximo: null };

test('consulta somente publicados com chave pública no cabeçalho e preserva preços desconhecidos', async () => {
  const result = await loadCatalog(config, async (url, options) => {
    const request = new URL(url);
    assert.equal(request.pathname, '/rest/v1/passeios');
    assert.equal(request.searchParams.get('publicado'), 'eq.true');
    assert.equal(request.searchParams.get('order'), 'nome.asc');
    assert.equal(options.headers.apikey, config.supabasePublishableKey);
    assert.equal(options.headers.Authorization, undefined);
    assert.ok(!url.includes(config.supabasePublishableKey));
    return Response.json([published, { ...published, codigo: 'RASCUNHO', publicado: false }]);
  });
  assert.deepEqual(result.trips, [published]);
  assert.equal(result.source, 'supabase');
});

test('catálogo remoto vazio permanece vazio sem carregar exemplos fictícios', async () => {
  let calls = 0;
  const result = await loadCatalog(config, async () => { calls++; return Response.json([]); });
  assert.equal(calls, 1);
  assert.deepEqual(result.trips, []);
});

test('tabela ausente, chave recusada e falha de rede têm mensagens úteis sem fallback', async () => {
  for (const [status, expected] of [[404, /SQL Editor/], [401, /recusou/], [403, /recusou/], [500, /Tente novamente/]]) {
    let calls = 0;
    await assert.rejects(loadCatalog(config, async () => { calls++; return new Response('', { status }); }), expected);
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
  const fetcher = async () => Response.json([]);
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
    await assert.rejects(loadCatalog(config, async () => Response.json(data)), /formato esperado/);
  }
  await assert.rejects(loadCatalog(config, async () => new Response('<html>')), /resposta inválida/);
});

test('permite o catálogo completo com armazenamento separado e recusa outros nomes de tabela', async () => {
  const result = await loadCatalog({ ...config, catalogTable: 'passeios_catalogo' }, async url => {
    assert.equal(new URL(url).pathname, '/rest/v1/passeios_catalogo');
    return Response.json([published]);
  });
  const original = await loadCatalog(config, async () => Response.json([]));
  assert.notEqual(result.storageKey, original.storageKey);
  await assert.rejects(loadCatalog({ ...config, catalogTable: '../outro' }, async () => assert.fail()), /catalogTable/);
});
