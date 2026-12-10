// Contrato do chat local. Não envia nome, favoritos ou catálogo fornecido pelo navegador.
import { dateKey, summarize, money, formatDate } from './model.mjs';
import { normalizeObservability } from './observability.mjs?v=20261120-chat-agents';
import { validPlaceReference, placePrice } from './place-references.mjs';
import { catalogSelection } from './config.mjs?v=20261201-eventos';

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
    information_only: true,
    transport: state.profile.transport === 'aplicativo' ? 'uber' : state.profile.transport,
    ...catalogSelection(config),
    context: {
      month,
      participants: state.profile.participants,
      available_centavos: Math.max(0, summarize(state.plan, trips, state.profile, month).available),
      origin: state.profile.origin,
      interests: state.profile.interests,
      children: state.profile.children,
      free_dates: state.freeDates.filter(date => date.startsWith(month) && date >= today),
      occupied_slots: state.plan.filter(item => item.date.startsWith(month) && item.period !== 'a_confirmar').map(({ date, period }) => ({ date, period })),
    },
  };
}

export async function requestAssistant(endpoint, body, fetcher = fetch) {
  let response;
  try {
    response = await fetcher(resolveAssistantEndpoint(endpoint), {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body), signal: AbortSignal.timeout(body.agent_planning ? 300000 : 135000),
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
  if (result.observability !== undefined && result.observability !== null
      && !normalizeObservability(result.observability)) {
    throw new Error('O assistente retornou uma resposta inválida. Tente novamente.');
  }
  if (result.calendar_dates !== undefined && (!Array.isArray(result.calendar_dates)
      || result.calendar_dates.length > 93 || result.calendar_dates.some(value => {
        if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return true;
        const date = new Date(`${value}T12:00:00`);
        return Number.isNaN(date.valueOf()) || dateKey(date) !== value;
      }))) throw new Error('O assistente retornou datas inválidas. Tente novamente.');
  if (result.catalog_source !== body.catalog_source || typeof result.message !== 'string'
      || (result.schedule_requested !== undefined && typeof result.schedule_requested !== 'boolean')
      || (result.planner_itinerary !== undefined && typeof result.planner_itinerary !== 'boolean')
      || (result.place_references !== undefined && (!Array.isArray(result.place_references)
        || result.place_references.length > 3 || !result.place_references.every(validPlaceReference)))
      || (result.required_context_month !== undefined && result.required_context_month !== null
        && (typeof result.required_context_month !== 'string' || !/^\d{4}-(0[1-9]|1[0-2])$/.test(result.required_context_month)))
      || (result.cinema_references !== undefined && (!Array.isArray(result.cinema_references)
        || result.cinema_references.length > 10 || result.cinema_references.some(reference =>
          !reference || ['codigo', 'nome', 'descricao', 'horarios', 'regras_preco', 'fonte_url', 'verificado_em'].some(field => typeof reference[field] !== 'string')
          || (reference.preco_inteira_centavos !== null && (!Number.isSafeInteger(reference.preco_inteira_centavos) || reference.preco_inteira_centavos < 0)))))
      || !Array.isArray(result.itinerary) || !Array.isArray(result.warnings)
      || result.itinerary.length > 6
      || (body.information_only && (result.itinerary.length || result.schedule_requested
        || result.planner_itinerary || result.required_context_month))
      || (result.required_context_month && result.itinerary.length)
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
  const writtenDate = date => formatDate(date, { day: 'numeric', month: 'long', year: 'numeric' });
  const parts = [result.message];
  if (result.place_references?.length) parts.push('Locais encontrados', ...result.place_references.map(reference => [
    reference.nome, reference.descricao, reference.cinema_nome || reference.regiao_administrativa,
    reference.endereco || 'Endereço não informado.', reference.horarios || 'Funcionamento não informado.',
    placePrice(reference), reference.regras_preco, `Fonte: ${reference.fonte_url}`,
  ].filter(Boolean).join('\n')));
  else if (result.cinema_references?.length) parts.push('Sessões consultadas', ...result.cinema_references.map(reference => [
    reference.nome, reference.horarios,
    reference.preco_inteira_centavos === null ? 'Inteira: preço não informado.' : `Inteira por pessoa: ${money(reference.preco_inteira_centavos)}`,
    reference.regras_preco, `Fonte: ${reference.fonte_url}`,
  ].join('\n')));
  if (result.calendar_dates?.length) {
    parts.push(`Datas consultadas:\n${result.calendar_dates.map(writtenDate).join('\n')}`);
  }
  if (result.itinerary.length) {
    parts.push(result.agenda_saved ? 'Seu roteiro na agenda' : 'Seu roteiro sugerido');
    parts.push(...result.itinerary.map((step, i) => [
      `${i + 1}. ${writtenDate(step.date)} · ${periods[step.period]}`,
      `${step.nome} — ${step.cinema_nome || step.regiao_administrativa}`,
      step.motivo,
      step.endereco ? `Endereço: ${step.endereco}` : 'Endereço não informado.',
      step.horarios ? `Funcionamento cadastrado: ${step.horarios}` : 'Funcionamento não informado.',
      step.duracao_estimada_minutos ? `Duração estimada: ${step.duracao_estimada_minutos} min.` : 'Duração não informada.',
      `Entradas para o grupo: ${money(step.entrada_grupo_centavos)}`,
      step.regras_preco,
      `Fonte: ${step.fonte_url} · Registro: ${writtenDate(step.verificado_em)}`,
    ].filter(Boolean).join('\n')));
    parts.push(`Total de entradas: ${money(result.total_entradas_centavos)}`);
  }
  parts.push(...result.warnings);
  return parts.join('\n\n');
}
