-- Primeira versão do catálogo. Aplicar uma vez em um projeto Supabase novo.
-- A planilha contém os campos de negócio; o banco gera id e timestamps.
begin;

create table public.passeios (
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
    criado_em timestamptz not null default now(),
    atualizado_em timestamptz not null default now(),
    constraint faixa_preco_valida check (
        preco_minimo is null or preco_maximo is null or preco_maximo >= preco_minimo
    )
);

comment on table public.passeios is
    'Catálogo curado do BSBora. Somente registros revisados e publicados são visíveis ao site.';
comment on column public.passeios.codigo is
    'Código estável da planilha, por exemplo BSB-001. Reutilizar ao atualizar o mesmo passeio.';
comment on column public.passeios.preco_minimo is
    'Menor preço de entrada confirmado por pessoa, sujeito às regras de preço. NULL significa desconhecido.';
comment on column public.passeios.preco_maximo is
    'Maior preço de entrada confirmado por pessoa. Não inclui transporte, alimentação ou outros gastos.';
comment on column public.passeios.regras_preco is
    'Condições de preço e gratuidade por dia, público ou modalidade de ingresso.';
comment on column public.passeios.horarios is
    'Descrição dos horários confirmados. Este texto ainda não permite validar automaticamente a agenda.';
comment on column public.passeios.adequado_criancas is
    'TRUE ou FALSE somente com evidência; NULL significa informação não confirmada.';

create function public.atualizar_timestamp_passeio()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    new.atualizado_em := pg_catalog.now();
    return new;
end;
$$;

revoke all on function public.atualizar_timestamp_passeio() from public, anon, authenticated;

create trigger atualizar_timestamp_passeio
before update on public.passeios
for each row execute function public.atualizar_timestamp_passeio();

alter table public.passeios enable row level security;

-- O navegador consulta o catálogo. A equipe faz a curadoria pelo painel.
-- Revogar também privilégios herdados dos padrões do projeto Supabase.
revoke all on table public.passeios from public, anon, authenticated;
grant usage on schema public to anon, authenticated;
grant select on table public.passeios to anon, authenticated;
grant select, insert, update, delete on table public.passeios to service_role;

create policy "Consultar passeios publicados"
on public.passeios
for select
to anon, authenticated
using (publicado = true);

commit;
