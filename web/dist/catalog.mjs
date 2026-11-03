// Leitura do catálogo pela Data API. Não exige SDK nem etapa de build.
export async function loadCatalog(config, fetcher = fetch) {
  const demo = config.catalogSource === 'demo';
  let url = './catalogo-demo.json';
  let options = { signal: AbortSignal.timeout(12000) };
  let storageKey = 'bsbora.web.prototype.v1';
  const table = config.catalogTable ?? 'passeios';

  if (!demo) {
    if (config.catalogSource !== 'supabase') throw new Error('Escolha demo ou supabase em config.mjs.');
    let project;
    try { project = new URL(config.supabaseUrl); } catch {
      throw new Error('Confira a URL do projeto em config.mjs.');
    }
    if (project.protocol !== 'https:' || project.username || project.password || project.pathname !== '/' || project.search || project.hash) {
      throw new Error('Use a URL HTTPS do projeto, sem caminhos, em config.mjs.');
    }
    if (!/^sb_publishable_[A-Za-z0-9_-]+$/.test(config.supabasePublishableKey ?? '')) {
      throw new Error('Configure a chave pública Publishable em config.mjs. Chaves Secret e service_role não pertencem ao navegador.');
    }
    if (!['passeios', 'passeios_catalogo'].includes(table)) throw new Error('Escolha passeios ou passeios_catalogo em catalogTable.');
    url = `${project.origin}/rest/v1/${table}?select=*&publicado=eq.true&order=nome.asc`;
    options.headers = { apikey: config.supabasePublishableKey };
    storageKey = `bsbora.web.supabase.v1:${project.origin}`;
    if (table !== 'passeios') storageKey += `:${table}`;
  }

  let response;
  try { response = await fetcher(url, options); } catch {
    throw new Error('Não foi possível acessar o catálogo. Confira sua conexão e tente novamente.');
  }
  if (!response.ok) {
    if (!demo && response.status === 404) {
      throw new Error(`O catálogo ainda não está disponível. Confira a tabela ${table} e sua migração no SQL Editor do Supabase; veja supabase/README.md.`);
    }
    if (!demo && [401, 403].includes(response.status)) {
      throw new Error(`O Supabase recusou a consulta. Confira a chave Publishable, as permissões e a política de leitura da tabela ${table}.`);
    }
    throw new Error('Não foi possível carregar o catálogo. Tente novamente.');
  }
  let trips;
  try { trips = await response.json(); } catch {
    throw new Error('O catálogo retornou uma resposta inválida.');
  }
  if (!Array.isArray(trips) || trips.some(trip => !trip || ['codigo', 'nome', 'descricao', 'categoria', 'regiao_administrativa'].some(field => typeof trip[field] !== 'string'))) {
    throw new Error('O catálogo não está no formato esperado. Confira a estrutura da tabela passeios.');
  }
  return { trips: demo ? trips : trips.filter(trip => trip.publicado === true), source: demo ? 'demo' : 'supabase', storageKey };
}
