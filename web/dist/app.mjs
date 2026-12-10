import { showTripDetails, openLinkedTrip, entryPrice } from './trip-details.mjs?v=20261201-eventos';
import { photoFor, remotePhoto, photoCredit } from './trip-photo.mjs';
import { CATEGORIES, REGIONS, TRANSPORTS, DEFAULT_PROFILE, money, dateKey, formatDate, estimateTrip, summarize, stageFinancialPlan, validatePlanItem, normalizeState, planningDates } from './model.mjs';
import config, { catalogSelection } from './config.mjs?v=20261201-eventos';
import { loadCatalog, loadPlannedTrips } from './catalog.mjs?v=20261201-eventos';
import { sessionStatus, sessionMinutesDiff, nextSessionForFilm } from './cinema.mjs';
import { eventCatalogEnabled, EVENT_CATEGORY } from './events.mjs';
import { renderCinemaReferences } from './cinema-references.mjs';
import { renderPlaceReferences } from './place-references.mjs';
import { renderResponseTimings } from './observability.mjs?v=20261120-chat-agents';
import { renderChatResponse } from './chat-response.mjs';
import { buildChatRequest, requestAssistant, formatAssistantResponse } from './assistant.mjs?v=20261201-eventos';
import { stageAssistantPlan } from './chat-planning.mjs';
import { createConversationStore, conversationTitle, conversationContext, conversationItinerary } from './conversations.mjs?v=20261210-conta';
import { mountFinancialPlanner } from './financial-planner-view.mjs?v=20261210-destaque-avisos';
import { canUseGeolocation, requestRegion, geolocationMessage } from './geolocation.mjs';
import { chooseAccount } from './account-view.mjs?v=20261210-cadastro-direto';

const ICONS = {
  pin: '<path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/>',
  compass: '<circle cx="12" cy="12" r="9"/><path d="m16 8-2.5 5.5L8 16l2.5-5.5L16 8Z"/>',
  book: '<path d="M12 6a4 4 0 0 0-4-2H3v15h5a4 4 0 0 1 4 2 4 4 0 0 1 4-2h5V4h-5a4 4 0 0 0-4 2v15"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M16 3v4M8 3v4M3 11h18M8 15h1m6 0h1m-8 3h1"/>',
  heart: '<path d="M20.8 4.7a5.5 5.5 0 0 0-7.8 0L12 5.8l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.9-8.5a5.5 5.5 0 0 0-.1-7.8Z"/>',
  sliders: '<path d="M4 6h6m4 0h6M4 12h11m4 0h1M4 18h2m4 0h10M10 3v6m5 0v6M6 15v6"/>',
  sparkles: '<path d="m12 3 2.7 6.3L21 12l-6.3 2.7L12 21l-2.7-6.3L3 12l6.3-2.7L12 3ZM20 2v4m-2-2h4M3 18v4m-2-2h4"/>',
  'message-circle': '<path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8v.5Z"/><path d="M8 11h8m-8 4h5"/>',
  'arrow-right': '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  'arrow-up-right': '<path d="M6 18 18 6M6 6h12v12"/>',
  'arrow-up': '<path d="M12 20V4m-6 6 6-6 6 6"/>',
  'chevron-right': '<path d="m9 5 7 7-7 7"/>',
  'chevron-left': '<path d="m15 5-7 7 7 7"/>',
  'chevron-down': '<path d="m5 9 7 7 7-7"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m20 0v-2a4 4 0 0 0-3-3.9"/><circle cx="9" cy="7" r="4"/><path d="M16 3.1a4 4 0 0 1 0 7.8"/>',
  wallet: '<path d="M20 8V5a2 2 0 0 0-2-2L5 5a3 3 0 0 0-2 3v11a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1V9a1 1 0 0 0-1-1H5a3 3 0 0 1 0-3"/><path d="M21 12h-5v5h5m-2.5-2.5h0"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3m.1 4h.01"/>',
  leaf: '<path d="M20 3c0 0 3 11-4 16a8 8 0 0 1-11-11C9 3 20 3 20 3Z"/><path d="M3 21 16 8m-8 8v-5m0 5h5"/>',
  palette: '<path d="M12 3a9 9 0 0 0 0 18h1a2 2 0 0 0 1-3.7 1 1 0 0 1 .5-1.8H17a4 4 0 0 0 4-4A9 9 0 0 0 12 3Z"/><path d="M7 10h.01M11 7h.01M16 8h.01M6 14h.01"/>',
  fork: '<path d="M4 3v6a3 3 0 0 0 6 0V3M7 3v18m13 0V3c-4 2-5 6-5 9h5"/>',
  film: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M7 3v18M17 3v18M3 8h4m-4 8h4m10-8h4m-4 8h4M7 12h10"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  search: '<circle cx="10.8" cy="10.8" r="7"/><path d="m16 16 5 5"/>',
  filter: '<path d="M4 7h16M7 12h10m-7 5h4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  more: '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  'check-circle': '<circle cx="12" cy="12" r="9"/><path d="m7 12 3 3 7-7"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10h.01"/>',
  shield: '<path d="m12 2 8 4v6c0 5-8 10-8 10S4 17 4 12V6l8-4Z"/><path d="m8 12 3 3 5-6"/>',
  edit: '<path d="m16 3 5 5-12 12-6 1 1-6L16 3Zm-12 12 5 5M14 5l5 5"/>',
  x: '<path d="m6 6 12 12M6 18 18 6"/>',
  download: '<path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5"/>',
  trash: '<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>',
  bus: '<rect x="4" y="3" width="16" height="16" rx="3"/><path d="M4 11h16M8 15h.01m8 0h.01M7 19v2m10-2v2M12 3v8"/>',
  cloud: '<path d="M6 19a5 5 0 1 1 1-9.9 7 7 0 0 1 13 2A4 4 0 0 1 19 19H6Z"/>',
  child: '<circle cx="12" cy="4" r="2"/><path d="m4 8 8 3 8-3M12 11v5m-4 6 4-6 4 6"/>',
  alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
};
const icon = name => `<svg class="icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] ?? ICONS.compass}</svg>`;
const $ = selector => document.querySelector(selector);
const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
const categoryIcons = { natureza: 'leaf', cultura: 'palette', gastronomia: 'fork', entretenimento: 'film', [EVENT_CATEGORY]: 'calendar' };
const periods = { manha: 'Manhã', tarde: 'Tarde', noite: 'Noite', a_confirmar: 'Horário a confirmar' };
let isDemo = config.catalogSource !== 'supabase';
const photoAttrs = trip => {
  const fallback = `assets/${photoFor(trip)}.jpg`, remote = remotePhoto(trip);
  return remote ? `src="${esc(remote)}" data-fallback="${fallback}" referrerpolicy="no-referrer"` : `src="${fallback}"`;
};
const photoLabel = trip => {
  if (isDemo) return '<span class="card-photo-label">Experiência fictícia</span>';
  const credit = photoCredit(trip);
  return credit ? `<span class="card-photo-label" title="${esc(credit.text)}">${esc(credit.text)}</span>`
    : '<span class="card-photo-label">Foto ilustrativa</span>';
};
const photoCreditNote = trip => {
  const credit = photoCredit(trip);
  if (!credit) return '';
  const link = credit.url ? ` · <a href="${esc(credit.url)}" target="_blank" rel="noopener noreferrer">ver licença e autoria</a>` : '';
  return `<p class="photo-credit">${esc(credit.text)}${link}</p>`;
};
// Se a foto remota falhar, volta à ilustração da categoria e retira o crédito que não se aplica mais.
document.addEventListener('error', event => {
  const img = event.target;
  if (!(img instanceof HTMLImageElement) || !img.dataset.fallback) return;
  img.src = img.dataset.fallback;
  delete img.dataset.fallback;
  img.removeAttribute('referrerpolicy');
  const label = img.closest('.card-photo')?.querySelector('.card-photo-label');
  if (label) { label.textContent = 'Foto ilustrativa'; label.removeAttribute('title'); }
  if (img.closest('.trip-detail-photo')) {
    img.alt = 'Foto ilustrativa; não representa o local';
    img.closest('#trip-dialog-content')?.querySelector('.photo-credit')?.remove();
  }
}, true);
const locationFor = trip => trip.cinema_nome || trip.regiao_administrativa;
const today = dateKey(new Date());
let trips = [], state, view = 'explorar', category = '', selectedTrip = null, calendarDate = new Date();
let accountData, conversationStore, toastTimer;
let planRemovalItems = [];
let catalogStatus = 'loading';
let catalogPage = 1, catalogRequest = 0, catalogResult, catalogQueryKey, searchTimer;
const compactChat = window.matchMedia('(max-width: 700px)');
const pendingReplies = new Map();
const usesLocalAssistant = config.assistantMode === 'local';
const financialPlanner = mountFinancialPlanner($('#financial-screen'), {
  endpoint: config.plannerEndpoint ?? '/api/agents/planner',
  catalog: catalogSelection(config),
  getOccupiedPeriods: date => [...new Set(state?.plan.filter(item => item.date === date && item.period !== 'a_confirmar').map(item => item.period) ?? [])],
  onApproved(item) {
    if (!state) throw new Error('A agenda ainda não foi carregada. Abra Meu mês e tente novamente.');
    Object.assign(state, stageFinancialPlan(item, state, trips));
    calendarDate = new Date(`${item.date}T12:00:00`);
    persistPlanning();
    renderAll();
  },
  getDefaults: () => {
    const profile = state?.profile ?? DEFAULT_PROFILE;
    const month = `${calendarDate.getFullYear()}-${String(calendarDate.getMonth() + 1).padStart(2, '0')}`;
    return { origem: profile.origin, participantes: profile.participants,
      orcamento_centavos: state ? Math.max(0, summarize(state.plan, trips, profile, month).available)
        : Math.max(0, profile.budget - profile.reserve),
      meio_transporte: profile.transport === 'aplicativo' ? 'uber' : profile.transport,
      criancas: profile.children,
      data: state?.freeDates.find(date => date >= today && date.startsWith(month)) ?? today };
  },
});
const cinemaOnly = config.catalogSource === 'supabase'
  && (config.catalogTables ?? [config.catalogTable]).every(table => table === 'sessoes_cinema');
document.querySelectorAll('[data-icon]').forEach(el => {
  if (el.classList.contains('brand-symbol') || el.classList.contains('assistant-icon')) {
    el.innerHTML = icon(el.dataset.icon); el.removeAttribute('data-icon');
  } else el.outerHTML = icon(el.dataset.icon);
});

function toast(message) {
  const el = $('#toast'); el.textContent = message; el.classList.add('visible');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.remove('visible'), 6500);
}
function persistPlanning() {
  const { profile, plan, freeDates } = state;
  accountData?.save('planning', { profile, plan, freeDates });
}
function openDialog(id) { const el = $(id); if (!el.open) el.showModal(); }
function closeDialog() { document.querySelector('dialog[open]')?.close(); }
function showError(id, message) { const el = $(id); el.textContent = message; el.hidden = false; el.focus(); }
function emptyState(title, description, action = 'clear-filters', label = 'Limpar filtros', symbol = 'compass') {
  return `<div class="empty-state">${icon(symbol)}<h3>${esc(title)}</h3><p>${esc(description)}</p><button class="outline-button" data-action="${action}">${esc(label)} ${icon('arrow-right')}</button></div>`;
}

async function start(initialProfile) {
  if (usesLocalAssistant) {
    $('#assistant-description').textContent = 'Converse com a IA local sobre o catálogo e peça um roteiro para seus dias livres. Confira as fontes antes de sair.';
  }
  $('#cards').setAttribute('aria-busy', 'true');
  $('#cards').innerHTML = '<p role="status">Carregando passeios…</p>';
  if (!isDemo) {
    $('.catalog-note').innerHTML = `${icon('info')} Catálogo publicado pela equipe. Fotos ilustrativas; transporte e distâncias continuam sendo simulações. Confira a fonte e a data de verificação nos detalhes.`;
    if (!usesLocalAssistant) $('#assistant-description').textContent = 'Sugestões por regras do catálogo publicado.';
  }
  try {
    const catalog = await loadCatalog(config);
    trips = catalog.trips; catalogResult = catalog; catalogQueryKey = JSON.stringify({ page: 1, category: '', search: '', region: '', freeOnly: false, childrenOnly: false, environment: '' }); isDemo = catalog.source === 'demo';
    catalogStatus = 'ready';
  } catch (error) {
    catalogStatus = 'error';
    $('#cards').innerHTML = emptyState('O catálogo não carregou.', error.message, 'reload', 'Tentar novamente');
    $('#cards').setAttribute('role', 'alert');
    $('#cards [data-action=reload]').addEventListener('click', () => location.reload());
    return;
  } finally {
    $('#cards').setAttribute('aria-busy', 'false');
  }
  const planning = accountData?.get('planning');
  const raw = { ...(planning ?? { profile: initialProfile }), favorites: accountData?.get('favorites') };
  try {
    const planned = await loadPlannedTrips(config, (Array.isArray(raw?.plan) ? raw.plan : []).filter(item => !item?.financial).map(item => item?.code).filter(code => !trips.some(trip => trip.codigo === code)));
    trips = [...new Map([...trips, ...planned].map(trip => [trip.codigo, trip])).values()];
  } catch (error) {
    $('#cards').innerHTML = emptyState('Não foi possível restaurar sua agenda.', error.message, 'reload', 'Tentar novamente');
    catalogStatus = 'error';
    $('#cards [data-action=reload]').addEventListener('click', () => location.reload());
    return;
  }
  state = normalizeState(raw, trips);
  // Um favorito pode estar em outra página; sua ausência na amostra não o apaga.
  if (Array.isArray(raw?.favorites)) state.favorites = [...new Set(raw.favorites.filter(code => typeof code === 'string' && code.length > 0 && code.length <= 200))];
  if (cinemaOnly) {
    if (!planning?.profile) state.profile.interests = ['entretenimento'];
    $('#search').placeholder = 'Busque filme, cinema, gênero ou horário';
    const prompts = [
      ['Quais sessões de cinema são mais baratas?', 'Cinema barato', 'wallet'],
      ['Quais filmes têm sessão hoje à noite?', 'Cinema hoje', 'film'],
      ['Quais filmes de comédia têm sessão amanhã?', 'Ver comédias', 'film'],
    ];
    document.querySelectorAll('.quick-prompts').forEach(group => {
      group.innerHTML = prompts.map(([message, label, symbol]) => `<button type="button" data-prompt="${esc(message)}">${icon(symbol)}${label}</button>`).join('');
    });
    $('.catalog-note').innerHTML = `${icon('info')} Dados de programação obtidos via Ingresso.com. Confira datas, horários e condições nos detalhes. Transporte e distâncias são simulados.`;
  }
  $('#year').textContent = new Date().getFullYear();
  const tabs = Object.entries(CATEGORIES).filter(([key]) => !cinemaOnly || key === 'entretenimento');
  if (eventCatalogEnabled(config)) {
    const others = tabs.findIndex(([key]) => key === 'outros');
    tabs.splice(others === -1 ? tabs.length : others, 0, [EVENT_CATEGORY, 'Eventos']);
  }
  $('#category-tabs').innerHTML = [['', 'Todos', 'grid'], ...tabs.map(([key, label]) => [key, label, categoryIcons[key]])].map(([key, label, symbol]) => `<button type="button" data-category="${key}" aria-pressed="${key === ''}" class="${key === '' ? 'active' : ''}">${icon(symbol)}${label}</button>`).join('');
  $('#region-options').innerHTML = [...new Set([...(cinemaOnly ? [] : REGIONS), ...trips.map(locationFor)])].sort((a,b) => a.localeCompare(b, 'pt-BR')).map(region => `<option value="${esc(region)}"></option>`).join('');
  if (cinemaOnly) {
    $('#region-filter').closest('label').querySelector('.sr-only').textContent = 'Filtrar por cinema';
    $('#region-filter').placeholder = 'Todos os cinemas';
  }
  const originOptions = [...REGIONS].sort((a, b) => a.localeCompare(b, 'pt-BR')).map(region => `<option>${esc(region)}</option>`).join('');
  $('#profile-origin').innerHTML = originOptions;
  $('#financial-origin [data-current-location]').insertAdjacentHTML('beforebegin', originOptions);
  $('#interest-options').innerHTML = Object.entries(CATEGORIES).map(([key, label]) => `<label class="interest-option"><input type="checkbox" name="interests" value="${key}">${label}</label>`).join('');
  bindEvents();
  $('#guide-preferences').disabled = false;
  route();
  renderAll();
}

function renderAll() { renderProfile(); renderCards(); renderCalendar(); renderBudget(); renderPlan(); }
function renderProfile() {
  const p = state.profile;
  $('#profile-name').textContent = p.name || 'Seu espaço';
  $('#avatar').textContent = p.name ? p.name.charAt(0).toUpperCase() : 'V';
  $('#greeting').textContent = p.name ? `OI, ${p.name.toUpperCase()}. BORA VIVER O DF?` : 'MAIS VIDA FORA DA ROTINA';
  $('#origin-summary').textContent = p.origin;
  $('#people-summary').textContent = `${p.participants} ${p.participants === 1 ? 'pessoa' : 'pessoas'}`;
  $('#budget-summary').textContent = `${money(p.budget)} no mês`;
  $('#plan-count').textContent = state.plan.length;
}
function catalogQuery() {
  return { page: catalogPage, category, search: $('#search').value.trim(), region: $('#region-filter').value.trim(),
    freeOnly: $('#free-only').checked, childrenOnly: $('#children-only').checked,
    environment: $('#environment-filter').value,
    userRegion: state?.profile?.origin,
    ...(view === 'favoritos' ? { codes: state?.favorites ?? [] } : {}) };
}
function renderPagination(result) {
  const nav = $('#catalog-pagination');
  nav.hidden = result.pageCount <= 1;
  if (nav.hidden) { nav.innerHTML = ''; return; }
  const pages = [...new Set([1, result.page - 1, result.page, result.page + 1, result.page + 2, result.page + 3, result.pageCount])]
    .filter(page => page >= 1 && page <= result.pageCount).sort((a,b) => a-b);
  const button = (page, label, content, disabled = false) => `<button type="button" data-action="catalog-page" data-page="${page}" aria-label="${label}" ${disabled ? 'disabled' : ''} ${page === result.page && /^\d+$/.test(content) ? 'aria-current="page"' : ''}>${content}</button>`;
  nav.innerHTML = button(result.page - 1, 'Página anterior', icon('chevron-left'), result.page === 1)
    + pages.map((page, index) => `${index && page > pages[index - 1] + 1 ? '<span aria-hidden="true">…</span>' : ''}${button(page, `Página ${page}`, String(page))}`).join('')
    + button(result.page + 1, 'Próxima página', icon('chevron-right'), result.page === result.pageCount);
}
async function renderCards(focusPage = false) {
  if (!state || (view !== 'explorar' && view !== 'favoritos')) return;
  const requestId = ++catalogRequest, query = catalogQuery(), key = JSON.stringify(query);
  const eventsSelected = query.category === EVENT_CATEGORY;
  $('#cards').setAttribute('aria-busy', 'true');
  $('#cards').removeAttribute('role');
  try {
    if (catalogQueryKey !== key) {
      $('#catalog-pagination').hidden = true;
      $('#cards').innerHTML = `<p role="status">${eventsSelected ? 'Carregando eventos…' : 'Carregando passeios…'}</p>`;
      const result = await loadCatalog(config, fetch, query);
      if (requestId !== catalogRequest) return;
      catalogResult = result; catalogQueryKey = key;
      const retained = trips.filter(trip => state.plan.some(item => item.code === trip.codigo));
      trips = [...new Map([...retained, ...result.trips].map(trip => [trip.codigo, trip])).values()];
    }
    const result = catalogResult, list = result.trips;
    if (result.pageCount > 0 && result.page > result.pageCount) {
      catalogPage = result.pageCount; renderCards(focusPage); return;
    }
    const first = (result.page - 1) * result.pageSize;
    $('#results-count').textContent = query.category && !eventsSelected
      ? `${list.length} ${list.length === 1 ? 'possibilidade' : 'possibilidades'}`
      : result.total ? `${first + 1}–${first + list.length} de ${result.total}` : '0 possibilidades';
    renderPagination(result);
    if (!list.length) {
      const noFavorites = view === 'favoritos' && !state.favorites.length;
      $('#cards').innerHTML = noFavorites
        ? emptyState('Guarde os rolês que dão vontade.', 'Toque no coração de um passeio para encontrar suas ideias favoritas aqui.', 'explore', 'Encontrar meu próximo rolê', 'heart')
        : eventsSelected ? emptyState('Nenhum evento encontrado.', query.childrenOnly || query.environment
          ? 'Para ver eventos, limpe os filtros de ambiente e adequação infantil.' : 'Experimente outro termo de busca ou outra região.')
          : emptyState('Ainda não achamos essa combinação.', 'Experimente outro local ou categoria. Seu próximo rolê pode estar logo ali.');
      return;
    }
    $('#cards').innerHTML = list.map(trip => {
      const favorite = state.favorites.includes(trip.codigo);
      const photo = `<div class="card-photo"><img ${photoAttrs(trip)} alt="" loading="lazy" width="400" height="260"><span class="card-badge">${icon(categoryIcons[trip.categoria])}${trip.categoria === EVENT_CATEGORY ? 'Eventos' : CATEGORIES[trip.categoria]}</span><button class="favorite-button" data-favorite="${esc(trip.codigo)}" aria-pressed="${favorite}" aria-label="${favorite ? 'Remover' : 'Salvar'} ${esc(trip.nome)} ${favorite ? 'dos' : 'nos'} favoritos">${icon('heart')}</button>${photoLabel(trip)}</div>`;
      const heading = `<div class="card-location">${icon('pin')}${esc(locationFor(trip))}</div><h3><button type="button" class="trip-card-link" data-details="${esc(trip.codigo)}" aria-haspopup="dialog">${esc(trip.nome)}</button></h3>`;
      if (trip.categoria === EVENT_CATEGORY) {
        const description = [trip.local_nome, trip.descricao].filter(Boolean).join(' · ');
        return `<article class="trip-card">${photo}<div class="card-body">${heading}
          <p class="event-schedule">${esc(trip.horarios || 'Data a confirmar')}</p>
          ${description ? `<p class="card-description">${esc(description)}</p>` : ''}
          <div class="card-cost"><div><strong>${entryPrice(trip)}</strong><small>Entrada</small></div></div>
        </div></article>`;
      }
      const cost = estimateTrip(trip, state.profile);
      const env = { ao_ar_livre: ['sun', 'Ao ar livre'], coberto: ['cloud', 'Coberto'], misto: ['sun', 'Misto'] }[trip.ambiente];
      const planned = state.plan.some(item => item.code === trip.codigo);
      const started = Boolean(trip.sessao_data) && sessionStatus(trip, new Date(), state.profile.origin) === 'started';
      const warningHtml = started ? (() => {
        const mins = Math.max(1, Math.round(sessionMinutesDiff(trip, new Date())));
        const next = nextSessionForFilm(trip, list, new Date());
        return `<div class="session-warning">${icon('alert')} Sessão iniciada há ${mins} min${next ? ` · Próxima: ${esc(next.sessao_horario)}` : ''}</div>`;
      })() : '';
      return `<article class="trip-card${started ? ' session-started-card' : ''}">${photo}<div class="card-body">${heading}${trip.sessao_data ? `<p class="card-entry">${esc(trip.horarios)} · Ingresso.com</p>${warningHtml}` : ''}<p class="card-description">${esc(trip.descricao)}</p><div class="card-tags">${env ? `<span>${icon(env[0])}${env[1]}</span>` : ''}${trip.duracao_estimada_minutos ? `<span>${icon('clock')}${trip.duracao_estimada_minutos} min</span>` : ''}${trip.adequado_criancas === true ? `<span>${icon('users')}Pra família</span>` : ''}</div><div class="card-cost"><div><strong>${cost ? money(cost.total) : 'A confirmar'}</strong><small>${cost ? `estimativa · ${state.profile.participants === 1 ? '1 pessoa' : `grupo de ${state.profile.participants}`}` : 'preço ainda indisponível'}</small></div><button class="card-add" data-trip="${esc(trip.codigo)}" aria-label="Ver detalhes e planejar ${esc(trip.nome)}">${icon(planned ? 'check' : 'plus')}</button></div><p class="card-entry">${trip.preco_minimo === 0 && trip.preco_maximo === 0 ? 'Entrada gratuita' : trip.preco_maximo !== null ? `Entrada até ${money(Math.round(trip.preco_maximo * 100))}/pessoa` : 'Entrada não confirmada'}${cost ? ' · transporte incluído' : ''}</p></div></article>`;
    }).join('');
    if (focusPage) {
      $('#catalog-pagination [aria-current="page"]')?.focus({ preventScroll: true });
      $('#section-title').scrollIntoView({ block: 'start' });
    }
  } catch (error) {
    if (requestId !== catalogRequest) return;
    $('#results-count').textContent = '';
    $('#catalog-pagination').hidden = true;
    $('#cards').innerHTML = emptyState('O catálogo não carregou.', error.message, 'retry-catalog', 'Tentar novamente');
    $('#cards').setAttribute('role', 'alert');
  } finally {
    if (requestId === catalogRequest) $('#cards').setAttribute('aria-busy', 'false');
  }
}
function renderCalendar() {
  const year = calendarDate.getFullYear(), month = calendarDate.getMonth();
  const label = calendarDate.toLocaleDateString('pt-BR', { month: 'long', year: 'numeric' });
  $('#calendar-month').textContent = label;
  $('#header-month').textContent = label.charAt(0).toUpperCase() + label.slice(1);
  $('[data-action=previous-month]').disabled = `${year}-${String(month + 1).padStart(2,'0')}` <= today.slice(0,7);
  const days = new Date(year, month + 1, 0).getDate(), offset = new Date(year, month, 1).getDay();
  const elements = Array.from({ length: offset }, () => '<span aria-hidden="true"></span>');
  let freeCount = 0;
  for (let day = 1; day <= days; day++) {
    const date = dateKey(new Date(year, month, day));
    const isPast = date < today, free = state.freeDates.includes(date), planned = state.plan.some(item => item.date === date);
    if (free) freeCount++;
    elements.push(`<button type="button" data-date="${date}" class="${isPast ? 'past' : ''} ${free ? 'free' : ''} ${planned ? 'planned' : ''} ${date === today ? 'today' : ''}" ${isPast ? 'disabled' : ''} ${date === today ? 'aria-current="date"' : ''} aria-pressed="${free}" aria-label="${esc(formatDate(date, { weekday:'long', day:'numeric', month:'long', year:'numeric' }))}${planned ? ', passeio marcado' : free ? ', dia livre' : ''}">${day}</button>`);
  }
  $('#calendar-days').innerHTML = elements.join('');
  $('#free-days-count').textContent = `${freeCount} ${freeCount === 1 ? 'dia livre neste mês' : 'dias livres neste mês'}. Bora aproveitar?`;
}
function renderBudget() {
  const budget = summarize(state.plan, trips, state.profile, dateKey(calendarDate).slice(0,7));
  $('#budget-limit').textContent = money(state.profile.budget);
  $('#budget-planned').textContent = money(budget.total);
  $('#budget-reserve').textContent = money(budget.reserve);
  $('#budget-remaining').textContent = money(budget.available);
  const total = state.profile.budget;
  $('#progress-planned').style.width = `${total ? budget.total / total * 100 : 0}%`;
  $('#progress-reserve').style.width = `${total ? budget.reserve / total * 100 : 0}%`;
  $('#budget-progress').setAttribute('aria-label', `${money(budget.total)} planejados, ${money(budget.reserve)} reservados, ${money(budget.available)} disponíveis.`);
}
function describePlanItem(item) {
  const trip = trips.find(t => t.codigo === item.code);
  if (item.financial) {
    const { name, region, participants, transport, total } = item.financial;
    return { name, region, participants, total, photo: trip ?? { codigo: item.code },
      transport: ({ uber: 'Aplicativo', moto: 'Moto' })[transport] ?? TRANSPORTS[transport] };
  }
  const cost = estimateTrip(trip, state.profile, item.date);
  return { name: trip.nome, region: locationFor(trip), participants: state.profile.participants, photo: trip,
    transport: TRANSPORTS[state.profile.transport], total: cost.total, cost };
}
function visiblePlanItems() {
  const month = dateKey(calendarDate).slice(0, 7);
  return state.plan.filter(item => item.date.startsWith(month)).sort((a,b) => a.date.localeCompare(b.date) || Object.keys(periods).indexOf(a.period) - Object.keys(periods).indexOf(b.period));
}
function renderPlan() {
  const visible = visiblePlanItems();
  const total = summarize(visible, trips, state.profile, dateKey(calendarDate).slice(0, 7)).total;
  $('#month-summary').innerHTML = `<div><span>Passeios no mês selecionado</span><strong>${visible.length}</strong></div><div><span>Estimativa do mês</span><strong>${money(total)}</strong></div><div><span>Participantes no perfil</span><strong>${state.profile.participants}</strong></div>`;
  $('#plan-list').innerHTML = visible.length ? visible.map(item => {
    const { name, region, participants, transport, total, photo } = describePlanItem(item);
    const title = item.financial ? esc(name) : `<button class="plan-title-button" data-trip="${esc(item.code)}">${esc(name)}</button>`;
    const steps = item.financial?.steps;
    const itinerary = steps?.length ? `<details><summary>Ver roteiro</summary><ol>${steps.map(step =>
      `<li>${esc(step.horario)} · ${esc(step.atividade)}</li>`).join('')}</ol></details>` : '';
    return `<article class="plan-item"><img ${photoAttrs(photo)} alt="" width="83" height="85"><div class="plan-item-body"><span class="plan-date">${esc(formatDate(item.date, { weekday:'short', day:'numeric', month:'short' }))} · ${periods[item.period]}</span><h3>${title}</h3><p>${esc(region)} · ${transport} · ${participants} ${participants === 1 ? 'pessoa' : 'pessoas'}</p>${itinerary}</div><div class="plan-item-end"><strong>${money(total)}</strong><button data-remove="${esc(item.code)}" data-remove-date="${item.date}" data-remove-period="${item.period}" aria-label="Remover ${esc(name)} de ${esc(formatDate(item.date))}">${icon('trash')}Remover</button></div></article>`;
  }).join('') : emptyState('Uma agenda cheia de possibilidades.', 'Marque seus dias livres e escolha os passeios. A gente ajuda a fazer tudo caber no seu mês.', 'explore', 'Escolher meu primeiro rolê', 'calendar');
  $('[data-action=export]').disabled = visible.length === 0;
  $('[data-action=clear-plan]').disabled = visible.length === 0;
}

function updatePlanRemoval() {
  const count = $('#plan-removal-list').querySelectorAll('input:checked').length;
  const submit = $('#plan-removal-submit');
  submit.disabled = count === 0;
  submit.textContent = count ? `Excluir selecionados (${count})` : 'Excluir selecionados';
}

function openPlanRemoval() {
  planRemovalItems = visiblePlanItems();
  if (!planRemovalItems.length) return;
  $('#plan-removal-month').textContent = `Passeios de ${$('#calendar-month').textContent}`;
  $('#plan-removal-list').innerHTML = planRemovalItems.map((item, index) => {
    const { name } = describePlanItem(item);
    return `<label><input type="checkbox" name="trip" value="${index}"><span><strong>${esc(name)}</strong><small>${esc(formatDate(item.date))} · ${periods[item.period]}</small></span></label>`;
  }).join('');
  updatePlanRemoval();
  openDialog('#plan-removal-dialog');
}

function removePlanItems(matches) {
  const remaining = state.plan.filter(item => !matches(item));
  const count = state.plan.length - remaining.length;
  if (!count) return;
  state.plan = remaining;
  persistPlanning();
  renderAll();
  toast(count === 1 ? 'Passeio removido. O valor voltou para seu saldo disponível.' : `${count} passeios removidos. O valor voltou para seu saldo disponível.`);
}

function route({ moveFocus = false } = {}) {
  const previousView = view;
  const hash = location.hash.slice(1);
  const target = document.getElementById(hash);
  const guideTopic = target?.matches('.guide-topic > h2') ? target : null;
  view = guideTopic ? 'guia' : ['explorar', 'meu-mes', 'favoritos', 'chat', 'financeiro', 'guia'].includes(hash) ? hash : 'explorar';
  if (view !== previousView) { catalogPage = 1; catalogRequest++; }
  document.querySelectorAll('[data-nav]').forEach(link => {
    link.classList.toggle('active', link.dataset.nav === view);
    if (link.dataset.nav === view) link.setAttribute('aria-current', 'page'); else link.removeAttribute('aria-current');
  });
  $('#explore-content').hidden = view !== 'explorar';
  $('#main').dataset.view = view;
  $('#chat-screen').hidden = view !== 'chat';
  $('#financial-screen').hidden = view !== 'financeiro';
  $('#guide-screen').hidden = view !== 'guia';
  if (view === 'financeiro') financialPlanner.open();
  else if (previousView === 'financeiro') financialPlanner.close();
  $('.content-layout').hidden = view === 'chat' || view === 'financeiro' || view === 'guia';
  $('#catalog-section').hidden = view === 'meu-mes';
  $('#month-section').hidden = view !== 'meu-mes';
  $('#page-title').textContent = { explorar: 'Bora fazer algo diferente?', favoritos: 'A vontade de ir fica guardada.', 'meu-mes': 'Seu tempo livre merece um plano.', chat: 'Chat BSBora', financeiro: 'Seu passeio, com todos os custos.', guia: 'Guia de uso' }[view];
  $('#page-description').textContent = { explorar:'Seu próximo rolê pode estar mais perto do que você imagina.', favoritos:'Seus lugares favoritos, prontos para virar boas histórias.', 'meu-mes':'Dias livres, boas escolhas e o orçamento sob controle.', chat:'Seu próximo rolê começa com uma conversa.', financeiro: 'Veja o que está confirmado, estimado ou ainda precisa de informação.', guia: 'Encontre passeios no DF, compare custos e organize seus dias livres no BsBora.' }[view];
  $('#section-title').textContent = view === 'favoritos' ? 'Seus próximos “bora?”' : 'Principais Passeios';
  if (view === 'chat') {
    initializeConversation();
    $('#chat-messages').scrollTop = $('#chat-messages').scrollHeight;
    if (!document.querySelector('dialog[open]') && !(compactChat.matches && !$('#chat-history').hidden)) $('#chat-input').focus({ preventScroll: true });
  } else if (moveFocus && (view === 'guia' || previousView === 'guia')) {
    const heading = guideTopic ?? $('#page-title');
    heading.focus({ preventScroll: true });
    if (guideTopic) guideTopic.scrollIntoView();
    else window.scrollTo(0, 0);
  }
  if (catalogStatus === 'ready' && state) { renderCards(); renderPlan(); }
}
function navigate(target) {
  if (location.hash === `#${target}`) route(); else location.hash = target;
}
function clearFilters() {
  category = ''; catalogPage = 1;
  $('#search').value = ''; $('#region-filter').value = ''; $('#free-only').checked = false; $('#children-only').checked = false; $('#environment-filter').value = '';
  renderCategories(); renderCards();
}
function renderCategories() { document.querySelectorAll('[data-category]').forEach(button => { const active = button.dataset.category === category; button.classList.toggle('active', active); button.setAttribute('aria-pressed', String(active)); }); }
function openProfile() {
  const form = $('#profile-form'), p = state.profile;
  for (const key of ['name','origin','participants','transport']) form.elements[key].value = p[key];
  form.elements.budget.value = (p.budget / 100).toFixed(2); form.elements.reserve.value = (p.reserve / 100).toFixed(2);
  form.elements.children.checked = p.children;
  form.querySelectorAll('[name=interests]').forEach(input => { input.checked = p.interests.includes(input.value); });
  $('#profile-error').hidden = true;
  
  // NOVO: Limpa a mensagem de status de localização ao abrir o perfil
  const locationStatus = form.querySelector('[data-location-status]');
  if (locationStatus) locationStatus.textContent = '';

  openDialog('#profile-dialog');
}
function saveProfile(event) {
  event.preventDefault();
  const form = new FormData(event.target);
  const next = { name: String(form.get('name')).trim(), origin: String(form.get('origin')), participants: Number(form.get('participants')), budget: Math.round(Number(form.get('budget')) * 100), reserve: Math.round(Number(form.get('reserve')) * 100), transport: String(form.get('transport')), interests: form.getAll('interests'), children: form.has('children') };
  if (!Number.isInteger(next.participants) || next.participants < 1 || next.participants > 20) return showError('#profile-error','Escolha de 1 a 20 participantes.');
  if (!Number.isSafeInteger(next.budget) || next.budget < 0 || !Number.isSafeInteger(next.reserve) || next.reserve < 0) return showError('#profile-error','Informe valores válidos de orçamento e reserva.');
  if (next.reserve > next.budget) return showError('#profile-error','A reserva não pode ultrapassar o orçamento mensal.');
  if ([...new Set(state.plan.map(item => item.date.slice(0,7)))].some(month => summarize(state.plan, trips, next, month).available < 0)) return showError('#profile-error','Essas preferências ultrapassam seu orçamento em um mês com passeios já planejados. Ajuste os valores ou remova passeios na tela Meu mês.');
  state.profile = next; persistPlanning(); closeDialog(); renderAll(); toast('Pronto. Suas preferências foram atualizadas.');
}
function toggleDate(date) {
  if (date < today) return;
  if (state.plan.some(item => item.date === date)) return toast('Esse dia já tem rolê marcado. Remova o passeio em Meu mês para liberar a data.');
  state.freeDates = state.freeDates.includes(date) ? state.freeDates.filter(d => d !== date) : [...state.freeDates, date];
  persistPlanning(); renderCalendar();
}
function reasonFor(trip) {
  const reasons = [];
  if (state.profile.interests.includes(trip.categoria)) reasons.push(`Combina com seu interesse em ${CATEGORIES[trip.categoria].toLowerCase()}.`);
  if (trip.regiao_administrativa === state.profile.origin) reasons.push('Fica na sua região de partida.');
  const cost = estimateTrip(trip, state.profile), summary = summarize(state.plan, trips, state.profile, dateKey(calendarDate).slice(0,7));
  if (cost && cost.total <= summary.available) reasons.push(`A estimativa de ${money(cost.total)} para o grupo cabe no saldo atual de ${money(summary.available)}.`);
  else if (cost) reasons.push('A estimativa está acima do saldo atual. Você pode ajustar seu planejamento.');
  else reasons.push('Falta confirmar o preço. Por isso, ainda não dá para incluir este passeio no orçamento.');
  if (trip.adequado_criancas === true && state.profile.children) reasons.push(isDemo ? 'É uma opção adequada para crianças neste cenário fictício.' : 'O catálogo informa que é uma opção adequada para crianças.');
  return reasons.join(' ') || 'Uma possibilidade para experimentar algo diferente.';
}
function sourceNote(trip) {
  const date = esc(formatDate(trip.verificado_em, { day:'2-digit', month:'2-digit', year:'numeric' }));
  if (isDemo) return `${icon('info')} Registro fictício criado em ${date} · código ${esc(trip.codigo)}. Sem fonte real de visitação. Horários, endereço e acessibilidade não confirmados.`;
  if (trip.origem_tabela === 'sessoes_cinema') return `${icon('info')} Dados de programação obtidos via <a href="https://www.ingresso.com/cinemas" target="_blank" rel="noopener noreferrer">Ingresso.com · consultar ingressos</a>. Coleta em ${date}. Confirme disponibilidade e preços antes da compra.`;
  const source = /^https?:\/\/[^\s]+$/.test(trip.fonte_url ?? '')
    ? `<a href="${esc(trip.fonte_url)}" target="_blank" rel="noopener noreferrer">Consultar fonte do passeio</a>` : 'Fonte não informada';
  return `${icon('info')} ${source} · verificado pela equipe em ${date} · código ${esc(trip.codigo)}. Confira as condições atuais antes de visitar.`;
}
function openTrip(code) {
  const trip = trips.find(t => t.codigo === code); if (!trip) return;
  selectedTrip = trip;
  const cost = estimateTrip(trip, state.profile), freeDates = planningDates(trip, state.freeDates, today);
  $('#trip-dialog-content').innerHTML = `<div class="trip-detail-photo"><img ${photoAttrs(trip)} width="575" height="209" alt="${remotePhoto(trip) ? `Foto de ${esc(trip.nome)}` : 'Foto ilustrativa; não representa o local'}"><button class="icon-button close-photo" data-action="close" aria-label="Fechar passeio">${icon('x')}</button><span class="card-badge">${icon(categoryIcons[trip.categoria])}${CATEGORIES[trip.categoria]} · ${isDemo ? 'Demonstração' : 'Catálogo publicado'}</span></div><div class="trip-detail-body">${photoCreditNote(trip)}<div class="card-location">${icon('pin')}${esc(locationFor(trip))}${isDemo ? ' · local fictício' : ''}</div><h2 id="trip-title">${esc(trip.nome)}</h2><p class="trip-detail-description">${esc(trip.descricao)}</p><div class="detail-meta">${trip.duracao_estimada_minutos ? `<span>${icon('clock')}${trip.duracao_estimada_minutos} min estimados</span>` : `<span>${icon('clock')}Duração não confirmada</span>`}<span>${icon(trip.ambiente === 'coberto' ? 'cloud' : 'sun')}${({ ao_ar_livre:'Ao ar livre', coberto:'Coberto', misto:'Ambiente misto' }[trip.ambiente] ?? 'Ambiente não informado')}</span><span>${icon('child')}${trip.adequado_criancas === true ? (isDemo ? 'Adequado para crianças (demo)' : 'Adequado para crianças no catálogo') : 'Adequação infantil não confirmada'}</span></div><div class="reason-box"><strong>${icon('sparkles')}Por que pode ser a sua cara?</strong>${esc(reasonFor(trip))}</div><div class="cost-details">${cost ? `<div><span>Entradas · ${state.profile.participants} ${state.profile.participants === 1 ? 'pessoa' : 'pessoas'}</span><strong>${money(cost.entry)}</strong></div><div><span>${TRANSPORTS[state.profile.transport]} · ida e volta do grupo</span><strong>${money(cost.transport)}</strong></div><div><span>Estimativa total do grupo</span><strong>${money(cost.total)}</strong></div>` : `<div><span>Entrada e total do grupo</span><strong>A confirmar</strong></div>`}<details><summary>Entenda os valores e as limitações</summary><p>${esc(trip.regras_preco || 'Preço de entrada não confirmado. Não é possível calcular o total.')}</p><p>${cost ? `Distância sintética: ${cost.distance} km por trecho a partir de ${esc(state.profile.origin)}. ` : ''}Ônibus: R$ 5/trecho/pessoa (gratuito aos domingos e feriados pelo Programa Vai de Graça do DF). Carro: 10 km/L, R$ 6,50/L e R$ 5 de estacionamento. Aplicativo: R$ 8 + R$ 2,10/km por trecho. Carro e aplicativo: até 4 pessoas/veículo. Valores fictícios, sem cotação ou mapa real. Alimentação e extras não incluídos.</p></details></div><p class="source-note">${sourceNote(trip)} ${trip.sessao_data ? 'A agenda respeita a data e o horário cadastrados; não reserva ingressos.' : 'A escolha de um período simula a agenda; não confirma funcionamento.'}</p><form id="trip-form" class="trip-form"><div id="trip-error" class="form-error" role="alert" tabindex="-1" hidden></div>${freeDates.length ? `<div class="form-grid"><label>Um dia livre<select name="date" required>${freeDates.map(date => `<option value="${date}">${esc(formatDate(date, { weekday:'short',day:'numeric',month:'short' }))}</option>`).join('')}</select></label><label>Melhor período<select name="period"><option value="manha">Manhã</option><option value="tarde" selected>Tarde</option><option value="noite">Noite</option></select></label></div>` : '<p class="form-note">Marque pelo menos um dia livre no calendário para planejar este passeio.</p>'}<button class="primary-button full-width" type="submit" ${!cost || !freeDates.length ? 'disabled' : ''}>${!cost ? 'Aguardando confirmação de preço' : 'Adicionar ao meu mês'} ${icon('plus')}</button></form></div>`;
  $('#trip-form').addEventListener('submit', addTrip);
  if (trip.sessao_data) {
    const periodSelect = $('#trip-form select[name=period]');
    if (periodSelect) periodSelect.innerHTML = `<option value="${trip.sessao_periodo}">${periods[trip.sessao_periodo]} · ${esc(trip.sessao_horario)}</option>`;
    const note = $('#trip-form .form-note');
    if (note) note.textContent = `Esta sessão ocorre em ${formatDate(trip.sessao_data)} às ${trip.sessao_horario}. Marque esse dia como livre no calendário para adicioná-la.`;
    const details = document.createElement('p');
    details.className = 'form-note';
    details.textContent = `Sessão: ${trip.horarios}. A data e o horário são fixos.`;
    $('#trip-form').prepend(details);
    const status = sessionStatus(trip, new Date(), state.profile.origin);
    if (status === 'started') {
      const mins = Math.max(1, Math.round(sessionMinutesDiff(trip, new Date())));
      const next = nextSessionForFilm(trip, trips, new Date());
      const warning = document.createElement('div');
      warning.className = 'session-alert-box';
      warning.innerHTML = `<strong>${icon('alert')} Sessão já começou há ${mins} min</strong><p>Esta sessão já está em andamento (exibição de trailers/início). Como você está na região (${esc(state.profile.origin)}), ainda é possível aproveitar.${next ? ` Se preferir, a próxima sessão deste filme neste cinema é às <strong>${esc(next.sessao_horario)}</strong>.` : ''}</p>`;
      $('#trip-form').prepend(warning);
    }
  }
  openDialog('#trip-dialog');
}
function addTrip(event) {
  event.preventDefault();
  const data = new FormData(event.target), date = String(data.get('date')), period = String(data.get('period'));
  const error = validatePlanItem({ trip:selectedTrip, date, period, plan:state.plan, trips, profile:state.profile, freeDates:state.freeDates });
  if (error) return showError('#trip-error', error);
  state.plan.push({ code:selectedTrip.codigo, date, period });
  calendarDate = new Date(`${date.slice(0,7)}-01T12:00:00`);
  persistPlanning(); closeDialog(); renderAll(); toast(`${selectedTrip.nome} entrou no seu mês. Bora viver essa história!`);
}
function autoPlan() {
  const month = dateKey(calendarDate).slice(0,7);
  const free = [...state.freeDates].filter(date => date >= today && date.startsWith(month) && !state.plan.some(item => item.date === date)).sort();
  if (!free.length) {
    toast('Marque mais dias livres no calendário do mês selecionado para receber sugestões.');
    $('.calendar-card').scrollIntoView({ block:'center', behavior:'smooth' });
    $('#calendar-days button:not(:disabled)')?.focus({ preventScroll:true });
    return;
  }
  const matches = trips.filter(trip => estimateTrip(trip, state.profile) && (!state.profile.children || trip.adequado_criancas === true) && (!state.profile.interests.length || state.profile.interests.includes(trip.categoria)))
    .sort((a,b) => Number(b.regiao_administrativa === state.profile.origin) - Number(a.regiao_administrativa === state.profile.origin) || estimateTrip(a,state.profile).total - estimateTrip(b,state.profile).total);
  const added = [];
  for (const date of free) {
    const trip = matches.find(trip => !state.plan.some(item => item.code === trip.codigo) && !validatePlanItem({ trip, date, period:trip.sessao_periodo ?? 'tarde', plan:state.plan, trips, profile:state.profile, freeDates:state.freeDates }));
    if (trip) { state.plan.push({ code:trip.codigo, date, period:trip.sessao_periodo ?? 'tarde' }); added.push(trip); }
  }
  if (!added.length) return toast('Não encontramos opções novas com seus interesses, dias e saldo. Tente ajustar as preferências.');
  persistPlanning(); renderAll(); navigate('meu-mes');
  toast(`${added.length} ${added.length === 1 ? 'rolê sugerido' : 'rolês sugeridos'} para seu mês, dentro do orçamento. Você pode remover qualquer um.`);
}
function messageElement(text, user = false, references = [], observability = null, placeReferences = []) {
  const element = document.createElement('div'); element.className = `chat-message${user ? ' user' : ''}`;
  if (user) element.textContent = text;
  else renderChatResponse(element, text);
  if (placeReferences.length) renderPlaceReferences(element, placeReferences);
  else renderCinemaReferences(element, references);
  if (!user) renderResponseTimings(element, observability);
  return element;
}
function renderConversationHistory() {
  const focusedId = document.activeElement?.closest('[data-conversation]')?.dataset.conversation;
  const conversations = conversationStore.conversations.filter(conversation => conversation.messages.some(message => message.role === 'user'));
  $('#chat-conversations').innerHTML = conversations.length ? conversations.map(conversation => {
    const title = conversationTitle(conversation);
    return `<button type="button" class="chat-conversation" data-conversation="${esc(conversation.id)}" aria-current="${conversation.id === conversationStore.active.id}" title="${esc(title)}"><strong>${esc(title.length > 72 ? `${title.slice(0, 72)}…` : title)}</strong><small>${esc(new Date(conversation.updatedAt).toLocaleDateString('pt-BR', { day: 'numeric', month: 'short', year: 'numeric' }))}</small></button>`;
  }).join('') : '<p class="chat-history-empty">Suas conversas aparecerão aqui quando você enviar a primeira mensagem.</p>';
  if (focusedId) [...$('#chat-conversations').children].find(button => button.dataset.conversation === focusedId)?.focus({ preventScroll: true });
}
function setChatHistoryOpen(open, focus = false) {
  $('#chat-history').hidden = !open;
  $('#chat-history-toggle').setAttribute('aria-expanded', String(open));
  $('#chat-screen').dataset.historyOpen = String(open);
  if (focus) {
    if (open) $('#chat-history-title').focus({ preventScroll: true });
    else $('#chat-history-toggle').focus({ preventScroll: true });
  }
}
function updateChatControls() {
  const busy = pendingReplies.has(conversationStore.active.id);
  document.querySelectorAll('#chat-form input, #chat-form button, #chat-start-form input, #chat-start-form button, [data-prompt]')
    .forEach(control => { control.disabled = busy; });
  $('#chat-form').setAttribute('aria-busy', String(busy));
  $('#chat-screen .quick-prompts').hidden = conversationStore.active.messages.some(message => message.role === 'user');
  $('#chat-delete').disabled = !conversationStore.active.messages.length;
  const itinerary = conversationItinerary(conversationStore.active);
  $('#chat-download').disabled = busy || !itinerary;
  $('#chat-download-hint').textContent = busy ? 'Aguarde a resposta do assistente.'
    : itinerary ? 'Arquivo de texto com o último roteiro pronto.' : 'Disponível quando o roteiro estiver pronto.';
}
function setChatOptionsOpen(open, focus = false) {
  $('#chat-options-panel').hidden = !open;
  $('#chat-options-toggle').setAttribute('aria-expanded', String(open));
  if (focus) $('#chat-options-toggle').focus({ preventScroll: true });
}
function appendMessage(text, user = false) {
  conversationStore.append(conversationStore.active, { role: user ? 'user' : 'assistant', content: text });
  const element = messageElement(text, user); $('#chat-messages').append(element);
  renderConversationHistory(); updateChatControls();
  if (view === 'chat') $('#chat-messages').scrollTop = $('#chat-messages').scrollHeight;
  return element;
}
function initializeConversation(showLatestReply = false) {
  const conversation = conversationStore.active;
  const thread = $('#chat-messages');
  if (conversation.messages.length) {
    thread.replaceChildren(...conversation.messages.map(message => messageElement(message.content, message.role === 'user', message.references, message.observability, message.placeReferences)));
  } else {
    const welcome = messageElement(usesLocalAssistant
      ? 'Me conte que passeio você quer fazer no DF. Para marcar, diga o passeio e a data aqui no chat: eu preparo o roteiro e adiciono à sua agenda, se os horários e o orçamento permitirem. O transporte usa estimativas simuladas.'
      : 'Bora aproveitar o DF? Me diga se você quer natureza, cultura, gastronomia ou um passeio que custe pouco. Vou buscar opções no catálogo, usando seu grupo e seu saldo. O transporte é simulado.');
    const name = state?.profile.name;
    welcome.querySelector('.chat-response p').prepend(name ? `Oi, ${name}! ` : 'Oi! ');
    thread.replaceChildren(welcome);
  }
  if (pendingReplies.has(conversation.id)) thread.append(messageElement('Consultando o catálogo e preparando a resposta no modelo local…'));
  renderConversationHistory(); updateChatControls();
  const latest = thread.lastElementChild;
  thread.scrollTop = showLatestReply && latest && latest.offsetHeight > thread.clientHeight
    ? thread.scrollTop + latest.getBoundingClientRect().top - thread.getBoundingClientRect().top - parseFloat(getComputedStyle(thread).paddingTop)
    : thread.scrollHeight;
}
function openAssistant(message = '') {
  if (compactChat.matches) setChatHistoryOpen(false);
  navigate('chat');
  route();
  if (message) assistantReply(message);
}
async function assistantReply(message) {
  const conversation = conversationStore.active;
  if (pendingReplies.has(conversation.id)) return;
  appendMessage(message, true);
  const userMessage = conversation.messages.at(-1);
  if (catalogStatus === 'loading') return appendMessage('O catálogo ainda está carregando. Envie sua mensagem novamente em instantes para buscar as opções.');
  if (catalogStatus === 'error') return appendMessage('Não consegui carregar o catálogo de passeios. Abra a aba Explorar e use “Tentar novamente” na lista de passeios para tentar carregar as opções.');
  if (usesLocalAssistant) {
    pendingReplies.set(conversation.id, true);
    initializeConversation();
    try {
      let body = buildChatRequest(message, conversationContext(conversation), state, trips, dateKey(calendarDate).slice(0, 7), config);
      let result = await requestAssistant(config.assistantEndpoint, body);
      if (!conversationStore.conversations.includes(conversation)) return;
      // Uma data em outro mês consulta seu saldo e seus conflitos antes de gerar etapas.
      if (result.required_context_month) {
        body = buildChatRequest(message, conversationContext(conversation), state, trips, result.required_context_month, config);
        result = await requestAssistant(config.assistantEndpoint, body);
        if (!conversationStore.conversations.includes(conversation)) return;
        if (result.required_context_month) throw new Error('Não consegui definir o mês do passeio. Informe a data completa e tente novamente.');
      }
      if (result.schedule_requested && result.itinerary.length) {
        try {
          const fresh = await loadPlannedTrips(config, result.itinerary.map(step => step.codigo));
          if (!conversationStore.conversations.includes(conversation)) return;
          // A amostra da tela pode não conter os passeios que o chat encontrou.
          const codes = new Set(result.itinerary.map(step => step.codigo));
          const updatedTrips = [...trips.filter(trip => !codes.has(trip.codigo)), ...fresh];
          const staged = stageAssistantPlan(result, state, updatedTrips);
          state.plan = staged.plan; state.freeDates = staged.freeDates; trips = updatedTrips;
          calendarDate = new Date(`${result.itinerary[0].date.slice(0, 7)}-01T12:00:00`);
          persistPlanning(); renderAll();
          result = { ...result, agenda_saved: true, message: staged.added
            ? `Pronto! Adicionei ${staged.added === 1 ? 'o passeio' : 'os passeios'} à sua agenda. Veja em “Meu mês” ou baixe o roteiro no menu de opções.`
            : 'Esse roteiro já está na sua agenda. Veja em “Meu mês” ou baixe pelo menu de opções.' };
        } catch (error) {
          result = { ...result, message: `Preparei um roteiro, mas não consegui adicioná-lo à agenda: ${error.message}` };
        }
      }
      userMessage.context = true;
      conversationStore.append(conversation, { role: 'assistant', content: formatAssistantResponse({ ...result, cinema_references: [], place_references: [] }),
        context: true, contextContent: formatAssistantResponse(result), references: result.cinema_references,
        placeReferences: result.place_references,
        observability: result.observability,
        itineraryText: result.itinerary.length || result.planner_itinerary ? formatAssistantResponse(result) : undefined });
    } catch (error) {
      conversationStore.append(conversation, { role: 'assistant', content: error.message });
    } finally {
      pendingReplies.delete(conversation.id);
      renderConversationHistory();
      if (conversationStore.active.id === conversation.id) {
        initializeConversation(true);
        if (view === 'chat' && !document.querySelector('dialog[open]') && !$('#chat-history').contains(document.activeElement)) {
          $('#chat-input').focus({ preventScroll: true });
        }
      }
    }
    return;
  }
  const query = message.toLocaleLowerCase('pt-BR'), budget = summarize(state.plan, trips, state.profile, dateKey(calendarDate).slice(0,7));
  const wanted = /natureza|parque|verde|ar livre/.test(query) ? 'natureza' : /arte|cultura|museu|galeria/.test(query) ? 'cultura' : /comida|comer|gastronomia|feira/.test(query) ? 'gastronomia' : /cinema|filme/.test(query) ? 'entretenimento' : null;
  if (/clima|chuva|tempo hoje|aberto|funciona|horário|acessibilidade/.test(query)) {
    appendMessage('O assistente não consulta clima ou condições de visitação em tempo real. Confira as informações e a fonte nos detalhes do passeio. Posso filtrar opções de natureza, cultura e gastronomia; o transporte é simulado.'); return;
  }
  let candidates = trips.filter(t => (!wanted || t.categoria === wanted) && (!state.profile.children || t.adequado_criancas === true)).map(trip => ({trip,cost:estimateTrip(trip,state.profile)})).filter(item => item.cost && item.cost.total <= budget.available).sort((a,b) => a.cost.total-b.cost.total).slice(0,2);
  if (!wanted && !/barato|pouco|gratuit|econom|suger|passeio|rol[eê]|fazer|oi|ol[aá]|ajud|fam[ií]lia/.test(query)) {
    appendMessage('Nesta demonstração, consigo buscar opções por natureza, cultura, gastronomia e menor custo. Tente “quero natureza” ou “quero gastar pouco”. As sugestões usam filtros do catálogo, sem IA conectada.'); return;
  }
  if (!candidates.length) return appendMessage('Não encontrei um passeio com preço disponível que caiba no seu saldo para essa escolha. Tente outra categoria ou ajuste suas preferências. Preço desconhecido não é tratado como gratuito.');
  appendMessage(`Pensando no seu grupo de ${state.profile.participants} ${state.profile.participants === 1 ? 'pessoa' : 'pessoas'} e no saldo de ${money(budget.available)}, estas opções podem combinar:\n\n${candidates.map(({trip,cost}) => `${trip.nome} · ${CATEGORIES[trip.categoria]}\n${money(cost.total)} para o grupo, incluindo ${TRANSPORTS[state.profile.transport].toLowerCase()} ida e volta. ${state.profile.interests.includes(trip.categoria) ? 'Combina com seus interesses. ' : ''}${trip.preco_maximo === 0 ? 'A entrada está cadastrada como gratuita.' : 'Usamos o maior preço de entrada cadastrado.'}`).join('\n\n')}\n\nProcure o nome na aba Explorar e toque em + para escolher dia e período. ${isDemo ? 'Todos os locais e valores são fictícios.' : 'Transporte e distâncias são simulados. Confira preços e condições na fonte do passeio.'}`);
}
function exportPlan() {
  const month = dateKey(calendarDate).slice(0,7), entries = state.plan.filter(item => item.date.startsWith(month)).sort((a,b)=>a.date.localeCompare(b.date));
  if (!entries.length) return;
  const lines = entries.map(item => {
    const { name, region, participants, transport, total, cost } = describePlanItem(item);
    const amounts = cost ? `Entradas: ${money(cost.entry)} | Transporte ida/volta: ${money(cost.transport)} | Total do grupo: ${money(total)}`
      : `Total aprovado para o grupo: ${money(total)}`;
    return [`${formatDate(item.date, { weekday:'long', day:'numeric', month:'long' })} · ${periods[item.period]}`,
      `${name} — ${region}`, `Grupo: ${participants} | Transporte: ${transport}`, amounts,
      ...(item.financial?.steps ?? []).map(step => `${step.horario} · ${step.atividade}`), ''].join('\n');
  });
  const content = [isDemo ? 'BSBora — Meu roteiro de demonstração' : 'BSBora — Meu roteiro',
    calendarDate.toLocaleDateString('pt-BR', { month:'long', year:'numeric' }),
    `Partida do perfil: ${state.profile.origin}`, '', ...lines,
    `Total do mês selecionado: ${money(summarize(entries, trips, state.profile, month).total)}`, '',
    isDemo ? 'DADOS FICTÍCIOS: locais, preços e distâncias são demonstrações. Não confirmam visitação, funcionamento ou acessibilidade.'
      : 'Confira preços e condições nas fontes dos passeios.',
    'Para passeios adicionados pelo catálogo, transporte e distâncias são simulados. A estimativa do catálogo exclui alimentação e extras.'];
  const url = URL.createObjectURL(new Blob([content.join('\n')],{type:'text/plain;charset=utf-8'}));
  const anchor = document.createElement('a'); anchor.href=url; anchor.download=`bsbora-roteiro-${month}.txt`; anchor.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);
  toast('Seu roteiro foi preparado para download.');
}

function bindChatEvents() {
  window.addEventListener('hashchange', () => route({ moveFocus: true }));
  $('.skip-link').addEventListener('click', event => {
    event.preventDefault();
    $('#main').focus();
  });
  setChatHistoryOpen(!compactChat.matches);
  compactChat.addEventListener('change', () => setChatHistoryOpen(!compactChat.matches));
  $('#chat-history-toggle').addEventListener('click', () => setChatHistoryOpen($('#chat-history').hidden, true));
  $('#chat-options-toggle').addEventListener('click', () => setChatOptionsOpen($('#chat-options-panel').hidden));
  document.addEventListener('click', event => {
    if (!$('#chat-options').contains(event.target)) setChatOptionsOpen(false);
  });
  $('#chat-options').addEventListener('focusout', event => {
    if (!$('#chat-options').contains(event.relatedTarget)) setChatOptionsOpen(false);
  });
  $('#chat-delete').addEventListener('click', () => {
    const conversation = conversationStore.active;
    if (!conversation.messages.length) return;
    setChatOptionsOpen(false, true);
    $('#chat-delete-dialog').dataset.conversationId = conversation.id;
    $('#chat-delete-name').textContent = conversationTitle(conversation);
    openDialog('#chat-delete-dialog');
  });
  $('#chat-delete-confirm').addEventListener('click', () => {
    const dialog = $('#chat-delete-dialog');
    if (!conversationStore.remove(dialog.dataset.conversationId)) return;
    dialog.close();
    initializeConversation(); $('#chat-input').value = ''; $('#chat-start-input').value = '';
    if (compactChat.matches) setChatHistoryOpen(false);
    $(pendingReplies.has(conversationStore.active.id) ? '#chat-messages' : '#chat-input').focus({ preventScroll: true });
    toast('Conversa excluída do histórico.');
  });
  $('#chat-download').addEventListener('click', () => {
    const conversation = conversationStore.active, itinerary = conversationItinerary(conversation);
    if (!itinerary || pendingReplies.has(conversation.id)) return;
    const content = ['BSBora — Roteiro da conversa', conversationTitle(conversation), '', itinerary].join('\n');
    const url = URL.createObjectURL(new Blob([content], { type: 'text/plain;charset=utf-8' }));
    const anchor = document.createElement('a'); anchor.href = url; anchor.download = `bsbora-roteiro-chat-${dateKey(new Date())}.txt`;
    anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    setChatOptionsOpen(false, true);
    toast('Seu roteiro foi preparado para download.');
  });
  $('#chat-new').addEventListener('click', () => {
    conversationStore.create(); initializeConversation(); $('#chat-input').value = '';
    if (compactChat.matches) setChatHistoryOpen(false);
    $('#chat-input').focus({ preventScroll: true });
  });
  $('#chat-conversations').addEventListener('click', event => {
    const button = event.target.closest('[data-conversation]');
    if (!button || !conversationStore.select(button.dataset.conversation)) return;
    initializeConversation(); $('#chat-input').value = '';
    if (compactChat.matches) setChatHistoryOpen(false);
    $(pendingReplies.has(conversationStore.active.id) ? '#chat-messages' : '#chat-input').focus({ preventScroll: true });
  });
  $('#chat-screen').addEventListener('keydown', event => {
    if (event.key === 'Escape' && !$('#chat-options-panel').hidden) { setChatOptionsOpen(false, true); event.preventDefault(); return; }
    if (event.key === 'Escape' && !$('#chat-history').hidden) { setChatHistoryOpen(false, true); event.preventDefault(); }
  });
  $('#chat-start-form').addEventListener('submit', event => {
    event.preventDefault();
    const input = $('#chat-start-input'), message = input.value.trim();
    if (message) { openAssistant(message); input.value = ''; }
  });
  $('#chat-form').addEventListener('submit', event => {
    event.preventDefault();
    const input = $('#chat-input'), message = input.value.trim();
    if (message) { assistantReply(message); input.value = ''; input.focus(); }
  });
  document.addEventListener('click', event => {
    const action = event.target.closest('[data-action]');
    if (action?.dataset.action === 'assistant') openAssistant();
    const prompt = event.target.closest('[data-prompt]');
    if (prompt) openAssistant(prompt.dataset.prompt);


      // NOVO: Lógica dos botões de localização no Chat
  const chatGeoBtn = document.getElementById('chat-geolocation');
  const chatStartGeoBtn = document.getElementById('chat-start-geolocation');

  const handleGeoClick = async (btn, inputId) => {
    if (!canUseGeolocation()) {
      toast(geolocationMessage('unavailable'));
      return;
    }
    
    const inputElement = document.getElementById(inputId);
    if (!inputElement) return;

    btn.disabled = true;
    
    try {
      const region = await requestRegion();
      const textToInsert = `[Localização: ${region}] `;
      // Adiciona a localização no início do texto que já está no input
      inputElement.value = textToInsert + inputElement.value;
      inputElement.focus();
      toast(`Localização aproximada adicionada: ${region}`);
    } catch (errorCode) {
      toast(geolocationMessage(errorCode));
    } finally {
      btn.disabled = false;
    }
  };

  if (chatGeoBtn) {
    chatGeoBtn.addEventListener('click', () => handleGeoClick(chatGeoBtn, 'chat-input'));
  }
  if (chatStartGeoBtn) {
    chatStartGeoBtn.addEventListener('click', () => handleGeoClick(chatStartGeoBtn, 'chat-start-input'));
  }
  });
}
function bindEvents() {
  $('#profile-form').addEventListener('submit',saveProfile);
  for (const selector of ['#search','#region-filter','#free-only','#children-only','#environment-filter']) {
    $(selector).addEventListener(['#search', '#region-filter'].includes(selector) ? 'input' : 'change', () => {
      catalogPage = 1; catalogRequest++; clearTimeout(searchTimer);
      if (['#search', '#region-filter'].includes(selector)) searchTimer = setTimeout(() => renderCards(), 250);
      else renderCards();
    });
  }

  // NOVO: Lógica do botão de localização no Perfil
  const profileForm = document.getElementById('profile-form');
  const locationBtn = profileForm.querySelector('[data-action="use-location"]');
  const locationStatus = profileForm.querySelector('[data-location-status]');

  if (locationBtn && canUseGeolocation()) {
    locationBtn.hidden = false;
    locationBtn.addEventListener('click', async () => {
      locationBtn.disabled = true;
      locationStatus.textContent = "Localizando…";
      try {
        const region = await requestRegion();
        profileForm.elements.origin.value = region;
        locationStatus.textContent = `Localização aproximada: ${region}. Você pode alterar.`;
      } catch (errorCode) {
        locationStatus.textContent = geolocationMessage(errorCode);
      } finally {
        locationBtn.disabled = false;
      }
    });
  }

  $('#plan-removal-list').addEventListener('change', updatePlanRemoval);
  $('#plan-removal-select-all').addEventListener('click', () => {
    $('#plan-removal-list').querySelectorAll('input').forEach(input => { input.checked = true; });
    updatePlanRemoval();
  });
  $('#plan-removal-form').addEventListener('submit', event => {
    event.preventDefault();
    const selected = new Set(new FormData(event.currentTarget).getAll('trip').map(index => planRemovalItems[index]));
    if (!selected.size) return;
    $('#plan-removal-dialog').close();
    removePlanItems(item => selected.has(item));
    if ($('[data-action=clear-plan]').disabled) $('#month-title').focus();
  });
  $('#plan-removal-dialog').addEventListener('close', event => {
    if (!event.currentTarget.open) planRemovalItems = [];
  });
  document.querySelectorAll('dialog').forEach(dialog => dialog.addEventListener('click',event=>{ if(event.target === dialog){const rect=dialog.getBoundingClientRect();if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)dialog.close();} }));
  document.addEventListener('click', event => {
    const action = event.target.closest('[data-action]');
    if (action) {
      switch(action.dataset.action) {
        case 'profile': openProfile(); break;
        case 'close': closeDialog(); break;
        case 'reload': location.reload(); break;
        case 'catalog-page': {
          const page = Number(action.dataset.page);
          if (Number.isSafeInteger(page) && page >= 1 && page <= catalogResult.pageCount && page !== catalogPage) {
            catalogPage = page; renderCards(true);
          }
          break;
        }
        case 'retry-catalog': catalogQueryKey = null; renderCards(); break;
        case 'explore': clearFilters(); navigate('explorar'); break;
        case 'month': navigate('meu-mes'); $('.calendar-card').scrollIntoView({block:'center',behavior:'smooth'}); break;
        case 'clear-filters': clearFilters(); break;
        case 'more-filters': { const panel=$('#extra-filters');panel.hidden=!panel.hidden;action.setAttribute('aria-expanded',String(!panel.hidden));break; }
        case 'previous-month': calendarDate = new Date(calendarDate.getFullYear(),calendarDate.getMonth()-1,1);renderCalendar();renderPlan();renderBudget();break;
        case 'next-month': calendarDate = new Date(calendarDate.getFullYear(),calendarDate.getMonth()+1,1);renderCalendar();renderPlan();renderBudget();break;
        case 'auto-plan': autoPlan(); break;
        case 'export': exportPlan(); break;
        case 'clear-plan': openPlanRemoval(); break;
      }
      return;
    }
    const categoryButton = event.target.closest('[data-category]');
    if (categoryButton) { category=categoryButton.dataset.category;catalogPage=1;renderCategories();renderCards();return; }
    const favorite = event.target.closest('[data-favorite]');
    if (favorite) { const code=favorite.dataset.favorite, saved=state.favorites.includes(code);state.favorites=saved?state.favorites.filter(c=>c!==code):[...state.favorites,code];accountData?.save('favorites', state.favorites);if(view==='favoritos')renderCards();else{favorite.setAttribute('aria-pressed',String(!saved));const trip=trips.find(t=>t.codigo===code);favorite.setAttribute('aria-label',`${saved?'Salvar':'Remover'} ${trip.nome} ${saved?'nos':'dos'} favoritos`);}toast(saved?'Passeio removido dos favoritos.':'Passeio adicionado aos favoritos.');return; }
    const detailsButton = event.target.closest('[data-details]');
    if (detailsButton) {
      const trip = trips.find(item => item.codigo === detailsButton.dataset.details);
      if (trip) showTripDetails(trip);
      return;
    }
    const tripButton=event.target.closest('[data-trip]');if(tripButton){openTrip(tripButton.dataset.trip);return;}
    const dateButton=event.target.closest('[data-date]');if(dateButton){toggleDate(dateButton.dataset.date);return;}
    const remove = event.target.closest('[data-remove]');
    if (remove) removePlanItems(item => item.code === remove.dataset.remove
      && item.date === remove.dataset.removeDate && item.period === remove.dataset.removePeriod);
  });
}
async function initialize() {
  const { user, data } = await chooseAccount(isDemo ? 'demo' : 'site');
  accountData = data;
  const initial = accountData ? { version: 1, activeId: accountData.get('activeChat'), conversations: accountData.entries('chat:') } : null;
  conversationStore = createConversationStore(config, {
    initial,
    onChange({ activeId, conversation, removedId }) {
      if (!accountData) return;
      if (conversation) accountData.save(`chat:${conversation.id}`, conversation);
      if (removedId) accountData.save(`chat:${removedId}`, null);
      accountData.save('activeChat', activeId);
    },
  });
  if (accountData) {
    document.dispatchEvent(new CustomEvent('bsbora:preferences', { detail: { theme: accountData.get('theme'), sidebar: accountData.get('sidebar') } }));
    document.addEventListener('bsbora:preference-change', ({ detail }) => accountData.save(detail.key, detail.value));
  } else {
    $('#chat-history-toggle span:last-child').textContent = 'Conversas';
    $('#chat-history-title').textContent = 'Conversas da sessão';
    $('#chat-history-status').textContent = 'Disponíveis enquanto esta página estiver aberta.';
  }
  bindChatEvents();
  route({ moveFocus: true });
  openLinkedTrip();
  await start(user?.initialProfile);
}

initialize();
