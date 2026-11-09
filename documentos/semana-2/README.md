# Semana 2 — Catálogo e primeiro RAG

[← README do projeto](../../README.md)

**Foco:** base de conhecimento e recuperação. **Entregável da semana:** primeiro mecanismo RAG.

**Atualizado em 05/11/2026.** O repositório já implementa documentos por passeio, embeddings locais com `embeddinggemma:300m`, armazenamento e busca por cosseno no Supabase/pgvector e integração com o chat no Ollama. Cinema tem recuperação textual própria. Há registros de verificações de integração; a curadoria da base final, a avaliação sistemática e as referências gerais nas respostas informativas ainda precisam ser concluídas.

## Documentação da entrega

Os documentos estão reunidos na pasta [Entrega](Entrega/README.md), com um índice próprio dos artefatos, da demonstração e das pendências.

| Documento | Conteúdo |
| --- | --- |
| [Entregável consolidado da Semana 2](Entrega/entregavel-semana-2.md) | Documento unificado consolidando base curada, 20 documentos-fonte, chunking, embeddings, banco vetorial, demonstração, arquitetura, pipeline e conformidade. |
| [Plano de entregas e curadoria](Entrega/plano-entregas-rag.md) | Requisitos, situação observada, seleção da base, inventário das 20 fontes, rastreabilidade e ordem de execução. |
| [Estratégias de chunking, embeddings e banco vetorial](Entrega/estrategias-rag.md) | Unidade de recuperação, conteúdo, metadados, modelo, versões, sincronização e limites atuais. |
| [Arquitetura e pipeline de ingestão](Entrega/arquitetura-pipeline.md) | Diagramas, etapas manuais e automatizadas, componentes e tratamento de atualizações. |
| [Avaliação e demonstração](Entrega/avaliacao-demonstracao.md) | Perguntas, métricas, separação entre ajuste e avaliação, comandos de inspeção e evidências a entregar. |
| [Decisão técnica original](decisao-rag-semantico-local.md) | Contexto e alternativas que motivaram a implementação. O corpo e o [PDF](decisao-rag-semantico-local.pdf) preservam o planejamento original. |

Esta atualização documenta o código e os registros locais disponíveis; não representa nova execução dos serviços remotos, revisão das fontes ou conclusão da avaliação.

## Frentes de trabalho

| Frente | Próxima entrega | Dependência |
| --- | --- | --- |
| Dados e curadoria | Selecionar 20–30 passeios e comprovar no mínimo 20 documentos-fonte distintos. | Revisão dos campos e inventário das fontes. |
| Banco e integração | Indexar a base revisada e registrar a cobertura e a versão do índice. | Catálogo aprovado e migrações aplicadas; ver [guia do banco](../../supabase/README.md). |
| Recuperação e avaliação | Preparar pelo menos 20 perguntas, ajustar parâmetros e avaliar em casos separados. | Respostas esperadas sustentadas pela base revisada. |
| Fundamentação e demonstração | Associar afirmações às evidências e salvar consultas, recuperação, respostas e fontes. | Referências gerais no contrato do chat e base indexada. |

A distribuição nominal das novas atividades ainda deve ser acordada pela equipe. A interface não é prioridade desta etapa; a demonstração pode ocorrer por terminal e API.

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
- [x] Implementar a leitura de passeios publicados e registrar integração com o catálogo remoto.
- [x] Implementar documento por passeio e embeddings locais de 768 dimensões.
- [x] Criar migrações de armazenamento e recuperação com pgvector, com aplicação registrada no guia do backend.
- [x] Implementar inspeção da recuperação, integração com o chat e tratamento de ausência de correspondência.
- [ ] Consolidar a base curada e o inventário de pelo menos 20 documentos-fonte distintos.
- [ ] Revisar e indexar o recorte final de 20–30 passeios.
- [ ] Preparar pelo menos 20 perguntas com evidências esperadas e separar ajuste de avaliação.
- [ ] Calibrar a recuperação e publicar os resultados medidos.
- [ ] Implementar referências gerais nas respostas informativas e verificar o suporte por afirmação.
- [ ] Salvar a demonstração completa em artefatos acessíveis à equipe.

Os itens concluídos se referem ao código e aos registros de integração existentes, não à certificação da qualidade da base final. Login, novos agentes, serviços de transporte e evolução da interface não fazem parte das próximas entregas de recuperação.
