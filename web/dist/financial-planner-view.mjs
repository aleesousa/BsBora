import { dateKey, money } from './model.mjs';
import { centavosFromInput, createPlannerSession, FINANCIAL_STATUS } from './financial-planner.mjs';
import { renderResponseTimings } from './observability.mjs?v=20261120-agent-timings';
// NOVO IMPORT ADICIONADO AQUI:
import { canUseGeolocation, requestRegion, geolocationMessage } from './geolocation.mjs';

const VALUE_TYPES = { confirmado: 'Confirmado', estimado: 'Estimativa', limite_conservador: 'Limite conservador' };
const CATEGORIES = { entradas: 'Entrada', transporte: 'Transporte', alimentacao: 'Alimentação', outros: 'Outros gastos' };
function element(doc, tag, text, className) {
  const node = doc.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

export function renderFinancialCosts(container, result) {
  const doc = container.ownerDocument;
  container.append(element(doc, 'p', FINANCIAL_STATUS[result.status], `financial-status financial-${result.status}`));
  const partial = result.status === 'dados_insuficientes' || result.total_centavos === null;
  const summary = element(doc, 'dl', undefined, 'financial-totals');
  const total = element(doc, 'div');
  total.append(element(doc, 'dt', partial ? 'Subtotal conhecido do grupo' : 'Total previsto do grupo'),
    element(doc, 'dd', money(partial ? result.total_conhecido_centavos : result.total_centavos)));
  summary.append(total);
  if (!partial && result.saldo_restante_centavos !== null) {
    const balance = element(doc, 'div');
    balance.append(element(doc, 'dt', 'Saldo após o passeio'), element(doc, 'dd', money(result.saldo_restante_centavos)));
    summary.append(balance);
  }
  container.append(summary);
  if (partial) container.append(element(doc, 'p', 'Há custos ou dados a confirmar. Este subtotal não é o custo final e não permite confirmar a opção.', 'financial-note'));
  const list = element(doc, 'ul', undefined, 'financial-costs');
  for (const cost of result.custos_discriminados) {
    const row = element(doc, 'li');
    row.append(element(doc, 'strong', cost.descricao));
    const incidence = cost.incidencia === 'grupo' ? 'Uma cobrança para o grupo'
      : cost.incidencia === 'por_pessoa' ? `Por pessoa · ${cost.quantidade ?? 'quantidade a confirmar'} participante(s)`
        : 'Incidência a confirmar';
    row.append(element(doc, 'span', `${CATEGORIES[cost.categoria]} · ${incidence}`, 'financial-note'));
    const price = cost.valor_centavos === null ? 'Valor a confirmar' : `Valor unitário: ${money(cost.valor_centavos)}`;
    row.append(element(doc, 'span', `${price} · Subtotal: ${cost.subtotal_centavos === null ? 'a confirmar' : money(cost.subtotal_centavos)}`));
    if (cost.valor_centavos !== null) row.append(element(doc, 'span', VALUE_TYPES[cost.tipo_valor] ?? 'Valor informado', 'financial-value-type'));
    if (cost.observacao) row.append(element(doc, 'p', cost.observacao, 'financial-note'));
    if (cost.fonte) row.append(element(doc, 'p', `Fonte: ${cost.fonte}`, 'financial-note'));
    list.append(row);
  }
  container.append(list);
  if (result.dados_faltantes.length) {
    const missing = element(doc, 'ul', undefined, 'financial-missing');
    for (const path of result.dados_faltantes) {
      const match = path.match(/^custos\[(\d+)\]\.(valor_centavos|incidencia)$/);
      const text = match ? `${result.custos_discriminados[Number(match[1])]?.descricao ?? 'Gasto'}: ${match[2] === 'valor_centavos' ? 'informe o valor' : 'confirme se a cobrança é individual ou do grupo'}.`
        : ({ participantes: 'Informe o número de participantes.', orcamento_disponivel_centavos: 'Informe o orçamento do grupo.', custos: 'Informe todos os gastos previstos.' }[path] ?? 'Complete os dados da proposta.');
      missing.append(element(doc, 'li', text));
    }
    container.append(missing);
  }
}

function renderWarnings(container, warnings, open = false) {
  if (!warnings.length) return;
  const doc = container.ownerDocument, section = element(doc, 'details', undefined, 'financial-warnings');
  section.open = open;
  section.append(element(doc, 'summary', 'Avisos deste planejamento'));
  const list = element(doc, 'ul');
  warnings.forEach(warning => list.append(element(doc, 'li', warning)));
  section.append(list); container.append(section);
}

function isSimulation(plan, detail) {
  return plan?.agentes?.some(agent => agent.fonte === 'mock') || plan?.llm === 'fake' || detail?.llm === 'fake';
}

function renderSource(container, passeio) {
  let url;
  try { url = new URL(passeio.fonte_url); } catch { return; }
  if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password) return;
  const link = element(container.ownerDocument, 'a', 'Consultar fonte do passeio');
  link.href = url.href;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  container.append(link);
}

export function renderPlannerResults(container, state) {
  container.replaceChildren();
  const doc = container.ownerDocument, { plan, detail } = state;
  if (!plan) return;
  const hasSchedule = Boolean(detail?.etapas.length);
  const title = element(doc, 'h2', detail
    ? (hasSchedule ? 'Seu roteiro sugerido' : 'Horário do passeio a confirmar')
    : 'Opções com avaliação financeira');
  title.tabIndex = -1; container.append(title);
  if (isSimulation(plan, detail)) container.append(element(doc, 'p', 'Demonstração: este planejamento contém dados ou respostas simuladas.', 'financial-simulation'));
  if (detail) {
    container.append(element(doc, 'h3', detail.passeio.nome));
    renderSource(container, detail.passeio);
    renderFinancialCosts(container, detail.custos);
    if (hasSchedule) {
      const timeline = element(doc, 'ol', undefined, 'financial-timeline');
      detail.etapas.forEach(step => {
        const item = element(doc, 'li');
        item.append(element(doc, 'strong', `${step.horario} · ${step.atividade}`));
        if (step.observacao) item.append(element(doc, 'p', step.observacao));
        timeline.append(item);
      });
      container.append(timeline);
    }
    container.append(element(doc, 'h3', 'Se chover'));
    container.append(element(doc, 'p', detail.plano_b_chuva.descricao));
    if (detail.plano_b_chuva.custos) {
      const rain = element(doc, 'details'); rain.append(element(doc, 'summary', 'Ver custos próprios da alternativa de chuva'));
      renderFinancialCosts(rain, detail.plano_b_chuva.custos); container.append(rain);
    }
    renderWarnings(container, detail.avisos, !hasSchedule);
    renderResponseTimings(container, detail.observability);
    return;
  }
  if (!plan.sugestoes.length) {
    const message = plan.avaliacoes_financeiras.length
      ? 'Nenhuma opção recebeu aprovação financeira. Veja as pendências abaixo.'
      : 'Nenhuma opção confirmada para os critérios do pedido.';
    container.append(element(doc, 'p', message));
  }
  const options = element(doc, 'div', undefined, 'financial-options');
  for (const suggestion of plan.sugestoes) {
    const card = element(doc, 'article', undefined, 'financial-option');
    card.append(element(doc, 'h3', suggestion.nome), element(doc, 'p', suggestion.motivo));
    if (suggestion.sessao_horario) {
      card.append(element(doc, 'p', `Sessão às ${suggestion.sessao_horario.slice(0, 5)}`));
    }
    renderSource(card, suggestion);
    renderFinancialCosts(card, suggestion.custos);
    if (suggestion.status_financeiro === 'aprovado') {
      const button = element(doc, 'button', 'Escolher e adicionar a Meu mês', 'primary-button');
      button.type = 'button'; button.dataset.financialOption = suggestion.opcao;
      button.disabled = !!state.pending;
      card.append(button);
    }
    options.append(card);
  }
  container.append(options);
  const selected = new Set(plan.sugestoes.map(s => s.codigo));
  const others = plan.avaliacoes_financeiras.filter(a => !selected.has(a.codigo));
  if (others.length) {
    const evaluations = element(doc, 'details', undefined, 'financial-evaluations');
    evaluations.open = !plan.sugestoes.length;
    evaluations.append(element(doc, 'summary', `Outras avaliações e pendências (${others.length})`));
    for (const a of others) {
      const card = element(doc, 'article', undefined, 'financial-option');
      const entry = a.proposta.custos?.find(c => c.categoria === 'entradas');
      card.append(element(doc, 'h3', entry?.descricao ?? a.codigo));
      if (a.resultado) renderFinancialCosts(card, a.resultado);
      else card.append(element(doc, 'p', 'Avaliação financeira indisponível. Esta opção não pode ser confirmada.'));
      evaluations.append(card);
    }
    container.append(evaluations);
  }
  renderWarnings(container, plan.avisos);
  renderResponseTimings(container, plan.observability);
}

export function mountFinancialPlanner(root, {
  endpoint, catalog = {}, getDefaults = () => ({}), getOccupiedPeriods = () => [], request, onApproved,
} = {}) {
  const form = root.querySelector('form'), results = root.querySelector('[data-financial-results]');
  const status = root.querySelector('[data-financial-status]'), error = root.querySelector('[data-financial-error]');
  const cancel = root.querySelector('[data-financial-cancel]'), retry = root.querySelector('[data-financial-retry]');
  const submit = form.querySelector('[type=submit]');
  const dateInput = form.elements.data;
  function openDatePicker(event) {
    if (!dateInput.showPicker || (event.type === 'keydown' && !['Enter', ' '].includes(event.key))) return;
    try {
      dateInput.showPicker();
      event.preventDefault();
    } catch (error) {
      // Em uma página incorporada, o navegador pode permitir apenas a abertura nativa.
      if (error.name !== 'SecurityError' && error.name !== 'NotAllowedError') throw error;
    }
  }
  dateInput.addEventListener('click', openDatePicker);
  dateInput.addEventListener('keydown', openDatePicker);
  let initialized = false, wasPending = false;
  const session = createPlannerSession({ endpoint, request, onApproved, onChange(state) {
    root.setAttribute('aria-busy', String(!!state.pending));
    submit.disabled = !!state.pending; cancel.hidden = !state.pending;
    error.hidden = !state.error; error.textContent = state.error || ''; retry.hidden = !state.error;
    status.textContent = state.pending === 'planejar' ? 'Consultando opções, transporte e custos. Isso pode levar alguns minutos…'
      : state.pending === 'detalhar' ? 'Reavaliando os custos do passeio e da alternativa de chuva…'
        : state.detail && onApproved ? 'Passeio adicionado a Meu mês.'
        : state.plan ? `${state.plan.sugestoes.length} opção(ões) aprovadas financeiramente.` : '';
    renderPlannerResults(results, state);
    if (state.detail && onApproved) {
      const link = element(root.ownerDocument, 'a', 'Ver em Meu mês', 'text-button');
      link.href = '#meu-mes';
      status.append(' ', link);
    }
    if (!root.hidden && wasPending && !state.pending) {
      if (state.error) error.focus(); else results.querySelector('h2')?.focus();
    }
    wasPending = !!state.pending;
  } });
  
  function invalidate() { session.invalidate(); }
  
  // NOVO: Lógica do botão de localização no Planejador
  const locationBtn = form.querySelector('[data-action="use-location"]');
  const locationStatus = form.querySelector('[data-location-status]');

  if (locationBtn && canUseGeolocation()) {
    locationBtn.hidden = false;
    locationBtn.addEventListener('click', async () => {
      locationBtn.disabled = true;
      locationStatus.textContent = "Localizando…";
      
      try {
        const region = await requestRegion();
        form.elements.origem.value = region;
        locationStatus.textContent = `Localização aproximada: ${region}. Você pode alterar.`;
        
        // Dispara o evento para o planejador recalcular os custos
        form.elements.origem.dispatchEvent(new Event('input', { bubbles: true }));
      } catch (errorCode) {
        locationStatus.textContent = geolocationMessage(errorCode);
      } finally {
        locationBtn.disabled = false;
      }
    });
  }
  // FIM DO NOVO BLOCO

  form.addEventListener('input', invalidate);
  form.addEventListener('change', invalidate);
  form.addEventListener('submit', event => {
    event.preventDefault();
    try {
      const fields = new FormData(form);
      const body = {
        ...catalog,
        mensagem: String(fields.get('mensagem')).trim(), origem: String(fields.get('origem')).trim(),
        data: fields.get('data'), participantes: Number(fields.get('participantes')),
        periodos_ocupados: getOccupiedPeriods(fields.get('data')),
        orcamento_centavos: centavosFromInput(fields.get('orcamento')), meio_transporte: fields.get('meio_transporte'),
        criancas: fields.has('criancas') ? true : null, alimentacao_prevista: fields.has('alimentacao_prevista'),
        gastos_adicionais: [...form.querySelectorAll('[data-financial-cost-row]')].map(row => {
          const value = row.querySelector('[name=valor]').value.trim();
          return { descricao: row.querySelector('[name=descricao]').value.trim(),
            categoria: row.querySelector('[name=categoria]').value, valor_centavos: value ? centavosFromInput(value) : null,
            incidencia: row.querySelector('[name=incidencia]').value,
            tipo_valor: value ? row.querySelector('[name=tipo_valor]').value : null,
            fonte: 'Informado pelo usuário neste planejamento.' };
        }),
      };
      session.plan(body);
    } catch (err) { error.textContent = err.message; error.hidden = false; error.focus(); }
  });
  cancel.addEventListener('click', () => { session.cancel(); status.textContent = 'Consulta cancelada. Você pode buscar novamente.'; submit.focus(); });
  retry.addEventListener('click', () => form.requestSubmit());
  root.querySelector('[data-financial-add-cost]').addEventListener('click', () => {
    if (form.querySelectorAll('[data-financial-cost-row]').length >= 180) return;
    const row = root.ownerDocument.createElement('div');
    row.dataset.financialCostRow = ''; row.className = 'financial-cost-row';
    // Apenas marcação estática; respostas e textos do usuário usam textContent/value.
    row.innerHTML = `<label>Gasto<input name="descricao" maxlength="300" placeholder="Ex.: almoço, estacionamento" required></label>
      <label>Categoria<select name="categoria"><option value="alimentacao">Alimentação</option><option value="outros">Outros</option></select></label>
      <label>Valor (R$)<input name="valor" type="number" min="0" step="0.01" placeholder="A confirmar"></label>
      <label>Cobrança<select name="incidencia"><option value="por_pessoa">Por pessoa</option><option value="grupo">Pelo grupo</option></select></label>
      <label>Natureza do valor<select name="tipo_valor"><option value="estimado">Estimativa</option><option value="confirmado">Confirmado</option></select></label>
      <button type="button" class="text-button" data-financial-remove-cost>Remover gasto</button>`;
    row.querySelector('[data-financial-remove-cost]').addEventListener('click', () => {
      row.remove(); invalidate(); root.querySelector('[data-financial-add-cost]').focus();
    });
    root.querySelector('[data-financial-extra-costs]').append(row); invalidate(); row.querySelector('input').focus();
  });
  results.addEventListener('click', event => {
    const button = event.target.closest('[data-financial-option]');
    if (button) session.detail(Number(button.dataset.financialOption));
  });
  return {
    open() {
      if (initialized) return;
      initialized = true;
      const defaults = getDefaults();
      form.elements.origem.value = defaults.origem ?? '';
      form.elements.participantes.value = defaults.participantes ?? 1;
      form.elements.orcamento.value = ((defaults.orcamento_centavos ?? 0) / 100).toFixed(2);
      form.elements.meio_transporte.value = defaults.meio_transporte ?? 'onibus';
      form.elements.criancas.checked = defaults.criancas === true;
      dateInput.min = dateKey(new Date());
      dateInput.value = defaults.data ?? dateInput.min;
    },
    close() { session.cancel(); },
  };
}