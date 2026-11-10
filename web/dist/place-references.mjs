import { money } from './model.mjs';

export function validPlaceReference(reference) {
  return reference && ['codigo', 'nome', 'descricao', 'categoria', 'regiao_administrativa', 'fonte_url', 'verificado_em']
    .every(field => typeof reference[field] === 'string')
    && ['endereco', 'horarios', 'regras_preco', 'cinema_nome'].every(field => reference[field] == null || typeof reference[field] === 'string')
    && (reference.preco_maximo_centavos === null || (Number.isSafeInteger(reference.preco_maximo_centavos) && reference.preco_maximo_centavos >= 0));
}

export function placePrice(reference) {
  if (reference.preco_maximo_centavos === null) return 'Preço não informado.';
  return `${reference.cinema_nome ? 'Inteira' : 'Entrada máxima cadastrada'} por pessoa: ${money(reference.preco_maximo_centavos)}`;
}

export function renderPlaceReferences(container, references) {
  if (!references?.length) return;
  const doc = container.ownerDocument;
  const el = (tag, text) => { const node = doc.createElement(tag); node.textContent = text; return node; };
  const section = el('section', '');
  section.className = 'cinema-references';
  section.append(el('h3', 'Locais encontrados'));
  const list = el('ul', '');
  for (const reference of references.slice(0, 3)) {
    const item = el('li', '');
    item.append(el('strong', reference.nome), el('p', reference.descricao),
      el('p', reference.cinema_nome || reference.regiao_administrativa),
      el('p', reference.endereco || 'Endereço não informado.'),
      el('p', reference.horarios || 'Funcionamento não informado.'), el('p', placePrice(reference)));
    if (reference.regras_preco) item.append(el('p', reference.regras_preco));
    let url;
    try { url = new URL(reference.fonte_url); } catch { /* Fonte inválida não vira link. */ }
    if (url && ['http:', 'https:'].includes(url.protocol)) {
      const source = el('a', reference.cinema_nome ? 'Ingresso.com · consultar ingressos' : 'Consultar fonte do local');
      source.href = url.href; source.target = '_blank'; source.rel = 'noopener noreferrer';
      item.append(source);
    }
    list.append(item);
  }
  section.append(list);
  container.append(section);
}
