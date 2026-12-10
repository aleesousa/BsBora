begin;

create table public.bsbora_account_data (
    user_id uuid not null references auth.users(id) on delete cascade,
    scope text not null check (scope ~ '^[a-z0-9_,:-]{1,180}$'),
    key text not null check (key ~ '^(planning|favorites|theme|sidebar|activeChat|chat:[a-z0-9-]{1,80})$'),
    revision uuid not null,
    value jsonb not null,
    primary key (user_id, scope, key)
);

alter table public.bsbora_account_data enable row level security;
revoke all on public.bsbora_account_data from public, anon, authenticated;
grant select, insert, update, delete on public.bsbora_account_data to authenticated;

create policy "Ler os próprios dados" on public.bsbora_account_data for select to authenticated
    using (user_id = (select auth.uid()));
create policy "Criar os próprios dados" on public.bsbora_account_data for insert to authenticated
    with check (user_id = (select auth.uid()));
create policy "Alterar os próprios dados" on public.bsbora_account_data for update to authenticated
    using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "Excluir os próprios dados" on public.bsbora_account_data for delete to authenticated
    using (user_id = (select auth.uid()));

commit;
