// Metadados de execução ficam separados do texto e do contexto da conversa.
export function normalizeObservability(value) {
  if (!value || typeof value !== 'object' || typeof value.request_id !== 'string'
      || !value.request_id.trim() || value.request_id.length > 128
      || !Number.isFinite(value.total_elapsed_ms) || value.total_elapsed_ms < 0
      || typeof value.model_called !== 'boolean'
      || (value.model_called
        ? !Number.isFinite(value.model_elapsed_ms) || value.model_elapsed_ms < 0
        : value.model_elapsed_ms !== null)) return null;
  return {
    request_id: value.request_id, total_elapsed_ms: value.total_elapsed_ms,
    model_called: value.model_called, model_elapsed_ms: value.model_elapsed_ms,
  };
}

export function formatResponseTiming(value) {
  const metrics = normalizeObservability(value);
  if (!metrics) return '';
  const duration = ms => `${(ms / 1000).toLocaleString('pt-BR', {
    minimumFractionDigits: 2, maximumFractionDigits: 2,
  })} s`;
  return `Resposta em ${duration(metrics.total_elapsed_ms)} · ${metrics.model_called
    ? `LLM: ${duration(metrics.model_elapsed_ms)}` : 'Sem chamada à LLM'}`;
}
