# Banco inicial do BSBora

**Organização atual (05/11/2026):** a equipe adotou tabelas separadas por fonte e informou que importou somente `dados/scraper/sessoes_brasilia.csv` na tabela `sessoes_cinema`. A tabela remota já possui `publicado` e é a referência para a aplicação. O CSV/JSON locais ainda não têm esse campo; o coletor atual já o inclui nas próximas exportações. O site e a API estão configurados para ler `passeios` e `sessoes_cinema` juntos, sem reimportar arquivos nem alterar o catálogo no banco. A leitura pública de `passeios` confirmou 13 publicados, incluindo Parque da Cidade, Zoológico, Ermida Dom Bosco e outras opções ao ar livre.

`catalogTables` no site e `SUPABASE_CATALOG_TABLES` no backend definem as fontes habilitadas. As tabelas aceitas são `sessoes_cinema`, `passeios` e `passeios_catalogo`; habilitar somente as que existirem e estiverem prontas. Os campos específicos são adaptados no código, sem renomear colunas no banco. A busca de cinema consulta as sessões publicadas por texto e filtros, sem depender das funções vetoriais de passeios. Os registros de validação abaixo descrevem integrações anteriores.

O arquivo [20261103000100_criar_catalogo_passeios.sql](migrations/20261103000100_criar_catalogo_passeios.sql) cria a tabela `public.passeios`, com validações de dados, atualização automática do timestamp e permissões de leitura para o site.

**Estado da validação em 03/11/2026:** a Data API respondeu HTTP 200 para `public.passeios`, com 10 registros publicados. A tabela `passeios_catalogo` respondeu HTTP 404; site e backend permanecem configurados para `passeios`. A adequação infantil dos 10 registros está sem preenchimento: eles podem ser consultados na conversa, mas precisam dessa confirmação para entrar em roteiros com crianças. Nenhuma estrutura ou dado do banco hospedado foi alterado nesta integração.

**Índice validado em 05/11/2026:** a migração de armazenamento foi aplicada e `public.passeios_busca` contém os 10 vetores reais de 768 dimensões de `passeios`, gerados localmente pelo `embeddinggemma:300m`. A sincronização e a leitura posterior confirmaram os documentos, hashes, perfil do modelo e vetores; a repetição reaproveitou os 10 vetores sem regravar registros idênticos. A busca por similaridade ainda será implementada.

O frontend também aceita as tabelas de passeios. `passeios_catalogo` corresponde à [migração do catálogo completo](migrations/20261103000300_criar_passeios_catalogo.sql). Configurar as mesmas fontes na [API do assistente local](../backend/README.md); não há troca automática para outra tabela em caso de falha.

O [guia da Semana 2](../documentos/semana-2/README.md) documenta os campos compartilhados pela planilha e pelo frontend.

## Conexão do site

[web/dist/config.mjs](../web/dist/config.mjs) contém a URL do projeto e a chave **Publishable**, próprias para uso público no navegador. A implementação usa `fetch` e a Data API, sem instalar pacotes. Não colocar senha, chave Secret, `service_role` ou token de administração nesse arquivo. Referência: [chaves de API do Supabase](https://supabase.com/docs/guides/getting-started/api-keys).

1. No projeto Supabase, abrir **SQL Editor → New query** e executar o conteúdo completo da [migração](migrations/20261103000100_criar_catalogo_passeios.sql) uma única vez.
2. Recarregar o site: enquanto não houver registros publicados, aparecerá um catálogo vazio.
3. Preencher e importar o [modelo de catálogo](../dados/catalogo/modelo_passeios.csv) pelo Table Editor; revisar os dados e publicar os registros aprovados com `publicado = true`.
4. Recarregar o site para visualizar os passeios publicados.

Para trocar de projeto, copiar a **Project URL** e a chave **Publishable** do botão **Connect** ou das configurações de API no painel e atualizar `config.mjs`. Como o site é estático e não tem build, um arquivo `.env` não é carregado automaticamente. A chave pública segue as permissões da tabela e a política RLS; ela não permite criar a tabela ou gerenciar o banco. Referências: [Data API](https://supabase.com/docs/guides/api) e [RLS](https://supabase.com/docs/guides/database/postgres/row-level-security).

Para demonstrar o site com dados fictícios, definir `catalogSource: 'demo'` em `config.mjs`. O modo Supabase usa os registros publicados no projeto.

## Contas no deploy

1. Aplique a [migração de dados de conta](migrations/20261210000100_criar_dados_de_conta.sql) no projeto Supabase. A tabela usa RLS para permitir que cada conta acesse apenas seus próprios dados.
2. Em Authentication, habilite o provedor Email, o cadastro de novos usuários e a confirmação de e-mail. Defina a **Site URL** com o endereço HTTPS do BsBora e inclua nas **Redirect URLs** os endereços exatos usados em desenvolvimento ou homologação, como `http://127.0.0.1:8000/`. O modelo de confirmação deve usar o link padrão do Supabase. [URLs de redirecionamento](https://supabase.com/docs/guides/auth/redirect-urls)
3. Configure um remetente SMTP no Supabase para enviar confirmações de cadastro e de troca de e-mail. Em **Authentication**, a opção **Secure email change** exige confirmação nos endereços atual e novo. [Envio de e-mails com SMTP](https://supabase.com/docs/guides/auth/auth-smtp) · [Troca de e-mail no Supabase](https://supabase.com/docs/reference/javascript/auth-updateuser)
4. Sirva o site pela mesma origem da API FastAPI. Configure `SUPABASE_URL` e `SUPABASE_PUBLISHABLE_KEY` no ambiente do backend. A API usa a chave pública e o token da conta para gravar os dados, com cookies `HttpOnly` e `Secure` em produção.

Depois do deploy, crie uma conta de teste com e-mail externo à equipe, confirme o cadastro, envie uma mensagem e edite uma preferência. Entre com a mesma conta em outro navegador para verificar a restauração. Teste uma segunda conta e o acesso como visitante para conferir o isolamento.

### Cadastro para apresentações

No projeto Supabase de demonstração, abra **Authentication → Sign In / Providers** e procure **User Signups**, acima da lista de provedores. Desative **Confirm email** e salve. Mantenha **Allow new users to sign up** e o provedor **Email** habilitados. O BsBora mostra a orientação para usar dados fictícios e entra diretamente na conta após o cadastro. A configuração vale para todos os novos cadastros desse projeto, então use um ambiente de apresentação separado do projeto de produção. [Instruções do Supabase para a opção Confirm email](https://supabase.com/blog/flutter-tutorial-building-a-chat-app)

Teste com um endereço fictício aceito pelo projeto antes da apresentação. O Supabase ainda valida o formato e pode recusar domínios de exemplo. Peça que cada participante use um endereço de teste diferente para poder voltar à própria conta depois. [Erros de autenticação do Supabase](https://supabase.com/docs/guides/auth/debugging/error-codes)

## Primeira aplicação pelo painel

1. Criar um projeto de desenvolvimento no Supabase ou selecionar um projeto novo dedicado ao BSBora.
2. Abrir o **SQL Editor**, copiar o conteúdo completo do arquivo SQL e executar uma vez. Ele cria os objetos dentro de uma transação e não apaga tabelas existentes.
3. Abrir `public.passeios` no **Table Editor** e importar o CSV preenchido a partir do [modelo](../dados/catalogo/modelo_passeios.csv).
4. Conferir a prévia da importação, os valores ausentes e as datas. Manter `publicado` como `false` durante a revisão.
5. Após conferir cada passeio, alterar `publicado` para `true` no painel. A consulta do site passa a enxergá-lo.

O `codigo` é único. Reimportar o mesmo código como uma nova linha gera erro de duplicidade; nesta primeira versão, editar o registro existente pelo painel. A importação com atualização automática pode ser adicionada depois.

## Alternativa com Supabase CLI

Usar esta alternativa se a primeira aplicação pelo painel ainda não foi feita. Com a [CLI instalada](https://supabase.com/docs/guides/local-development/cli/getting-started), executar na raiz do repositório:

```sh
supabase init
supabase login
supabase link --project-ref SEU_PROJECT_REF
supabase db push --dry-run
supabase db push
```

Se o arquivo já foi aplicado manualmente, depois de inicializar e vincular a CLI, registrar essa versão como aplicada antes de usar `db push`:

```sh
supabase migration repair --status applied 20261103000100
```

Fazer o reparo somente após confirmar que o SQL completo foi executado com sucesso. A partir daí, registrar mudanças de estrutura em novas migrações. Referência: [migrações do Supabase](https://supabase.com/docs/guides/deployment/database-migrations).

## Consulta do frontend

O carregamento já está implementado em [catalog.mjs](../web/dist/catalog.mjs). A Data API retorna registros no mesmo formato dos [exemplos fictícios](../dados/exemplos/passeios.ficticios.json). A consulta equivale a:

```js
// Configurar com a URL do projeto e a chave pública Publishable.
// Credenciais secretas e service_role pertencem somente ao servidor.
async function listarPasseios(supabaseUrl, chavePublica) {
  const resposta = await fetch(
    `${supabaseUrl}/rest/v1/passeios?select=*&publicado=eq.true&order=nome.asc`,
    { headers: { apikey: chavePublica } },
  );

  if (!resposta.ok) {
    throw new Error('Não foi possível carregar os passeios.');
  }

  return resposta.json();
}
```

A política de Row Level Security (RLS) deixa visitantes e usuários autenticados consultarem somente linhas com `publicado = true`. Esses papéis não podem inserir, editar, excluir nem publicar passeios. A equipe faz a curadoria pelo painel; um backend futuro poderá usar credenciais de servidor. Referência: [RLS no Supabase](https://supabase.com/docs/guides/database/postgres/row-level-security).

Uma resposta vazia é esperada enquanto nenhum passeio estiver publicado. Filtros por categoria e RA podem ser adicionados na consulta; a API Python/FastAPI prevista no projeto poderá centralizar esse acesso quando for implementada.

## Verificação do banco

A [migração de coordenadas](migrations/20261203000200_adicionar_coordenadas_passeios.sql) adiciona latitude e longitude a `public.passeios` e preenche os registros existentes pelo código do [CSV de locais fixos](../dados/catalogo/locais-fixos/catalogo_locais_fixos.csv). Aplicar o arquivo completo no SQL Editor do projeto do catálogo. Códigos sem um par válido no CSV continuam com as duas coordenadas nulas. A atualização das coordenadas preserva os vetores já armazenados.

Depois de aplicar a migração em um ambiente de desenvolvimento, executar [verificar_catalogo.sql](tests/verificar_catalogo.sql) no SQL Editor. O script cria exemplos temporários, verifica restrições e acesso com os papéis `anon` e `authenticated`, e termina com `rollback` para não manter os exemplos.

Uma execução bem-sucedida termina sem erros. Se ocorrer erro, executar `rollback;` na mesma sessão antes de tentar novamente.

## Armazenamento dos embeddings

A [migração 20261105000100](migrations/20261105000100_criar_indice_passeios.sql) cria `public.passeios_busca`, com documentos, metadados e `extensions.vector(768)`. Ela é independente da migração de sessões de cinema e aceita como origem a tabela de catálogo configurada, `passeios` ou `passeios_catalogo`.

Aplicar essa migração no SQL Editor de um projeto que já tenha a tabela de catálogo. Em seguida, configurar `SUPABASE_SECRET_KEY` somente no ambiente local do backend e executar:

```sh
.venv/bin/python -m backend.index_catalog
```

O [guia de indexação](../backend/README.md#gerar-e-armazenar-vetores--terceiro-passo) descreve geração local, cache, modelo/digest, reindexação e verificação após a gravação. Também é possível executar `--prepare-only` e aplicar `dados/busca/aplicar_indice.sql` no painel; esse arquivo reúne a migração e os vetores reais preparados, sem credenciais.

A tabela de busca e sua função de sincronização só permitem acesso ao papel `service_role`; visitantes e usuários autenticados não têm acesso direto. A sincronização valida os registros contra o catálogo atual e é atômica por tabela de origem. Triggers removem imediatamente os documentos derivados quando um passeio é alterado, despublicado ou excluído. Uma execução seguinte recompõe os documentos publicados. O catálogo original permanece como fonte dos fatos.

Com a API e o Ollama ligados e a chave Secret configurada no backend, a [indexação automática](../backend/README.md#indexação-automática-enquanto-a-api-estiver-ligada) recompõe os passeios publicados ao iniciar e verifica novamente 30 segundos após cada execução. Isso inclui mudanças de `publicado=false` para `true`, sem executar SQL ou o comando manual a cada publicação. Falhas são tentadas novamente; a automação pode ser desativada com `AUTO_INDEX_ENABLED=false`.

A migração de armazenamento não cria a consulta por similaridade nem índices aproximados. A consulta é adicionada separadamente pela migração descrita abaixo. Referência de armazenamento: [pgvector no Supabase](https://supabase.com/docs/guides/database/extensions/pgvector).

O script [verificar_indice.sql](tests/verificar_indice.sql) valida gravação pelo papel de servidor, dimensão, repetição sem regravações, rejeição de duplicatas e metadados obsoletos, atomicidade e invalidação por despublicação. Executar em desenvolvimento após as migrações de `passeios` e do índice. Ele usa vetores fictícios temporários e termina com `rollback`, restaurando o estado anterior.

## Recuperação por similaridade

A [migração 20261105000200](migrations/20261105000200_buscar_passeios.sql) cria `public.buscar_passeios`. Ela aceita o vetor de consulta, tabela de origem, modelo/digest, versões do processamento e da entrada, limite e limiar. Retorna similaridade, documentos e metadados, sem expor os vetores. A função tem `search_path` vazio, tabela de origem limitada à lista permitida e leitura explícita de registros publicados; ela pode ser executada por `anon`, `authenticated` e `service_role`, sem liberar acesso direto à tabela de busca.

A função confere os metadados contra o catálogo atual, filtra pelo perfil completo do índice e ordena por similaridade, com desempate por código. `catalog_empty` indica catálogo sem publicados; `index_not_ready` indica que a cobertura do índice para o perfil solicitado está incompleta ou desatualizada. `ok` com lista vazia indica ausência de correspondência no limiar escolhido. Essas situações não se substituem entre si.

O [guia do backend](../backend/README.md#recuperação-vetorial-e-chat--quarto-passo) descreve a inspeção por CLI e HTTP e o uso no chat. O script [verificar_recuperacao.sql](tests/verificar_recuperacao.sql) verifica consulta pública, isolamento da tabela, dimensão, limiar de perfil, metadados obsoletos e catálogo vazio. Executar em desenvolvimento com `passeios` totalmente indexados; todas as alterações são revertidas no final.

Em 05/11/2026, a migração de busca foi aplicada no projeto remoto e a função foi exercitada com a chave pública do backend. Perguntas sobre a Catedral e o Parque da Cidade recuperaram seus registros com fontes; uma pergunta fora do domínio retornou lista vazia. O chat passou a usar a recuperação vetorial. A avaliação sistemática de qualidade continua pendente.

## Tabela de sessões de cinema (`sessoes_cinema`)

Criada pela migração [20261104000100_criar_sessoes_cinema.sql](migrations/20261104000100_criar_sessoes_cinema.sql) para armazenar a programação completa dos cinemas de Brasília:
- **Alimentação diária:** Atualizada automaticamente todos os dias às 07:23 (horário de Brasília) via GitHub Actions ([`.github/workflows/atualizar_cinemas.yml`](../.github/workflows/atualizar_cinemas.yml)) através do [coletor de cinemas](../dados/scraper/README.md).
- **Segurança (RLS):** Leitura pública liberada (`anon`, `authenticated`) e escrita restrita com chave de serviço (`service_role`).
- **Campos registrados:** Cinema, endereço, filme, gênero, duração, classificação etária, data, dia da semana, horário, sala, tipo de sessão (3D, IMAX, Dublado, Legendado), preço de inteira (com taxa de conveniência) e estimativa de meia-entrada calculada pelo BSBora.

