-- Executar em desenvolvimento com passeios totalmente indexados; termina em rollback.
begin;
create temporary table retrieval_test_profile as
select catalog_table, embedding::text::jsonb as query, embedding_model, embedding_model_digest,
       processing_version, embedding_input_version
from public.passeios_busca where catalog_table = 'passeios' order by codigo limit 1;
grant select on retrieval_test_profile to anon, authenticated;

set local role anon;
do $$
declare
    profile record;
    result jsonb;
    rejected boolean := false;
begin
    select * into profile from retrieval_test_profile;
    if not found then
        raise exception 'Prepare pelo menos um passeio indexado para executar este teste.';
    end if;
    result := public.buscar_passeios(profile.catalog_table, profile.query,
        profile.embedding_model, profile.embedding_model_digest,
        profile.processing_version, profile.embedding_input_version, 2, -1);
    if result ->> 'status' <> 'ok' or jsonb_array_length(result -> 'matches') not between 1 and 2 then
        raise exception 'Falha: consulta pública não recuperou o índice atual.';
    end if;
    if exists (select 1 from jsonb_array_elements(result -> 'matches') m
               where m ? 'embedding' or (m -> 'metadata' ->> 'publicado') is distinct from 'true') then
        raise exception 'Falha: resultado contém vetor ou documento não publicado.';
    end if;
    if has_table_privilege('anon', 'public.passeios_busca', 'SELECT')
       or has_table_privilege('authenticated', 'public.passeios_busca', 'INSERT') then
        raise exception 'Falha: consulta abriu acesso direto à tabela.';
    end if;
    begin
        perform public.buscar_passeios(profile.catalog_table, '[1,0]',
            profile.embedding_model, profile.embedding_model_digest,
            profile.processing_version, profile.embedding_input_version, 3, 0.5);
    exception when others then
        rejected := true;
    end;
    if not rejected then
        raise exception 'Falha: dimensão incorreta aceita.';
    end if;
    result := public.buscar_passeios(profile.catalog_table, profile.query,
        profile.embedding_model, repeat('f', 64), profile.processing_version,
        profile.embedding_input_version, 3, 0.5);
    if result ->> 'status' <> 'index_not_ready' or jsonb_array_length(result -> 'matches') <> 0 then
        raise exception 'Falha: perfil incompatível não foi distinguido de ausência de correspondência.';
    end if;
end;
$$;
reset role;

-- Mesmo se um vetor persistir com metadados obsoletos, não poderá ser recuperado.
update public.passeios_busca set metadata = jsonb_set(metadata, '{descricao}', '"Descrição desatualizada."')
where document_id = (select min(document_id) from public.passeios_busca where catalog_table = 'passeios');
do $$
declare
    profile record;
    result jsonb;
begin
    select * into profile from retrieval_test_profile;
    result := public.buscar_passeios(profile.catalog_table, profile.query, profile.embedding_model,
        profile.embedding_model_digest, profile.processing_version, profile.embedding_input_version, 3, -1);
    if result ->> 'status' <> 'index_not_ready' or jsonb_array_length(result -> 'matches') <> 0 then
        raise exception 'Falha: documento obsoleto retornado ou índice incompleto ignorado.';
    end if;
end;
$$;

update public.passeios set publicado = false where publicado;
do $$
declare
    profile record;
    result jsonb;
begin
    select * into profile from retrieval_test_profile;
    result := public.buscar_passeios(profile.catalog_table, profile.query, profile.embedding_model,
        profile.embedding_model_digest, profile.processing_version, profile.embedding_input_version, 3, -1);
    if result ->> 'status' <> 'catalog_empty' or jsonb_array_length(result -> 'matches') <> 0 then
        raise exception 'Falha: catálogo vazio foi confundido com ausência de correspondência.';
    end if;
end;
$$;
rollback;
