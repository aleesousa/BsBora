# Rodar o BSBora no Mac

Você vai instalar as ferramentas, preparar a pasta do projeto e abrir o BSBora no navegador. Faça os passos na ordem. A instalação é feita uma vez; depois, use [Abrir novamente](#abrir-novamente).

**Como usar os comandos:** copie uma linha por vez, cole no Terminal e pressione **Enter**. Espere aparecer novamente a linha em que você pode digitar antes de executar o próximo comando. Mantenha o Terminal aberto enquanto estiver usando o site.

## 1. Instalar as ferramentas

| Ferramenta | O que fazer |
| --- | --- |
| Python 3.11 ou superior | Baixe o instalador para macOS no [site do Python](https://www.python.org/downloads/), abra o arquivo `.pkg` e siga a instalação. |
| Git | Siga a conferência abaixo. Se faltar, instale as ferramentas de linha de comando da Apple. Veja também o [guia oficial do Git para Mac](https://git-scm.com/install/mac). |
| Ollama | Baixe a versão para macOS no [site do Ollama](https://ollama.com/download), instale e abra o aplicativo. Ele executará a IA no seu computador. |

Abra o Terminal: pressione **⌘ + Espaço**, digite **Terminal** e pressione **Enter**. Se ele já estava aberto durante a instalação, feche e abra novamente para reconhecer as ferramentas.

Confira:

```sh
python3 --version
git --version
ollama --version
```

Você deve ver a versão de cada ferramenta, com Python **3.11 ou superior**. Se o Mac oferecer a instalação das ferramentas de desenvolvimento ao conferir o Git, aceite e aguarde. Se o Git continuar indisponível, execute:

```sh
xcode-select --install
```

Conclua a instalação e repita `git --version` antes de continuar. Não é preciso instalar o Xcode completo.

## 2. Baixar e abrir a pasta do projeto

Os comandos abaixo criam a pasta `BsBora` dentro da sua pasta pessoal:

```sh
cd ~
git clone https://github.com/aleesousa/BsBora.git
cd BsBora
```

**Já tem o projeto?** Pule o download. Digite `cd ` no Terminal, arraste a pasta `BsBora` do Finder para a janela e pressione **Enter**. Isso também funciona se o caminho tiver espaços.

Confira se está na pasta certa:

```sh
ls
```

Devem aparecer as pastas **`backend`**, **`web`** e **`supabase`**. Todos os próximos comandos são executados nessa pasta, sem entrar em `backend` ou `web`.

## 3. Preparar o Python e os arquivos de configuração

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.txt
```

O primeiro comando cria uma pasta com o Python do projeto. O segundo instala as dependências; aguarde terminar sem erro.

Crie a configuração inicial. Este comando preserva o arquivo se ele já existir:

```sh
if [ ! -f backend/.env ]; then cp backend/.env.example backend/.env; fi
```

Para abrir a pasta no Finder:

```sh
open .
```

O arquivo `.env` fica oculto por começar com ponto. No Finder, use **⌘ + Shift + .** para exibir arquivos ocultos. Abra `.env` e `config.mjs` em um editor de código, como o VS Code, mantendo os nomes e as extensões originais.

## 4. Escolher o catálogo

Abra a [configuração do catálogo](COMO_RODAR.md#configurar-o-catálogo), siga **uma** das opções e volte aqui:

- **Catálogo real:** para usar os passeios e cinemas da equipe no Supabase.
- **Demonstração:** para experimentar com seis locais fictícios, sem precisar de acesso ao banco.

Nos dois casos, você editará **`backend/.env`** e **`web/dist/config.mjs`**. Salve os dois arquivos antes de continuar. Os trechos de configuração desse passo vão nos arquivos, não no Terminal.

## 5. Preparar a IA

Deixe o aplicativo **Ollama aberto**. No mesmo Terminal do projeto, baixe o modelo de conversa:

```sh
ollama pull qwen2.5:3b
```

Se escolheu o catálogo real com passeios, baixe também o modelo de busca:

```sh
ollama pull embeddinggemma:300m
```

Os downloads podem demorar e precisam de espaço em disco. Eles são feitos uma vez. Confira:

```sh
ollama list
```

A lista deve incluir `qwen2.5:3b` e, para passeios reais, `embeddinggemma:300m`.

Se o comando disser que não consegue conectar ao Ollama, abra o aplicativo. Se preferir iniciá-lo pelo Terminal, abra **outra aba com ⌘ + T**, execute `ollama serve` e deixe essa aba aberta; volte à aba do projeto para continuar. Se aparecer que a porta `11434` já está em uso, confira `ollama list`: o Ollama pode já estar ativo.

## 6. Iniciar e abrir o BSBora

No Terminal que está na pasta do projeto, execute:

```sh
.venv/bin/python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Espere aparecer **`Application startup complete`**. O Terminal continuará ocupado porque está mantendo o site no ar.

Abra no navegador: **<http://127.0.0.1:8000/>**.

Confira se o catálogo aparece. Marque uma data futura como livre e pergunte no chat sobre um passeio exibido. O primeiro uso da IA pode demorar enquanto o modelo carrega.

Abra o site pelo endereço acima; não dê dois cliques em `index.html`. O site e a API já estão sendo executados juntos, sem instalar Node.js ou executar um build.

Se algo falhar, consulte [Resolver problemas comuns](COMO_RODAR.md#resolver-problemas-comuns).

## Encerrar

Na aba do servidor, pressione **Control + C** (`⌃ + C`, não `⌘ + C`). Se iniciou `ollama serve` em outra aba, use **Control + C** nela também.

## Abrir novamente

1. Abra o aplicativo **Ollama**.
2. Abra o **Terminal** e entre na pasta do projeto. Se seguiu o caminho deste guia:

   ```sh
   cd ~/BsBora
   ```

   Se salvou em outro lugar, use `cd ` e arraste a pasta do Finder para o Terminal.

3. Inicie o servidor:

   ```sh
   .venv/bin/python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
   ```

4. Abra **<http://127.0.0.1:8000/>**.

Não precisa recriar a `.venv`, copiar a configuração nem baixar os modelos novamente. Os comandos usam diretamente o Python do projeto, sem precisar ativar o ambiente virtual.

Para compartilhar na rede, executar testes ou explorar só as telas, consulte o [guia complementar](COMO_RODAR.md).
