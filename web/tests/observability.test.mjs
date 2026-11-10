import test from 'node:test';
import assert from 'node:assert/strict';
import { formatResponseTiming, normalizeObservability } from '../dist/observability.mjs';
import { createConversationStore, conversationContext } from '../dist/conversations.mjs';
import { requestAssistant, formatAssistantResponse } from '../dist/assistant.mjs';

const metrics = { request_id: 'test-request', total_elapsed_ms: 1500, model_called: true, model_elapsed_ms: 1250 };
const result = { message: 'Resposta', itinerary: [], warnings: [], catalog_source: 'demo', total_entradas_centavos: 0, observability: metrics };

test('exibe tempo total e da LLM em segundos e distingue respostas sem inferência', () => {
  assert.equal(formatResponseTiming(metrics), 'Resposta em 1,50 s · LLM: 1,25 s');
  assert.equal(formatResponseTiming({ ...metrics, total_elapsed_ms: 0, model_called: false, model_elapsed_ms: null }),
    'Resposta em 0,00 s · Sem chamada à LLM');
  assert.equal(formatResponseTiming(undefined), '');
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
  store.append(store.active, { role: 'assistant', content: 'Resposta', context: true, observability: metrics });
  const restored = createConversationStore(config, { storage });
  assert.deepEqual(restored.active.messages[0].observability, metrics);
  assert.deepEqual(conversationContext(restored.active), [{ role: 'assistant', content: 'Resposta' }]);
});

test('descarta tempos inválidos do armazenamento e rejeita metadados inválidos na API', async () => {
  for (const change of [{ total_elapsed_ms: -1 }, { total_elapsed_ms: '1500' }, { model_elapsed_ms: null },
    { model_elapsed_ms: -1 }, { request_id: '' }, { model_called: false }, { model_called: 'true' }]) {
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
