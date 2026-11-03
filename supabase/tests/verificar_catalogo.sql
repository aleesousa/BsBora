-- Executar no SQL Editor de um projeto de desenvolvimento após a migração.
-- Todos os registros de teste são descartados no final.
begin;

insert into public.passeios (
    codigo, nome, descricao, categoria, regiao_administrativa,
    fonte_url, verificado_em, publicado
) values
    ('TESTE-CATALOGO-PUBLICADO', 'Teste publicado', 'Dado fictício temporário.',
     'cultura', 'Região de teste', 'https://example.org/teste', current_date, true),
    ('TESTE-CATALOGO-RASCUNHO', 'Teste rascunho', 'Dado fictício temporário.',
     'natureza', 'Região de teste', 'https://example.org/teste', current_date, false);

do $$
begin
    -- Um preço negativo deve ser rejeitado.
    begin
        update public.passeios set preco_minimo = -1
        where codigo = 'TESTE-CATALOGO-PUBLICADO';
        raise exception 'Falha: preço negativo aceito.';
    exception when check_violation then
        null;
    end;

    -- Uma faixa invertida também deve ser rejeitada.
    begin
        update public.passeios set preco_minimo = 20, preco_maximo = 10
        where codigo = 'TESTE-CATALOGO-PUBLICADO';
        raise exception 'Falha: faixa de preços invertida aceita.';
    exception when check_violation then
        null;
    end;

    -- Valores desconhecidos devem permanecer NULL, e não virar zero/false.
    if not exists (
        select 1 from public.passeios
        where codigo = 'TESTE-CATALOGO-RASCUNHO'
          and preco_minimo is null and preco_maximo is null
          and adequado_criancas is null
    ) then
        raise exception 'Falha: informações ausentes não foram preservadas.';
    end if;

    -- Novas importações devem começar sem publicação.
    insert into public.passeios (
        codigo, nome, descricao, categoria, regiao_administrativa, fonte_url, verificado_em
    ) values (
        'TESTE-CATALOGO-PADRAO', 'Teste padrão', 'Dado fictício temporário.',
        'outros', 'Região de teste', 'https://example.org/teste', current_date
    );
    if exists (
        select 1 from public.passeios
        where codigo = 'TESTE-CATALOGO-PADRAO' and publicado
    ) then
        raise exception 'Falha: registro novo publicado automaticamente.';
    end if;
end;
$$;

set local role anon;

do $$
begin
    if (select count(*) from public.passeios where codigo like 'TESTE-CATALOGO-%') <> 1 then
        raise exception 'Falha: visitante não vê exatamente o exemplo publicado.';
    end if;

    begin
        update public.passeios set publicado = true where codigo = 'TESTE-CATALOGO-RASCUNHO';
        raise exception 'Falha: visitante tem permissão de escrita.';
    exception when insufficient_privilege then
        null;
    end;

    if has_table_privilege(current_user, 'public.passeios', 'INSERT')
       or has_table_privilege(current_user, 'public.passeios', 'DELETE') then
        raise exception 'Falha: visitante tem permissão de inserir ou excluir.';
    end if;
end;
$$;

reset role;
set local role authenticated;

do $$
begin
    if (select count(*) from public.passeios where codigo like 'TESTE-CATALOGO-%') <> 1 then
        raise exception 'Falha: usuário autenticado não vê exatamente o exemplo publicado.';
    end if;

    begin
        update public.passeios set nome = 'Alteração indevida'
        where codigo = 'TESTE-CATALOGO-PUBLICADO';
        raise exception 'Falha: usuário autenticado tem permissão de escrita.';
    exception when insufficient_privilege then
        null;
    end;

    if has_table_privilege(current_user, 'public.passeios', 'INSERT')
       or has_table_privilege(current_user, 'public.passeios', 'DELETE') then
        raise exception 'Falha: usuário autenticado tem permissão de inserir ou excluir.';
    end if;
end;
$$;

reset role;
rollback;
