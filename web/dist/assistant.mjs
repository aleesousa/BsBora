// Contrato do chat local. Não envia nome, favoritos ou catálogo fornecido pelo navegador.
import { dateKey, summarize, money, formatDate } from './model.mjs';

export function resolveAssistantEndpoint(endpoint, location = globalThis.location) {
  // O servidor estático local não possui rotas de API. Usa o FastAPI já iniciado.
  if (endpoint === '/api/chat' && location?.protocol === 'http:' && location.port === '4173'
      && ['127.0.0.1', 'localhost'].includes(location.hostname)) {
    return `http://${location.hostname}:8000/api/chat`;
  }
  return endpoint;
}

export function buildChatRequest(message, history, state, trips, month, config, today = dateKey(new Date())) {
  return {
    message,
    history: history.slice(-12),
    catalog_source: config.catalogSource,
    catalog_table: config.catalogTable ?? 'passeios',
    context: {
      month,
      participants: state.profile.participants,
      available_centavos: Math.max(0, summarize(state.plan, trips, state.profile, month).available),
      origin: state.profile.origin,
      interests: state.profile.interests,
      children: state.profile.children,
      free_dates: state.freeDates.filter(date => date.startsWith(month) && date >= today),
      occupied_slots: state.plan.filter(item => item.date.startsWith(month)).map(({ date, period }) => ({ date, period })),
    },
  };
}

export async function requestAssistant(endpoint, body, fetcher = fetch) {
  let response;
  try {
    response = await fetcher(resolveAssistantEndpoint(endpoint), {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body), signal: AbortSignal.timeout(135000),
    });
  } catch {
    throw new Error('O assistente local não respondeu. Confira se a API e o Ollama estão em execução e envie a mensagem novamente.');
  }
  let result;
  try { result = await response.json(); } catch {
    throw new Error('A API do chat não está disponível neste endereço. Abra o site pelo servidor FastAPI e tente novamente.');
  }
  if (!response.ok) {
    throw new Error(typeof result.detail === 'string' ? result.detail : 'Não foi possível atender ao pedido. Confira suas preferências e tente novamente.');
  }
  if (result.catalog_source !== body.catalog_source || typeof result.message !== 'string'
      || !Array.isArray(result.itinerary) || !Array.isArray(result.warnings)
      || !result.warnings.every(warning => typeof warning === 'string')
      || !Number.isSafeInteger(result.total_entradas_centavos) || result.total_entradas_centavos < 0
      || result.itinerary.some(step => !step || typeof step.codigo !== 'string' || typeof step.nome !== 'string'
        || !/^\d{4}-\d{2}-\d{2}$/.test(step.date) || !['manha', 'tarde', 'noite'].includes(step.period)
        || !Number.isSafeInteger(step.entrada_grupo_centavos) || step.entrada_grupo_centavos < 0)) {
    throw new Error('O assistente retornou uma resposta inválida. Tente novamente.');
  }
  return result;
}

export function formatAssistantResponse(result) {
  const periods = { manha: 'Manhã', tarde: 'Tarde', noite: 'Noite' };
  const parts = [result.message];
  if (result.cinema_references?.length) parts.push('Sessões consultadas', ...result.cinema_references.map(reference => [
    reference.nome, reference.horarios,
    reference.preco_inteira_centavos === null ? 'Inteira: preço não informado.' : `Inteira por pessoa: ${money(reference.preco_inteira_centavos)}`,
    reference.regras_preco, `Fonte: ${reference.fonte_url}`,
  ].join('\n')));
  if (result.itinerary.length) {
    parts.push('Seu roteiro sugerido');
    parts.push(...result.itinerary.map((step, i) => [
      `${i + 1}. ${formatDate(step.date)} · ${periods[step.period]}`,
      `${step.nome} — ${step.regiao_administrativa}`,
      step.motivo,
      step.endereco ? `Endereço: ${step.endereco}` : 'Endereço não informado.',
      step.horarios ? `Funcionamento cadastrado: ${step.horarios}` : 'Funcionamento não informado.',
      step.duracao_estimada_minutos ? `Duração estimada: ${step.duracao_estimada_minutos} min.` : 'Duração não informada.',
      `Entradas para o grupo: ${money(step.entrada_grupo_centavos)}`,
      step.regras_preco,
      `Fonte: ${step.fonte_url} · Registro: ${step.verificado_em}`,
    ].filter(Boolean).join('\n')));
    parts.push(`Total de entradas: ${money(result.total_entradas_centavos)}`);
  }
  parts.push(...result.warnings);
  return parts.join('\n\n');
}
