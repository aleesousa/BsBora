import test from 'node:test';
import assert from 'node:assert/strict';
import { buildChatRequest, requestAssistant, formatAssistantResponse, resolveAssistantEndpoint } from '../dist/assistant.mjs';
import { DEFAULT_PROFILE } from '../dist/model.mjs';

const state = {
  profile: { ...DEFAULT_PROFILE, name: 'Nome privado' }, favorites: ['FAVORITO'],
  freeDates: ['2026-11-01', '2026-11-14', '2026-12-05'],
  plan: [{ code: 'P-01', date: '2026-11-14', period: 'manha' }],
};
const body = buildChatRequest('Quero cultura', [], state, [], '2026-11', { catalogSource: 'supabase' }, '2026-11-03');
const result = { message: 'Bora!', itinerary: [], warnings: [], catalog_source: 'supabase', total_entradas_centavos: 0 };

test('site estático local envia chat para FastAPI sem alterar endpoints explícitos ou outras origens', () => {
  for (const hostname of ['localhost', '127.0.0.1']) {
    const location = { protocol: 'http:', hostname, port: '4173' };
    assert.equal(resolveAssistantEndpoint('/api/chat', location), `http://${hostname}:8000/api/chat`);
    assert.equal(resolveAssistantEndpoint('http://localhost:9000/api/chat', location), 'http://localhost:9000/api/chat');
    assert.equal(resolveAssistantEndpoint('/api/chat', { ...location, port: '8000' }), '/api/chat');
  }
  assert.equal(resolveAssistantEndpoint('/api/chat', { protocol: 'https:', hostname: 'bsbora.example', port: '4173' }), '/api/chat');
  assert.equal(resolveAssistantEndpoint('/api/chat', undefined), '/api/chat');
});

test('envia contexto do mês, dias futuros e ocupação sem nome, favoritos ou catálogo', () => {
  assert.deepEqual(body.context.free_dates, ['2026-11-14']);
  assert.deepEqual(body.context.occupied_slots, [{ date: '2026-11-14', period: 'manha' }]);
  assert.equal(body.context.available_centavos, 32000);
  assert.equal(body.information_only, true);
  assert.equal(body.agent_planning, undefined);
  assert.equal(body.transport, 'onibus');
  assert.equal(body.catalog_table, 'passeios');
  assert.ok(!JSON.stringify(body).includes('Nome privado'));
  assert.ok(!JSON.stringify(body).includes('FAVORITO'));
  assert.equal(body.trips, undefined);
});

test('limita o histórico às últimas doze mensagens', () => {
  const history = Array.from({ length: 18 }, (_, i) => ({ role: 'user', content: String(i) }));
  const request = buildChatRequest('Oi', history, state, [], '2026-11', { catalogSource: 'demo' });
  assert.equal(request.history.length, 12);
  assert.equal(request.history[0].content, '6');
});

test('consulta API por POST sem enviar chave e preserva resposta estruturada', async () => {
  const response = await requestAssistant('/api/chat', body, async (url, options) => {
    assert.equal(url, '/api/chat');
    assert.equal(options.method, 'POST');
    assert.deepEqual(JSON.parse(options.body), body);
    assert.deepEqual(options.headers, { 'Content-Type': 'application/json' });
    return Response.json(result);
  });
  assert.deepEqual(response, result);
});

test('erro de rede, API ausente, contrato inválido e catálogo divergente não geram resposta por regras', async () => {
  await assert.rejects(requestAssistant('/api/chat', body, async () => { throw new TypeError(); }), /Ollama/);
  await assert.rejects(requestAssistant('/api/chat', body, async () => new Response('<html>')), /FastAPI/);
  await assert.rejects(requestAssistant('/api/chat', body, async () => Response.json({ detail: 'Modelo indisponível' }, { status: 503 })), /Modelo indisponível/);
  for (const invalid of [{}, { ...result, catalog_source: 'demo' }, { ...result, itinerary: [null] }]) {
    await assert.rejects(requestAssistant('/api/chat', body, async () => Response.json(invalid)), /inválida/);
  }
});

test('roteiro formatado identifica entradas, fonte e condições ausentes', () => {
  const text = formatAssistantResponse({ ...result, total_entradas_centavos: 3000, itinerary: [{
    codigo: 'P-01', nome: 'Museu', regiao_administrativa: 'Guará', date: '2026-11-14', period: 'manha',
    motivo: 'Cultura', entrada_grupo_centavos: 3000, fonte_url: 'https://example.org/fonte', verificado_em: '2026-11-03',
  }] });
  assert.match(text, /Museu — Guará/);
  assert.match(text, /1\. 14 de novembro de 2026 · Manhã/);
  assert.match(text, /Registro: 3 de novembro de 2026/);
  assert.match(text, /Funcionamento não informado/);
  assert.match(text, /Total de entradas: R\$\s*30,00/);
  assert.match(text, /https:\/\/example.org\/fonte/);
});

test('aceita datas sem roteiro e inclui as consultas no histórico textual', async () => {
  const response = await requestAssistant('/api/chat', body, async () => Response.json({
    ...result, calendar_dates: ['2026-11-14'],
  }));
  assert.deepEqual(response.calendar_dates, ['2026-11-14']);
  assert.match(formatAssistantResponse(response), /Datas consultadas:\n14 de novembro de 2026/);
  assert.doesNotMatch(formatAssistantResponse(response), /sábado|2026-11-14/);
});

test('rejeita datas inexistentes ou fora do formato antes de apresentar a resposta', async () => {
  for (const dates of [['2026-02-31'], ['14/11/2026'], [null], '2026-11-14', Array(94).fill('2026-11-14')]) {
    await assert.rejects(requestAssistant('/api/chat', body, async () => Response.json({
      ...result, calendar_dates: dates,
    })), /datas inválidas/);
  }
});

test('rejeita comandos de agenda e roteiros no chat informativo', async () => {
  for (const changes of [{ schedule_requested: 'sim' }, { schedule_requested: true }, { planner_itinerary: true },
    { required_context_month: '2026-12' }, { itinerary: [{ codigo: 'P-01', nome: 'Museu', date: '2026-11-14',
      period: 'manha', entrada_grupo_centavos: 3000 }] }]) {
    await assert.rejects(requestAssistant('/api/chat', body, async () => Response.json({ ...result, ...changes })), /inválida/);
  }
});

test('ao consultar outro mês, envia o saldo e os conflitos daquele mês', () => {
  const current = { ...state, plan: [
    { code: 'P-01', date: '2026-11-14', period: 'manha' },
    { code: 'P-01', date: '2026-12-05', period: 'tarde' },
  ] };
  const trip = { codigo: 'P-01', preco_minimo: 10, preco_maximo: 10, regiao_administrativa: 'Plano Piloto' };
  const request = buildChatRequest('Marque para dezembro', [], current, [trip], '2026-12', { catalogSource: 'demo' }, '2026-11-10');
  assert.equal(request.context.month, '2026-12');
  assert.equal(request.context.available_centavos, 28000);
  assert.deepEqual(request.context.free_dates, ['2026-12-05']);
  assert.deepEqual(request.context.occupied_slots, [{ date: '2026-12-05', period: 'tarde' }]);
});
