// Metadados de execução ficam separados do texto e do contexto da conversa.
const agentTimingFields = ['planejador_elapsed_ms', 'eventos_elapsed_ms', 'financeiro_elapsed_ms'];
const validDuration = value => Number.isFinite(value) && value >= 0;

export function normalizeObservability(value) {
  if (!value || typeof value !== 'object' || typeof value.request_id !== 'string'
      || !value.request_id.trim() || value.request_id.length > 128
      || !validDuration(value.total_elapsed_ms)
      || typeof value.model_called !== 'boolean'
      || (value.model_called
        ? !validDuration(value.model_elapsed_ms)
        : value.model_elapsed_ms !== null)
      || agentTimingFields.some(field => value[field] != null && !validDuration(value[field]))) return null;
  const agentTimings = Object.fromEntries(agentTimingFields.filter(field => Object.hasOwn(value, field))
    .map(field => [field, value[field]]));
  return {
    request_id: value.request_id, total_elapsed_ms: value.total_elapsed_ms,
    model_called: value.model_called, model_elapsed_ms: value.model_elapsed_ms,
    ...agentTimings,
  };
}

const timingLabels = [
  ['total_elapsed_ms', 'Resposta total:'],
  ['planejador_elapsed_ms', 'Resposta do A-Planejador:'],
  ['eventos_elapsed_ms', 'Resposta do A-Eventos:'],
  ['financeiro_elapsed_ms', 'Resposta do A-Financeiro:'],
];
function formatDuration(ms) {
  if (!validDuration(ms)) return 'Não acionado';
  if (ms < 1000) return `${ms.toLocaleString('pt-BR', { maximumFractionDigits: 2 })} ms`;
  return `${(ms / 1000).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} s`;
}

export function renderResponseTimings(container, metrics, { showAgentTimings = true } = {}) {
  if (!validDuration(metrics?.total_elapsed_ms)) return;
  const doc = container.ownerDocument;
  const footer = doc.createElement('dl');
  footer.className = 'response-timings';
  if (typeof metrics.request_id === 'string') {
    footer.title = `Tempo no servidor. Requisição ${metrics.request_id}`;
    footer.dataset.requestId = metrics.request_id;
  }
  const rows = showAgentTimings ? timingLabels : timingLabels.slice(0, 1);
  for (const [field, label] of rows) {
    const row = doc.createElement('div');
    const term = doc.createElement('dt');
    const value = doc.createElement('dd');
    term.textContent = label;
    value.textContent = formatDuration(metrics[field]);
    row.append(term, value);
    footer.append(row);
  }
  container.append(footer);
}
