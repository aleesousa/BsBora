-- Tabela para armazenar sessões de cinema coletadas do ingresso.com
-- Somente cinemas de Brasília. Dados atualizados pelo scraper.
begin;

create table public.sessoes_cinema (
    id uuid primary key default gen_random_uuid(),

    -- Cinema
    cinema_nome text not null check (btrim(cinema_nome) <> ''),
    cinema_endereco text,

    -- Filme
    filme text not null check (btrim(filme) <> ''),
    genero text,                   -- ex: "Comédia, Aventura"
    duracao_min integer,           -- duração em minutos
    classificacao text,            -- ex: "12 anos", "Livre"

    -- Sessão
    data date not null,
    dia_semana text,               -- ex: "quinta-feira"
    horario time not null,
    sala text,
    tipo_sessao text,              -- ex: "3D | Dublado", "IMAX | Legendado"
    preco_inteira numeric(10, 2),        -- valor da inteira com taxa de conveniência
    preco_meia_estimado numeric(10, 2),  -- estimativa de meia-entrada (50%)
    publicado boolean not null default true,

    -- Metadados de coleta
    coletado_em timestamptz not null default now(),

    -- Evita duplicatas: mesmo cinema + filme + data + horário + sala
    constraint sessoes_cinema_unica unique (cinema_nome, filme, data, horario, sala)
);

comment on table public.sessoes_cinema is
    'Sessões de cinema em Brasília, coletadas automaticamente do endpoint de catálogo da Ingresso.com para fins acadêmicos (FIAP Challenge). Dados factuais de mercado; nenhum dado pessoal.';
comment on column public.sessoes_cinema.data is
    'Data da sessão (YYYY-MM-DD).';
comment on column public.sessoes_cinema.horario is
    'Horário de início da sessão (HH:MM).';
comment on column public.sessoes_cinema.tipo_sessao is
    'Tipo de exibição: Normal, 3D, IMAX, Dublado, Legendado, etc.';
comment on column public.sessoes_cinema.preco_inteira is
    'Preço da sessão em R$, conforme retornado pelo endpoint da Ingresso.com (inteira + taxa de conveniência online). Meia-entrada é estimativa do BSBora.';
comment on column public.sessoes_cinema.coletado_em is
    'Momento em que o scraper coletou esta sessão da API.';

-- Índices para consultas frequentes
create index idx_sessoes_cinema_data on public.sessoes_cinema (data);
create index idx_sessoes_cinema_filme on public.sessoes_cinema (filme);
create index idx_sessoes_cinema_nome on public.sessoes_cinema (cinema_nome);

-- RLS: leitura pública, escrita somente pela service_role (scraper)
alter table public.sessoes_cinema enable row level security;
revoke all on table public.sessoes_cinema from public, anon, authenticated;
grant usage on schema public to anon, authenticated;
grant select on table public.sessoes_cinema to anon, authenticated;
grant select, insert, update, delete on table public.sessoes_cinema to service_role;

create policy "Consultar sessoes de cinema"
on public.sessoes_cinema
for select
to anon, authenticated
using (publicado = true);

commit;
