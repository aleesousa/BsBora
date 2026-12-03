// Contrato e sessão das duas fases. Valores desconhecidos permanecem null.
export const FINANCIAL_STATUS = {
  aprovado: 'Aprovado financeiramente', revisao_necessaria: 'Acima do orçamento',
  dados_insuficientes: 'Custos pendentes',
};
export function podeDetalharSugestao(plan, suggestion) {
  return suggestion.status_financeiro === 'aprovado' && plan.conciliacao_cartaz?.status !== 'divergencia';
}

const amount = value => Number.isSafeInteger(value) && value >= 0;
const nullableAmount = value => value === null || amount(value);

export function centavosFromInput(value) {
  const match = String(value).trim().match(/^(\d+)(?:[.,](\d{1,2}))?$/);
  if (!match) throw new Error('Informe valores positivos ou zero, com até duas casas decimais.');
  const cents = Number(match[1]) * 100 + Number((match[2] || '').padEnd(2, '0'));
  if (!amount(cents)) throw new Error('O valor informado está fora do limite permitido.');
  return cents;
}

export function validFinancial(result) {
  if (!result || !Object.hasOwn(FINANCIAL_STATUS, result.status)
      || !amount(result.total_conhecido_centavos) || !nullableAmount(result.total_centavos)
      || !nullableAmount(result.excedente_orcamento_centavos)
      || !(result.saldo_restante_centavos === null || Number.isSafeInteger(result.saldo_restante_centavos))
      || !Array.isArray(result.dados_faltantes) || !result.dados_faltantes.every(v => typeof v === 'string')
      || !Array.isArray(result.custos_discriminados) || !result.custos_discriminados.every(cost => cost
        && typeof cost.descricao === 'string' && ['entradas', 'transporte', 'alimentacao', 'outros'].includes(cost.categoria)
        && [null, 'grupo', 'por_pessoa'].includes(cost.incidencia)
        && nullableAmount(cost.valor_centavos) && nullableAmount(cost.subtotal_centavos)
        && (cost.quantidade === null || (Number.isSafeInteger(cost.quantidade) && cost.quantidade > 0))
        && [undefined, null, 'confirmado', 'estimado', 'limite_conservador'].includes(cost.tipo_valor)
        && [cost.fonte, cost.observacao].every(v => v === undefined || v === null || typeof v === 'string'))) return false;
  if (result.status === 'aprovado' && (result.dados_faltantes.length || result.total_centavos === null
      || result.saldo_restante_centavos === null || result.saldo_restante_centavos < 0
      || result.total_conhecido_centavos !== result.total_centavos
      || result.excedente_orcamento_centavos !== 0
      || result.custos_discriminados.some(c => c.valor_centavos === null || c.subtotal_centavos === null
        || c.incidencia === null || c.quantidade === null))) return false;
  return true;
}

function validAssessment(a) {
  return a && typeof a.codigo === 'string' && typeof a.versao_proposta === 'string'
    && typeof a.execution_id === 'string' && a.proposta && (a.resultado === null || validFinancial(a.resultado));
}

function validPlan(plan) {
  const isPosterPlan = Boolean(plan?.cartaz || plan?.analise_cartaz || plan?.conciliacao_cartaz || plan?.extracao_cartaz);
  return plan && typeof plan.session_id === 'string' && Array.isArray(plan.sugestoes) && plan.sugestoes.length <= 3
    && new Set(plan.sugestoes.map(s => s?.codigo)).size === plan.sugestoes.length
    && plan.sugestoes.every((s, i) => s && s.opcao === i + 1 && typeof s.codigo === 'string' && typeof s.nome === 'string'
      && typeof s.motivo === 'string'
      && (s.status_financeiro === 'aprovado' || (isPosterPlan && ['revisao_necessaria', 'dados_insuficientes'].includes(s.status_financeiro)))
      && validFinancial(s.custos)
      && (s.sessao_horario == null || (typeof s.sessao_horario === 'string' && /^(?:[01]\d|2[0-3]):[0-5]\d/.test(s.sessao_horario)))
      && (s.custos.status === 'aprovado' || (isPosterPlan && s.custos.status === s.status_financeiro))
      && (s.custo_total_centavos === s.custos.total_centavos
        || (isPosterPlan && s.status_financeiro !== 'aprovado' && amount(s.custo_total_centavos))))
    && Array.isArray(plan.avaliacoes_financeiras) && plan.avaliacoes_financeiras.every(validAssessment)
    && Array.isArray(plan.avisos) && plan.avisos.every(v => typeof v === 'string');
}

function validDetail(detail, plan, option) {
  const suggestion = plan.sugestoes.find(s => s.opcao === option);
  return detail && detail.session_id === plan.session_id && detail.opcao === option
    && detail.passeio?.codigo === suggestion?.codigo && detail.passeio.status_financeiro === 'aprovado'
    && validFinancial(detail.custos) && detail.custos.status === 'aprovado'
    && Array.isArray(detail.etapas) && detail.etapas.every(e => e && typeof e.horario === 'string'
      && typeof e.atividade === 'string' && (e.observacao === null || typeof e.observacao === 'string'))
    && detail.plano_b_chuva && typeof detail.plano_b_chuva.descricao === 'string'
    && (!detail.plano_b_chuva.codigo || (validFinancial(detail.plano_b_chuva.custos)
      && detail.plano_b_chuva.custos.status === 'aprovado'))
    && Array.isArray(detail.avisos) && detail.avisos.every(v => typeof v === 'string');
}

export class PlannerError extends Error {
  constructor(message, status = null) { super(message); this.status = status; }
}

export function plannerEndpoint(base, phase, location = globalThis.location) {
  const endpoint = `${base.replace(/\/$/, '')}/${phase}`;
  if (base === '/api/agents/planner' && location?.protocol === 'http:' && location.port === '4173'
      && ['localhost', '127.0.0.1'].includes(location.hostname)) {
    return `http://${location.hostname}:8000${endpoint}`;
  }
  return endpoint;
}

function posterBase64(file) {
  if (!file.size) throw new PlannerError('O arquivo do cartaz está vazio. Envie outra imagem.');
  if (file.size > 10 * 1024 * 1024) throw new PlannerError('Envie um cartaz de até 10 MB.');
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(',', 2)[1]);
    reader.onerror = () => reject(new PlannerError('Não foi possível ler o cartaz. Selecione a imagem novamente.'));
    reader.readAsDataURL(file);
  });
}

export async function requestPlanner(base, phase, body, {
  fetcher = globalThis.fetch, signal, cartaz = null, respostaRapida = false,
} = {}) {
  let response;
  const payload = phase === 'planejar' && cartaz
    ? { ...body, imagem_cartaz_base64: await posterBase64(cartaz) } : body;
  signal?.throwIfAborted();
  const endpoint = plannerEndpoint(base, phase);
  try {
    response = await fetcher(respostaRapida ? `${endpoint}?resposta_rapida=true` : endpoint, { method: 'POST',
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
      signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(300000)]) : AbortSignal.timeout(300000) });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new PlannerError('O planejamento não respondeu. Confira sua conexão e tente novamente.');
  }
  let result;
  try { result = await response.json(); } catch {
    throw new PlannerError('Não foi possível ler o planejamento. Abra o site pela API e tente novamente.');
  }
  if (!response.ok) throw new PlannerError(typeof result.detail === 'string' ? result.detail
    : 'Não foi possível planejar. Confira os campos e tente novamente.', response.status);
  return result;
}

function approvedPlanItem(result, planRequest) {
  const trip = result.passeio;
  if (result.data !== planRequest.data || result.participantes !== planRequest.participantes
      || (trip.sessao_data && trip.sessao_data !== result.data)) {
    throw new PlannerError('O roteiro recebido diverge da data ou do grupo do pedido. Faça uma nova consulta.');
  }
  const time = trip.sessao_horario ?? result.etapas[1]?.horario;
  const hour = time ? Number(time.slice(0, 2)) : null;
  const period = hour === null ? 'a_confirmar' : hour < 12 ? 'manha' : hour < 18 ? 'tarde' : 'noite';
  return { code: trip.codigo, date: result.data, period, financial: {
    name: trip.nome, region: trip.regiao_administrativa, total: result.custos.total_centavos,
    participants: result.participantes, transport: planRequest.meio_transporte, steps: result.etapas,
  } };
}

// A geração impede uma resposta antiga de reaparecer mesmo se o transporte ignorar AbortSignal.
export function createPlannerSession({ request = requestPlanner, endpoint = '/api/agents/planner',
  onChange = () => {}, onApproved, onJustifications = () => {},
} = {}) {
  let generation = 0, controller, justificationController, planRequest;
  const state = { plan: null, detail: null, pending: null, error: null };
  const notify = () => onChange({ ...state });
  function cancel({ clear = false } = {}) {
    generation++; controller?.abort(); controller = null;
    justificationController?.abort();
    state.pending = null; state.error = null;
    if (clear) { state.plan = null; state.detail = null; }
    notify();
  }
  async function execute(phase, body, validate, extra = {}) {
    controller?.abort(); controller = new AbortController();
    const current = ++generation;
    state.pending = phase; state.error = null; state.detail = null;
    if (phase === 'planejar') state.plan = null;
    notify();
    try {
      const result = await request(endpoint, phase, body, { signal: controller.signal, ...extra });
      if (current !== generation) return;
      if (!validate(result)) throw new PlannerError('O planejamento retornou custos ou opções inconsistentes. Faça uma nova consulta.');
      if (phase === 'planejar') {
        state.plan = result;
      } else {
        if (onApproved) {
          onApproved(approvedPlanItem(result, planRequest));
        }
        state.detail = result;
      }
    } catch (error) {
      if (current !== generation) return;
      state.error = error.message;
      if (phase === 'detalhar') {
        state.plan = null;
        if (error.status === 404) state.error = 'A sessão expirou ou foi reiniciada. Busque novas opções para continuar.';
        if (error.status === 409) state.error = `${error.message} Busque novas opções antes de selecionar.`;
      }
    } finally {
      if (current === generation) { state.pending = null; controller = null; notify(); }
    }
  }
  function detail(option) {
    const plan = state.plan;
    if (!plan?.sugestoes.some(s => s.opcao === option && podeDetalharSugestao(plan, s)) || state.pending) return;
    return execute('detalhar', { session_id: plan.session_id, opcao: option }, result => validDetail(result, plan, option));
  }
  async function justify(plan) {
    const background = new AbortController();
    justificationController = background;
    try {
      const result = await request(endpoint, 'justificar', {
        session_id: plan.session_id, execution_id: plan.execution_id,
      }, { signal: background.signal });
      if (background.signal.aborted || state.plan !== plan || result?.execution_id !== plan.execution_id
          || !result.motivos) return;
      const suggestions = plan.sugestoes.map(suggestion => {
        const reason = Object.hasOwn(result.motivos, suggestion.codigo) && result.motivos[suggestion.codigo];
        return typeof reason === 'string' && reason.trim() ? { ...suggestion, motivo: reason.trim() } : suggestion;
      });
      state.plan = { ...plan, sugestoes: suggestions };
      onJustifications(suggestions);
    } catch {
      // As justificativas iniciais continuam visíveis se a consulta ao Ollama falhar.
    } finally {
      if (justificationController === background) justificationController = null;
    }
  }
  return {
    get state() { return { ...state }; }, cancel,
    invalidate() { cancel({ clear: true }); },
    // `cartaz`: File/Blob opcional da imagem anexada em Planejar com custos.
    async plan(body, { cartaz = null } = {}) {
      justificationController?.abort();
      planRequest = body;
      const pending = execute('planejar', body, validPlan, cartaz ? { cartaz } : { respostaRapida: true });
      const current = generation;
      await pending;
      if (current === generation && state.plan?.justificativas_pendentes) void justify(state.plan);
      if (onApproved && current === generation && state.plan?.sugestoes.length === 1
          && !state.plan.conciliacao_cartaz?.precisa_confirmacao) {
        await detail(state.plan.sugestoes[0].opcao);
      }
    },
    detail,
  };
}
