# Estratégias de chunking, embeddings e banco vetorial

[← Semana 2](../README.md) · [Índice da entrega](README.md) · [Plano de entregas](plano-entregas-rag.md)

**Referência:** código inspecionado em 05/11/2026. As configurações descritas são padrões do código; o ambiente pode sobrescrevê-las. A qualidade da recuperação ainda precisa de avaliação sistemática.

## Chunking implementado

Para lugares fixos, a unidade de recuperação é **um documento completo por passeio publicado**. A implementação está em [search_documents.py](../../../backend/search_documents.py), com versão `passeio-documento-v1`.

| Aspecto | Comportamento atual |
| --- | --- |
| Unidade | Uma ficha de passeio vira um documento/chunk. |
| Tamanho | Variável conforme os campos cadastrados; não há janela fixa de tokens. |
| Sobreposição | Não há sobreposição entre documentos. |
| Conteúdo | Nome, descrição, categoria, região, endereço, ambiente, adequação infantil, acessibilidade, horários, preços, regras de preço e duração. |
| Ausências | Textos de informação desconhecida no conteúdo; valores `null` preservados nos metadados. |
| Identidade | `supabase:<tabela>:<codigo>`, estável enquanto a origem e o código forem preservados. |
| Metadados | Campos validados do passeio, incluindo código, URL, data de verificação e publicação. |
| Integridade | SHA-256 calculado a partir de identidade, versão, conteúdo e metadados em JSON canônico. |

A escolha mantém juntas condições que precisam ser interpretadas em conjunto, como preço e regras de gratuidade. Também permite recuperar e rastrear o passeio inteiro sem separar qualificações importantes em trechos diferentes. É adequada como ponto de partida para fichas curtas; sua qualidade será medida sobre as perguntas da entrega.

O texto é montado a partir do catálogo normalizado, não diretamente dos HTML/PDF originais. Portanto, preservar evidências por campo e cópias das fontes na curadoria continua necessário para demonstrar a procedência.

### Documentos extensos e limites

Não existe divisão automática em múltiplos chunks por passeio. O cliente de embeddings envia `truncate: false`; uma entrada extensa deve falhar explicitamente, sem cortar informações silenciosamente. Ainda é necessário medir o tamanho dos documentos do recorte final e registrar eventuais falhas.

Se a base passar a incluir textos longos, propor uma nova versão que separe por seções de significado, preserve condições e mantenha identificador da fonte, seção e posição do trecho. Definir tamanho e eventual sobreposição por avaliação. Esse formato exigirá revisar a unicidade atual de `(catalog_table, codigo)`, a sincronização e os contratos que hoje pressupõem um documento por passeio.

## Embeddings implementados

| Parâmetro | Perfil atual |
| --- | --- |
| Execução | Ollama local, endpoint `/api/embed`. |
| Modelo | `embeddinggemma:300m`. |
| Dimensão | 768 componentes. |
| Entrada do documento | `title: <titulo> | text: <conteudo>`. |
| Entrada da consulta | `task: search result | query: <pergunta>`. |
| Versão das entradas | `embeddinggemma-retrieval-v1`. |
| Truncamento | Desativado. |
| Lotes do indexador | Padrão de 8 documentos, configurável de 1 a 32. |
| Validações | Quantidade, dimensão, componentes finitos e vetor não nulo. |

O perfil está definido em [embedding_profile.py](../../../backend/embedding_profile.py), o cliente em [embeddings.py](../../../backend/embeddings.py) e o fluxo em [index_catalog.py](../../../backend/index_catalog.py).

O nome identifica o modelo configurado; o digest identifica a versão instalada. O indexador verifica o digest antes e depois da geração para evitar misturar versões. Documentos e consultas usam o mesmo modelo, digest, dimensão e versões compatíveis.

O modelo de resposta é separado: o padrão é `qwen3:8b`, configurável. Ele redige a partir do contexto recuperado; não gera os vetores da busca. A adoção do modelo de embeddings deve ser revista se os resultados no domínio e em português forem insuficientes.

### Atualização e reindexação

Os documentos armazenam `content_hash`, versão de processamento, nome/digest do modelo, versão/hash da entrada de embedding e dimensão. Vetores compatíveis podem ser reaproveitados; mudança de conteúdo, metadados ou perfil exige atualização correspondente. Mudar apenas a URL ou a data da fonte também altera o hash do documento.

Alteração ou exclusão de passeio invalida sua entrada derivada por trigger; a despublicação é uma alteração. A sincronização posterior reconstrói os documentos publicados válidos e remove os que saíram da coleção. O indexador automático pode executar enquanto a API está ligada e configurada; o modo manual continua disponível.

## Banco vetorial implementado

O banco é **PostgreSQL no Supabase com a extensão pgvector**. A tabela `public.passeios_busca` armazena documento, metadados, hashes, perfil do modelo, vetor `vector(768)` e data de indexação.

| Componente | Implementação |
| --- | --- |
| Estrutura e sincronização | [Migração 20261105000100](../../../supabase/migrations/20261105000100_criar_indice_passeios.sql). |
| Consulta | [Migração 20261105000200](../../../supabase/migrations/20261105000200_buscar_passeios.sql). |
| Escrita | Função `sincronizar_passeios_busca`, restrita ao servidor, com validação da coleção contra o catálogo e transação. |
| Recuperação | Função `buscar_passeios`, acessível com a credencial pública dentro das regras da função. |
| Similaridade | `1 - distância de cosseno`, com ordenação decrescente. |
| Quantidade | Até 3 documentos por consulta por padrão, configurável. |
| Limiar | Padrão de 0,3 em `backend/config.py`; a execução pode sobrescrever. Ainda precisa de calibração. |
| Validade | Somente documentos de passeios publicados, com metadados atuais e perfil compatível. |

Não há índice aproximado HNSW/IVFFlat nessas migrações. A busca atual calcula similaridade sobre os vetores elegíveis; essa implementação já constitui armazenamento e recuperação vetorial. Otimizações de escala dependem de medições posteriores.

A tabela vetorial e a sincronização são restritas ao servidor. A função de busca faz a verificação de publicação e validade antes de retornar dados. Cobertura incompleta do índice é tratada como indisponibilidade temporária, não como ausência de passeios relevantes.

Similaridade não é probabilidade de acerto. O limiar 0,5 aparece nos registros de integração anteriores; isso não torna esse valor o padrão atual nem uma calibração final. Registrar sempre os parâmetros efetivamente usados.

## Escopo da recuperação por fonte

`passeios` e `passeios_catalogo` usam o caminho semântico. `sessoes_cinema` usa busca textual e filtros de programação; retorna `retrieval_method=catalog_text`, `similarity=null` e `text_score`.

Quando várias fontes estão habilitadas, o código intercala os resultados e identifica o método como `hybrid`. Esse nome descreve a combinação atual de fontes; não significa fusão calibrada entre BM25 e vetores. Não comparar numericamente contagem de termos e similaridade de cosseno.

Para a demonstração vetorial inicial, usar uma única tabela de lugares fixos e avaliar cinema separadamente caso seja incluído. Consultar a [avaliação e demonstração](avaliacao-demonstracao.md) para os registros necessários.
