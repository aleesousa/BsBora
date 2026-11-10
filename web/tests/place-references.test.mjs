import test from 'node:test';
import assert from 'node:assert/strict';
import { requestAssistant, formatAssistantResponse } from '../dist/assistant.mjs';
import { createConversationStore } from '../dist/conversations.mjs';
import { renderPlaceReferences } from '../dist/place-references.mjs';

const place = {
  codigo: 'MUSEU-1', nome: 'Museu de arte', descricao: 'Exposições de arte brasileira.', categoria: 'cultura',
  regiao_administrativa: 'Plano Piloto', endereco: null, horarios: null, preco_maximo_centavos: null,
  regras_preco: null, fonte_url: 'https://example.org/museu', verificado_em: '2026-11-10', cinema_nome: null,
};
const result = { message: 'Encontrei locais culturais parecidos.', itinerary: [], warnings: [],
  catalog_source: 'supabase', total_entradas_centavos: 0, place_references: [place] };

test('aceita e formata locais de qualquer categoria com fonte e campos desconhecidos', async () => {
  const response = await requestAssistant('/api/chat', { catalog_source: 'supabase' }, async () => Response.json(result));
  const text = formatAssistantResponse(response);
  for (const expected of ['Locais encontrados', place.nome, place.descricao, place.fonte_url,
    'Preço não informado.', 'Funcionamento não informado.', 'Endereço não informado.']) assert.ok(text.includes(expected));
  assert.doesNotMatch(text, /Sessões consultadas|Ingresso.com|null/);
});

test('rejeita mais de três locais, valores inválidos e referências incompletas', async () => {
  for (const references of [Array(4).fill(place), [null], [{ ...place, preco_maximo_centavos: -1 }],
    [{ ...place, preco_maximo_centavos: 1.5 }], [{ ...place, nome: null }], [{ ...place, horarios: {} }]]) {
    await assert.rejects(requestAssistant('/api/chat', { catalog_source: 'supabase' }, async () => Response.json({
      ...result, place_references: references,
    })), /inválida/);
  }
});

test('cinema com referências legadas não duplica os locais no histórico textual', () => {
  const text = formatAssistantResponse({ ...result, cinema_references: [{ nome: 'Duplicado' }] });
  assert.doesNotMatch(text, /Sessões consultadas|Duplicado/);
});

test('restaura locais estruturados no histórico sem perder campos desconhecidos', () => {
  const values = new Map(), storage = { getItem: key => values.get(key), setItem: (key, value) => values.set(key, value) };
  const config = { catalogSource: 'demo', assistantMode: 'local' };
  const store = createConversationStore(config, { storage });
  store.append(store.active, { role: 'assistant', content: result.message, placeReferences: [place] });
  assert.deepEqual(createConversationStore(config, { storage }).active.messages[0].placeReferences, [place]);
});

// DOM mínimo para conferir o conteúdo produzido e a segurança dos links sem dependências.
function container() {
  const doc = { createElement: tag => ({ tag, textContent: '', children: [], ownerDocument: doc,
    append(...nodes) { this.children.push(...nodes); } }) };
  return doc.createElement('div');
}
const descendants = node => [node, ...node.children.flatMap(descendants)];

test('renderiza até três locais e mantém textos do catálogo como texto', () => {
  const root = container();
  renderPlaceReferences(root, Array.from({ length: 4 }, (_, i) => ({ ...place, nome: `<script>Local ${i}</script>` })));
  const nodes = descendants(root);
  assert.equal(nodes.filter(node => node.tag === 'li').length, 3);
  assert.equal(nodes.find(node => node.tag === 'h3').textContent, 'Locais encontrados');
  assert.equal(nodes.find(node => node.tag === 'strong').textContent, '<script>Local 0</script>');
  assert.equal(nodes.find(node => node.tag === 'a').href, place.fonte_url);
  assert.equal(nodes.some(node => node.tag === 'script'), false);
});

test('não cria links executáveis nas fontes de locais', () => {
  const root = container();
  renderPlaceReferences(root, [{ ...place, fonte_url: 'javascript:alert(1)' }]);
  assert.equal(descendants(root).some(node => node.tag === 'a'), false);
});
