# Entrega — Semana 2: base de conhecimento e primeiro RAG

[← Semana 2](../README.md)

Esta pasta reúne a documentação das entregas, com referência em 05/11/2026. Os arquivos distinguem o código existente, as verificações de integração registradas e as atividades ainda necessárias para concluir a entrega.

## Arquivos

| Arquivo | Conteúdo |
| --- | --- |
| [Plano de entregas e curadoria](plano-entregas-rag.md) | Requisitos, situação atual, seleção da base, inventário de pelo menos 20 documentos-fonte, rastreabilidade e checklist de conclusão. |
| [Estratégias de chunking, embeddings e banco vetorial](estrategias-rag.md) | Documento por passeio, metadados, modelo local, dimensões, versões, armazenamento com pgvector e limites. |
| [Arquitetura e pipeline de ingestão](arquitetura-pipeline.md) | Diagramas de consulta e ingestão, componentes, etapas manuais e automatizadas e atualização do índice. |
| [Avaliação e demonstração](avaliacao-demonstracao.md) | Perguntas, métricas, calibração, comandos de execução e pacote de evidências a produzir. |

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

A organização desta pasta não conclui a curadoria nem a avaliação. Ainda precisam ser produzidos o inventário final das fontes, o recorte revisado, os vínculos de evidência, as perguntas anotadas, os resultados medidos e os registros da demonstração. O contrato geral de referências das respostas informativas também está pendente.

O pacote de resultados poderá ser salvo em `documentos/semana-2/Entrega/evidencias/`, conforme o roteiro de avaliação. A pasta de evidências deverá ser criada quando houver arquivos reais para incluir.

A [decisão técnica original](../decisao-rag-semantico-local.md) e seu [PDF histórico](../decisao-rag-semantico-local.pdf) permanecem na raiz da Semana 2 como referência do planejamento anterior.
