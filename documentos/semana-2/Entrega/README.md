# Entrega — Semana 2: base de conhecimento e primeiro RAG

[← Semana 2](../README.md)

Esta pasta reúne a documentação das entregas, atualizada em 06/11/2026. O fluxo de demonstração registra consulta, documentos recuperados, resposta e fontes em relatórios HTML, PDF e JSON da mesma execução.

## Arquivos

Para demonstrar **consulta, recuperação, resposta e fontes**, comece pelo [roteiro simples](demonstracao-simples.md): execute `.\testar-rag.cmd`, digite a pergunta e abra o relatório gerado.

| Arquivo | Conteúdo |
| --- | --- |
| [Entregável consolidado da Semana 2](entregavel-semana-2.md) | Documento unificado consolidando base curada, 20 fontes, chunking, embeddings, banco vetorial, demonstração completa, arquitetura, pipeline e conformidade. |
| [Demonstração simples](demonstracao-simples.md) | Um comando para gerar relatório HTML, PDF e JSON com os quatro itens solicitados, usando as evidências da própria geração. |
| [Plano de entregas e curadoria](plano-entregas-rag.md) | Requisitos, situação atual, seleção da base, inventário de pelo menos 20 documentos-fonte, rastreabilidade e checklist de conclusão. |
| [Inventário das fontes](evidencias/inventario-fontes.csv) | Lista versionada dos 20 documentos consultados, com instituição, URL, data, arquivo local, hash SHA-256, classificação e limitações. |
| [Estratégias de chunking, embeddings e banco vetorial](estrategias-rag.md) | Documento por passeio, metadados, modelo local, dimensões, versões, armazenamento com pgvector e limites. |
| [Arquitetura e pipeline de ingestão](arquitetura-pipeline.md) | Diagramas de consulta e ingestão, componentes, etapas manuais e automatizadas e atualização do índice. |
| [Avaliação e demonstração](avaliacao-demonstracao.md) | Critérios para conferir os quatro itens solicitados e organizar os relatórios da entrega. |
| [Exemplo real da Catedral](evidencias/demonstracoes/20261106-183411-2dd223c1/relatorio.html) | Consulta executada em 06/11/2026, com documentos, resposta e fontes; acompanhada do [registro JSON](evidencias/demonstracoes/20261106-183411-2dd223c1/registro.json). |

## Cobertura dos requisitos

O [Entregável consolidado da Semana 2](entregavel-semana-2.md) reúne e documenta todos os requisitos abaixo em um único artefato:

| Entrega solicitada | Onde está documentada |
| --- | --- |
| Base curada e mínimo de 20 documentos-fonte | [Entregável](entregavel-semana-2.md#1-base-de-conhecimento-curada) e [Plano de entregas e curadoria](plano-entregas-rag.md). |
| Estratégia de chunking | [Entregável](entregavel-semana-2.md#3-descrição-da-estratégia-de-chunking) e [Estratégias RAG](estrategias-rag.md). |
| Estratégia de embeddings | [Entregável](entregavel-semana-2.md#4-descrição-da-estratégia-de-embeddings) e [Estratégias RAG](estrategias-rag.md). |
| Implementação de banco vetorial | [Entregável](entregavel-semana-2.md#5-implementação-de-um-banco-vetorial) e [Estratégias RAG](estrategias-rag.md). |
| Consulta, recuperação, resposta fundamentada e fontes | [Entregável](entregavel-semana-2.md#6-demonstração-consulta-recuperação-resposta-e-evidências) e [Avaliação e demonstração](avaliacao-demonstracao.md). |
| Diagrama de arquitetura | [Entregável](entregavel-semana-2.md#7-documentação-diagrama-de-arquitetura-e-pipeline-de-ingestão-de-dados) e [Arquitetura e pipeline](arquitetura-pipeline.md). |
| Pipeline de ingestão de dados | [Entregável](entregavel-semana-2.md#73-pipeline-de-ingestão-de-dados) e [Arquitetura e pipeline](arquitetura-pipeline.md). |

## Artefatos ainda pendentes

O relatório da Catedral já demonstra o fluxo completo. Para a entrega final, conferir as afirmações com os campos enviados ao modelo e organizar os relatórios escolhidos com seus registros JSON. O inventário das 20 fontes já está disponível em [evidencias/inventario-fontes.csv](evidencias/inventario-fontes.csv). A curadoria do recorte final continua descrita no plano de entregas.

As novas consultas são salvas em `documentos/semana-2/Entrega/evidencias/demonstracoes/`. Cada execução cria uma pasta própria e preserva as anteriores.

A [decisão técnica original](../decisao-rag-semantico-local.md) e seu [PDF histórico](../decisao-rag-semantico-local.pdf) permanecem na raiz da Semana 2 como referência do planejamento anterior.
