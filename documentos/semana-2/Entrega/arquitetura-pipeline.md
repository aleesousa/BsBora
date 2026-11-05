# Arquitetura e pipeline de ingestão do primeiro RAG

[← Semana 2](../README.md) · [Índice da entrega](README.md) · [Estratégias de recuperação](estrategias-rag.md)

**Referência:** 05/11/2026. Os diagramas distinguem componentes implementados de atividades manuais e incrementos pendentes.

## Arquitetura de consulta

```mermaid
flowchart TD
    A[Consulta por terminal ou API] --> B[FastAPI e coordenador de recuperação]
    B --> C{Fonte consultada}
    C -->|Lugares fixos| D[Embedding da consulta no Ollama]
    D --> E[RPC buscar_passeios no Supabase]
    V[(passeios_busca com pgvector)] --> E
    T[(Catálogo publicado)] --> E
    E --> F[Validação de documentos e pontuações]
    C -->|Cinema opcional| G[Busca textual e filtros nas sessões]
    G --> F
    F --> H{Há evidência suficiente?}
    H -->|Sim| I[Contexto recuperado para Qwen local]
    I --> J[Resposta e validações determinísticas]
    H -->|Não| K[Informação de ausência de evidência]
    J -.-> L[Referências gerais por afirmação: pendente]
    F --> M[Inspeção de chunks, metadados e pontuações]
```

O caminho principal pressupõe serviços disponíveis e índice válido. Catálogo vazio, índice incompleto, falha de infraestrutura e ausência de correspondência têm tratamentos distintos. A inspeção da recuperação não chama o Qwen. Fontes de roteiro e referências de cinema já existem; a coleção geral de referências nas respostas informativas sobre lugares fixos ainda está pendente.

| Componente | Responsabilidade | Código |
| --- | --- | --- |
| API | Receber consultas e expor recuperação/chat. | [main.py](../../../backend/main.py) |
| Documentos | Montar texto, identidade, metadados e hash por passeio. | [search_documents.py](../../../backend/search_documents.py) |
| Embeddings | Formatar entradas e obter vetores locais. | [embedding_profile.py](../../../backend/embedding_profile.py), [embeddings.py](../../../backend/embeddings.py) |
| Indexação | Reutilizar/gerar vetores e sincronizar a coleção. | [index_catalog.py](../../../backend/index_catalog.py), [auto_index.py](../../../backend/auto_index.py) |
| Recuperação | Consultar as fontes e validar evidências. | [retrieval.py](../../../backend/retrieval.py) |
| Geração | Preparar contexto, chamar o Qwen e validar roteiro. | [assistant.py](../../../backend/assistant.py) |
| Armazenamento | Catálogo, documentos, vetores e funções SQL. | [Migrações](../../../supabase/migrations) |

Embeddings e geração executam localmente. Catálogo e vetores permanecem no Supabase remoto, portanto o sistema completo depende da rede. A interface é um consumidor opcional dos endpoints para esta entrega.

## Pipeline de ingestão

```mermaid
flowchart LR
    A[Fontes oficiais e institucionais] --> B[Consulta e captura pela equipe]
    B --> C[Inventário e evidências por campo]
    C --> D[Curadoria e normalização]
    D --> E[Revisão e publicação no catálogo]
    E --> F[Leitura paginada dos publicados]
    F --> G[Documento por passeio e hash]
    G --> H[Comparação com perfil do índice]
    H --> I[Reutilizar vetor válido ou gerar no Ollama]
    I --> J[Sincronização transacional no pgvector]
    J --> K[Verificação da cobertura e integridade]
```

| Etapa | Entrada e saída | Situação e validação |
| --- | --- | --- |
| Consulta e captura | Página/arquivo → conteúdo consultado e cópia quando disponível. | Curadoria manual. Há material arquivado; inventário final de 20 fontes ainda pendente. |
| Evidências | Conteúdo → vínculo entre fonte, campo e passeio. | Há evidências no levantamento; consolidar o recorte e localizadores. |
| Normalização | Dados pesquisados → campos do esquema do catálogo. | Revisar ausências, conflitos, duplicações e significado de preços. Não há ingestão genérica automática de HTML/PDF para o catálogo. |
| Publicação | Registro revisado → `publicado=true`. | Aprovação editorial da equipe; o estado publicado não comprova sozinho a qualidade dos dados. |
| Leitura | Catálogo publicado → coleção paginada e validada. | Implementada; indexação usa a coleção completa da tabela selecionada. |
| Documentos | Passeios → texto, metadados e SHA-256. | Implementada; rejeita códigos duplicados e valores incompatíveis. |
| Vetorização | Texto formatado → vetor e perfil. | Implementada; verifica dimensões, valores e versão do modelo, sem truncamento. |
| Sincronização | Coleção derivada → `passeios_busca`. | Implementada; confere quantidade e metadados contra o catálogo na gravação. |
| Verificação | Índice gravado → confirmação ou erro. | Implementada; relê e confere perfil, hashes e valores dos vetores. |

A exportação `python -m backend.search_documents` é uma forma de inspecionar os documentos. O indexador consulta novamente o catálogo e constrói seus documentos; não depende de importar esse JSON como entrada. O gerador do levantamento de locais fixos trabalha com material local e não substitui a revisão/publicação no catálogo.

## Atualizações e consistência

1. A equipe altera, despublica ou exclui um passeio.
2. O trigger invalida o documento derivado correspondente.
3. A indexação manual ou automática lê o catálogo e gera apenas os vetores necessários.
4. A função de sincronização valida a coleção e aplica as mudanças em transação.
5. A busca verifica publicação, metadados e perfil; cobertura incompleta gera erro temporário, sem usar evidência desatualizada como válida.

O indexador automático verifica novamente o catálogo 30 segundos após terminar cada execução, por padrão, quando API, credenciais e Ollama estão configurados. Esse intervalo não garante atualização em 30 segundos: geração e novas tentativas podem aumentar o tempo. Se o catálogo mudar durante a geração, a sincronização pode ser rejeitada e precisará ser repetida.

## Registro da ingestão final

Guardar a data de execução, versão/identificação da base, quantidade publicada, quantidade indexada, documentos gerados/reutilizados/removidos, perfil dos embeddings, versões de processamento e resultado da verificação. Associar os hashes dos documentos ao inventário das fontes.

As credenciais de escrita ficam no ambiente do servidor e não devem integrar os documentos ou os relatórios. Os comandos existentes e as evidências a salvar estão no [roteiro de avaliação e demonstração](avaliacao-demonstracao.md).
