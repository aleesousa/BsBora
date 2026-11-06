# Demonstração simples do RAG

Para mostrar os quatro itens pedidos pelos mentores, use um relatório por consulta: pergunta, documentos recuperados, resposta e fontes do contexto fornecido ao modelo.

**Exemplo real pronto:** [consulta sobre o endereço da Catedral](evidencias/demonstracoes/20261106-183411-2dd223c1/relatorio.html), executada em 06/11/2026. A resposta informou o endereço contido no documento `PSS-002`, registrado no contexto da própria geração. O [JSON da execução](evidencias/demonstracoes/20261106-183411-2dd223c1/registro.json) acompanha o relatório.

## Como usar no Windows

Com o ambiente Python preparado, Ollama funcionando e `backend/.env` configurado para Supabase, abra o PowerShell na raiz do projeto e execute:

```powershell
.\testar-rag.cmd
```

Digite a pergunta e pressione Enter. O programa faz a recuperação e gera a resposta, salva HTML, JSON e PDF na mesma pasta e abre o relatório HTML no navegador. O PDF inclui os blocos de detalhes abertos, com o perfil/histórico e os campos enviados ao modelo. O primeiro uso pode demorar enquanto o Ollama carrega os modelos.

A geração do PDF usa o Chrome, Edge ou Chromium instalado, detectado automaticamente, sem instalar pacotes Python adicionais. O navegador roda em segundo plano com um perfil temporário. Se ele não for encontrado, indique seu executável:

```powershell
.\testar-rag.cmd "Qual é o endereço da Catedral?" --pdf-browser "C:\Program Files\Google\Chrome\Application\chrome.exe"
```

Se a conversão falhar ou exceder 60 segundos, o terminal mostra o motivo e o comando retorna código 1. O HTML e o JSON continuam salvos para consulta; também é possível abrir o HTML e salvá-lo em PDF pelo navegador.

Também é possível enviar a pergunta diretamente:

```powershell
.\testar-rag.cmd "Qual é o endereço da Catedral Metropolitana de Brasília?"
```

Não é necessário iniciar a API nem abrir o site: o comando usa as mesmas funções de recuperação e resposta do backend, com a configuração local. Ele não publica registros nem escreve no banco.

## O que mostrar aos mentores

| Item solicitado | Onde está no relatório |
| --- | --- |
| Consulta submetida ao sistema | Seção 1, com a pergunta e o perfil/histórico disponíveis para inspeção. |
| Recuperação dos chunks ou documentos relevantes | Seção 2, com ordem, IDs, pontuações e conteúdo integral dos documentos retornados. |
| Resposta fundamentada no conteúdo recuperado | Seção 3, para comparar a resposta real com os documentos da seção 2. A fundamentação deve ser conferida; o relatório não atribui uma aprovação automática. |
| Evidência das fontes | Seção 4, com links das fontes dos registros fornecidos à geração e ligação para os documentos correspondentes. |

Em cada documento, a opção **Campos exatos fornecidos ao modelo** mostra o contexto efetivamente enviado, incluindo possíveis abreviações. Assim, o documento recuperado completo não é confundido com os campos abreviados usados na geração.

Escolha uma pergunta respondível pela base publicada para demonstrar o fluxo completo. Uma pergunta sobre um registro ausente serve para demonstrar a falta de suporte, mas não apresenta uma resposta factual fundamentada sobre aquele local.

## Arquivos para entregar

Cada consulta cria uma pasta exclusiva dentro de:

```text
documentos/semana-2/Entrega/evidencias/demonstracoes/
```

A pasta contém:

- `relatorio.html`: relatório interativo para consulta no navegador.
- `relatorio.pdf`: versão A4 gerada automaticamente, com os detalhes expandidos.
- `registro.json`: pergunta/perfil, documentos, campos enviados à geração, resposta e configuração da mesma chamada, sem credenciais.

Guarde os três arquivos juntos. O programa preserva as rodadas anteriores e registra falhas de execução como falhas, sem preencher respostas fictícias. A lista de fontes corresponde ao contexto enviado; ela não afirma que todas foram citadas em cada frase. As páginas externas não são reconsultadas nem arquivadas automaticamente.

O perfil inicial é uma pessoa, orçamento de entrada de R$ 100, origem Plano Piloto, sem crianças, sem datas livres e sem histórico. Ele aparece no relatório. Para casos com perfil ou conversa específicos, use o contrato completo de chat em um JSON:

```powershell
.\testar-rag.cmd --request caminho\consulta.json
```

O formato de `consulta.json` segue `ChatRequest`, definido nos [contratos do backend](../../../backend/contracts.py). Datas livres devem ser futuras ou de hoje e pertencer ao mês informado.

Em outros sistemas, ou para gerar arquivos sem abrir o navegador, use o Python do ambiente:

```sh
python -m backend.demo_rag "Qual é o endereço da Catedral Metropolitana de Brasília?" --no-open
```
