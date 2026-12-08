-- Fase 2: colunas de validação e índices de performance para `locais_osm`

ALTER TABLE public.locais_osm
  ADD COLUMN IF NOT EXISTS confianca_origem double precision,
  ADD COLUMN IF NOT EXISTS status_validacao text;

CREATE INDEX IF NOT EXISTS idx_locais_osm_busca_filtros
  ON public.locais_osm (publicado, regiao_administrativa, categoria_grupo, subcategoria);

CREATE INDEX IF NOT EXISTS idx_locais_osm_coletado_em
  ON public.locais_osm (coletado_em DESC);
