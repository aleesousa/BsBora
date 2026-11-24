import config from './config.mjs?v=20261120-planner-catalog';

const photos = { 'WEB-001': 'parque', 'WEB-002': 'galeria', 'WEB-003': 'lago', 'WEB-004': 'comida', 'WEB-005': 'jardim', 'WEB-006': 'cinema' };
export const photoFor = trip => photos[trip.codigo] ?? ({ natureza: 'parque', cultura: 'galeria', gastronomia: 'comida', entretenimento: 'cinema' }[trip.categoria] ?? 'lago');
// Foto real do catálogo (imagem_url) quando houver; senão, a ilustração local da categoria.
export const remotePhoto = trip => {
  const url = typeof trip.imagem_url === 'string' ? trip.imagem_url.trim() : '';
  return config.catalogSource === 'supabase' && /^https:\/\/[^\s"'<>]+$/.test(url) ? url : '';
};
// imagem_credito: "Foto: Autor, Licença, via Wikimedia Commons (https://página-do-arquivo)".
export const photoCredit = trip => {
  if (!remotePhoto(trip)) return null;
  const raw = String(trip.imagem_credito ?? '').trim();
  const match = raw.match(/^(.*\S)\s+\((https:\/\/\S+)\)$/);
  return { text: (match ? match[1] : raw) || 'Foto do local', url: match ? match[2] : '' };
};
