// Configuração pública do site. Estes valores ficam visíveis no navegador.
// Use somente a chave Publishable; nunca coloque senha ou chave Secret aqui.
export function catalogSelection(config) {
  return {
    catalog_source: config.catalogSource,
    catalog_table: config.catalogTable ?? 'passeios',
    ...(config.catalogTables ? { catalog_tables: config.catalogTables } : {}),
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
