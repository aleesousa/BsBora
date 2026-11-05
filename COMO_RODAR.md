# Como rodar o BSBora localmente

Este guia explica como preparar o ambiente, abrir o site e usar o assistente com IA local. Execute os comandos na **raiz do repositório**, onde ficam as pastas `backend`, `web` e `supabase`, salvo indicação diferente.

O FastAPI serve o site e a API na porta `8000`. O Ollama executa os modelos na porta `11434`. O frontend usa HTML, CSS e JavaScript diretamente: **não precisa de `npm install` nem de build**.

## 1. Preparar os pré-requisitos

- Git para baixar o repositório.
- Python 3.11 ou superior, com `pip` e suporte a ambientes virtuais.
- Ollama instalado para executar o assistente com IA.
- Internet para instalar dependências, baixar modelos e consultar o Supabase.
- Acesso ao catálogo Supabase da equipe ou a um projeto próprio configurado, caso use dados reais.

Confira no terminal:

```sh
git --version
python3 --version
ollama --version
```

No Windows, use `py --version` para conferir o Python. Os modelos são baixados para o computador; reserve espaço em disco e memória para executá-los. O tempo de resposta depende da máquina.

Node.js é opcional e serve para executar os testes do frontend. Para conhecer apenas as telas sem Ollama ou Supabase, veja a seção 8.

## 2. Baixar o projeto

```sh
git clone https://github.com/aleesousa/BsBora.git
cd BsBora
```

Se você já tem o repositório, abra o terminal na pasta existente.

## 3. Criar o ambiente Python e instalar as dependências

### macOS ou Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
cp backend/.env.example backend/.env
```

### Windows — PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements-dev.txt
python -m pip install tzdata
Copy-Item backend/.env.example backend/.env
```

O pacote `tzdata` disponibiliza os fusos horários usados pela aplicação em instalações Windows que não possuem essa base no sistema.

Se o PowerShell bloquear a ativação, você pode chamar diretamente `.\.venv\Scripts\python.exe` no lugar de `python` nos comandos seguintes, inclusive na instalação das dependências.

O arquivo `requirements-dev.txt` instala a API e o `pytest`. Para executar sem as ferramentas de testes, use `backend/requirements.txt` no comando de instalação.

**Copie o `.env.example` somente na primeira configuração.** Se `backend/.env` já existir, edite-o sem sobrescrever seus valores.

## 4. Escolher e configurar a fonte dos dados

Escolha uma das opções abaixo. O site e a API precisam usar a mesma fonte e a mesma tabela.

### Opção A — Catálogo real no Supabase

Edite `backend/.env` e preencha:

```dotenv
CATALOG_SOURCE=supabase
SUPABASE_URL=https://SEU_PROJETO.supabase.co
SUPABASE_PUBLISHABLE_KEY=sb_publishable_SUBSTITUIR
SUPABASE_CATALOG_TABLE=passeios
SUPABASE_CATALOG_TABLES=passeios,sessoes_cinema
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

A tabela escolhida deve existir, permitir leitura pública e possuir o campo `publicado`. Só registros publicados aparecem. A aplicação também aceita `passeios_catalogo`; se usar essa alternativa, ajuste a tabela nos dois arquivos.

**Para um banco novo**, prepare a estrutura pelo SQL Editor conforme o [guia do Supabase](supabase/README.md). Para a configuração acima, os arquivos relevantes, nesta ordem, são:

1. [Catálogo de passeios](supabase/migrations/20261103000100_criar_catalogo_passeios.sql).
2. [Imagens dos passeios](supabase/migrations/20261103000200_adicionar_imagens_passeios.sql).
3. [Armazenamento dos vetores](supabase/migrations/20261105000100_criar_indice_passeios.sql).
4. [Busca por similaridade](supabase/migrations/20261105000200_buscar_passeios.sql).

Importe os dados revisados e confira a publicação dos registros. As migrações criam a estrutura, mas não preenchem o catálogo. A tabela alternativa `passeios_catalogo` só precisa da sua migração se for escolhida como fonte. Em um banco da equipe já preparado, confirme o que está aplicado antes de executar SQL novamente.

**Busca de passeios:** além dos registros publicados, o índice vetorial deve estar atualizado e compatível com o modelo local. Se a equipe já mantém esse índice, você pode consultar com a chave pública, deixando `SUPABASE_SECRET_KEY` vazia e definindo `AUTO_INDEX_ENABLED=false` no seu `.env`.

Para manter o índice a partir desta máquina, configure no `backend/.env`:

```dotenv
SUPABASE_SECRET_KEY=sb_secret_SUBSTITUIR
AUTO_INDEX_ENABLED=true
AUTO_INDEX_INTERVAL_SECONDS=30
```

Depois de preparar as migrações e os modelos da seção 5, a API indexa os passeios ao iniciar e verifica alterações em segundo plano. Aguarde a mensagem `Índice atualizado e verificado` no terminal. Essa opção grava no índice derivado do Supabase; os detalhes e a alternativa manual estão no [guia do backend](backend/README.md#gerar-e-armazenar-vetores--terceiro-passo).

**Nunca coloque a chave Secret, `service_role` ou senhas em `web/dist/config.mjs`, nem envie `backend/.env` para o Git.** Somente URL e chave Publishable pertencem à configuração pública do site.

### Opção B — Demonstração sem Supabase, com IA local

Em `backend/.env`, altere:

```dotenv
CATALOG_SOURCE=demo
AUTO_INDEX_ENABLED=false
```

Em `web/dist/config.mjs`, use:

```js
catalogSource: 'demo',
assistantMode: 'local',
assistantEndpoint: '/api/chat',
```

Mantenha `catalogTable` igual a `SUPABASE_CATALOG_TABLE` do backend. Não é preciso preencher chaves do Supabase neste modo.

O catálogo usa seis locais fictícios de `web/dist/catalogo-demo.json`. A conversa ainda precisa do Ollama e do modelo `qwen3:8b`; a recuperação dos exemplos é textual e dispensa o modelo de embeddings.

## 5. Preparar e iniciar o Ollama

Abra o aplicativo Ollama ou, em um terminal separado, execute:

```sh
ollama serve
```

Se o aplicativo já estiver servindo na porta `11434`, não é necessário iniciar outro processo. Com o serviço disponível, baixe o modelo de conversa:

```sh
ollama pull qwen3:8b
```

Para consultar ou indexar passeios reais no Supabase, baixe também:

```sh
ollama pull embeddinggemma:300m
```

Confira os modelos instalados:

```sh
ollama list
```

O `backend/.env.example` já define `OLLAMA_URL=http://127.0.0.1:11434`, `OLLAMA_MODEL=qwen3:8b`, `OLLAMA_EMBEDDING_MODEL=embeddinggemma:300m` e dimensão `768`. Mantenha esses valores no primeiro uso. O modelo de busca deve coincidir com o perfil do índice; atualizar o modelo pode exigir reindexação.

## 6. Iniciar o site e a API

No terminal do projeto, com o ambiente virtual ativado, execute:

```sh
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Mantenha esse terminal aberto e acesse:

- Site: <http://127.0.0.1:8000/>
- Documentação interativa da API: <http://127.0.0.1:8000/docs>
- Configuração da API: <http://127.0.0.1:8000/api/health>

O endpoint `/api/health` deve indicar `status: "configured"`. Isso confirma a configuração, mas **não testa a conexão com o Supabase, a disponibilidade dos modelos ou o índice**.

Não abra `web/dist/index.html` diretamente pelo gerenciador de arquivos. Use o endereço HTTP acima para permitir o carregamento do catálogo.

### Acesso de outras pessoas na mesma rede

Na máquina que executa o aplicativo, encerre o servidor anterior com `Ctrl+C` e inicie:

```sh
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Nos outros aparelhos, abra `http://IP_DA_MAQUINA:8000/`, substituindo `IP_DA_MAQUINA` pelo IPv4 local do computador que executa a API (no macOS, consulte em Ajustes do Sistema → Wi-Fi → Detalhes → TCP/IP). Todos precisam acessar esse mesmo servidor. `127.0.0.1` e `localhost` apontam para o próprio aparelho de quem abre a página; `0.0.0.0` é o endereço de escuta do servidor, não o endereço de acesso.

O site e o chat usam a mesma porta. Mantenha `assistantEndpoint: '/api/chat'` e o Ollama local em `127.0.0.1:11434`; os visitantes não precisam executar Python nem Ollama. Se o sistema solicitar, permita conexões de entrada para o Python na rede local.

Se aparecer “catálogos diferentes”, confira `/api/health` nesse mesmo endereço: `catalog_source` deve corresponder a `catalogSource`, e `catalog_tables` deve conter as mesmas fontes de `catalogTables`. Reinicie a API após editar `backend/.env` e recarregue o site após editar `web/dist/config.mjs`. O FastAPI exige revalidação dos arquivos do site para evitar configurações antigas no cache.

## 7. Conferir se tudo funciona

1. Abra o site e confira se o catálogo aparece, com dados reais ou indicação de demonstração conforme a opção escolhida.
2. Ajuste as preferências, o grupo e o orçamento.
3. Marque uma data futura como livre na agenda.
4. No chat, pergunte sobre um passeio exibido no catálogo. Isso exercita a recuperação e a conversa com o modelo; uma saudação isolada não comprova a integração completa.
5. Peça um roteiro para o dia livre e confira datas, fontes e custos. A sugestão não é adicionada automaticamente à agenda.

O primeiro carregamento do modelo pode demorar. Favoritos, preferências, agenda e histórico de conversas ficam no navegador; use o mesmo endereço para retomar esses dados.

## 8. Alternativa: abrir somente as telas, sem IA e sem banco

Para explorar a interface com exemplos fictícios, altere `web/dist/config.mjs`:

```js
catalogSource: 'demo',
assistantMode: 'rules',
```

Na raiz, execute com o Python disponível:

```sh
python -m http.server 4173 --bind 127.0.0.1 --directory web/dist
```

No macOS/Linux sem ambiente virtual ativado, use `python3` no lugar de `python`; no Windows, pode usar `py`. Abra <http://127.0.0.1:4173/>. Essa opção não precisa instalar as dependências da API e usa o assistente por regras, sem inferência de IA.

Sirva somente `web/dist`, para não expor arquivos locais como `backend/.env`. Para voltar ao chat com IA, restaure `assistantMode: 'local'`, alinhe a fonte dos dois arquivos e execute a API da seção 6.

## 9. Executar os testes (opcional)

Na raiz, com o ambiente virtual ativado e as dependências de desenvolvimento instaladas:

```sh
python -m pytest backend/tests -q
```

Com Node.js instalado, execute os testes do frontend na pasta `web`:

```sh
cd web
node --test tests/*.test.mjs
cd ..
```

Esses testes usam serviços simulados e não exigem Supabase ou modelos em execução. Eles complementam a conferência manual da seção 7.

## 10. Resolver problemas comuns

| Problema | O que conferir |
| --- | --- |
| `python` não encontrado | Use `python3` no macOS/Linux ou `py` no Windows para criar o ambiente; depois ative a `.venv` ou chame seu executável diretamente. |
| `No module named uvicorn` ou `fastapi` | Ative a `.venv` e instale as dependências com `python -m pip install -r backend/requirements-dev.txt`. |
| `No module named backend` | Execute o Uvicorn na raiz do repositório, fora da pasta `backend`. |
| Erro de fuso horário no Windows | Instale `tzdata` no mesmo ambiente Python usado para iniciar a API. |
| Porta `8000` ocupada | Encerre com `Ctrl+C` a instância anterior do servidor antes de iniciá-lo novamente. |
| Porta `11434` ocupada ao usar `ollama serve` | Confira se o aplicativo Ollama já está em execução; nesse caso, use o serviço existente. |
| API com `configuration_required` | Revise URL, chave Publishable e `CATALOG_SOURCE` em `backend/.env`. |
| Catálogo vazio ou com erro | Confira projeto, tabela escolhida, acesso público/RLS e registros com `publicado=true`. |
| Chat informa fonte ou tabela divergentes | Confira se todos acessam o IP da mesma máquina. Alinhe `catalogSource` e `catalogTables` com `CATALOG_SOURCE` e `SUPABASE_CATALOG_TABLES` da API; reinicie a API e recarregue o site. |
| Falha ao preparar a busca ou conversar | Confira se o Ollama está ativo e se `ollama list` mostra os modelos configurados. |
| Busca do catálogo sendo atualizada | Confira as migrações de índice/busca e a indexação. Se ela for mantida pela equipe, peça a verificação do índice; se for local, confira a chave Secret e os avisos no terminal. |
| Resposta demora ou expira | Aguarde o carregamento inicial, confira os recursos da máquina e consulte os limites de tempo no guia do backend. |
| Alterei a configuração e nada mudou | Após editar `backend/.env`, pare e reinicie a API; após editar `web/dist/config.mjs`, recarregue o navegador, forçando a atualização se necessário. |

## 11. Encerrar e rodar novamente

Para encerrar o servidor, pressione `Ctrl+C` no terminal da API. Se iniciou `ollama serve` manualmente, encerre também esse processo. Use `deactivate` para sair do ambiente virtual.

Nas próximas vezes, abra a pasta do projeto, ative a `.venv`, confira se o Ollama está em execução e repita o comando da seção 6. Não é necessário recriar o ambiente, copiar o `.env` ou baixar os modelos novamente.

Para mais detalhes, consulte os guias do [backend](backend/README.md), do [frontend](web/README.md) e do [Supabase](supabase/README.md).
