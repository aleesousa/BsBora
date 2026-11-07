# Entrega — Semana 2: base de conhecimento e primeiro RAG

[← Semana 2](../README.md)

Esta pasta reúne a documentação das entregas, atualizada em 06/11/2026. O fluxo de demonstração registra consulta, documentos recuperados, resposta e fontes em relatórios HTML, PDF e JSON da mesma execução.

## Arquivos

Para demonstrar **consulta, recuperação, resposta e fontes**, comece pelo [roteiro simples](demonstracao-simples.md): execute `.\testar-rag.cmd`, digite a pergunta e abra o relatório gerado.

| Arquivo | Conteúdo |
| --- | --- |
| [Demonstração simples](demonstracao-simples.md) | Um comando para gerar relatório HTML, PDF e JSON com os quatro itens solicitados, usando as evidências da própria geração. |
| [Plano de entregas e curadoria](plano-entregas-rag.md) | Requisitos, situação atual, seleção da base, inventário de pelo menos 20 documentos-fonte, rastreabilidade e checklist de conclusão. |\n| [Inventário das fontes](evidencias/inventario-fontes.csv) | Lista versionada dos 20 documentos consultados, com instituição, URL, data, arquivo local, hash SHA-256, classificação e limitações. |
| [Estratégias de chunking, embeddings e banco vetorial](estrategias-rag.md) | Documento por passeio, metadados, modelo local, dimensões, versões, armazenamento com pgvector e limites. |
| [Arquitetura e pipeline de ingestão](arquitetura-pipeline.md) | Diagramas de consulta e ingestão, componentes, etapas manuais e automatizadas e atualização do índice. |
| [Avaliação e demonstração](avaliacao-demonstracao.md) | Critérios para conferir os quatro itens solicitados e organizar os relatórios da entrega. |
| [Exemplo real da Catedral](evidencias/demonstracoes/20261106-183411-2dd223c1/relatorio.html) | Consulta executada em 06/11/2026, com documentos, resposta e fontes; acompanhada do [registro JSON](evidencias/demonstracoes/20261106-183411-2dd223c1/registro.json). |

## Cobertura dos requisitos

| Entrega solicitada | Onde está documentada |
| --- | --- |
| Base curada e mínimo de 20 documentos-fonte | Plano de entregas e curadoria. |
| Estratégia de chunking | Estratégias de chunking, embeddings e banco vetorial. |
| Estratégia de embeddings | Estratégias de chunking, embeddings e banco vetorial. |
| Implementação de banco vetorial | Estratégias, com links para código e migrações existentes. |
| Consulta, recuperação, resposta fundamentada e fontes | Avaliação e demonstração, complementada pelo plano de rastreabilidade. |
| Diagrama de arquitetura | Arquitetura e pipeline de ingestão. |
| Pipeline de ingestão de dados | Arquitetura e pipeline de ingestão. |

## Artefatos ainda pendentes

O relatório da Catedral já demonstra o fluxo completo. Para a entrega final, conferir as afirmações com os campos enviados ao modelo e organizar os relatórios escolhidos com seus registros JSON. O inventário das 20 fontes já está disponível em [evidencias/inventario-fontes.csv](evidencias/inventario-fontes.csv). A curadoria do recorte final continua descrita no plano de entregas.

As novas consultas são salvas em `documentos/semana-2/Entrega/evidencias/demonstracoes/`. Cada execução cria uma pasta própria e preserva as anteriores.

A [decisão técnica original](../decisao-rag-semantico-local.md) e seu [PDF histórico](../decisao-rag-semantico-local.pdf) permanecem na raiz da Semana 2 como referência do planejamento anterior.
