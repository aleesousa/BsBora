# Assistente do BSBora

A API Python/FastAPI consulta o catálogo, envia informações ao modelo de conversa e retorna uma resposta com roteiro estruturado. O padrão é o **Ollama com `qwen2.5:3b`**. O chat também pode usar a **API da DeepSeek**.

```text
Site / chat → FastAPI → Fontes habilitadas no Supabase
                 ↓
       Cinema: texto + data/horário | Passeios: busca por cosseno
                 ↓
          Ollama ou DeepSeek → Validação do roteiro → Site
```

O modelo conversa, esclarece preferências e propõe as etapas. O backend confere códigos dos passeios, dias livres, períodos ocupados, adequação infantil confirmada, repetição de passeios e soma das entradas em centavos. Nome, endereço, preço, fonte e data do registro retornam do catálogo, preenchidos por código, sem depender do texto gerado.

O prompt do chat fica em `SYSTEM_PROMPT`, em [`backend/assistant.py`](assistant.py). As instruções estão agrupadas por conversa, evidências, roteiro, datas/cinema e formato de resposta. Quatro exemplos curtos e fictícios mostram comparação de locais, mudança de preferência, referência à resposta anterior e informação ausente, com saídas no JSON esperado. Os exemplos não são registros de usuários nem fontes de dados: as respostas devem usar o catálogo enviado em cada chamada. Os prompts do experimento de comparação continuam separados em `backend/experiments/run_comparison.py`.

Informação ausente não bloqueia a conversa: o modelo pode explicar os dados de um passeio mesmo que preço ou adequação infantil não estejam preenchidos. Com crianças no perfil, apenas opções com `adequado_criancas=true` podem entrar no roteiro. O backend envia ao modelo os códigos permitidos e valida as etapas; os demais locais continuam disponíveis para perguntas, com as limitações informadas. A resposta de catálogo vazio é usada somente quando não há registros publicados.

[`grounding.py`](grounding.py) seleciona os locais citados entre os resultados da busca usando nome, código e aliases derivados do cadastro. Consultas diretas de preço de entrada, horário, endereço, acessibilidade, duração e adequação infantil recebem uma resposta montada pelo servidor com os campos completos desses locais e a fonte cadastrada; valores desconhecidos não viram zero ou falso. Menções ambíguas pedem esclarecimento. Recomendações e pedidos de locais parecidos mantêm vários candidatos. Serviços específicos, programação de sessões/eventos, locais não identificados e prosa de recomendações não são cobertos por essa validação. As evidências da demonstração guardam `raw_response_text` e `grounding`, distinguindo a mensagem original da resposta apresentada.

Na versão `local-campos-v2`, `regras_preco` recebido do Supabase também fundamenta a resposta de entrada. Uma regra explícita de entrada gratuita permite informar a gratuidade mesmo com `preco_maximo=null`, sem preencher esse campo nem alterar o orçamento do roteiro. Regras de dias, grupos, agendamento, valores por modalidade ou gratuidade parcial são apresentadas integralmente, sem estender a isenção ao público geral. Custos de consumo não são confundidos com ingresso. Uma regra de gratuidade geral em conflito com preço numérico positivo gera aviso de divergência; sem regra e sem limites completos, a informação continua desconhecida.

Consultas informativas retornam `place_references` com até três locais distintos, na ordem de relevância da recuperação, de qualquer categoria habilitada. As referências incluem descrição, região, endereço, funcionamento, maior preço cadastrado por pessoa e fonte, preenchidos pelo servidor; campos desconhecidos continuam nulos. Sessões diferentes do mesmo cinema contam como um local. Em catálogos mistos, pedidos genéricos de preço ou data não incluem cinema sem assunto ou termos correspondentes. O campo `cinema_references` continua disponível para compatibilidade, mas a interface prioriza os locais para evitar repetição.

## Defesa contra prompt injection no chat

O fluxo de conversa em assistant.reply aplica as barreiras de [security.py](security.py), sem serviço externo ou dependência adicional:

- Somente o prompt fixo recebe papel de sistema. O catálogo e o histórico são enviados em uma mensagem de usuário com JSON identificado como dados_nao_confiaveis. Mensagens de assistente recebidas do navegador permanecem dentro desse JSON, sem assumir o papel de respostas autênticas do modelo.
- Antes de consultar serviços, verifica a mensagem, todo o histórico recebido e os campos do perfil. Padrões conhecidos de substituição de instruções, falsificação de papéis, extração de instruções/credenciais e execução de instruções codificadas bloqueiam o pedido com HTTP 400.
- Verifica todos os campos textuais dos registros recuperados, antes de selecionar locais, abreviar textos ou construir respostas factuais. Um registro suspeito bloqueia a consulta com HTTP 502, sem encaminhá-lo ao modelo nem devolvê-lo nas referências. Os dados originais não são alterados; precisam ser revisados pela equipe.
- Verifica também o texto e os motivos do roteiro gerados pelo modelo antes de retorná-los. Conteúdo suspeito gera HTTP 502. As validações de códigos, datas, orçamento e adequação infantil continuam independentes dessa verificação.
- A detecção normaliza acentos, caracteres Unicode de compatibilidade, entidades HTML e caracteres invisíveis. Os logs prompt_injection_blocked registram somente origem (request, catalog ou response) e identificador da regra, sem copiar o conteúdo suspeito.

O detector usa heurísticas em português e inglês: pode rejeitar textos legítimos e não cobre todas as paráfrases, codificações ou ataques. JSON e separação de papéis não garantem isolamento semântico da LLM. Não há garantia de impedir toda prompt injection nem verificação factual de toda prosa livre. A proteção descrita se aplica ao chat e à demonstração que usa assistant.reply; os scripts de comparação em backend/experiments mantêm seus prompts e fluxos próprios.

As regressões adversariais estão em [tests/test_security.py](tests/test_security.py), com serviços simulados. Executar na raiz:

    .venv/bin/python -m pytest backend/tests/test_security.py -q

## Executar

Requer Python 3.11+ e [Ollama](https://ollama.com). Na raiz do repositório:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
cp backend/.env.example backend/.env
```

Em `backend/.env`, preencha `SUPABASE_URL` e `SUPABASE_PUBLISHABLE_KEY` com os valores públicos de `web/dist/config.mjs`. Use `SUPABASE_CATALOG_TABLES=passeios,sessoes_cinema,eventos_brasilia` para reunir as fontes `catalogTables` e `catalogEventTable` do site no chat. A lista prevalece sobre a configuração individual `SUPABASE_CATALOG_TABLE` / `catalogTable`.

A lista também aceita `passeios_catalogo`. Configure as mesmas fontes no site e no backend e garanta leitura pública das tabelas habilitadas. Códigos de passeios devem ser únicos entre fontes. Sessões recebem o prefixo `CIN-` seguido do UUID remoto.

### Sessões de cinema

A API lê `sessoes_cinema` diretamente, com `publicado=eq.true`, ordenação estável e paginação completa. O CSV local não é fonte de dados da aplicação. O catálogo combina as redes comerciais da Ingresso.com com a programação oficial do **Cine Drive-in de Brasília** (coletado diretamente da API oficial `cinedrivein.com` com áudio via FM 88.7 MHz e mapeado regionalmente para o Plano Piloto no `EventsAgent`). Sessões que já começaram são excluídas, considerando `America/Sao_Paulo`. Duração zero significa desconhecida. A data, o horário e o período da sessão são fixos e validados novamente no roteiro.

A recuperação de cinema é textual: cruza palavras do título, cinema, gênero, classificação e endereço, e aceita filtros por data ISO ou `DD/MM`, hoje/amanhã, dia da semana, horário (`19h30` ou `19:30`) e período. Datas livres recebem prioridade na ordenação. A busca favorece variedade de filmes/cinemas; não representa uma listagem exaustiva da programação na resposta do chat. Perguntas complexas ou sinônimos ainda podem não recuperar os registros desejados. `/api/retrieve` identifica `retrieval_method=catalog_text`, `similarity=null` e a contagem de termos em `text_score`; nenhum vetor ou similaridade é fabricado. Nas respostas informativas, `cinema_references` contém as sessões consultadas, preenchidas diretamente pelo servidor; a interface mostra horário, inteira e fonte mesmo se o modelo retornar apenas uma introdução. Essas referências não adicionam passeios à agenda.

O orçamento usa `preco_inteira`, incluindo a taxa online informada pela fonte. `preco_meia_estimado` é mostrado como estimativa do BSBora e não reduz o orçamento. Sem preço de inteira, a sessão pode ser consultada, mas não entra no roteiro. Região administrativa, acessibilidade e adequação infantil ficam desconhecidas, pois esses campos não existem na tabela; classificação Livre não confirma adequação para crianças.

Cinema não exige migração adicional, chave Secret ou índice vetorial. A indexação automática considera somente as fontes `passeios` / `passeios_catalogo` habilitadas. Os comandos de indexação descritos abaixo continuam exclusivos dessas tabelas; para uso manual com várias fontes configuradas, selecionar uma única tabela de passeios nas duas variáveis de ambiente durante a execução. Na busca combinada, os resultados são intercalados por fonte, sem comparar pontuações textuais com cosseno.

Conferir se o Ollama está em execução e se o modelo está instalado:

```sh
ollama list
```

Se ainda não estiver instalado, baixar uma vez:

```sh
ollama pull qwen2.5:3b
```

Se o Ollama não estiver rodando pelo aplicativo, executar `ollama serve` em outro terminal. Então iniciar o site e a API juntos:

```sh
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Abrir **http://127.0.0.1:8000**. A documentação interativa fica em **http://127.0.0.1:8000/docs**. O frontend usa `assistantMode: 'local'` e `assistantEndpoint: '/api/chat'`. Se o site já estiver aberto em `http://localhost:4173` ou `http://127.0.0.1:4173`, o chat encaminha a chamada à porta `8000` do mesmo hostname. Servir apenas `web/dist` com `python -m http.server` não inicia a API; manter o FastAPI em execução.

Para experimentar: marcar um dia futuro na agenda, ajustar grupo e saldo, abrir o chat e pedir “Quero um roteiro de natureza no meu dia livre”. Depois continuar com “Prefiro cultura”. O histórico recente acompanha a conversa e permanece somente na memória da página. Recarregar limpa esse histórico.

## Validar o Supabase antes da conversa real

1. Conferir a tabela escolhida, a política de leitura e pelo menos um registro publicado conforme o [guia do banco](../supabase/README.md).
2. Confirmar que o site exibe esses passeios e suas fontes.
3. Conferir `GET /api/health`: o campo `status` indica apenas configuração presente, sem comprovar conexão com o Supabase ou modelo carregado.
4. Pedir um roteiro no chat e conferir os códigos, datas, fontes e total de entradas retornados.

Falhas de rede, tabela ausente ou catálogo vazio não são substituídos por dados fictícios. A API não executa migrações nem altera o catálogo original. Com a indexação automática habilitada e a chave Secret configurada, ela mantém somente o índice derivado atualizado em segundo plano.

Para testar **sem Supabase**, definir explicitamente `CATALOG_SOURCE=demo` no `backend/.env` e `catalogSource: 'demo'` em `web/dist/config.mjs`. Esse modo usa os seis locais inventados de `web/dist/catalogo-demo.json` e identifica as respostas como demonstração. O chat recusa fonte ou tabela divergentes entre site e backend. Retornar ambos para Supabase antes da validação real.

## Trocar o modelo

### Testar a DeepSeek no chat

Crie uma chave no painel de API da DeepSeek e acrescente estas variáveis ao `backend/.env` existente. Guarde a chave nesse arquivo ignorado pelo Git ou no ambiente do servidor. [Painel de chaves](https://platform.deepseek.com/api_keys)

```dotenv
CHAT_PROVIDER=deepseek
DEEPSEEK_MODEL=deepseek-flash
DEEPSEEK_API_KEY=<sua chave>
```

Reinicie a API em `127.0.0.1` e abra `/api/health`. O campo `provider` deve mostrar `deepseek`. Faça um pedido como “Sugira passeios culturais no Plano Piloto” para testar uma chamada real. O evento `chat_response` deve mostrar `model_called: true`, `provider: deepseek` e `status_code: 200`. O campo `usage` nesse evento registra os tokens de entrada, cache e saída quando a DeepSeek os informa. Confira o custo cobrado no painel de uso. [Painel de uso](https://platform.deepseek.com/usage)

O chat usa o modo JSON com raciocínio desativado e limite de 2.048 tokens de saída por chamada. O backend valida a resposta e o roteiro. Para o teste, use perfil e histórico fictícios. O pedido, o histórico recente, o contexto do perfil e os registros recuperados compõem a entrada enviada à DeepSeek. [Modo JSON](https://api-docs.deepseek.com/guides/json_mode/)

Com `CHAT_PROVIDER=deepseek`, Planejador, Eventos e Financeiro também usam `DEEPSEEK_MODEL` nas tarefas que dependem de LLM. Para comparar o mesmo fluxo com o Qwen, use `CHAT_PROVIDER=ollama` e reinicie a API. O Ollama serve os embeddings nos dois casos.

### Modelo local no Ollama

Alterar `OLLAMA_MODEL` no `backend/.env` para outro modelo instalado com suporte a chat e JSON estruturado. `qwen2.5:3b` é o padrão da equipe desde a Semana 3, escolhido por responder dentro do limite de 5 s do RNF07 ([ADR-003](../documentos/ADRs/ADR-003-busca-web-complementar.md)); `qwen3:8b` também funciona, mas é mais lento. A API usa o [endpoint de chat do Ollama](https://docs.ollama.com/api/chat), com `stream: false`, temperatura zero e `think: false`. O tempo de resposta e a memória necessária dependem da máquina.

`OLLAMA_TIMEOUT_SECONDS` controla a espera da API; o padrão é 120 segundos. O site espera até 135 segundos; se aumentar o limite do backend acima disso, ajustar também o timeout em `web/dist/assistant.mjs`. `OLLAMA_NUM_CTX` define o contexto local, inicialmente 16384 tokens. Os limites de saída e validações continuam sendo aplicados pelo backend.

O [JSON Schema enviado em `format`](https://docs.ollama.com/capabilities/structured-outputs) orienta a estrutura. Limites extensos de strings são aplicados pelo Pydantic após a geração para evitar incompatibilidade de gramática no runtime local. Resposta incompleta, JSON inválido ou roteiro inconsistente geram erro explícito; não há resposta simulada automática para substituir o LLM.

## Embeddings — primeiro passo

O projeto usa **`embeddinggemma:300m` como candidato inicial de embeddings**, separado de `OLLAMA_MODEL`, que continua sendo o modelo de conversa. A qualidade da recuperação em português ainda será avaliada com o catálogo. Segundo a [página do modelo no Ollama](https://ollama.com/library/embeddinggemma), o download ocupa aproximadamente 622 MB e exige Ollama 0.11.10 ou posterior.

Com o Ollama em execução, instalar uma vez:

```sh
ollama pull embeddinggemma:300m
ollama show embeddinggemma:300m
```

Adicionar ao `backend/.env` existente (também disponível no `.env.example`):

```dotenv
OLLAMA_EMBEDDING_MODEL=embeddinggemma:300m
OLLAMA_EMBEDDING_DIMENSIONS=768
OLLAMA_EMBEDDING_TIMEOUT_SECONDS=120
```

Esses são os padrões quando as variáveis não estão preenchidas. Com `EMBEDDINGS_URL` e `EMBEDDINGS_API_TOKEN` vazios, os embeddings usam `OLLAMA_URL`. `OLLAMA_EMBEDDING_DIMENSIONS` define a dimensão esperada na resposta do Ollama. Ao trocar o modelo, conferir a dimensão nativa.

Na raiz, com o ambiente Python ativado, verificar a integração sem acessar o Supabase ou o Qwen:

```sh
python -m backend.embeddings
```

O comando gera vetores para dois textos sintéticos em português e imprime `status`, `model`, `dimensions`, `vectors` e `norms`. O resultado esperado é `status: "ok"`, dois vetores e dimensão 768; `norms` mostra o comprimento de cada vetor. Falhas retornam código de saída 1 e uma mensagem no terminal.

O cliente reutilizável em `backend/embeddings.py` usa a [API `/api/embed`](https://docs.ollama.com/api/embed), aceita lotes e preserva a ordem dos textos. Envia `truncate: false` para recusar entradas que excedam o contexto do modelo. Valida quantidade, dimensão e valores finitos, rejeita vetores nulos e informa erros de conexão, timeout, modelo ausente ou resposta inválida.

Em 05/11/2026, o modelo foi instalado nesta máquina e o comando real retornou `status: "ok"`, dois vetores de 768 dimensões e normas 1,0. Os 56 testes do backend passaram, incluindo os casos de embeddings e os testes existentes do chat.

### Usar uma VPS para embeddings

Configure as duas variáveis no ambiente do backend ou no seu `backend/.env` local.

```dotenv
EMBEDDINGS_URL=https://embeddings.exemplo.com
EMBEDDINGS_API_TOKEN=<token do proxy>
```

Use a origem HTTPS do proxy com certificado válido e o token sem o prefixo `Bearer`. O proxy deve exigir `Authorization: Bearer <token>` em `POST /api/embed` e `GET /api/tags`. Mantenha o Ollama da VPS no loopback, atrás do proxy. `OLLAMA_URL` é o endereço HTTP local usado quando `CHAT_PROVIDER=ollama`.

Execute `python -m backend.embeddings` para confirmar que a VPS gera vetores de 768 dimensões. Com o catálogo Supabase configurado e indexado, execute `python -m backend.retrieval "Quero visitar a Catedral Metropolitana de Brasília"` para consultar uma tabela de passeios e conferir o `model_digest`. Para reaproveitar o índice, o modelo remoto `embeddinggemma:300m` deve ter o digest registrado no índice. Se o digest mudar, alinhe a versão do modelo ou reindexe com o modelo que atenderá às consultas.

## Documentos de busca — segundo passo

`backend/search_documents.py` transforma cada passeio publicado em um documento, usando os campos compartilhados por `passeios` e `passeios_catalogo`. Na raiz do projeto:

```sh
.venv/bin/python -m backend.search_documents
```

O comando lê a fonte e a tabela de `backend/.env` e grava `dados/busca/documentos.json`. A leitura do Supabase usa a chave pública já configurada e consulta somente publicados, ordenados por código, com [paginação por limite e deslocamento](https://docs.postgrest.org/en/stable/references/api/pagination_count.html#query-parameters) até receber uma página vazia. O deslocamento avança pela quantidade efetivamente recebida, mesmo quando o servidor reduz o tamanho das páginas. A exportação pode incluir mais de 200 passeios. O chat Supabase consulta o índice diretamente, sem carregar essa coleção completa.

Cada documento contém:

- `document_id`: identidade estável por fonte, tabela e código, como `supabase:passeios:BSB-001`.
- `title` e `content`: nome e texto em português com descrição, categoria, região, endereço, ambiente, adequação infantil, acessibilidade, horários, preços, regras e duração.
- `metadata`: os campos originais validados do passeio, inclusive `codigo`, `fonte_url`, `verificado_em` e `publicado`; os preços são serializados como strings decimais e ausências como `null`.
- `processing_version`: `passeio-documento-v1`, identificando o formato de transformação.
- `content_hash`: SHA-256 de uma representação JSON canônica da identidade, versão, texto e metadados. Alterações na fonte ou data de verificação também mudam o hash, mesmo que o texto de busca seja igual.

O texto normaliza espaços e preserva acentos e conteúdo completo, sem abreviações. Campos ausentes aparecem como não informados. `adequado_criancas` distingue `true`, `false` e `null`; preços desconhecidos não viram zero nem gratuidade. Faixas de preço invertidas, durações inválidas e códigos duplicados impedem a exportação.

O arquivo contém `document_count` e a lista `documents`, com ordem determinística por código e sem timestamps de execução. A mesma base e versão produzem o mesmo arquivo. Se o catálogo estiver vazio, o resultado registra zero documentos. Falhas de leitura ou validação retornam código de saída 1 e preservam a exportação anterior; a gravação só substitui o arquivo depois de preparar a coleção completa. O arquivo padrão é ignorado pelo Git e deve ser regenerado quando o catálogo mudar.

Para testar com os seis exemplos fictícios, sem acessar serviços, escolher explicitamente o modo de demonstração e um arquivo separado:

```sh
.venv/bin/python -m backend.search_documents --source demo --output /tmp/bsbora-documentos-demo.json
```

Esses documentos usam `demo:catalogo-demo:<codigo>` e incluem a identificação de demonstração no texto. `--source supabase` força a leitura real somente nesta execução, sem editar o `.env`. `--output` permite escolher outro destino, relativo ao diretório de execução.

Esta etapa gera somente documentos locais. Não chama o Ollama, não grava no Supabase e não modifica a recuperação do chat. Um documento longo é preservado integralmente: a compatibilidade com o contexto do modelo será conferida na geração dos vetores com truncamento desativado. A exportação é uma leitura paginada, sem transação de snapshot; se a curadoria mudar registros durante a leitura, regenerar antes da indexação.

Em 05/11/2026, a exportação real de `supabase/passeios` gerou 10 documentos em `dados/busca/documentos.json`. Foram conferidas a identidade dos registros e a preservação da fonte, data de verificação e adequação infantil desconhecida. Os 79 testes do backend passaram, incluindo paginação acima de 200 registros, campos ausentes, alterações de hash e preservação do arquivo anterior em caso de falha.

## Gerar e armazenar vetores — terceiro passo

`backend/index_catalog.py` consulta novamente os passeios publicados, transforma os documentos e gera embeddings em lotes. Ele usa `embeddinggemma:300m`, 768 dimensões e o formato `title: <nome> | text: <documento>`, recomendado na [documentação do modelo](https://huggingface.co/google/embeddinggemma-300m#prompt-instructions). A versão `embeddinggemma-retrieval-v1` também define o prefixo de consulta `task: search result | query: <pergunta>`, disponível para a próxima etapa em `query_input`.

Antes da primeira gravação, aplicar **somente** a [migração do índice](../supabase/migrations/20261105000100_criar_indice_passeios.sql) no SQL Editor do mesmo projeto do catálogo. Ela cria `public.passeios_busca`, habilita `vector` e instala a função de sincronização. Não executar todas as migrações antigas sobre um projeto já configurado.

Configurar no `backend/.env` uma [chave Secret do Supabase](https://supabase.com/docs/guides/api/api-keys), obtida nas configurações de API do projeto:

```dotenv
SUPABASE_SECRET_KEY=sb_secret_SUBSTITUIR
```

A chave é lida pelo comando de indexação e pelo processo automático no backend, e enviada no cabeçalho `apikey` das operações do índice. Não vai ao navegador, Ollama, documentos, arquivos SQL ou relatórios. A leitura do catálogo continua usando a chave pública. Esta versão aceita chaves `sb_secret_...`; não aceita a chave pública para escrita.

Com a migração aplicada e o Ollama em execução:

```sh
.venv/bin/python -m backend.index_catalog
```

O comando compara hash, versão do documento, hash do texto enviado, versão dos prefixos, nome e digest do modelo. Reaproveita vetores válidos e gera somente os que mudaram; o digest vem de `/api/tags` e é conferido novamente após a geração para evitar misturar versões do modelo. `--batch-size` ajusta o lote entre 1 e 32 documentos, com padrão 8. A dimensão é validada e o truncamento permanece desativado; erros de lote informam os códigos envolvidos.

A coleção completa é enviada a `sincronizar_passeios_busca` em uma única transação. A função confere os metadados e a quantidade contra o catálogo publicado atual, atualiza os documentos alterados e remove entradas derivadas que saíram daquela tabela de origem. Uma falha reverte a sincronização inteira. Alterações e exclusões no catálogo invalidam imediatamente os vetores correspondentes por trigger. A migração instala os triggers nas tabelas existentes; se a outra tabela de catálogo for criada depois, reaplicar esta migração para instalar seu trigger.

O resultado `status: "stored_and_verified"` só aparece depois de ler novamente o índice e conferir os hashes, o perfil e os valores dos vetores. A leitura admite as pequenas diferenças de precisão de `vector`, que armazena componentes de precisão simples. A tabela tem RLS e acesso restrito ao servidor; a função de recuperação pública será implementada separadamente.

Para gerar e revisar os vetores antes da gravação, ou preparar tudo para aplicar pelo painel:

```sh
.venv/bin/python -m backend.index_catalog --prepare-only
```

Esse modo gera `dados/busca/vetores.json` e `dados/busca/aplicar_indice.sql`, sem escrever no Supabase nem precisar da chave de servidor. O JSON inclui os documentos, vetores e identificação do modelo; pode ser reaproveitado como cache em outra preparação. O SQL contém a migração e a sincronização dos vetores e pode ser executado inteiro no SQL Editor do projeto configurado. Ele representa o catálogo no momento da geração: se a base mudar, gerar novamente. A estrutura e a sincronização usam transações separadas; se a importação falhar, a estrutura poderá existir e os dados da importação serão revertidos.

Os dois arquivos são ignorados pelo Git. Os parâmetros `--vectors` e `--sql` permitem outros caminhos, relativos ao diretório de execução. Este comando não usa os exemplos fictícios, não muda os passeios do catálogo e não conecta a recuperação vetorial ao Qwen.

Em 05/11/2026, a preparação real gerou os 10 vetores de 768 dimensões com norma 1,0. O SQL completo foi executado em PostgreSQL 16.2 com pgvector 0.6.2 temporário: armazenou os 10 vetores e passou pelo [script de validação do índice](../supabase/tests/verificar_indice.sql). Também foram conferidos o isolamento entre as duas tabelas de origem, catálogo vazio e invalidação por exclusão. Os 99 testes do backend passaram.

Após a aplicação do SQL no Supabase remoto, o comando real retornou `status: "stored_and_verified"`, com `stored: 10`, `written: 0`, `removed: 0`, `generated: 0` e `reused: 10`. A leitura após a sincronização confirmou os hashes, o perfil e os valores dos 10 vetores armazenados; a execução reaproveitou todos os vetores e não regravou documentos idênticos.

### Indexação automática enquanto a API estiver ligada

Ao iniciar a API, `backend/auto_index.py` verifica o catálogo e repete a verificação **30 segundos após o fim de cada execução**. Um passeio publicado com `publicado=true` é incluído na próxima sincronização; alterações em passeios publicados também são reindexadas. A despublicação e a exclusão continuam removendo o documento imediatamente pelo trigger do banco.

A automação vem habilitada por padrão. Requer as migrações do índice já aplicadas, `CATALOG_SOURCE=supabase`, conexão pública configurada, `SUPABASE_SECRET_KEY` válida no ambiente do backend e Ollama acessível com `embeddinggemma:300m`. No modo `demo` ou sem credencial de servidor válida, não inicia o indexador; a API continua funcionando. A ausência da credencial gera um aviso no terminal.

As opções de `backend/.env` são:

```dotenv
AUTO_INDEX_ENABLED=true
AUTO_INDEX_INTERVAL_SECONDS=30
```

Reiniciar a API após ajustar a configuração:

```sh
.venv/bin/python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Não é necessário executar o comando manual após cada publicação. O processo reutiliza vetores válidos, evita gravações quando nada mudou e não gera arquivos de exportação. Cada processo da API executa uma sincronização por vez e cancela a tarefa ao encerrar; para o uso local, manter uma única instância. O comando manual e `--prepare-only` continuam disponíveis.

Em caso de falha no Supabase, Ollama ou sincronização, registra um aviso e tenta novamente após o intervalo. A próxima sincronização bem-sucedida imprime `Índice atualizado e verificado`. Se o catálogo mudar durante a geração, a validação do banco impede gravar uma coleção desatualizada, e o processo tenta novamente. Enquanto a cobertura estiver incompleta, a busca pode retornar `index_not_ready`.

O computador e a API precisam estar ligados; o Ollama precisa estar disponível para verificar o modelo e gerar novos vetores. Ao reiniciar, a primeira verificação também processa alterações feitas enquanto a API estava desligada. O intervalo é o tempo entre execuções, não uma garantia de publicação em 30 segundos: geração de vetores e novas tentativas podem aumentar a espera.

## Recuperação vetorial e chat — quarto passo

Aplicar a [migração 20261105000200](../supabase/migrations/20261105000200_buscar_passeios.sql) após a migração do índice. Ela adiciona `buscar_passeios`, acessível com a chave pública. A tabela de vetores e a sincronização continuam restritas ao servidor. A busca usa [similaridade de cosseno](https://github.com/pgvector/pgvector#querying), com consulta e documentos do mesmo modelo, digest, dimensão e versões de processamento.

O backend em `backend/retrieval.py` gera o vetor da pergunta e consulta a função do Supabase. A resposta contém somente documentos publicados e compatíveis com os dados atuais do catálogo. A função confere publicação, metadados, perfil e cobertura do índice em um único snapshot; o backend também confere a identidade, texto, hash, perfil, pontuações, ordem e duplicatas antes de usar as evidências.

Os parâmetros no `.env` são:

```dotenv
RETRIEVAL_MATCH_COUNT=3
RETRIEVAL_MIN_SIMILARITY=0.3
```

O limite aceita 1 a 10 resultados. O limiar aceita valores finitos entre -1 e 1 e se aplica à similaridade de cosseno; não é uma probabilidade de acerto. **O padrão é 0,3, ajustado com perguntas reais de demonstração; a calibração em um conjunto de avaliação separado continua pendente.** O limite anterior de 0,5 descartava pedidos válidos como “Quero um passeio ao ar livre” (0,3291) e “Quais passeios você recomenda?” (0,3132). Se o `.env` já definir `RETRIEVAL_MIN_SIMILARITY=0.5`, atualizar para `0.3` e reiniciar a API.

Por padrão, a consulta usa somente a pergunta atual. Para referências explícitas como “esse passeio” ou continuações curtas como “E o endereço?”, acrescenta até 300 caracteres da última pergunta do usuário. Não junta todo o histórico nem inclui respostas do assistente na consulta. Essa regra é uma heurística e ainda exige avaliação com mudanças de assunto e referências ambíguas. As preferências do perfil continuam disponíveis para a conversa e para as validações do roteiro, sem alterar a ordenação por similaridade.

Os três atalhos da interface recebem contexto explícito somente na consulta vetorial: “Quero gastar pouco” busca passeios gratuitos ou baratos no DF; “Quero natureza” busca parques e passeios ao ar livre; “Quero cultura” busca passeios culturais. A mensagem original continua sendo enviada ao Qwen, e o texto efetivamente buscado aparece em `effective_query`. Essa expansão não se aplica a perguntas arbitrárias nem usa o histórico de outro assunto. Saudações simples, como “Olá” e “Bom dia”, recebem uma pergunta inicial sobre preferências sem exigir evidências do catálogo e sem chamar serviços externos.

Para inspecionar a recuperação sem chamar o Qwen:

```sh
.venv/bin/python -m backend.retrieval "Quero visitar a Catedral Metropolitana de Brasília"
.venv/bin/python -m backend.retrieval "Quero um passeio ao ar livre" --min-similarity 0.4 --match-count 3
```

O resultado JSON inclui pergunta efetiva, modelo/digest, versões, parâmetros, contagens, tempo, documentos, fontes e pontuações. Também existe `POST /api/retrieve`, com `{"message":"Quero visitar a Catedral","history":[]}`; a tabela e a fonte vêm da configuração do backend. A inspeção não usa a chave Secret, não gera respostas com o Qwen e não altera o banco.

`POST /api/chat` agora usa essa mesma recuperação no modo Supabase e envia ao Qwen somente os passeios recuperados. Nenhum registro é acrescentado para completar o limite. Se não houver correspondência acima do limiar, retorna um pedido de esclarecimento com roteiro vazio, sem chamar o Qwen. Catálogo vazio tem resposta própria. Índice incompleto, desatualizado ou incompatível e falhas de infraestrutura geram erro explícito, sem retorno à busca textual nem aos exemplos fictícios.

O modo `demo` continua explicitamente separado, com seus seis exemplos e recuperação textual local. Os módulos de catálogo, erros e formato dos embeddings foram separados para que indexação e recuperação compartilhem os mesmos contratos sem depender do chat. A integração vetorial com o Qwen foi ativada nesta etapa por solicitação do usuário; a avaliação sistemática prevista no passo 5 continua pendente.

Em 05/11/2026, a migração foi aplicada no Supabase e a inspeção real recuperou apenas `PSS-002` para a pergunta sobre a Catedral (similaridade 0,6779) e apenas `PSS-007` para o Parque da Cidade (0,5281), com limiar 0,5. Uma pergunta sobre receita de bolo retornou `no_match`. No teste HTTP completo, o Qwen respondeu ao endereço da Catedral a partir da evidência recuperada; a pergunta fora do domínio retornou roteiro vazio sem chamar o Qwen. O relatório local está em `dados/busca/verificacao_recuperacao.json`, ignorado pelo Git. Os 132 testes do backend e os testes SQL em PostgreSQL/pgvector passaram. São verificações de integração, sem substituir o conjunto de avaliação e a calibração do limiar.

## Contrato

`POST /api/chat` recebe:

- `message`: pedido atual, até 1000 caracteres.
- `history`: até 12 mensagens recentes, apenas `user` e `assistant`. Para limitar o contexto do modelo local, a inferência recebe as seis últimas, com até 1500 caracteres cada; campos extensos do catálogo também são abreviados somente no prompt.
- `catalog_source` e `catalog_table`: fonte e tabela selecionadas no site.
- `context`: mês, participantes, região de partida, interesses, presença de crianças, saldo em centavos, dias livres e períodos ocupados.
- `agent_planning` e `transport` indicam que o cliente quer o fluxo multiagente para pedidos de roteiro e informam o meio de transporte do perfil. A interface do site envia `agent_planning: true`.

Retorna `message`, `itinerary`, `calendar_dates`, `total_entradas_centavos`, `warnings`, `catalog_source`, `schedule_requested`, `required_context_month` e `observability`. Cada etapa inclui código, nome, data, período, motivo, endereço, funcionamento cadastrado, duração, entrada para o grupo, regras de preço, fonte e data do registro.

Pedidos de roteiro de um dia, como “Monte um roteiro cultural para amanhã”, usam as fases de planejamento e detalhamento com Eventos, Financeiro e Planejador. O chat considera o saldo do mês e usa o próximo dia livre quando o pedido não traz data. Se nenhum dia estiver disponível, pede uma data na conversa. `planner_itinerary: true` identifica o roteiro detalhado em `message` para download. O pedido de roteiro gera uma sugestão, e as instruções explícitas de agendamento seguem o fluxo de inclusão na agenda.

Pedidos explícitos como “marque o Parque da Cidade no dia 14 à tarde” usam a data informada como disponibilidade, sem exigir marcação manual no calendário. `schedule_requested` autoriza a interface a incluir as etapas; perguntas informativas, negativas e pedidos de sugestão não autorizam inclusão. Se faltar a data, o chat pergunta e aceita a resposta na conversa. Para uma data de outro mês, `required_context_month` solicita o saldo e os conflitos daquele mês; a interface refaz a chamada automaticamente, antes da inferência.

O modelo recebe a ação, as datas e o período solicitados. Se responder apenas com instruções manuais, o backend monta etapas a partir dos passeios recuperados, preservando preços, adequação infantil, sessões fixas, períodos ocupados e limite de entradas. A interface consulta os códigos no catálogo publicado e valida novamente o roteiro inteiro com o perfil e a agenda atuais, incluindo o transporte simulado. Só então salva os passeios, os dias livres e o histórico no navegador. Uma falha não inclui etapas parcialmente; uma conversa apagada enquanto a resposta está pendente não altera a agenda.

### Tempo de resposta e observabilidade

Cada resposta do chat inclui metadados medidos pelo backend com relógio monotônico, em milissegundos:

```json
"observability": {
  "request_id": "identificador único da chamada",
  "total_elapsed_ms": 1500.0,
  "model_called": true,
  "model_elapsed_ms": 1250.0
}
```

`total_elapsed_ms` mede o processamento da conversa, incluindo busca, preparação do prompt, chamada ao modelo e validação do roteiro. Não inclui transporte entre navegador e API nem renderização. `model_elapsed_ms` mede a chamada HTTP ao Ollama e a leitura/validação da resposta estruturada, incluindo eventual carregamento do modelo. Não representa apenas o tempo de geração de tokens. Saudações, consultas de datas e respostas sem evidência suficiente usam `model_called: false` e `model_elapsed_ms: null`.

O rodapé da mensagem mostra o tempo total e os tempos acumulados de A-Planejador, A-Eventos e A-Financeiro nas duas fases do roteiro. Os campos `planejador_elapsed_ms`, `eventos_elapsed_ms` e `financeiro_elapsed_ms` ficam em `observability`. O valor `null` aparece como “Não acionado”. Nos roteiros multiagente, `model_elapsed_ms` soma as consultas ao Ollama e o mesmo `request_id` correlaciona os eventos dos agentes com a resposta do chat. Os metadados ficam no histórico local, separados do texto e do contexto enviado nas próximas perguntas.

O terminal da API recebe um evento JSON `chat_response` por chamada, pelo logger `uvicorn.error` em nível `INFO`, com os mesmos metadados, `status_code`, `provider`, `model` e `catalog_source`. O `request_id` identifica a resposta e seu evento. Falhas de busca, respostas inválidas e timeouts também registram duração e status no log; o contrato HTTP de erro continua usando `detail`. Os eventos não incluem mensagens, histórico ou credenciais. A coleta e retenção dos logs ficam a cargo do ambiente que executa a API.

`calendar_dates` contém datas consultadas no formato `YYYY-MM-DD`, inclusive quando `itinerary` está vazio. A interface apresenta essas datas em texto, com dia numérico, mês por extenso e ano numérico (por exemplo, “14 de novembro de 2026”). Perguntas simples sobre datas explícitas, hoje/amanhã, dias livres, dias da semana e meses são resolvidas sem consultar o catálogo ou o Ollama. Datas sem ano usam o ano do mês selecionado; “dia 14” usa esse mês. Perguntas sobre locais e passeios continuam consultando o catálogo e podem incluir datas retornadas pelo modelo. Consultar uma data fora dos dias livres não permite incluir um passeio nela automaticamente.

Um roteiro solicitado como sugestão permanece informativo. Um pedido explícito para marcar ou adicionar passeios permite a inclusão automática em “Meu mês”, após as validações da interface. Não há reserva de ingressos nem cálculo real de rotas.

## Limites desta etapa

- Recuperação por cosseno no Supabase, com até três evidências por padrão e limiar de 0,3. O ajuste com perguntas de demonstração não substitui um conjunto de avaliação separado; a calibração sistemática ainda precisa ser concluída. O modo de demonstração usa recuperação textual sobre os seis exemplos fictícios.
- Datas e saldo vêm das escolhas locais do site. Não há autenticação ou persistência da conversa, nem comprovação de dados de perfil no servidor.
- O custo considera **somente entradas**, pelo maior valor cadastrado para cada participante. Não confirma descontos infantis, transporte, alimentação ou extras. Preço ausente não vira gratuidade; impede inclusão no roteiro.
- Dias e períodos livres são conferidos; o funcionamento real e o deslocamento entre locais ainda exigem confirmação. O texto conversacional e as justificativas ainda podem conter erros e precisam ser avaliados; validar o JSON não comprova todos os fatos gerados.
- `OLLAMA_URL` aceita apenas loopback HTTP. A opção `EMBEDDINGS_URL` usa um proxy HTTPS autenticado para embeddings. Com `CHAT_PROVIDER=deepseek`, o chat usa a API remota para geração. Em modo Supabase, a leitura do catálogo também acessa um serviço remoto.
- Execução de desenvolvimento em `127.0.0.1`. Publicação exige definir hospedagem do modelo/backend, autenticação e limites de uso. Um site acessado em outro dispositivo não passa a alcançar o Ollama desta máquina automaticamente.

## Agente Financeiro

`POST /api/agents/financial/evaluate` avalia entradas, transporte, alimentação e
outros gastos, distinguindo cobrança por pessoa ou pelo grupo. Recebe orçamento e
valores em centavos inteiros e devolve custos discriminados, saldo, excesso,
restrições para revisão e um dos estados `aprovado`, `revisao_necessaria` ou
`dados_insuficientes`.

O cálculo é determinístico em Python e está integrado às duas fases do Planejador,
com seleção somente de opções aprovadas, revisão limitada e reavaliação do plano B.
O site consome essas rotas na área **Planejar com custos** (`#financeiro`), com
composição, estimativas, pendências e seleção somente de aprovados. O chat usa
as duas fases do Planejador para pedidos de roteiro e apresenta a primeira opção aprovada.
Consulte o
[contrato e exemplos](agents/README.md).

## Eventos na recuperação e no fluxo financeiro

O chat consulta `eventos_brasilia` pelo adaptador de eventos. O backend também aceita
`eventos_sympla` e reúne as duas fontes pelo `id_evento` quando ambas estão ativas.
O adaptador pode consultar os snapshots locais se a API de eventos estiver indisponível.

As duas buscas aplicam os mesmos filtros de data, início do evento, região administrativa
e preço antes de ordenar candidatos. A gratuidade depende de `gratuito=true`. Para
um limite em reais, a consulta informativa seleciona eventos com preço inicial
anunciado dentro do limite. O valor final depende das condições na fonte.

`EVENT_RANKING=hybrid` é o padrão e combina cobertura lexical (25%) e similaridade
por cosseno (75%) no chat. `EVENT_RANKING=text` seleciona a busca por palavras.
Candidatos sem palavras em comum
precisam atingir `RETRIEVAL_MIN_SIMILARITY`. O Ollama gera vetores locais com cache
em memória. Em caso de falha do Ollama, a busca usa palavras e registra
`event_ranking=text_fallback` em `/api/retrieve`.

Para repetir a comparação das três primeiras sugestões no catálogo de eventos:

```sh
python -m backend.experiments.compare_event_retrieval
```

Em 1º de dezembro de 2026, 14 consultas avaliadas sobre os mesmos 581 eventos retornaram
14 opções relevantes no modo textual e 16 no híbrido. O primeiro resultado foi relevante
em 8 e 11 consultas, respectivamente. Das sugestões retornadas, 5 textuais e 8 híbridas
ficaram fora do tema segundo a avaliação. Os dois modos respeitaram todos os filtros e
retornaram zero sugestões nos três casos sem opção compatível. A geração inicial de vetores
e a primeira ordenação levaram 8,1 s. Após a primeira consulta, a mediana híbrida foi de 103 ms,+medida após carregar o catálogo. [Resultados por consulta](../output/event-retrieval-comparison-2026-12-01.json)

Um preço de evento anunciado como "a partir de" permanece somente como mínimo:
o máximo fica desconhecido. O Financeiro retorna `dados_insuficientes` até haver
tarifa aplicável ou teto confirmado. Apenas `gratuito=true` confirma entrada de
valor zero. Nos testes do fluxo com carro e aplicativo, o Transporte entrega
centavos para o grupo e o trecho `ida_e_volta` é contabilizado uma única vez.

## Testes

```sh
python -m pytest backend/tests -q
node --test web/tests/*.test.mjs
```

Os testes automatizados usam serviços simulados e verificam o contrato HTTP, histórico, leitura de publicados, erros do Supabase/Ollama, preços desconhecidos, orçamento acumulado, datas, conflitos, crianças, fonte/tabela divergentes e tratamento no frontend. Não exigem baixar ou carregar um modelo. O teste com o modelo real deve ser feito separadamente no chat; o tempo de resposta varia por máquina.

Os testes de embeddings também usam Ollama simulado e conferem envio em lote, configuração independente do chat, recusa de truncamento e falhas de infraestrutura ou vetores inválidos. A verificação com o modelo real é executada separadamente por `python -m backend.embeddings`.

Nesta implementação, `qwen3:8b` foi exercitado no Ollama local com o catálogo fictício: uma primeira resposta pediu a escolha do local e a continuação retornou uma etapa válida para o dia livre, com fonte e entrada preenchidas pelo backend. As duas respostas levaram aproximadamente 14 s e 11 s nesta máquina. Isso confirma a integração local, sem comprovar funcionamento com o catálogo remoto ou substituir a avaliação da qualidade das respostas. Não houve nova validação visual em navegador.

Depois, a leitura real do Supabase confirmou 10 passeios publicados. Duas perguntas por HTTP, sobre o Parque da Cidade e a Catedral Metropolitana, com crianças no perfil e adequação infantil ausente, receberam respostas diferentes do Qwen e nenhuma etapa de roteiro indevida. Também foi conferido o encaminhamento do chat da origem local na porta `4173` para a API na porta `8000`, com resposta JSON e permissão CORS. Os testes automatizados passaram: 28 no backend e 24 no frontend. A avaliação visual e a revisão da qualidade das respostas permanecem etapas próprias.
