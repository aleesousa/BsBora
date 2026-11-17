-- Tabela para armazenar eventos culturais e de entretenimento coletados da Sympla
-- Foco no Distrito Federal (37 Regiões Administrativas).
begin;

create table if not exists public.eventos_sympla (
    id uuid primary key default gen_random_uuid(),

    -- Identificador único de integração (SMP-<id_sympla>)
    id_evento text not null unique,
    fonte text not null default 'sympla',

    -- Dados do Evento
    nome_evento text not null check (btrim(nome_evento) <> ''),
    categoria text,
    data_inicio date,
    hora_inicio time,
    data_fim date,
    hora_fim time,
    dia_semana text,

    -- Localização e Georreferenciamento (37 RAs)
    local_nome text not null check (btrim(local_nome) <> ''),
    endereco text,
    bairro text,
    regiao_administrativa text not null default 'Plano Piloto',
    latitude double precision,
    longitude double precision,

    -- Informações Comerciais e Organizador
    organizador text,
    gratuito boolean not null default false,
    preco_minimo numeric(10, 2),
    imagem_url text,
    url_evento text not null,

    -- Metadados de Controle e Integridade (CDC)
    publicado boolean not null default true,
    hash_conteudo text,
    coletado_em timestamptz not null default now()
);

comment on table public.eventos_sympla is
    'Eventos culturais, shows, gastronomia e lazer em Brasília coletados eticamente da Sympla para o projeto BSBora.';
comment on column public.eventos_sympla.id_evento is
    'Identificador canônico único com prefixo da fonte, ex: SMP-3658237.';
comment on column public.eventos_sympla.regiao_administrativa is
    'Região Administrativa oficial do DF dentre as 37 RAs mapeadas.';
comment on column public.eventos_sympla.hash_conteudo is
    'Fingerprint SHA-256 para controle de alteração e idempotência.';

-- Índices otimizados para busca do Agente de Eventos e Roteirização
create index if not exists idx_eventos_sympla_data on public.eventos_sympla (data_inicio);
create index if not exists idx_eventos_sympla_ra on public.eventos_sympla (regiao_administrativa);
create index if not exists idx_eventos_sympla_categoria on public.eventos_sympla (categoria);
create index if not exists idx_eventos_sympla_gratuito on public.eventos_sympla (gratuito);

-- Row Level Security (RLS)
alter table public.eventos_sympla enable row level security;
revoke all on table public.eventos_sympla from public, anon, authenticated;
grant usage on schema public to anon, authenticated;
grant select on table public.eventos_sympla to anon, authenticated;
grant select, insert, update, delete on table public.eventos_sympla to service_role;

-- Política de leitura: usuários públicos/anônimos leem apenas eventos marcados como publicados
drop policy if exists "Consultar eventos sympla publicados" on public.eventos_sympla;
create policy "Consultar eventos sympla publicados"
on public.eventos_sympla
for select
to anon, authenticated
using (publicado = true);

commit;
