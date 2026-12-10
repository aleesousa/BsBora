import { dateKey, money } from './model.mjs';
import { centavosFromInput, createPlannerSession, FINANCIAL_STATUS, podeDetalharSugestao } from './financial-planner.mjs?v=20261203-custos';
import { renderResponseTimings } from './observability.mjs?v=20261120-agent-timings';
import { canUseGeolocation, requestCoordinates, geolocationMessage } from './geolocation.mjs?v=20261203-localizacao';

const VALUE_TYPES = { confirmado: 'Confirmado', estimado: 'Estimativa', limite_conservador: 'Limite conservador' };
const CATEGORIES = { entradas: 'Entrada', transporte: 'Transporte', alimentacao: 'Alimentação', outros: 'Outros gastos' };
const POSTER_SOURCES = { cartaz: 'Cartaz', catalogo: 'Catálogo', divergente: 'Cartaz e catálogo com divergência',
  desconhecido: 'A confirmar' };
function element(doc, tag, text, className) {
  const node = doc.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function sourceLink(doc, source, label = source) {
  let url;
  try { url = new URL(source); } catch { return null; }
  if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password) return null;
  const link = element(doc, 'a', label, 'financial-source-link');
  link.href = url.href;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  return link;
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
    if (cost.fonte) {
      const link = sourceLink(doc, cost.fonte);
      const source = element(doc, 'p', link ? 'Fonte: ' : `Fonte: ${cost.fonte}`, 'financial-note');
      if (link) source.append(link);
      row.append(source);
    }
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

function renderWarnings(container, warnings, open) {
  if (!warnings.length) return;
  const doc = container.ownerDocument, section = element(doc, 'details', undefined, 'financial-warnings');
  section.open = open;
  section.append(element(doc, 'summary', 'Avisos deste planejamento'));
  const list = element(doc, 'ul');
  list.id = 'financial-warning-messages';
  warnings.forEach(warning => list.append(element(doc, 'li', warning)));
  section.append(list); container.append(section);
}

function isSimulation(plan, detail) {
  return plan?.agentes?.some(agent => agent.fonte === 'mock') || plan?.llm === 'fake' || detail?.llm === 'fake';
}

function renderSource(container, passeio) {
  const doc = container.ownerDocument;
  const price = POSTER_SOURCES[passeio.origem_preco], time = POSTER_SOURCES[passeio.origem_horario];
  if (price) container.append(element(doc, 'p', `Fonte do preço · ${price}`, 'financial-note'));
  if (time) container.append(element(doc, 'p', `Fonte do horário · ${time}`, 'financial-note'));
  const link = sourceLink(doc, passeio.fonte_url, 'Consultar fonte do passeio');
  if (link) container.append(link);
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

  if (!detail && !plan.sugestoes.length && !plan.analise_cartaz) {
    const message = plan.avaliacoes_financeiras.length
      ? 'Nenhuma opção recebeu aprovação financeira. Veja as pendências abaixo.'
      : 'Nenhuma opção confirmada para os critérios do pedido.';
    container.append(element(doc, 'p', message));
  }
  if (plan.conciliacao_cartaz?.status === 'divergencia') {
    container.append(element(doc, 'p', 'Confira os dados na fonte e refaça a consulta com um cartaz atualizado para incluir o passeio em Meu mês.', 'financial-note'));
  }

  const posterWarnings = plan.conciliacao_cartaz?.divergencias?.map(item => item.mensagem) ?? [];
  const warnings = [...new Set([...(detail?.avisos ?? plan.avisos), ...posterWarnings])];
  const blocked = detail ? !hasSchedule : !plan.sugestoes.some(suggestion => podeDetalharSugestao(plan, suggestion));
  const agentFailed = plan.agentes?.some(agent => agent.situacao === 'falhou' || agent.situacao === 'timeout');
  const showPosterWarnings = detail ? posterWarnings.length > 0
    : Boolean(plan.cartaz || plan.analise_cartaz || plan.extracao_cartaz || plan.conciliacao_cartaz);
  renderWarnings(container, warnings, blocked || agentFailed || showPosterWarnings);
  if (warnings.length && (blocked || agentFailed)) title.setAttribute('aria-describedby', 'financial-warning-messages');

  // NOVO: Mostrar a análise do cartaz se existir
  if (plan.analise_cartaz) {
    const ac = plan.analise_cartaz;
    const box = element(doc, 'div', undefined, 'financial-option cartaz-analysis-box');
    box.style.borderLeft = '4px solid var(--primary)';
    box.style.paddingLeft = '1rem';
    
    box.append(element(doc, 'h3', 'Análise do Cartaz Anexado'));
    
    if (ac.resumo) {
      box.append(element(doc, 'p', ac.resumo, 'financial-status financial-aprovado'));
    }
    
    if (ac.pendencias && ac.pendencias.length > 0) {
      const pends = element(doc, 'ul', undefined, 'financial-missing');
      ac.pendencias.forEach(p => pends.append(element(doc, 'li', p)));
      box.append(element(doc, 'strong', 'Pendências a confirmar:'), pends);
    }
    
    if (ac.sessoes_avaliadas && ac.sessoes_avaliadas.length > 0) {
      const sess = element(doc, 'ul');
      ac.sessoes_avaliadas.forEach(s => {
        const status = s.compativel ? '✅ Compatível' : '❌ ' + s.motivo;
        sess.append(element(doc, 'li', `${s.horario}: ${status}`));
      });
      box.append(element(doc, 'strong', 'Sessões avaliadas:'), sess);
    }
    
    if (ac.origem_dados) {
      const orig = element(doc, 'ul', undefined, 'financial-note');
      if (ac.origem_dados.transporte === 'estimativa') {
        orig.append(element(doc, 'li', 'O valor do transporte é uma estimativa.'));
      }
      if (ac.origem_dados.preco === 'cartaz') {
        orig.append(element(doc, 'li', 'O preço foi lido do cartaz.'));
      }
      box.append(element(doc, 'strong', 'Origem dos dados:'), orig);
    }
    
    container.append(box);
  }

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
    renderResponseTimings(container, detail.observability);
    return;
  }

  const options = element(doc, 'div', undefined, 'financial-options');
  for (const suggestion of plan.sugestoes) {
    const card = element(doc, 'article', undefined, 'financial-option');
    const motive = element(doc, 'p', suggestion.motivo);
    motive.dataset.financialMotive = String(suggestion.opcao);
    card.append(element(doc, 'h3', suggestion.nome), motive);
    if (suggestion.sessao_horario) {
      card.append(element(doc, 'p', `Sessão às ${suggestion.sessao_horario.slice(0, 5)}`));
    }
    renderSource(card, suggestion);
    renderFinancialCosts(card, suggestion.custos);
    if (podeDetalharSugestao(plan, suggestion)) {
      const label = plan.conciliacao_cartaz?.status === 'ausente'
        ? 'Usar dados do cartaz e adicionar a Meu mês' : 'Escolher e ver roteiro';
      const button = element(doc, 'button', label, 'primary-button');
      button.type = 'button'; button.dataset.financialOption = suggestion.opcao;
      button.disabled = !!state.pending;
      card.append(button);
    }
    options.append(card);
  }
  container.append(options);
  
  const selected = new Set(plan.sugestoes.map(s => s.codigo));
  const others = plan.avaliacoes_financeiras.filter(a => !selected.has(a.codigo));
  if (others.length && !plan.analise_cartaz) { // Esconde as outras avaliações se for análise de cartaz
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
  
  renderResponseTimings(container, plan.observability);
}

export function mountFinancialPlanner(root, {
  endpoint, catalog = {}, getDefaults = () => ({}), getOccupiedPeriods = () => [], request, onApproved,
} = {}) {
  const form = root.querySelector('form'), results = root.querySelector('[data-financial-results]');
  const status = root.querySelector('[data-financial-status]'), error = root.querySelector('[data-financial-error]');
  const cancel = root.querySelector('[data-financial-cancel]'), retry = root.querySelector('[data-financial-retry]');
  const submit = form.querySelector('[type=submit]');
  const includeCosts = form.elements.incluir_gastos;
  const costFields = form.querySelector('#financial-cost-fields');
  const costError = form.querySelector('[data-financial-cost-error]');
  const extraCosts = form.querySelector('[data-financial-extra-costs]');
  const addCost = form.querySelector('[data-financial-add-cost]');
  let initialized = false, wasPending = false;
  const session = createPlannerSession({ endpoint, request, onApproved, onJustifications(suggestions) {
    for (const suggestion of suggestions) {
      const motive = results.querySelector(`[data-financial-motive="${suggestion.opcao}"]`);
      if (motive && motive.textContent !== suggestion.motivo) motive.textContent = suggestion.motivo;
    }
  }, onChange(state) {
    root.setAttribute('aria-busy', String(!!state.pending));
    submit.disabled = !!state.pending; cancel.hidden = !state.pending;
    error.hidden = !state.error; error.textContent = state.error || ''; retry.hidden = !state.error;
    const approvedCount = state.plan?.sugestoes.filter(s => s.status_financeiro === 'aprovado').length;
    status.textContent = state.pending === 'planejar' ? 'Consultando opções, transporte e custos…'
      : state.pending === 'detalhar' ? 'Reavaliando os custos do passeio e da alternativa de chuva…'
        : state.plan ? `${approvedCount} opção(ões) aprovadas financeiramente.` : '';
    renderPlannerResults(results, state);
    if (!root.hidden && wasPending && !state.pending) {
      if (state.error) error.focus(); else results.querySelector('h2')?.focus();
    }
    wasPending = !!state.pending;
  } });
  
  function invalidate() { session.invalidate(); }

  function updateCostFields() {
    costFields.hidden = !includeCosts.checked;
    costFields.disabled = !includeCosts.checked;
    costError.hidden = true;
  }
  
  const cartazInput = form.elements.cartaz;
  const dateInput = form.elements.data;
  dateInput.addEventListener('click', () => dateInput.showPicker?.());
  const originSelect = form.elements.origem;
  const currentLocation = originSelect.querySelector('[data-current-location]');
  const originOptional = form.querySelector('[data-origin-optional]');
  const cartazPreviewContainer = root.querySelector('#cartaz-preview-container');
  const cartazPreviewImg = root.querySelector('#cartaz-preview-img');
  const cartazRemoveBtn = root.querySelector('#cartaz-remove-btn');

  const selectedPoster = () => cartazInput.files[0] ?? null;
  let originCoordinates;
  let locationRequest = 0;
  let previewUrl;
  function updatePoster() {
    const file = selectedPoster();
    originSelect.required = !file;
    originOptional.hidden = !file;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = file ? URL.createObjectURL(file) : null;
    if (previewUrl) cartazPreviewImg.src = previewUrl;
    else cartazPreviewImg.removeAttribute('src');
    cartazPreviewContainer.hidden = !file;
  }
  updatePoster();
  cartazRemoveBtn.addEventListener('click', () => {
    cartazInput.value = '';
    updatePoster();
    invalidate();
    cartazInput.focus();
  });

  // Lógica do botão de localização no Planejador
  const locationBtn = form.querySelector('[data-action="use-location"]');
  const locationStatus = form.querySelector('[data-location-status]');

  if (locationBtn && canUseGeolocation()) {
    locationBtn.hidden = false;
    locationBtn.addEventListener('click', async () => {
      const requestId = ++locationRequest;
      locationBtn.disabled = true;
      locationStatus.textContent = "Localizando…";
      
      try {
        const coordinates = await requestCoordinates();
        if (requestId !== locationRequest) return;
        originCoordinates = coordinates;
        currentLocation.disabled = currentLocation.hidden = false;
        originSelect.value = currentLocation.value;
        locationStatus.textContent = 'Localização atual selecionada para calcular o trajeto.';
        invalidate();
      } catch (errorCode) {
        if (requestId === locationRequest) locationStatus.textContent = geolocationMessage(errorCode);
      } finally {
        locationBtn.disabled = false;
      }
    });
  }

  form.addEventListener('input', event => {
    if (extraCosts.contains(event.target)) costError.hidden = true;
    if (event.target !== cartazInput) invalidate();
  });
  form.addEventListener('change', event => {
    if (event.target === cartazInput) updatePoster();
    if (event.target === originSelect && originSelect.value !== currentLocation.value) {
      locationRequest++;
      originCoordinates = undefined;
      currentLocation.disabled = currentLocation.hidden = true;
      locationStatus.textContent = '';
    }
    if (event.target === includeCosts) updateCostFields();
    invalidate();
  });
  
  form.addEventListener('submit', event => {
    event.preventDefault();
    try {
      const fields = new FormData(form);
      const costsIncluded = fields.has('incluir_gastos');
      const costRows = costsIncluded ? [...extraCosts.querySelectorAll('[data-financial-cost-row]')] : [];
      const costs = costRows.map(row => {
        const value = row.querySelector('[name=valor]').value.trim();
        return { descricao: row.querySelector('[name=descricao]').value.trim(),
          categoria: row.querySelector('[name=categoria]').value, valor_centavos: value ? centavosFromInput(value) : null,
          incidencia: row.querySelector('[name=incidencia]').value,
          tipo_valor: value ? row.querySelector('[name=tipo_valor]').value : null,
          fonte: 'Informado pelo usuário neste planejamento.' };
      });
      if (costsIncluded && !costs.some(cost => cost.descricao && cost.valor_centavos !== null)) {
        costError.textContent = 'Informe a descrição e o valor previsto de pelo menos um gasto.';
        costError.hidden = false;
        const missingField = costs[0]?.descricao ? 'valor' : 'descricao';
        (costRows[0]?.querySelector(`[name=${missingField}]`) ?? addCost).focus();
        return;
      }
      costError.hidden = true;
      const body = {
        ...catalog,
        mensagem: String(fields.get('mensagem')).trim(),
        origem: String(fields.get('origem')).trim(),
        ...(originCoordinates ? { coordenadas_origem: originCoordinates } : {}),
        data: fields.get('data'), participantes: Number(fields.get('participantes')),
        periodos_ocupados: getOccupiedPeriods(fields.get('data')),
        orcamento_centavos: centavosFromInput(fields.get('orcamento')), meio_transporte: fields.get('meio_transporte'),
        criancas: fields.has('criancas') ? true : null,
        alimentacao_prevista: costs.some(cost => cost.categoria === 'alimentacao'),
        gastos_adicionais: costs,
      };
      session.plan(body, { cartaz: selectedPoster() });
    } catch (err) { error.textContent = err.message; error.hidden = false; error.focus(); }
  });
  
  cancel.addEventListener('click', () => { session.cancel(); status.textContent = 'Consulta cancelada. Você pode buscar novamente.'; submit.focus(); });
  retry.addEventListener('click', () => form.requestSubmit());
  
  addCost.addEventListener('click', () => {
    if (extraCosts.children.length >= 180) return;
    const row = root.ownerDocument.createElement('div');
    row.dataset.financialCostRow = ''; row.className = 'financial-cost-row';
    row.innerHTML = `<label>Gasto<input name="descricao" maxlength="300" placeholder="Ex.: almoço, estacionamento" required></label>
      <label>Categoria<select name="categoria"><option value="alimentacao">Alimentação</option><option value="outros">Outros</option></select></label>
      <label>Valor (R$)<input name="valor" type="number" min="0" step="0.01" placeholder="A confirmar"></label>
      <label>Cobrança<select name="incidencia"><option value="por_pessoa">Por pessoa</option><option value="grupo">Pelo grupo</option></select></label>
      <label>Natureza do valor<select name="tipo_valor"><option value="estimado">Estimativa</option><option value="confirmado">Confirmado</option></select></label>
      <button type="button" class="text-button" data-financial-remove-cost>Remover gasto</button>`;
    row.querySelector('[data-financial-remove-cost]').addEventListener('click', () => {
      row.remove(); costError.hidden = true; invalidate(); addCost.focus();
    });
    extraCosts.append(row); costError.hidden = true; invalidate(); row.querySelector('input').focus();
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
      originSelect.value = defaults.origem ?? '';
      if (originSelect.selectedIndex === -1) originSelect.value = '';
      updateCostFields();
      form.elements.participantes.value = defaults.participantes ?? 1;
      form.elements.orcamento.value = ((defaults.orcamento_centavos ?? 0) / 100).toFixed(2);
      form.elements.meio_transporte.value = defaults.meio_transporte ?? 'onibus';
      form.elements.criancas.checked = defaults.criancas === true;
      dateInput.min = dateKey(new Date());
      dateInput.value = defaults.data ?? dateKey(new Date());
      form.inert = false;
    },
    close() { session.cancel(); },
  };
}
