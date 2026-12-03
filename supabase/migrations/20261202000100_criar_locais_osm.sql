-- Tabela dedicada para locais e estabelecimentos permanentes do DF coletados via OpenStreetMap (Overpass API).
-- Mantém gastronomia (bar, cafeteria, pizzaria, fast_food, restaurante, padaria, sorveteria),
-- lojas/comércios, espaços culturais e parques separados de eventos datados (`eventos_brasilia`).
begin;

create table if not exists public.locais_osm (
    id uuid primary key default gen_random_uuid(),
    id_evento text not null unique,
    fonte text not null default 'osm_overpass',
    nome_evento text not null check (btrim(nome_evento) <> ''),
    categoria text,
    categoria_grupo text not null,
    subcategoria text not null,
    cuisine text,
    horario_funcionamento text,
    osm_tag text,
    telefone text,
    regiao_administrativa text not null default 'Plano Piloto',
    endereco text,
    bairro text,
    latitude double precision,
    longitude double precision,
    gratuito boolean not null default false,
    preco_minimo numeric(10, 2),
    imagem_url text,
    url_evento text not null,
    publicado boolean not null default true,
    hash_conteudo text,
    coletado_em timestamptz not null default now()
);

create index if not exists idx_locais_osm_grupo_sub_ra
    on public.locais_osm (categoria_grupo, subcategoria, regiao_administrativa);
create index if not exists idx_locais_osm_publicado
    on public.locais_osm (publicado);

alter table public.locais_osm enable row level security;
revoke all on table public.locais_osm from public, anon, authenticated;
grant usage on schema public to anon, authenticated;
grant select on table public.locais_osm to anon, authenticated;
grant select, insert, update, delete on table public.locais_osm to service_role;

drop policy if exists "Consultar locais osm publicados" on public.locais_osm;
create policy "Consultar locais osm publicados"
on public.locais_osm
for select
to anon, authenticated
using (publicado = true);

commit;
