-- Nova tabela independente para importar a planilha completa, com imagens.
-- Pode ser aplicada sem as migrações das tabelas anteriores.
begin;

create table public.passeios_catalogo (
    id uuid primary key default gen_random_uuid(),
    codigo text not null unique check (btrim(codigo) <> ''),
    nome text not null check (btrim(nome) <> ''),
    descricao text not null check (btrim(descricao) <> ''),
    categoria text not null check (
        categoria in ('cultura', 'natureza', 'gastronomia', 'esporte', 'entretenimento', 'outros')
    ),
    regiao_administrativa text not null check (btrim(regiao_administrativa) <> ''),
    endereco text,
    ambiente text check (ambiente in ('ao_ar_livre', 'coberto', 'misto')),
    adequado_criancas boolean,
    acessibilidade text,
    horarios text,
    preco_minimo numeric(10, 2) check (preco_minimo >= 0),
    preco_maximo numeric(10, 2) check (preco_maximo >= 0),
    regras_preco text,
    duracao_estimada_minutos integer check (duracao_estimada_minutos > 0),
    fonte_url text not null check (fonte_url ~ '^https?://[^[:space:]]+$'),
    verificado_em date not null,
    publicado boolean not null default false,
    imagem_url text check (
        imagem_url is null or btrim(imagem_url) = ''
        or imagem_url ~ '^https://[^[:space:]]+$'
    ),
    imagem_credito text,
    criado_em timestamptz not null default now(),
    atualizado_em timestamptz not null default now(),
    constraint passeios_catalogo_faixa_preco_valida check (
        preco_minimo is null or preco_maximo is null or preco_maximo >= preco_minimo
    )
);

comment on table public.passeios_catalogo is
    'Catálogo completo com imagens, importado da planilha Excel da equipe. Registros publicados ficam disponíveis para leitura.';
comment on column public.passeios_catalogo.codigo is
    'Código estável da planilha, preservado do dataset, por exemplo PSS-001.';
comment on column public.passeios_catalogo.imagem_url is
    'URL HTTPS pública e direta da foto do local. NULL ou vazio significa foto ainda não cadastrada.';
comment on column public.passeios_catalogo.imagem_credito is
    'Autor e licença da foto, quando aplicáveis.';
comment on column public.passeios_catalogo.adequado_criancas is
    'TRUE ou FALSE somente quando confirmado; NULL significa informação desconhecida.';
comment on column public.passeios_catalogo.preco_minimo is
    'Menor preço de entrada cadastrado por pessoa. Consultar as condições em regras_preco; NULL significa desconhecido.';
comment on column public.passeios_catalogo.preco_maximo is
    'Maior preço de entrada cadastrado por pessoa, sem transporte, alimentação ou gastos extras.';

create function public.atualizar_timestamp_passeios_catalogo()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    new.atualizado_em := pg_catalog.now();
    return new;
end;
$$;

revoke all on function public.atualizar_timestamp_passeios_catalogo() from public, anon, authenticated;

create trigger atualizar_timestamp_passeios_catalogo
before update on public.passeios_catalogo
for each row execute function public.atualizar_timestamp_passeios_catalogo();

alter table public.passeios_catalogo enable row level security;
revoke all on table public.passeios_catalogo from public, anon, authenticated;
grant usage on schema public to anon, authenticated;
grant select on table public.passeios_catalogo to anon, authenticated;
grant select, insert, update, delete on table public.passeios_catalogo to service_role;

create policy "Consultar catalogo publicado com imagens"
on public.passeios_catalogo
for select
to anon, authenticated
using (publicado = true);

commit;
