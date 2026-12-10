// Conversas em memória com restauração e gravação opcionais.
import { normalizeObservability } from './observability.mjs?v=20261120-chat-agents';
import { validPlaceReference } from './place-references.mjs';

export function conversationStorageKey(config) {
  const source = config.catalogSource === 'supabase'
    ? [config.supabaseUrl?.replace(/\/$/, ''), [...(config.catalogTables ?? [config.catalogTable ?? 'passeios'])].sort().join(',')]
    : ['demo'];
  return `bsbora.web.conversations.v1:${JSON.stringify([config.catalogSource, ...source, config.assistantMode])}`;
}

function normalizeMessage(message) {
  if (!message || !['user', 'assistant'].includes(message.role) || typeof message.content !== 'string') return null;
  const observability = message.role === 'assistant' ? normalizeObservability(message.observability) : null;
  const references = Array.isArray(message.references) ? message.references.filter(reference => reference
    && ['nome', 'horarios', 'descricao', 'regras_preco', 'fonte_url'].every(key => typeof reference[key] === 'string')
    && (reference.preco_inteira_centavos === null || (Number.isSafeInteger(reference.preco_inteira_centavos) && reference.preco_inteira_centavos >= 0)))
    .map(reference => ({ ...reference, endereco: typeof reference.endereco === 'string' ? reference.endereco : '' })) : [];
  return { role: message.role, content: message.content, context: message.context === true,
    ...(message.role === 'assistant' && Array.isArray(message.placeReferences)
      ? { placeReferences: message.placeReferences.filter(validPlaceReference).slice(0, 3) } : {}),
    ...(observability ? { observability } : {}),
    ...(typeof message.contextContent === 'string' ? { contextContent: message.contextContent } : {}),
    ...(message.role === 'assistant' && typeof message.itineraryText === 'string' && message.itineraryText.trim()
      ? { itineraryText: message.itineraryText } : {}), references };
}

export function conversationTitle(conversation) {
  return conversation.messages.find(message => message.role === 'user')?.content.replace(/\s+/g, ' ').trim() || 'Nova conversa';
}

export function conversationContext(conversation) {
  return conversation.messages.filter(message => message.context)
    .slice(-12).map(message => ({ role: message.role, content: (message.contextContent ?? message.content).slice(0, 6000) }));
}

export function conversationItinerary(conversation) {
  return conversation.messages.findLast(message => message.role === 'assistant' && message.itineraryText)?.itineraryText ?? '';
}

export function createConversationStore(config, { storage, initial, onChange = () => {}, onUnavailable = () => {} } = {}) {
  const key = conversationStorageKey(config);
  let conversations = [], activeId, warned = false;
  const unavailable = () => { if (!warned) { warned = true; onUnavailable(); } };
  try {
    const raw = initial ?? JSON.parse(storage?.getItem(key) || 'null');
    if (raw?.version === 1 && Array.isArray(raw.conversations)) {
      const ids = new Set();
      conversations = raw.conversations.filter(conversation => {
        if (!conversation || typeof conversation.id !== 'string' || !conversation.id || ids.has(conversation.id)
            || !Number.isFinite(conversation.updatedAt) || !Array.isArray(conversation.messages)) return false;
        ids.add(conversation.id); return true;
      }).map(conversation => ({ id: conversation.id, updatedAt: conversation.updatedAt,
        messages: conversation.messages.map(normalizeMessage).filter(Boolean) }));
      activeId = raw.activeId;
    }
  } catch (error) {
    if (!(error instanceof SyntaxError)) unavailable();
  }
  const store = {
    get active() { return conversations.find(conversation => conversation.id === activeId); },
    get conversations() { return [...conversations].sort((a, b) => b.updatedAt - a.updatedAt); },
    save(change = {}) {
      onChange({ activeId, ...change });
      try { storage?.setItem(key, JSON.stringify({ version: 1, activeId, conversations })); }
      catch { unavailable(); }
    },
    create(save = true) {
      if (store.active && !store.active.messages.length) return store.active;
      const conversation = { id: globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`,
        updatedAt: Date.now(), messages: [] };
      conversations.push(conversation); activeId = conversation.id;
      if (save) store.save({ conversation });
      return conversation;
    },
    select(id) {
      if (!conversations.some(conversation => conversation.id === id)) return false;
      activeId = id; store.save(); return true;
    },
    remove(id) {
      if (!conversations.some(conversation => conversation.id === id)) return false;
      conversations = conversations.filter(conversation => conversation.id !== id);
      if (activeId === id) activeId = store.conversations[0]?.id;
      if (!store.active) store.create(false);
      store.save({ removedId: id });
      return true;
    },
    append(conversation, message) {
      // Respostas pendentes não podem restaurar uma conversa que foi excluída.
      if (!conversations.includes(conversation)) return null;
      const normalized = normalizeMessage(message);
      if (!normalized) throw new Error('Mensagem inválida.');
      conversation.messages.push(normalized); conversation.updatedAt = Date.now();
      store.save({ conversation });
      return normalized;
    },
  };
  if (!store.active) activeId = store.conversations[0]?.id;
  if (!store.active) store.create(false);
  return store;
}
