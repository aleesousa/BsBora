import { money } from './model.mjs';

export function renderCinemaReferences(container, references) {
  if (!references?.length) return;
  const doc = container.ownerDocument;
  const el = (tag, text) => { const node = doc.createElement(tag); if (text) node.textContent = text; return node; };
  const section = el('section');
  section.className = 'cinema-references';
  section.append(el('h3', 'Sessões consultadas'));
  const list = el('ul');
  for (const reference of references) {
    const item = el('li');
    item.append(el('strong', reference.nome), el('p', reference.horarios),
      el('p', reference.preco_inteira_centavos === null ? 'Inteira: preço não informado.' : `Inteira por pessoa: ${money(reference.preco_inteira_centavos)}`));
    const details = el('details');
    details.append(el('summary', 'Classificação, endereço e condições'), el('p', reference.descricao),
      el('p', reference.endereco || 'Endereço não informado.'), el('p', reference.regras_preco));
    item.append(details);
    const source = el('a', 'Ingresso.com · consultar ingressos');
    let url;
    try { url = new URL(reference.fonte_url); } catch { /* Fonte inválida não vira link. */ }
    if (url && ['http:', 'https:'].includes(url.protocol)) {
      source.href = url.href; source.target = '_blank'; source.rel = 'noopener noreferrer';
      item.append(source);
    }
    list.append(item);
  }
  section.append(list);
  container.append(section);
}
