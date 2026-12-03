import test from 'node:test';
import assert from 'node:assert/strict';
import { formatAssistantResponse } from '../dist/assistant.mjs';
import { renderChatResponse } from '../dist/chat-response.mjs';

function render(text) {
  const document = { createElement: tag => ({
    localName: tag, ownerDocument: document, children: [],
    append(...nodes) { this.children.push(...nodes); },
    appendChild(node) { this.append(node); return node; },
  }) };
  const root = document.createElement('div');
  renderChatResponse(root, text);
  const descendants = node => typeof node === 'string' ? [] : [node, ...node.children.flatMap(descendants)];
  return descendants(root);
}

const textOf = node => typeof node === 'string' ? node : node.textContent ?? node.children.map(textOf).join('');

test('organiza a etapa do catálogo e exibe uma fonte curta e clicável', () => {
  const url = 'https://www.turismo.df.gov.br/documentos/guia';
  const nodes = render(formatAssistantResponse({
    message: 'Encontrei um passeio.', agenda_saved: true, warnings: [], total_entradas_centavos: 0,
    itinerary: [{
      date: '2026-12-05', period: 'tarde', nome: "Parque Olhos d'Água", regiao_administrativa: 'Plano Piloto',
      motivo: 'Visitar o parque.', endereco: 'SQN 413 a 415', horarios: 'Todos os dias, 6h às 20h',
      duracao_estimada_minutos: 75, entrada_grupo_centavos: 0, fonte_url: url, verificado_em: '2026-11-03',
    }],
  }));
  const trip = nodes.find(node => node.localName === 'section');
  assert.equal(textOf(trip.children[0]), '5 de dezembro de 2026 · Tarde');
  assert.equal(textOf(trip.children[1]), "Parque Olhos d'Água — Plano Piloto");
  assert.deepEqual(nodes.filter(node => node.localName === 'dt').map(textOf),
    ['Endereço', 'Funcionamento cadastrado', 'Duração estimada', 'Entradas para o grupo']);
  const [source] = nodes.filter(node => node.localName === 'a');
  assert.equal(source.href, url);
  assert.equal(textOf(source), 'Consultar fonte');
  assert.equal(source.target, '_blank');
  assert.match(textOf(trip), /Registro: 3 de novembro de 2026/);
});

test('renderiza datas, quebras e URLs escapadas de conversas antigas', () => {
  const nodes = render([
    '1\\. 5 de dezembro de 2026 · Tarde\\',
    "Parque Olhos d'Água — Plano Piloto\\",
    'Fonte: https\\://www\\.turismo.df.gov.br/guia · Registro: 3 de novembro de 2026"',
  ].join('\n'));
  assert.equal(textOf(nodes.find(node => node.localName === 'h3')), "Parque Olhos d'Água — Plano Piloto");
  assert.equal(nodes.find(node => node.localName === 'a').href, 'https://www.turismo.df.gov.br/guia');
  assert.doesNotMatch(textOf(nodes[0]), /\\|2026"/);
});

test('formata listas e ênfase e restringe links a endereços web', () => {
  const nodes = render('### Passeios\n- **Parque**\n- Fonte: [Mapa](https://example.org/Parque_(DF)).\n'
    + '- [Endereço inválido](javascript:alert(1))\n- <img src=x>\n\nVeja https://example.org/guia.');
  assert.equal(textOf(nodes.find(node => node.localName === 'h3')), 'Passeios');
  assert.equal(textOf(nodes.find(node => node.localName === 'strong')), 'Parque');
  assert.equal(nodes.filter(node => node.localName === 'li').length, 4);
  assert.deepEqual(nodes.filter(node => node.localName === 'a').map(node => [textOf(node), node.href]), [
    ['Mapa', 'https://example.org/Parque_(DF)'], ['https://example.org/guia', 'https://example.org/guia'],
  ]);
  assert.equal(nodes.some(node => node.localName === 'img'), false);
});
