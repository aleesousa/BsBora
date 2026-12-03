begin;

alter table public.locais_osm
    add column if not exists falhas_ausencia_consecutivas integer not null default 0;

commit;

