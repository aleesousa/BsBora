import test from 'node:test';
import assert from 'node:assert/strict';
import { AccountError, openAccountData } from '../dist/account-data.mjs';
import { createConversationStore } from '../dist/conversations.mjs';

test('o visitante retoma conversas na página e começa sem histórico ao reabrir', () => {
  const config = { catalogSource: 'demo', assistantMode: 'rules' };
  const visitor = createConversationStore(config);
  visitor.append(visitor.active, { role: 'user', content: 'Quero conhecer Brasília' });
  assert.equal(visitor.active.messages.length, 1);
  assert.deepEqual(createConversationStore(config).active.messages, []);
});

test('preserva a operação pendente e usa sua revisão ao salvar a mudança seguinte', async () => {
  const writes = [];
  let failed = false;
  const user = { id: 'one' };
  const request = async (path, options) => {
    if (path.startsWith('data?')) return { rows: [], next: null };
    const { body } = options;
    writes.push(body);
    if (!failed) {
      failed = true;
      throw new TypeError('Conexão interrompida');
    }
    return { revision: body.revision };
  };
  const data = await openAccountData(user, 'site', () => {}, request);
  data.save('theme', 'light');
  data.save('theme', 'dark');
  assert.equal(await data.flush(), false);
  assert.equal(await data.flush(), true);
  assert.equal(writes.length, 3);
  assert.deepEqual(writes[1], writes[0]);
  assert.equal(writes[2].previous, writes[0].revision);
  assert.equal(data.get('theme'), 'dark');
});

test('interrompe a gravação quando a sessão renovada pertence a outra conta', async () => {
  const user = { id: 'one' };
  let writes = 0, status;
  const request = async path => {
    if (path.startsWith('data?')) return { rows: [], next: null };
    writes++;
    throw new AccountError(401, 'Sessão expirada');
  };
  const data = await openAccountData(user, 'site', next => { status = next; }, request, async () => ({ user: { id: 'two' } }));
  data.save('planning', { profile: { name: 'Conta um' } });
  assert.equal(await data.flush(), false);
  assert.equal(writes, 1);
  assert.equal(status.error.status, 401);
});
