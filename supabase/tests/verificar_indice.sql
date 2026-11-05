-- Executar em desenvolvimento, após criar passeios e aplicar a migração do índice.
-- Os vetores unitários abaixo são fictícios. Toda alteração termina em rollback.
begin;

insert into public.passeios (
    codigo, nome, descricao, categoria, regiao_administrativa, fonte_url, verificado_em, publicado
) values (
    'TESTE-INDICE-PUBLICADO', 'Teste d''arte', 'Dado fictício temporário.',
    'cultura', 'Plano Piloto', 'https://example.org/indice', current_date, true
);

create temporary table indice_test_payload as
select coalesce(jsonb_agg(jsonb_build_object(
    'document_id', 'supabase:passeios:' || c.codigo, 'catalog_table', 'passeios', 'codigo', c.codigo,
    'title', c.nome, 'content', c.descricao, 'processing_version', 'teste-v1',
    'content_hash', repeat('a', 64), 'metadata', to_jsonb(c),
    'embedding_model', 'teste-ficticio', 'embedding_model_digest', repeat('b', 64),
    'embedding_input_version', 'teste-v1', 'embedding_input_hash', repeat('c', 64),
    'embedding_dimensions', 768, 'embedding', ('[1,' || repeat('0,', 766) || '0]')::jsonb
) order by c.codigo), '[]'::jsonb) as documents from public.passeios c where c.publicado;
grant select on indice_test_payload to service_role;

set local role service_role;
do $$
declare
    payload jsonb;
    result jsonb;
    rejected boolean;
begin
    select documents into payload from indice_test_payload;
    result := public.sincronizar_passeios_busca('passeios', payload);
    if (result ->> 'stored')::integer <> jsonb_array_length(payload) then
        raise exception 'Falha: quantidade armazenada divergente.';
    end if;
    if exists (select 1 from public.passeios_busca where catalog_table = 'passeios'
               and extensions.vector_dims(embedding) <> 768) then
        raise exception 'Falha: dimensão incorreta.';
    end if;
    result := public.sincronizar_passeios_busca('passeios', payload);
    if (result ->> 'written')::integer <> 0 then
        raise exception 'Falha: segunda execução regravou documentos idênticos.';
    end if;

    rejected := false;
    begin
        perform public.sincronizar_passeios_busca('passeios',
            jsonb_set(payload, '{0,embedding}', '[1,0]'::jsonb));
    exception when others then
        rejected := true;
    end;
    if not rejected then
        raise exception 'Falha: vetor com dimensão incorreta aceito.';
    end if;

    rejected := false;
    begin
        perform public.sincronizar_passeios_busca('passeios', payload || (payload -> 0));
    exception when others then
        rejected := true;
    end;
    if not rejected then
        raise exception 'Falha: código duplicado aceito.';
    end if;

    rejected := false;
    begin
        perform public.sincronizar_passeios_busca('passeios',
            jsonb_set(payload, '{0,metadata,descricao}', '"Descrição obsoleta."'::jsonb));
    exception when others then
        rejected := true;
    end;
    if not rejected then
        raise exception 'Falha: metadados obsoletos aceitos.';
    end if;
    -- As operações rejeitadas não podem deixar gravações parciais.
    result := public.sincronizar_passeios_busca('passeios', payload);
    if (result ->> 'written')::integer <> 0 then
        raise exception 'Falha: sincronização rejeitada deixou alterações parciais.';
    end if;
end;
$$;
reset role;

update public.passeios set publicado = false where codigo = 'TESTE-INDICE-PUBLICADO';
do $$
declare
    payload jsonb;
    rejected boolean := false;
begin
    if exists (select 1 from public.passeios_busca where codigo = 'TESTE-INDICE-PUBLICADO') then
        raise exception 'Falha: despublicação não invalidou o documento.';
    end if;
    select documents into payload from indice_test_payload;
    begin
        perform public.sincronizar_passeios_busca('passeios', payload);
    exception when others then
        rejected := true;
    end;
    if not rejected then
        raise exception 'Falha: catálogo alterado durante indexação foi aceito.';
    end if;
    if has_table_privilege('anon', 'public.passeios_busca', 'SELECT')
       or has_table_privilege('authenticated', 'public.passeios_busca', 'INSERT')
       or has_function_privilege('anon', 'public.sincronizar_passeios_busca(text,jsonb)', 'EXECUTE')
       or has_function_privilege('authenticated', 'public.sincronizar_passeios_busca(text,jsonb)', 'EXECUTE') then
        raise exception 'Falha: acesso público indevido ao índice.';
    end if;
end;
$$;
rollback;
