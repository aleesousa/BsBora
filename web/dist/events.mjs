import { cinemaToday } from './cinema.mjs';

export const EVENT_CATEGORY = 'eventos';
export const EVENT_TABLE = 'eventos_brasilia';
export const eventCatalogEnabled = config => config.catalogSource === 'supabase' && config.catalogEventTable === EVENT_TABLE;

const displaySchedule = (date, time) => {
  if (!date) return '';
  const day = date.split('-').reverse().join('/');
  return time ? `${day} às ${time.slice(0, 5)}` : day;
};

export function adaptEvent(row) {
  if (!row || typeof row.id_evento !== 'string' || !row.id_evento.trim()
      || typeof row.nome_evento !== 'string' || !row.nome_evento.trim() || typeof row.publicado !== 'boolean') {
    throw new Error('A tabela eventos_brasilia não está no formato esperado. Confira id_evento, nome_evento e publicado.');
  }
  const start = displaySchedule(row.data_inicio, row.hora_inicio);
  const end = row.data_fim === row.data_inicio
    ? row.hora_fim?.slice(0, 5) : displaySchedule(row.data_fim, row.hora_fim);
  const minimum = row.preco_minimo == null || row.preco_minimo === '' ? null : Number(row.preco_minimo);
  const free = row.gratuito === true;

  return {
    codigo: `EVT-${row.id_evento}`, nome: row.nome_evento, categoria: EVENT_CATEGORY,
    descricao: row.categoria || '',
    regiao_administrativa: row.regiao_administrativa || 'Não informada', endereco: row.endereco,
    local_nome: row.local_nome,
    horarios: start ? [start, end].filter(Boolean).join(' até ') : end ? `Até ${end}` : '',
    preco_minimo: free ? 0 : Number.isFinite(minimum) && minimum >= 0 ? minimum : null,
    preco_maximo: free ? 0 : null,
    fonte_url: row.url_evento, imagem_url: row.imagem_url,
    verificado_em: row.coletado_em ? cinemaToday(new Date(row.coletado_em)) : null,
    publicado: row.publicado, origem_tabela: EVENT_TABLE,
  };
}
