// Configuração pública do site. Estes valores ficam visíveis no navegador.
// Use somente a chave Publishable; nunca coloque senha ou chave Secret aqui.
export default {
  catalogSource: 'supabase', // 'demo' carrega apenas os exemplos fictícios locais.
  catalogTable: 'passeios', // Ou 'passeios_catalogo', conforme a tabela validada.
  assistantMode: 'local', // 'rules' mantém o assistente anterior por filtros.
  assistantEndpoint: '/api/chat', // Em localhost:4173, o chat usa a API local na porta 8000.
  supabaseUrl: 'https://pbnrtxmsjpddczybeosa.supabase.co',
  supabasePublishableKey: 'sb_publishable_Z8CNOBUJah5mcJ3udWmS-A_yPt7EQ77',
};
