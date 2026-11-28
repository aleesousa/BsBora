# Como rodar o BSBora localmente

Escolha o passo a passo do seu computador:

| Seu sistema | Guia |
| --- | --- |
| Mac (macOS) | [Instalar e executar no Mac](COMO_RODAR_MAC.md) |
| Windows | [Instalar e executar no Windows](COMO_RODAR_WINDOWS.md) |

Cada guia mostra como instalar as ferramentas, abrir o terminal, baixar o projeto, iniciar o site e abrir novamente nas próximas vezes. **Comece pelo guia do seu sistema.** Volte a esta página quando chegar à escolha do catálogo ou precisar das opções complementares.

- [Configurar o catálogo](#configurar-o-catálogo)
- [Conferir se tudo funciona](#conferir-se-tudo-funciona)
- [Acessar de outros aparelhos](#acesso-de-outras-pessoas-na-mesma-rede)
- [Abrir somente as telas](#alternativa-abrir-somente-as-telas-sem-ia-e-sem-banco)
- [Executar os testes](#executar-os-testes-opcional)
- [Resolver problemas comuns](#resolver-problemas-comuns)

O site e a API usam a porta `8000`; o Ollama usa a porta `11434`. O frontend usa HTML, CSS e JavaScript diretamente: não precisa de `npm install` nem de build. Tenha internet para instalar dependências, baixar modelos e, se escolher o catálogo real, consultar o Supabase. O desempenho da IA depende da memória e dos recursos do computador.

## Configurar o catálogo

No passo 4 do guia do seu sistema, escolha **uma** das opções abaixo. Para experimentar sem acesso ao banco, use a **Opção B — Demonstração**. Para acessar os dados da equipe, use a **Opção A — Catálogo real**.

Você precisa editar dois arquivos: `backend/.env` configura a API e `web/dist/config.mjs` configura o site. **Altere as linhas indicadas, preserve as demais e salve os dois arquivos.** No `config.mjs`, mantenha o bloco `export default { ... };` e as vírgulas entre as propriedades. Não cole os trechos abaixo no terminal.

### Opção A — Catálogo real no Supabase

Em `backend/.env`, altere as linhas correspondentes (substitua os valores de exemplo pela URL e pela chave pública do seu projeto):

```dotenv
CATALOG_SOURCE=supabase
SUPABASE_URL=https://SEU_PROJETO.supabase.co
SUPABASE_PUBLISHABLE_KEY=sb_publishable_SUBSTITUIR
SUPABASE_CATALOG_TABLE=passeios
SUPABASE_CATALOG_TABLES=passeios,sessoes_cinema
AUTO_INDEX_ENABLED=false
```

Se usar o projeto da equipe, copie a URL e a chave pública de `web/dist/config.mjs`, confirmando com a equipe que o catálogo está disponível. Para um projeto próprio, obtenha esses valores no painel do Supabase e atualize também o site.

Em `web/dist/config.mjs`, mantenha as demais propriedades e configure:

```js
catalogSource: 'supabase',
catalogTable: 'passeios',
catalogTables: ['passeios', 'sessoes_cinema'],
assistantMode: 'local',
assistantEndpoint: '/api/chat',
supabaseUrl: 'https://SEU_PROJETO.supabase.co',
supabasePublishableKey: 'sb_publishable_SUBSTITUIR',
```

O backend carrega `backend/.env`; o frontend lê `web/dist/config.mjs` diretamente. Alterar um arquivo não atualiza o outro. A lista `SUPABASE_CATALOG_TABLES` prevalece sobre a tabela individual e precisa conter as mesmas fontes de `catalogTables` no site. A configuração acima combina passeios e cinema. Para usar somente passeios, configure `SUPABASE_CATALOG_TABLES=passeios` e `catalogTables: ['passeios']`.

**Mesmo na `main` atual, cada computador precisa atualizar seu `backend/.env`.** Esse arquivo é ignorado pelo Git: `git pull` não o altera, e o comando de configuração inicial preserva um `.env` que já existe. Para incluir cinema, ajuste `SUPABASE_CATALOG_TABLES=passeios,sessoes_cinema` nesse arquivo, além de `catalogTables` no site. Encerre a API com `Ctrl+C`, inicie novamente pelo comando do guia do seu sistema e recarregue a página; não dependa do `--reload` para reler o `.env`. Confira `/api/health` no endereço da API usada pelo chat: `catalog_source` deve ser `supabase` e `catalog_tables` deve conter `passeios` e `sessoes_cinema` (a ordem não importa). Se os valores antigos persistirem, confira se está acessando a API correta e se há variáveis `CATALOG_SOURCE` ou `SUPABASE_CATALOG_TABLES` definidas no terminal ou na configuração de execução da IDE: elas prevalecem sobre o `.env`.

A tabela escolhida deve existir, permitir leitura pública e possuir o campo `publicado`. Só registros publicados aparecem. A aplicação também aceita `passeios_catalogo`; se usar essa alternativa, ajuste a tabela nos dois arquivos.

**Para um banco novo**, prepare a estrutura pelo SQL Editor conforme o [guia do Supabase](supabase/README.md). Para a configuração acima, os arquivos relevantes, nesta ordem, são:

1. [Catálogo de passeios](supabase/migrations/20261103000100_criar_catalogo_passeios.sql).
2. [Imagens dos passeios](supabase/migrations/20261103000200_adicionar_imagens_passeios.sql).
3. [Armazenamento dos vetores](supabase/migrations/20261105000100_criar_indice_passeios.sql).
4. [Busca por similaridade](supabase/migrations/20261105000200_buscar_passeios.sql).

Para incluir cinema em um banco novo, prepare também a [tabela de sessões](supabase/migrations/20261104000100_criar_sessoes_cinema.sql) e o [campo de publicação](supabase/migrations/20261105000300_adicionar_publicado_sessoes_cinema.sql), nessa ordem, antes de importar e publicar os dados. Se quiser começar somente com passeios, use as listas com apenas `passeios` nos dois arquivos, como explicado acima.

Importe os dados revisados e confira a publicação dos registros. As migrações criam a estrutura, mas não preenchem o catálogo. A tabela alternativa `passeios_catalogo` só precisa da sua migração se for escolhida como fonte. Em um banco da equipe já preparado, confirme o que está aplicado antes de executar SQL novamente.

**Busca de passeios:** além dos registros publicados, o índice vetorial deve estar atualizado e compatível com o modelo local. Se a equipe já mantém esse índice, você pode consultar com a chave pública, deixando `SUPABASE_SECRET_KEY` vazia e definindo `AUTO_INDEX_ENABLED=false` no seu `.env`.

Para manter o índice a partir desta máquina, configure no `backend/.env`:

```dotenv
SUPABASE_SECRET_KEY=sb_secret_SUBSTITUIR
AUTO_INDEX_ENABLED=true
AUTO_INDEX_INTERVAL_SECONDS=30
```

Depois de preparar as migrações e os modelos do passo 5 do guia do seu sistema, a API indexa os passeios ao iniciar e verifica alterações em segundo plano. Aguarde a mensagem `Índice atualizado e verificado` no terminal. Essa opção grava no índice derivado do Supabase; os detalhes e a alternativa manual estão no [guia do backend](backend/README.md#gerar-e-armazenar-vetores--terceiro-passo).

**Nunca coloque a chave Secret, `service_role` ou senhas em `web/dist/config.mjs`, nem envie `backend/.env` para o Git.** Somente URL e chave Publishable pertencem à configuração pública do site.

### Opção B — Demonstração sem Supabase, com IA local

Em `backend/.env`, altere:

```dotenv
CATALOG_SOURCE=demo
SUPABASE_CATALOG_TABLE=passeios
SUPABASE_CATALOG_TABLES=passeios
AUTO_INDEX_ENABLED=false
```

Em `web/dist/config.mjs`, use:

```js
catalogSource: 'demo',
catalogTable: 'passeios',
catalogTables: ['passeios'],
assistantMode: 'local',
assistantEndpoint: '/api/chat',
```

Não é preciso preencher chaves do Supabase neste modo. As linhas acima mantêm as fontes do site e da API alinhadas.

O catálogo usa seis locais fictícios de `web/dist/catalogo-demo.json`. A conversa ainda precisa do Ollama e do modelo `qwen2.5:3b`; a recuperação dos exemplos é textual e dispensa o modelo de embeddings.

**Após salvar a opção escolhida, volte ao passo 5:** [Mac](COMO_RODAR_MAC.md#5-preparar-a-ia) ou [Windows](COMO_RODAR_WINDOWS.md#5-preparar-a-ia).

## Conferir a API

Depois de iniciar o servidor pelo guia do seu sistema, estes endereços ficam disponíveis:

- Site: <http://127.0.0.1:8000/>
- Documentação interativa da API: <http://127.0.0.1:8000/docs>
- Configuração da API: <http://127.0.0.1:8000/api/health>

O endpoint `/api/health` deve indicar `status: "configured"`. Isso confirma a configuração, mas **não testa a conexão com o Supabase, a disponibilidade dos modelos ou o índice**.

O `backend/.env.example` já define `OLLAMA_URL=http://127.0.0.1:11434`, `OLLAMA_MODEL=qwen2.5:3b`, `OLLAMA_EMBEDDING_MODEL=embeddinggemma:300m` e dimensão `768`. Mantenha esses valores no primeiro uso. O modelo de busca deve coincidir com o perfil do índice; atualizar o modelo pode exigir reindexação.

## Acesso de outras pessoas na mesma rede

Na máquina que executa o aplicativo, encerre o servidor anterior com `Ctrl+C` e inicie:

**Mac**, na pasta do projeto:

```sh
.venv/bin/python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

**Windows — PowerShell**, na pasta do projeto:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Nos outros aparelhos, abra `http://IP_DA_MAQUINA:8000/`, substituindo `IP_DA_MAQUINA` pelo IPv4 local do computador que executa a API (no Mac, consulte em Ajustes do Sistema → Wi-Fi → Detalhes → TCP/IP; no Windows, execute `ipconfig` no PowerShell e procure o Endereço IPv4 do adaptador conectado). Todos precisam acessar esse mesmo servidor. `127.0.0.1` e `localhost` apontam para o próprio aparelho de quem abre a página; `0.0.0.0` é o endereço de escuta do servidor, não o endereço de acesso.

O site e o chat usam a mesma porta. Mantenha `assistantEndpoint: '/api/chat'` e o Ollama local em `127.0.0.1:11434`; os visitantes não precisam executar Python nem Ollama. Se o sistema solicitar, permita conexões de entrada para o Python na rede local.

Se aparecer “catálogos diferentes”, confira `/api/health` nesse mesmo endereço: `catalog_source` deve corresponder a `catalogSource`, e `catalog_tables` deve conter as mesmas fontes de `catalogTables`. Reinicie a API após editar `backend/.env` e recarregue o site após editar `web/dist/config.mjs`. O FastAPI exige revalidação dos arquivos do site para evitar configurações antigas no cache.

## Conferir se tudo funciona

1. Abra o site e confira se o catálogo aparece, com dados reais ou indicação de demonstração conforme a opção escolhida.
2. Ajuste as preferências, o grupo e o orçamento.
3. Escolha uma data futura. Você pode informá-la diretamente ao chat.
4. No chat, pergunte sobre um passeio exibido no catálogo. Isso exercita a recuperação e a conversa com o modelo; uma saudação isolada não comprova a integração completa.
5. Peça “marque esse passeio no dia 14 à tarde”, usando a data escolhida. Confira o roteiro no chat e a inclusão em “Meu mês”; o menu de três pontos permite baixá-lo. Pedidos explícitos de inclusão validam conflitos, preços, adequação do grupo e orçamento com transporte. Apenas pedir uma sugestão não altera a agenda.

O primeiro carregamento do modelo pode demorar. Favoritos, preferências, agenda e histórico de conversas ficam no navegador; use o mesmo endereço para retomar esses dados.

## Alternativa: abrir somente as telas, sem IA e sem banco

Para explorar a interface com exemplos fictícios, altere `web/dist/config.mjs`:

```js
catalogSource: 'demo',
assistantMode: 'rules',
```

Na pasta do projeto, execute o comando do seu sistema.

**Mac:**

```sh
python3 -m http.server 4173 --bind 127.0.0.1 --directory web/dist
```

**Windows — PowerShell:**

```powershell
py -m http.server 4173 --bind 127.0.0.1 --directory web/dist
```

Se instalou o Python no Windows com o comando `python` disponível no lugar de `py`, use `python` nesse comando. Abra <http://127.0.0.1:4173/>. Essa opção não precisa instalar as dependências da API e usa o assistente por regras, sem inferência de IA.

Sirva somente `web/dist`, para não expor arquivos locais como `backend/.env`. Para voltar ao chat com IA, restaure `assistantMode: 'local'`, alinhe a fonte dos dois arquivos e inicie o servidor pelo passo 6 do guia do [Mac](COMO_RODAR_MAC.md#6-iniciar-e-abrir-o-bsbora) ou do [Windows](COMO_RODAR_WINDOWS.md#6-iniciar-e-abrir-o-bsbora).

## Executar os testes (opcional)

Na pasta do projeto, com as dependências de desenvolvimento instaladas pelo passo 3.

**Mac:**

```sh
.venv/bin/python -m pytest backend/tests -q
```

**Windows — PowerShell:**

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
```

Com Node.js instalado, execute os testes do frontend na pasta `web`:

```sh
cd web
node --test tests/*.test.mjs
cd ..
```

Esses testes usam serviços simulados e não exigem Supabase ou modelos em execução. Eles complementam a [conferência manual](#conferir-se-tudo-funciona).

## Resolver problemas comuns

| Problema | O que conferir |
| --- | --- |
| Python não encontrado | Confira a instalação: `python3 --version` no Mac; `py --version` ou `python --version` no Windows. Depois, feche e abra o terminal novamente. |
| `No module named uvicorn` ou `fastapi` | Repita a instalação de dependências do passo 3 do guia do seu sistema. Inicie pelo Python da `.venv`, conforme o passo 6. |
| O terminal não encontra `.venv` ou `requirements-dev.txt` | Entre na pasta `BsBora` e confira se aparecem `backend`, `web` e `supabase`. Depois repita o passo 3, se a `.venv` ainda não existir. |
| PowerShell bloqueia `Activate.ps1` | Use os comandos do guia Windows com `.\.venv\Scripts\python.exe`; eles dispensam a ativação e a alteração de políticas do sistema. |
| `No module named backend` | Execute o Uvicorn na raiz do repositório, fora da pasta `backend`. |
| Erro de fuso horário no Windows | Execute `.\.venv\Scripts\python.exe -m pip install tzdata` na pasta do projeto. |
| Porta `8000` ocupada | Encerre com `Ctrl+C` a instância anterior do servidor antes de iniciá-lo novamente. |
| Porta `11434` ocupada ao usar `ollama serve` | Confira se o aplicativo Ollama já está em execução; nesse caso, use o serviço existente. |
| API com `configuration_required` | Revise URL, chave Publishable e `CATALOG_SOURCE` em `backend/.env`. |
| Catálogo vazio ou com erro | Confira projeto, tabela escolhida, acesso público/RLS e registros com `publicado=true`. |
| Chat informa fonte ou tabela divergentes | Confira se todos acessam o IP da mesma máquina. Alinhe `catalogSource` e `catalogTables` com `CATALOG_SOURCE` e `SUPABASE_CATALOG_TABLES` da API; reinicie a API e recarregue o site. |
| Falha ao preparar a busca ou conversar | Confira se o Ollama está ativo e se `ollama list` mostra os modelos configurados. |
| Busca do catálogo sendo atualizada | Confira as migrações de índice/busca e a indexação. Se ela for mantida pela equipe, peça a verificação do índice; se for local, confira a chave Secret e os avisos no terminal. |
| Resposta demora ou expira | Aguarde o carregamento inicial, confira os recursos da máquina e consulte os limites de tempo no guia do backend. |
| Alterei a configuração e nada mudou | Após editar `backend/.env`, pare e reinicie a API; após editar `web/dist/config.mjs`, recarregue o navegador, forçando a atualização se necessário. |

## Encerrar e abrir novamente

Siga os atalhos do seu sistema: [Mac](COMO_RODAR_MAC.md#abrir-novamente) ou [Windows](COMO_RODAR_WINDOWS.md#abrir-novamente). Não é necessário reinstalar as dependências nem copiar a configuração a cada uso.

Para mais detalhes, consulte os guias do [backend](backend/README.md), do [frontend](web/README.md) e do [Supabase](supabase/README.md).
