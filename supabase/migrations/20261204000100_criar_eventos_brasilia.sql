-- Tabela unificada para armazenar eventos culturais, esportivos e de lazer no DF (`eventos_brasilia`).
begin;

create table if not exists public.eventos_brasilia (
    id uuid primary key default gen_random_uuid(),
    id_evento text not null unique,
    fonte text not null default 'sympla',
    nome_evento text not null check (btrim(nome_evento) <> ''),
    categoria text,
    data_inicio date,
    hora_inicio time,
    data_fim date,
    hora_fim time,
    dia_semana text,
    local_nome text not null check (btrim(local_nome) <> ''),
    endereco text,
    bairro text,
    regiao_administrativa text not null default 'Plano Piloto',
    latitude double precision,
    longitude double precision,
    organizador text,
    gratuito boolean not null default false,
    preco_minimo numeric(10, 2),
    imagem_url text,
    url_evento text not null,
    publicado boolean not null default true,
    hash_conteudo text,
    coletado_em timestamptz not null default now()
);

create index if not exists idx_eventos_brasilia_data on public.eventos_brasilia (data_inicio);
create index if not exists idx_eventos_brasilia_ra on public.eventos_brasilia (regiao_administrativa);
create index if not exists idx_eventos_brasilia_categoria on public.eventos_brasilia (categoria);
create index if not exists idx_eventos_brasilia_gratuito on public.eventos_brasilia (gratuito);
create index if not exists idx_eventos_brasilia_fonte on public.eventos_brasilia (fonte);
create index if not exists idx_eventos_brasilia_publicado on public.eventos_brasilia (publicado);

alter table public.eventos_brasilia enable row level security;
revoke all on table public.eventos_brasilia from public, anon, authenticated;
grant usage on schema public to anon, authenticated;
grant select on table public.eventos_brasilia to anon, authenticated;
grant select, insert, update, delete on table public.eventos_brasilia to service_role;

drop policy if exists "Consultar eventos brasilia publicados" on public.eventos_brasilia;
create policy "Consultar eventos brasilia publicados"
on public.eventos_brasilia
for select
to anon, authenticated
using (publicado = true);

commit;

