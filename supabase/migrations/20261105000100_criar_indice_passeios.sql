-- Índice derivado do catálogo. Não modifica os passeios nem libera escrita pública.
begin;

create schema if not exists extensions;
create extension if not exists vector with schema extensions;

create table if not exists public.passeios_busca (
    document_id text primary key,
    catalog_table text not null check (catalog_table in ('passeios', 'passeios_catalogo')),
    codigo text not null check (btrim(codigo) <> ''),
    title text not null check (btrim(title) <> ''),
    content text not null check (btrim(content) <> ''),
    processing_version text not null check (btrim(processing_version) <> ''),
    content_hash text not null check (content_hash ~ '^[0-9a-f]{64}$'),
    metadata jsonb not null check (jsonb_typeof(metadata) = 'object' and metadata @> '{"publicado":true}'),
    embedding_model text not null check (btrim(embedding_model) <> ''),
    embedding_model_digest text not null check (embedding_model_digest ~ '^[0-9a-f]{64}$'),
    embedding_input_version text not null check (btrim(embedding_input_version) <> ''),
    embedding_input_hash text not null check (embedding_input_hash ~ '^[0-9a-f]{64}$'),
    embedding_dimensions integer not null check (embedding_dimensions = 768),
    embedding extensions.vector(768) not null check (extensions.vector_norm(embedding) > 0),
    indexed_at timestamptz not null default now(),
    unique (catalog_table, codigo),
    check (document_id = 'supabase:' || catalog_table || ':' || codigo),
    check ((metadata ->> 'codigo' = codigo) is true)
);

comment on table public.passeios_busca is
    'Documentos e vetores derivados do catálogo. Indexação restrita ao servidor; busca pública será implementada separadamente.';

alter table public.passeios_busca enable row level security;
revoke all on table public.passeios_busca from public, anon, authenticated;
grant select, insert, update, delete on table public.passeios_busca to service_role;
grant usage on schema extensions to service_role;

create or replace function public.sincronizar_passeios_busca(p_catalog_table text, p_documents jsonb)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $$
declare
    expected integer;
    matched integer;
    written integer;
    removed integer;
begin
    if p_catalog_table is null or p_catalog_table not in ('passeios', 'passeios_catalogo')
       or to_regclass('public.' || p_catalog_table) is null then
        raise exception 'Tabela de catálogo inválida ou ausente.';
    end if;
    if p_documents is null or jsonb_typeof(p_documents) <> 'array' then
        raise exception 'Informe a coleção completa de documentos.';
    end if;
    expected := jsonb_array_length(p_documents);
    if exists (select 1 from jsonb_array_elements(p_documents) d
               where (d ->> 'catalog_table') is distinct from p_catalog_table)
       or (select count(distinct d ->> 'codigo') from jsonb_array_elements(p_documents) d) <> expected then
        raise exception 'Documentos de outra tabela, sem código ou duplicados.';
    end if;

    -- Serializa indexações e mantém o catálogo estável somente durante a gravação.
    perform pg_advisory_xact_lock(hashtextextended('bsbora-index:' || p_catalog_table, 0));
    execute format('lock table public.%I in share mode', p_catalog_table);
    execute format('select count(*) from public.%I where publicado', p_catalog_table) into matched;
    if matched <> expected then
        raise exception 'O catálogo mudou ou a coleção está incompleta. Gere novamente os documentos.';
    end if;
    -- Converte preços serializados como strings para os números JSON do PostgreSQL.
    execute format(
        'select count(*) from jsonb_array_elements($1) d
         join public.%I c on c.codigo = d ->> ''codigo'' and c.publicado
         where to_jsonb(c) @> ((d -> ''metadata'') || jsonb_build_object(
             ''preco_minimo'', (d -> ''metadata'' ->> ''preco_minimo'')::numeric,
             ''preco_maximo'', (d -> ''metadata'' ->> ''preco_maximo'')::numeric))',
        p_catalog_table
    ) into matched using p_documents;
    if matched <> expected then
        raise exception 'Metadados divergem do catálogo atual. Gere novamente os documentos e vetores.';
    end if;

    insert into public.passeios_busca as existing (
        document_id, catalog_table, codigo, title, content, processing_version, content_hash, metadata,
        embedding_model, embedding_model_digest, embedding_input_version, embedding_input_hash,
        embedding_dimensions, embedding
    ) select r.document_id, r.catalog_table, r.codigo, r.title, r.content, r.processing_version,
             r.content_hash, r.metadata, r.embedding_model, r.embedding_model_digest,
             r.embedding_input_version, r.embedding_input_hash, r.embedding_dimensions,
             (r.embedding::text)::extensions.vector(768)
      from jsonb_to_recordset(p_documents) as r(
        document_id text, catalog_table text, codigo text, title text, content text,
        processing_version text, content_hash text, metadata jsonb,
        embedding_model text, embedding_model_digest text, embedding_input_version text,
        embedding_input_hash text, embedding_dimensions integer, embedding jsonb
      )
    on conflict (document_id) do update set
        title = excluded.title, content = excluded.content, processing_version = excluded.processing_version,
        content_hash = excluded.content_hash, metadata = excluded.metadata,
        embedding_model = excluded.embedding_model, embedding_model_digest = excluded.embedding_model_digest,
        embedding_input_version = excluded.embedding_input_version, embedding_input_hash = excluded.embedding_input_hash,
        embedding_dimensions = excluded.embedding_dimensions, embedding = excluded.embedding, indexed_at = now()
    where (existing.content_hash, existing.processing_version, existing.embedding_model,
           existing.embedding_model_digest, existing.embedding_input_version, existing.embedding_input_hash,
           existing.embedding::text) is distinct from
          (excluded.content_hash, excluded.processing_version, excluded.embedding_model,
           excluded.embedding_model_digest, excluded.embedding_input_version, excluded.embedding_input_hash,
           excluded.embedding::text);
    get diagnostics written = row_count;

    delete from public.passeios_busca b where b.catalog_table = p_catalog_table
      and not exists (select 1 from jsonb_array_elements(p_documents) d
                      where d ->> 'document_id' = b.document_id);
    get diagnostics removed = row_count;
    return jsonb_build_object('stored', expected, 'written', written, 'removed', removed);
end;
$$;

revoke all on function public.sincronizar_passeios_busca(text, jsonb) from public, anon, authenticated;
grant execute on function public.sincronizar_passeios_busca(text, jsonb) to service_role;

-- Alterações e exclusões invalidam imediatamente o vetor do passeio correspondente.
create or replace function public.invalidar_passeio_busca()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    delete from public.passeios_busca where catalog_table = tg_table_name and codigo = old.codigo;
    return null;
end;
$$;
revoke all on function public.invalidar_passeio_busca() from public, anon, authenticated;

do $$
declare
    catalog text;
begin
    foreach catalog in array array['passeios', 'passeios_catalogo'] loop
        if to_regclass('public.' || catalog) is not null then
            execute format('drop trigger if exists invalidar_passeio_busca on public.%I', catalog);
            execute format('create trigger invalidar_passeio_busca after update or delete on public.%I
                            for each row execute function public.invalidar_passeio_busca()', catalog);
        end if;
    end loop;
end;
$$;

notify pgrst, 'reload schema';
commit;
