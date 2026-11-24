import test from 'node:test';
import assert from 'node:assert/strict';
import { renderResponseTimings, normalizeObservability } from '../dist/observability.mjs';
import { createConversationStore, conversationContext } from '../dist/conversations.mjs';
import { requestAssistant, formatAssistantResponse } from '../dist/assistant.mjs';

const metrics = { request_id: 'test-request', total_elapsed_ms: 1500, model_called: true, model_elapsed_ms: 1250 };
const result = { message: 'Resposta', itinerary: [], warnings: [], catalog_source: 'demo', total_entradas_centavos: 0, observability: metrics };

test('exibe o tempo do chat no rodapé e indica agentes que não participaram', () => {
  const doc = { createElement: tag => ({ tag, ownerDocument: doc, children: [], dataset: {},
    append(...nodes) { this.children.push(...nodes); } }) };
  const message = doc.createElement('div');
  const body = doc.createElement('p');
  message.append(body);
  renderResponseTimings(message, metrics);
  const [content, footer] = message.children;
  assert.equal(content, body);
  assert.equal(footer.dataset.requestId, 'test-request');
  assert.deepEqual(footer.children.map(row => row.children.map(node => node.textContent)), [
    ['Resposta total:', '1,50 s'],
    ['Resposta do A-Planejador:', 'Não acionado'],
    ['Resposta do A-Eventos:', 'Não acionado'],
    ['Resposta do A-Financeiro:', 'Não acionado'],
  ]);
  renderResponseTimings(message, undefined);
  assert.equal(message.children.length, 2);
});

test('contrato preserva metadados válidos e aceita respostas de versões anteriores', async () => {
  const response = await requestAssistant('/api/chat', { catalog_source: 'demo' }, async () => Response.json(result));
  assert.deepEqual(response.observability, metrics);
  assert.equal(formatAssistantResponse(response), 'Resposta');
  const legacy = { ...result }; delete legacy.observability;
  assert.deepEqual(await requestAssistant('/api/chat', { catalog_source: 'demo' }, async () => Response.json(legacy)), legacy);
});

test('histórico restaura os tempos sem enviá-los no contexto da LLM', () => {
  let stored;
  const storage = { getItem: () => stored, setItem: (key, value) => { stored = value; } };
  const config = { catalogSource: 'demo', assistantMode: 'local' };
  const store = createConversationStore(config, { storage });
  const plannerMetrics = { ...metrics, planejador_elapsed_ms: 300, eventos_elapsed_ms: 600, financeiro_elapsed_ms: 25 };
  store.append(store.active, { role: 'assistant', content: 'Resposta', context: true, observability: plannerMetrics });
  const restored = createConversationStore(config, { storage });
  assert.deepEqual(restored.active.messages[0].observability, plannerMetrics);
  assert.deepEqual(conversationContext(restored.active), [{ role: 'assistant', content: 'Resposta' }]);
});

test('descarta tempos inválidos do armazenamento e rejeita metadados inválidos na API', async () => {
  for (const change of [{ total_elapsed_ms: -1 }, { total_elapsed_ms: '1500' }, { model_elapsed_ms: null },
    { model_elapsed_ms: -1 }, { request_id: '' }, { model_called: false }, { model_called: 'true' },
    { planejador_elapsed_ms: -1 }, { eventos_elapsed_ms: '200' }, { financeiro_elapsed_ms: 'Infinity' }]) {
    const invalid = { ...metrics, ...change };
    assert.equal(normalizeObservability(invalid), null);
    await assert.rejects(requestAssistant('/api/chat', { catalog_source: 'demo' }, async () => Response.json({ ...result, observability: invalid })), /inválida/);
    const store = createConversationStore({ catalogSource: 'demo' }, { storage: { getItem: () => null, setItem() {} } });
    store.append(store.active, { role: 'assistant', content: 'Resposta', observability: invalid });
    assert.equal(store.active.messages[0].observability, undefined);
  }
  assert.equal(normalizeObservability({ ...metrics, total_elapsed_ms: Infinity }), null);
  assert.equal(normalizeObservability({ ...metrics, model_elapsed_ms: NaN }), null);
});
