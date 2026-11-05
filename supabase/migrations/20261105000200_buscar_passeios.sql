-- Busca por cosseno com leitura pública limitada a documentos atuais e publicados.
begin;

create or replace function public.buscar_passeios(
    p_catalog_table text, p_query_embedding jsonb, p_model text, p_model_digest text,
    p_processing_version text, p_input_version text,
    p_match_count integer default 3, p_min_similarity double precision default 0.5
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    query_vector extensions.vector(768);
    result jsonb;
begin
    if p_catalog_table is null or p_catalog_table not in ('passeios', 'passeios_catalogo')
       or to_regclass('public.' || p_catalog_table) is null then
        raise exception 'Tabela de catálogo inválida ou ausente.';
    end if;
    if p_query_embedding is null or jsonb_typeof(p_query_embedding) <> 'array'
       or jsonb_array_length(p_query_embedding) <> 768 then
        raise exception 'A consulta exige um vetor com 768 dimensões.';
    end if;
    query_vector := (p_query_embedding::text)::extensions.vector(768);
    if extensions.vector_norm(query_vector) = 0 then
        raise exception 'Vetor de consulta nulo.';
    end if;
    if p_match_count is null or p_match_count not between 1 and 10
       or p_min_similarity is null or p_min_similarity not between -1 and 1
       or p_model is null or btrim(p_model) = ''
       or p_model_digest is null or p_model_digest !~ '^[0-9a-f]{64}$'
       or p_processing_version is null or btrim(p_processing_version) = ''
       or p_input_version is null or btrim(p_input_version) = '' then
        raise exception 'Parâmetros de busca inválidos.';
    end if;

    -- Uma única instrução usa o mesmo snapshot para contagens, publicação e resultados.
    execute format($query$
        with catalog as (
            select c.codigo, to_jsonb(c) as data from public.%I c where c.publicado
        ), valid as (
            select b.* from public.passeios_busca b join catalog c on c.codigo = b.codigo
            where b.catalog_table = $2 and b.embedding_model = $3 and b.embedding_model_digest = $4
              and b.processing_version = $5 and b.embedding_input_version = $6
              and b.embedding_dimensions = 768
              and c.data @> (b.metadata || jsonb_build_object(
                  'preco_minimo', (b.metadata ->> 'preco_minimo')::numeric,
                  'preco_maximo', (b.metadata ->> 'preco_maximo')::numeric))
        ), counts as (
            select (select count(*) from catalog) as published_count,
                   (select count(*) from valid) as indexed_count
        ), scored as (
            select v.*, greatest(-1.0, least(1.0,
                1.0 - (v.embedding operator(extensions.<=>) $1))) as similarity
            from valid v
        ), matches as (
            select s.* from scored s, counts n
            where n.published_count = n.indexed_count and s.similarity >= $8
            order by s.similarity desc, s.codigo asc limit $7
        )
        select jsonb_build_object(
            'status', case when n.published_count = 0 then 'catalog_empty'
                           when n.published_count <> n.indexed_count then 'index_not_ready' else 'ok' end,
            'published_count', n.published_count, 'indexed_count', n.indexed_count,
            'matches', coalesce((select jsonb_agg(to_jsonb(m) - 'embedding' - 'indexed_at'
                order by m.similarity desc, m.codigo asc) from matches m), '[]'::jsonb)
        ) from counts n
    $query$, p_catalog_table) into result using query_vector, p_catalog_table, p_model,
        p_model_digest, p_processing_version, p_input_version, p_match_count, p_min_similarity;
    return result;
end;
$$;

revoke all on function public.buscar_passeios(text, jsonb, text, text, text, text, integer, double precision)
    from public, anon, authenticated;
grant execute on function public.buscar_passeios(text, jsonb, text, text, text, text, integer, double precision)
    to anon, authenticated, service_role;

-- A tabela e a função de sincronização continuam restritas ao servidor.
notify pgrst, 'reload schema';
commit;