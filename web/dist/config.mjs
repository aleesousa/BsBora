// Configuração pública do site. Estes valores ficam visíveis no navegador.
// Use somente a chave Publishable; nunca coloque senha ou chave Secret aqui.
import { eventCatalogEnabled } from './events.mjs';

export function catalogSelection(config) {
  const table = config.catalogTable ?? 'passeios';
  const tables = config.catalogTables ?? [table];
  const chatTables = eventCatalogEnabled(config) ? [...new Set([...tables, config.catalogEventTable])] : config.catalogTables;
  return {
    catalog_source: config.catalogSource,
    catalog_table: table,
    ...(chatTables ? { catalog_tables: chatTables } : {}),
  };
}

export default {
  catalogSource: 'supabase', // 'demo' carrega apenas os exemplos fictícios locais.
  catalogTable: 'passeios', // Fonte principal; preserva compatibilidade com o chat.
  catalogTables: ['passeios', 'sessoes_cinema'], // Passeios e programação de cinema publicados no Supabase.
  catalogEventTable: 'eventos_brasilia', // Fonte do filtro Eventos em Principais Passeios.
  assistantMode: 'local', // 'rules' mantém o assistente anterior por filtros.
  assistantEndpoint: '/api/chat', // Em localhost:4173, o chat usa a API local na porta 8000.
  plannerEndpoint: '/api/agents/planner', // Planejar com custos: sugestões, seleção e roteiro.
  supabaseUrl: 'https://pbnrtxmsjpddczybeosa.supabase.co',
  supabasePublishableKey: 'sb_publishable_Z8CNOBUJah5mcJ3udWmS-A_yPt7EQ77',
};
