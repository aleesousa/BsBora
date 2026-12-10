export class AccountError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

export async function accountRequest(path, { method = 'POST', body, timeout = 18000 } = {}) {
  const json = body === undefined ? undefined : JSON.stringify(body);
  const response = await fetch(`/api/account/${path}`, {
    method, credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(timeout),
    ...(json ? { body: json, headers: { 'Content-Type': 'application/json' }, keepalive: path === 'data' && json.length < 14000 } : {}),
  });
  if (response.status === 204) return null;
  const result = await response.json().catch(() => null);
  if (!response.ok || !result) {
    throw new AccountError(response.status, result?.detail || 'Não foi possível acessar sua conta. Tente novamente.');
  }
  return result;
}

export function accountSession() {
  const restore = () => accountRequest('session');
  return navigator.locks ? navigator.locks.request('bsbora-auth', restore) : restore();
}

export async function openAccountData(user, scope, onStatus, request = accountRequest, restore = accountSession) {
  let renewal;
  async function authenticated(path, options) {
    try {
      return await request(path, options);
    } catch (error) {
      if (error.status !== 401) throw error;
      renewal ??= restore().finally(() => { renewal = null; });
      const { user: current } = await renewal;
      if (current?.id !== user.id) throw new AccountError(401, 'Sua sessão expirou. Entre novamente para acessar sua conta.');
      return request(path, options);
    }
  }

  const records = new Map();
  const query = new URLSearchParams({ user_id: user.id, scope });
  do {
    const { rows, next } = await authenticated(`data?${query}`, { method: 'GET' });
    for (const { key, revision, value } of rows) records.set(key, { revision, value: JSON.stringify(value) });
    if (!next) break;
    query.set('after', next);
  } while (true);

  const pending = new Map();
  function report() {
    const error = [...pending.values()].find(change => change.error)?.error;
    onStatus({ error, pending: pending.size > 0 });
  }

  function process(key, change) {
    if (change.job) return change.job;
    change.error = null;
    change.job = (async () => {
      try {
        while (change.current) {
          const { revision, value } = change.current;
          const result = await authenticated('data', { body: {
            user_id: user.id, scope, key, previous: records.get(key)?.revision ?? null,
            revision, value: JSON.parse(value),
          } });
          if (result.revision) records.set(key, { revision: result.revision, value });
          else records.delete(key);
          change.current = change.next;
          change.next = null;
          if (change.current?.value === value) change.current = null;
        }
        pending.delete(key);
      } catch (error) {
        change.error = error;
      } finally {
        change.job = null;
        report();
      }
    })();
    report();
    return change.job;
  }

  return {
    get(key) { return JSON.parse(records.get(key)?.value ?? 'null'); },
    entries(prefix) {
      return [...records].filter(([key]) => key.startsWith(prefix)).map(([, record]) => JSON.parse(record.value));
    },
    save(key, value) {
      const serialized = JSON.stringify(value);
      const change = pending.get(key);
      if (serialized === (change?.next?.value ?? change?.current?.value ?? records.get(key)?.value ?? 'null')) return;
      const operation = { revision: crypto.randomUUID(), value: serialized };
      if (change) {
        change.next = operation;
      } else {
        const next = { current: operation, next: null, error: null, job: null };
        pending.set(key, next);
        process(key, next);
      }
    },
    get pending() { return pending.size > 0; },
    async flush() {
      await Promise.all([...pending].map(([key, change]) => process(key, change)));
      return pending.size === 0;
    },
  };
}
