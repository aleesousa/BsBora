# Semana 2 — Catálogo e primeiro RAG

[← README do projeto](../../README.md)

**Foco:** base de conhecimento e recuperação. **Entregável da semana:** primeiro mecanismo RAG.

O repositório já tem a estrutura SQL do catálogo, uma planilha modelo, exemplos fictícios, leitura de passeios publicados no Supabase e uma API de conversa com Ollama. A recuperação atual usa palavras em comum; a busca semântica e sua avaliação são o próximo incremento da entrega.

A [decisão técnica sobre recuperação semântica local](decisao-rag-semantico-local.md) registra a proposta de embeddings pelo Ollama, armazenamento com `pgvector`, alternativas consideradas, etapas de implementação e critérios de validação.

O documento também está disponível em [PDF](decisao-rag-semantico-local.pdf).

## Frentes de trabalho

| Frente | Trabalho inicial | Como trabalhar em paralelo |
| --- | --- | --- |
| Frontend | Criar cartões de passeios, filtros de categoria e região e a apresentação das fontes. | Usar os [dados fictícios](../../dados/exemplos/passeios.ficticios.json), com os mesmos campos do banco. |
| Dados — Eduarda | Preencher os primeiros cinco passeios, revisar o formato e ampliar para 15–20. | Usar o [modelo CSV](../../dados/catalogo/modelo_passeios.csv). |
| Banco e integração | Aplicar o SQL no Supabase, importar dados revisados e conectar a consulta. | Seguir o [guia do banco](../../supabase/README.md). |
| Recuperação e RAG | Escolher um modelo de embeddings adequado ao português, gerar os vetores e recuperar evidências para as respostas. | Avançar a partir dos primeiros registros revisados. |

## Como preencher a planilha

Abrir o CSV no Excel ou no Google Sheets e manter os nomes das colunas. Cada linha representa um passeio. Fazer uma cópia para preenchimento, preservando o modelo vazio no repositório.

| Coluna | Obrigatória? | Como preencher |
| --- | --- | --- |
| `codigo` | Sim | Código único e estável, como `BSB-001`. Não mudar ao revisar o passeio. |
| `nome` | Sim | Nome do atrativo. |
| `descricao` | Sim | Resumo factual, escrito pela equipe a partir da fonte. Será útil para a busca do RAG. |
| `categoria` | Sim | `cultura`, `natureza`, `gastronomia`, `esporte`, `entretenimento` ou `outros`. |
| `regiao_administrativa` | Sim | Nome da RA, com a mesma grafia em todos os registros. |
| `endereco` | Não | Endereço confirmado. |
| `ambiente` | Não | `ao_ar_livre`, `coberto` ou `misto`. Vazio se não confirmado. |
| `adequado_criancas` | Não | `true` ou `false`, somente quando confirmado. Vazio significa desconhecido. |
| `acessibilidade` | Não | Descrever recursos e limitações confirmados, sem presumir acessibilidade. |
| `horarios` | Não | Dias, horários e condições de visitação confirmados. |
| `preco_minimo` | Não | Menor valor de entrada confirmado por pessoa, usando ponto decimal: `10.50`. |
| `preco_maximo` | Não | Maior valor de entrada confirmado por pessoa, nas mesmas condições descritas. |
| `regras_preco` | Não | Explicar inteira, meia, gratuidade, dias promocionais e o que o ingresso inclui. |
| `duracao_estimada_minutos` | Não | Número inteiro positivo. É uma estimativa; deixar vazio sem referência. |
| `fonte_url` | Sim | Link da fonte consultada. Se usar fontes adicionais, registrá-las no texto do campo correspondente. |
| `verificado_em` | Sim | Data em que a equipe conferiu a fonte, no formato `AAAA-MM-DD`. |
| `publicado` | Sim | Começar com `false`. Alterar para `true` no painel somente após revisão. |

Exportar como **CSV UTF-8 separado por vírgulas**. O aplicativo de planilhas deve colocar entre aspas textos que contenham vírgulas ou quebras de linha. Não incluir `R$` nas colunas numéricas. Campos opcionais desconhecidos ficam vazios; na prévia de importação, conferir que eles serão tratados como `NULL`.

O banco gera `id`, `criado_em` e `atualizado_em`; essas colunas não entram na planilha.

## Regras para o frontend

- `null` significa informação não confirmada. Não converter preço desconhecido em zero nem adequação a crianças desconhecida em `false`.
- Mostrar gratuidade geral somente se os dois limites de preço forem zero e as regras confirmarem essa condição. Uma gratuidade válida em um dia específico deve aparecer nas condições.
- Os preços são de **entrada**, sem transporte ou alimentação. A faixa de valores não garante o preço aplicável a uma data ou participante; mostrar também `regras_preco`.
- `horarios` ainda é um texto informativo. A validação automática de disponibilidade exige uma estrutura de agenda posterior.
- Mostrar a fonte e a data de verificação junto às informações.
- Os exemplos locais são fictícios e têm `publicado: false`. Servem para a interface; não devem ser importados para o catálogo real.

## Etapas seguintes da semana

- [x] Criar o projeto Supabase e configurar a URL e a chave pública.
- [ ] Aplicar a estrutura SQL no projeto hospedado.
- [ ] Revisar os primeiros cinco passeios e importar o catálogo.
- [x] Implementar a consulta de passeios publicados no frontend; validar dados remotos após aplicar o SQL.
- [ ] Ampliar o catálogo para 15–20 registros com diversidade de regiões e categorias.
- [ ] Definir as 20 perguntas de avaliação e os registros esperados.
- [ ] Escolher o modelo de embeddings e criar a migração de armazenamento dos vetores no pgvector.
- [ ] Implementar recuperação e resposta com fontes, incluindo casos sem evidência suficiente.

Login, perfis, orçamento e agenda terão suas próprias tabelas nas etapas correspondentes. A estrutura atual permite começar pelo catálogo sem escolher antecipadamente a dimensão dos embeddings.
