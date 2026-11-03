-- Aplicar após a criação de public.passeios.
-- Depois, importar dados/catalogo/imagens_passeios.csv na tabela auxiliar.
begin;

alter table public.passeios
    add column if not exists imagem_url text,
    add column if not exists imagem_credito text;

comment on column public.passeios.imagem_url is
    'URL HTTPS direta da foto do passeio. NULL mantém a imagem ilustrativa no frontend.';
comment on column public.passeios.imagem_credito is
    'Crédito de autoria e licença da foto, quando aplicáveis.';

create table public.importacao_imagens_passeios (
    codigo text primary key references public.passeios(codigo),
    nome text not null check (btrim(nome) <> ''),
    imagem_url text,
    imagem_credito text,
    constraint imagem_importada_url_valida check (
        imagem_url is null or btrim(imagem_url) = ''
        or btrim(imagem_url) ~ '^https://[^[:space:]]+$'
    )
);

comment on table public.importacao_imagens_passeios is
    'Tabela auxiliar de importação de fotos por código. Não exposta aos visitantes do site.';

alter table public.importacao_imagens_passeios enable row level security;
revoke all on table public.importacao_imagens_passeios from public, anon, authenticated;
grant select, insert, update, delete on table public.importacao_imagens_passeios to service_role;

commit;
