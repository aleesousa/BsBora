# Rodar o BSBora no Windows

Você vai instalar as ferramentas, preparar a pasta do projeto e abrir o BSBora no navegador. Faça os passos na ordem. A instalação é feita uma vez; depois, use [Abrir novamente](#abrir-novamente).

**Como usar os comandos:** copie uma linha por vez, cole no **PowerShell** e pressione **Enter**. Espere aparecer novamente a linha em que você pode digitar antes de executar o próximo comando. Mantenha o PowerShell aberto enquanto estiver usando o site.

## 1. Instalar as ferramentas

| Ferramenta | O que fazer |
| --- | --- |
| Python 3.11 ou superior | Instale pelo [site do Python](https://www.python.org/downloads/), escolhendo a opção para Windows. |
| Git | Baixe e instale pelo [site do Git para Windows](https://git-scm.com/install/windows). |
| Ollama | Baixe a versão para Windows no [site do Ollama](https://ollama.com/download), instale e abra o aplicativo. Ele executará a IA no seu computador. |

Abra o menu **Iniciar**, procure **PowerShell** e abra **Windows PowerShell**. Também pode usar o aplicativo Terminal do Windows com uma aba **PowerShell**. Os comandos deste guia foram escritos para PowerShell.

Se o PowerShell já estava aberto durante a instalação, feche e abra novamente para reconhecer as ferramentas. Confira:

```powershell
py --version
git --version
ollama --version
```

Você deve ver a versão de cada ferramenta, com Python **3.11 ou superior**. Se `py` não for reconhecido, tente `python --version`. Se ele mostrar a versão correta, use `python` no lugar de `py` no comando que cria a `.venv` no passo 3. Se nenhum funcionar, conclua a instalação do Python antes de continuar.

## 2. Baixar e abrir a pasta do projeto

Os comandos abaixo criam a pasta `BsBora` dentro da sua pasta de usuário:

```powershell
cd $env:USERPROFILE
git clone https://github.com/aleesousa/BsBora.git
cd BsBora
```

**Já tem o projeto?** Pule o download. Abra a pasta `BsBora` no Explorador de Arquivos, clique na barra de endereço, digite `powershell` e pressione **Enter**. Uma janela abrirá nessa pasta.

Confira se está na pasta certa:

```powershell
dir
```

Devem aparecer as pastas **`backend`**, **`web`** e **`supabase`**. Todos os próximos comandos são executados nessa pasta, sem entrar em `backend` ou `web`.

## 3. Preparar o Python e os arquivos de configuração

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install tzdata
```

O primeiro comando cria uma pasta com o Python do projeto. Os seguintes instalam as dependências e a base de fusos horários usada no Windows. Aguarde terminar sem erro.

Este guia chama o Python da `.venv` diretamente. Assim, você não precisa executar `Activate.ps1` nem alterar a política de execução do PowerShell.

Crie a configuração inicial. Este comando preserva o arquivo se ele já existir:

```powershell
if (-not (Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
```

Você pode abrir os dois arquivos de configuração pelo Bloco de Notas:

```powershell
notepad backend\.env
notepad web\dist\config.mjs
```

Também pode usar um editor de código, como o VS Code. Ao salvar, mantenha os nomes originais: o arquivo deve se chamar **`.env`**, não `.env.txt`, e **`config.mjs`**, não `config.mjs.txt`. No Explorador, habilite **Extensões de nomes de arquivos** no menu **Exibir** para conferir.

## 4. Escolher o catálogo

Abra a [configuração do catálogo](COMO_RODAR.md#configurar-o-catálogo), siga **uma** das opções e volte aqui:

- **Catálogo real:** para usar os passeios e cinemas da equipe no Supabase.
- **Demonstração:** para experimentar com seis locais fictícios, sem precisar de acesso ao banco.

Nos dois casos, você editará **`backend/.env`** e **`web/dist/config.mjs`**. Salve os dois arquivos antes de continuar. Os trechos de configuração desse passo vão nos arquivos, não no PowerShell.

## 5. Preparar a IA

Deixe o aplicativo **Ollama aberto**. No mesmo PowerShell do projeto, baixe o modelo de conversa:

```powershell
ollama pull qwen2.5:3b
```

Se escolheu o catálogo real com passeios, baixe também o modelo de busca:

```powershell
ollama pull embeddinggemma:300m
```

Os downloads podem demorar e precisam de espaço em disco. Eles são feitos uma vez. Confira:

```powershell
ollama list
```

A lista deve incluir `qwen2.5:3b` e, para passeios reais, `embeddinggemma:300m`.

Se o comando disser que não consegue conectar ao Ollama, abra o aplicativo pelo menu Iniciar. Se preferir iniciá-lo por comando, abra **outra janela do PowerShell**, execute `ollama serve` e deixe essa janela aberta; volte à janela do projeto para continuar. Se aparecer que a porta `11434` já está em uso, confira `ollama list`: o Ollama pode já estar ativo.

## 6. Iniciar e abrir o BSBora

No PowerShell que está na pasta do projeto, execute:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Espere aparecer **`Application startup complete`**. O PowerShell continuará ocupado porque está mantendo o site no ar.

Abra no navegador: **<http://127.0.0.1:8000/>**.

Confira se o catálogo aparece. Marque uma data futura como livre e pergunte no chat sobre um passeio exibido. O primeiro uso da IA pode demorar enquanto o modelo carrega.

Abra o site pelo endereço acima; não dê dois cliques em `index.html`. O site e a API já estão sendo executados juntos, sem instalar Node.js ou executar um build.

Se algo falhar, consulte [Resolver problemas comuns](COMO_RODAR.md#resolver-problemas-comuns).

## Encerrar

Na janela do servidor, pressione **Ctrl + C**. Se iniciou `ollama serve` em outra janela, use **Ctrl + C** nela também.

## Abrir novamente

1. Abra o aplicativo **Ollama**.
2. Abra o **PowerShell** e entre na pasta do projeto. Se seguiu o caminho deste guia:

   ```powershell
   cd "$env:USERPROFILE\BsBora"
   ```

   Se salvou em outro lugar, abra a pasta no Explorador e digite `powershell` na barra de endereço.

3. Inicie o servidor:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
   ```

4. Abra **<http://127.0.0.1:8000/>**.

Não precisa recriar a `.venv`, copiar a configuração nem baixar os modelos novamente.

Para compartilhar na rede, executar testes ou explorar só as telas, consulte o [guia complementar](COMO_RODAR.md).
