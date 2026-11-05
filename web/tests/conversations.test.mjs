import test from 'node:test';
import assert from 'node:assert/strict';
import { createConversationStore, conversationStorageKey, conversationTitle, conversationContext } from '../dist/conversations.mjs';

const config = { catalogSource: 'supabase', supabaseUrl: 'https://example.supabase.co', catalogTables: ['passeios', 'sessoes_cinema'], assistantMode: 'local' };
const memory = () => {
  const values = new Map();
  return { getItem: key => values.get(key), setItem: (key, value) => values.set(key, value) };
};

test('salva conversas independentes, restaura a ativa e permite retomar o histórico', () => {
  const storage = memory(), store = createConversationStore(config, { storage });
  const first = store.active;
  store.append(first, { role: 'user', content: 'Quero natureza', context: true });
  store.append(first, { role: 'assistant', content: 'Um parque!', context: true });
  const second = store.create();
  store.append(second, { role: 'user', content: 'Quero cinema' });
  assert.equal(store.conversations.length, 2);
  assert.equal(conversationTitle(first), 'Quero natureza');
  assert.equal(conversationTitle(second), 'Quero cinema');
  const restored = createConversationStore(config, { storage });
  assert.equal(restored.active.id, second.id);
  assert.ok(restored.select(first.id));
  assert.equal(restored.active.messages[1].content, 'Um parque!');
  assert.deepEqual(conversationContext(restored.active), [{ role: 'user', content: 'Quero natureza' }, { role: 'assistant', content: 'Um parque!' }]);
  assert.equal(restored.select('inexistente'), false);
  assert.equal(createConversationStore(config, { storage }).active.id, first.id);
});

test('uma resposta atrasada é salva na conversa original', () => {
  const storage = memory(), store = createConversationStore(config, { storage });
  const first = store.active;
  store.append(first, { role: 'user', content: 'Primeira pergunta' });
  const second = store.create();
  store.append(first, { role: 'assistant', content: 'Resposta atrasada', context: true });
  assert.equal(store.active.id, second.id);
  assert.deepEqual(store.active.messages, []);
  const restored = createConversationStore(config, { storage });
  restored.select(first.id);
  assert.equal(restored.active.messages.at(-1).content, 'Resposta atrasada');
});

test('não duplica conversas vazias e não envia falhas nem saudações como contexto', () => {
  const store = createConversationStore(config, { storage: memory() });
  const id = store.active.id;
  assert.equal(store.create().id, id);
  store.append(store.active, { role: 'user', content: 'Pergunta sem resposta' });
  store.append(store.active, { role: 'assistant', content: 'Falha da API' });
  assert.deepEqual(conversationContext(store.active), []);
  for (let i = 0; i < 16; i++) store.append(store.active, { role: i % 2 ? 'assistant' : 'user', content: `${i}`, context: true });
  assert.equal(conversationContext(store.active).length, 12);
  assert.equal(conversationContext(store.active)[0].content, '4');
  assert.equal(store.active.messages.length, 18);
});

test('mantém referências estruturadas e contexto completo ao restaurar', () => {
  const storage = memory(), store = createConversationStore(config, { storage });
  const reference = { nome: 'Filme', horarios: '18h', descricao: 'Descrição', regras_preco: 'Inteira', fonte_url: 'https://ingresso.com/', preco_inteira_centavos: 3000 };
  store.append(store.active, { role: 'assistant', content: 'Programação', context: true, contextContent: 'Programação e fontes', references: [reference] });
  const restored = createConversationStore(config, { storage });
  assert.equal(restored.active.messages[0].references[0].nome, 'Filme');
  assert.equal(conversationContext(restored.active)[0].content, 'Programação e fontes');
});

test('separa demo, projetos, tabelas e modos, ignorando a ordem das tabelas', () => {
  const key = conversationStorageKey(config);
  assert.equal(key, conversationStorageKey({ ...config, catalogTables: [...config.catalogTables].reverse() }));
  for (const changes of [{ catalogSource: 'demo' }, { supabaseUrl: 'https://outro.supabase.co' }, { catalogTables: ['passeios'] }, { assistantMode: 'rules' }]) {
    assert.notEqual(key, conversationStorageKey({ ...config, ...changes }));
  }
});

test('recupera armazenamento corrompido e descarta entradas inválidas', () => {
  for (const raw of ['{invalido', 'null', '{"version":3}', JSON.stringify({ version: 1, activeId: 'missing', conversations: [null, { id: 'valid', updatedAt: 123, messages: [null, { role: 'script', content: 'x' }, { role: 'user', content: '<script>texto</script>' }] }] })]) {
    const storage = memory(); storage.setItem(conversationStorageKey(config), raw);
    const store = createConversationStore(config, { storage });
    assert.ok(store.active);
    if (store.active.id === 'valid') assert.equal(store.active.messages.length, 1);
  }
});

test('continua na sessão e avisa uma vez quando o navegador bloqueia leitura ou gravação', () => {
  let notices = 0;
  const storage = { getItem() { throw new Error('Bloqueado'); }, setItem() { throw new Error('Sem espaço'); } };
  const store = createConversationStore(config, { storage, onUnavailable: () => notices++ });
  store.append(store.active, { role: 'user', content: 'Oi' });
  const first = store.active.id; store.create(); store.select(first);
  assert.equal(store.active.messages[0].content, 'Oi');
  assert.equal(notices, 1);
});
