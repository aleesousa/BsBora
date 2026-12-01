import config from './config.mjs?v=20261201-eventos';
import { loadTripDetails } from './catalog.mjs?v=20261201-eventos';
import { EVENT_CATEGORY } from './events.mjs';
import { CATEGORIES, formatDate, money } from './model.mjs';
import { photoFor, remotePhoto, photoCredit } from './trip-photo.mjs';

const byId = id => document.getElementById('detail-' + id);
const environments = { ao_ar_livre: 'Ao ar livre', coberto: 'Coberto', misto: 'Misto' };
const price = value => money(Math.round(value * 100));

export function entryPrice(trip) {
  const { preco_minimo: min, preco_maximo: max } = trip;
  if (min === 0 && max === 0) return 'Gratuita';
  if (min != null && max != null) return min === max ? price(min) : `${price(min)} a ${price(max)}`;
  if (min != null) return `A partir de ${price(min)}`;
  if (max != null) return `Até ${price(max)}`;
  return 'A confirmar';
}

function renderPhoto(trip) {
  const image = byId('photo');
  const creditLine = byId('credit');
  image.onerror = null;
  const fallback = `assets/${photoFor(trip)}.jpg`;
  const remote = remotePhoto(trip);
  const showIllustration = () => {
    image.removeAttribute('referrerpolicy');
    image.src = fallback;
    creditLine.textContent = 'Foto ilustrativa';
    creditLine.hidden = false;
  };
  if (!remote) return showIllustration();

  const credit = photoCredit(trip);
  creditLine.textContent = credit.text;
  if (credit.url) {
    const link = document.createElement('a');
    link.href = credit.url;
    link.textContent = 'Licença e autoria';
    creditLine.append(' · ', link);
  }
  creditLine.hidden = false;
  image.onerror = () => { image.onerror = null; showIllustration(); };
  image.referrerPolicy = 'no-referrer';
  image.src = remote;
}

const dialog = byId('dialog');
const originalTitle = document.title;

export function showTripDetails(trip) {
  const event = trip.categoria === EVENT_CATEGORY;
  byId('facts').replaceChildren();
  byId('source').replaceChildren();
  document.title = `${trip.nome} · BSBora`;
  byId('name').textContent = trip.nome;
  byId('category').textContent = event ? 'Evento' : CATEGORIES[trip.categoria] || 'Passeio';
  byId('location').textContent = trip.cinema_nome || trip.regiao_administrativa;
  byId('description').textContent = trip.descricao;
  renderPhoto(trip);

  const facts = event ? [
    ['Local', trip.local_nome], ['Endereço', trip.endereco], ['Data e horário', trip.horarios], ['Entrada', entryPrice(trip)],
  ] : [
    ['Endereço', trip.endereco], ['Horários', trip.horarios],
    ['Entrada por pessoa', entryPrice(trip)], ['Condições de entrada', trip.regras_preco],
    ['Duração estimada', trip.duracao_estimada_minutos && `${trip.duracao_estimada_minutos} min`],
    ['Ambiente', environments[trip.ambiente]], ['Acessibilidade', trip.acessibilidade],
    ['Adequado para crianças', trip.adequado_criancas == null ? null : (trip.adequado_criancas ? 'Sim' : 'Não')],
  ];
  for (const [label, value] of facts) {
    const term = document.createElement('dt');
    const detail = document.createElement('dd');
    term.textContent = label;
    detail.textContent = value || 'A confirmar';
    const group = document.createElement('div');
    group.append(term, detail);
    byId('facts').append(group);
  }

  const source = byId('source');
  if (config.catalogSource === 'demo') {
    source.textContent = 'Passeio fictício do catálogo de demonstração do BSBora.';
  } else {
    if (/^https?:\/\/[^\s]+$/.test(trip.fonte_url || '')) {
      const link = document.createElement('a');
      link.href = trip.fonte_url;
      link.textContent = event ? 'Consultar programação e ingressos' : 'Consultar fonte do passeio';
      source.append(link);
    }
    if (trip.verificado_em) {
      const date = formatDate(trip.verificado_em, { day: 'numeric', month: 'long', year: 'numeric' });
      source.append(`${source.hasChildNodes() ? ' · ' : ''}${event ? 'Coletado' : 'Verificado'} em ${date}`);
    }
  }
  byId('feedback').hidden = true;
  byId('sheet').hidden = false;
  dialog.setAttribute('aria-labelledby', 'detail-name');
  if (!dialog.open) dialog.showModal();
  dialog.querySelector('.detail-scroll').scrollTop = 0;
}

export async function openLinkedTrip() {
  const code = new URLSearchParams(location.search).get('codigo');
  if (!code) return;
  byId('sheet').hidden = true;
  byId('feedback').hidden = false;
  byId('retry').hidden = true;
  byId('status').textContent = 'Carregando passeio…';
  dialog.removeAttribute('aria-labelledby');
  if (!dialog.open) dialog.showModal();
  try {
    const trip = await loadTripDetails(config, code);
    if (!dialog.open || !new URLSearchParams(location.search).has('codigo')) return;
    if (trip) showTripDetails(trip);
    else byId('status').textContent = 'Passeio não encontrado no catálogo.';
  } catch {
    byId('status').textContent = 'Não foi possível carregar este passeio.';
    byId('retry').hidden = false;
  }
}

byId('retry').addEventListener('click', openLinkedTrip);
dialog.addEventListener('close', () => {
  document.title = originalTitle;
  const url = new URL(location.href);
  if (!url.searchParams.has('codigo')) return;
  url.searchParams.delete('codigo');
  history.replaceState(history.state, '', url);
});
