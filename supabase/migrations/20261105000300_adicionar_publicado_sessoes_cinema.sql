-- Adiciona coluna 'publicado' na tabela sessoes_cinema
-- Permite que curadores e administradores aprovem ou ocultem sessões de cinema.
begin;

-- Adiciona a coluna com default true (todas as sessões existentes e novas entram como publicadas)
alter table public.sessoes_cinema
    add column if not exists publicado boolean not null default true;

comment on column public.sessoes_cinema.publicado is
    'Indica se a sessão está aprovada para exibição aos usuários (true) ou oculta (false).';

-- Índice para consultas filtrando por sessões publicadas
create index if not exists idx_sessoes_cinema_publicado on public.sessoes_cinema (publicado);

-- Atualiza a política de RLS para exibir aos usuários apenas sessões com publicado = true
drop policy if exists "Consultar sessoes de cinema" on public.sessoes_cinema;
create policy "Consultar sessoes de cinema"
on public.sessoes_cinema
for select
to anon, authenticated
using (publicado = true);

commit;
