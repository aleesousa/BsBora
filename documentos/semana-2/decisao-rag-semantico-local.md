# Decisão técnica — Recuperação semântica local para o primeiro RAG

[← Semana 2](README.md) · [README do projeto](../../README.md) · [Assistente local](../../backend/README.md)

**Data:** 05/11/2026

**Status atualizado em 05/11/2026:** direção técnica implementada no código, com verificações de integração registradas. Curadoria da base final, avaliação sistemática e rastreabilidade completa das respostas continuam pendentes.

> **Nota de leitura:** o corpo abaixo preserva o contexto e o planejamento anteriores à implementação. Expressões como “recuperação atual” e “implementação prevista” descrevem aquele momento. Para o estado consolidado, consultar o [plano de entregas](Entrega/plano-entregas-rag.md), as [estratégias implementadas](Entrega/estrategias-rag.md), a [arquitetura](Entrega/arquitetura-pipeline.md) e o [plano de avaliação](Entrega/avaliacao-demonstracao.md). O PDF é uma versão histórica e não foi regenerado nesta atualização.

**Escopo:** recuperação de informações do catálogo para a entrega do primeiro mecanismo RAG.

**Modelo de embeddings candidato:** `embeddinggemma:300m`, executado no Ollama. A adoção definitiva depende dos resultados em português no catálogo do BSBora.

## 1. Contexto e problema

A entrega da Semana 2 é um primeiro mecanismo de Retrieval-Augmented Generation (RAG): recuperar informações relevantes de uma base e usá-las como evidência para gerar respostas.

O BSBora já possui catálogo no Supabase, API Python/FastAPI e conversa com `qwen3:8b` pelo Ollama. A recuperação atual em [backend/assistant.py](../../backend/assistant.py) classifica registros por palavras em comum com a pergunta e o histórico, considerando também preferências do perfil, e envia até 12 passeios ao modelo.

Nos testes registrados em 03/11/2026, havia 10 passeios publicados. Com esse volume, todos podiam entrar no contexto mesmo sem correspondência relevante com a pergunta. O fluxo comprova a integração entre catálogo e LLM, mas ainda não comprova a seleção adequada de evidências. Não há atualmente um limite mínimo de relevância que permita distinguir ausência de evidência de catálogo vazio.

Os testes existentes verificam contratos, erros e regras de roteiro. A qualidade da recuperação precisa de uma avaliação própria, com perguntas e registros esperados.

## 2. Decisão

Implementar busca semântica com embeddings gerados localmente pelo Ollama e armazenados no Supabase com a extensão `pgvector`. Manter o Qwen como gerador das respostas e o backend como responsável pelas validações do roteiro.

| Componente | Responsabilidade definida |
| --- | --- |
| Catálogo Supabase | Fonte dos dados revisados, códigos dos passeios, fontes e datas de verificação. |
| `embeddinggemma:300m` no Ollama | Candidato inicial para representar documentos e perguntas como vetores. |
| Supabase com `pgvector` | Armazenar os vetores e recuperar documentos por similaridade de cosseno. |
| API FastAPI | Coordenar a busca, aplicar critérios de relevância, preparar o contexto e validar o resultado. |
| `qwen3:8b` no Ollama | Redigir a resposta e propor etapas usando as evidências recuperadas. O modelo continua configurável. |

A primeira configuração recuperará **até três passeios por pergunta**. A quantidade é um parâmetro inicial, sujeito à avaliação. Um limiar mínimo de similaridade será calibrado com perguntas pertinentes e perguntas fora do domínio; não será tratado como valor universal nem como probabilidade de a resposta estar correta.

O uso de embeddings não é condição obrigatória para qualquer RAG. A escolha semântica atende à necessidade de buscar por intenção e variações de linguagem e ao planejamento do projeto, que já prevê `pgvector`.

## 3. Motivos e alternativas consideradas

| Alternativa | Benefícios | Limitações | Encaminhamento |
| --- | --- | --- | --- |
| Manter a contagem de palavras atual | Simples e já integrada. | Depende da coincidência de termos e ainda retorna registros sem relevância suficiente. | Manter como referência para comparação. |
| Busca textual com BM25 ou busca de texto do PostgreSQL | Recuperação por palavras mais estruturada, útil para nomes e termos exatos. | Variações de intenção sem palavras em comum ainda precisam de tratamento. | Alternativa válida e possível complemento futuro. |
| Embeddings locais com Ollama e `pgvector` | Permite comparar significado, mantém a inferência local e aproveita o banco existente. | Exige indexação, avaliação do modelo, sincronização dos vetores e calibração da busca. | Caminho escolhido para o primeiro incremento semântico. |
| Embeddings por API de nuvem | Evita executar o modelo de embeddings na máquina da equipe. | Introduz dependência externa, credenciais e possíveis custos de uso. | Não adotada nesta etapa, conforme a preferência por modelos locais. |

O `embeddinggemma:300m` é um candidato por ser um modelo de embeddings multilíngue disponível no Ollama, com arquivo distribuído de aproximadamente 622 MB. Essa característica não garante sua qualidade no domínio do BSBora: os resultados em português serão avaliados antes de consolidar a escolha.

Não será necessário substituir o frontend, o FastAPI ou o Qwen para realizar esse incremento. A geração de embeddings e a geração de respostas terão modelos e configurações separados.

## 4. Fluxos propostos

### Indexação do catálogo

```mermaid
flowchart LR
    A[Catálogo publicado no Supabase] --> B[Documento por passeio]
    B --> C[Embedding no Ollama]
    C --> D[Documento, metadados e vetor no pgvector]
```

1. Consultar os registros publicados da tabela de catálogo configurada.
2. Montar um documento por passeio, com nome, descrição, categoria, região, ambiente e condições confirmadas de visitação. Manter código, fonte e data de verificação associados.
3. Representar campos ausentes como desconhecidos; não inferir gratuidade, acessibilidade ou adequação infantil.
4. Gerar embeddings com o modelo e o formato de entrada definidos para a versão do índice. Conferir a dimensão retornada antes de criar a coluna vetorial.
5. Armazenar documento, vetor, identificação do modelo e hash do conteúdo. Comparar o hash para reindexar apenas documentos alterados quando o modelo e o processamento forem os mesmos.
6. Invalidar ou remover entradas de passeios despublicados ou excluídos. Uma mudança de modelo, dimensão ou processamento exige reindexação correspondente.

O documento por passeio é a unidade inicial. Se um registro exceder o limite de entrada do modelo, o processo deve apontar o problema e definir sua divisão em trechos; não cortar silenciosamente informações importantes.

### Consulta e geração

```mermaid
flowchart TD
    A[Pergunta atual e contexto necessário] --> B[Embedding da consulta no Ollama]
    B --> C[Busca por similaridade no Supabase]
    C --> D{Há evidência acima do limiar?}
    D -->|Sim| E[Até três passeios e suas fontes]
    E --> F[Contexto para o Qwen]
    F --> G[Resposta e validações do roteiro]
    D -->|Não| H[Informar falta de evidência ou pedir esclarecimento]
```

Documentos e perguntas devem usar o mesmo modelo de embeddings, a mesma dimensão e formatos de entrada compatíveis com a tarefa de recuperação. O histórico poderá ajudar a resolver referências como “esse passeio”, mas não deverá fazer uma pergunta antiga dominar um novo assunto.

A busca precisa considerar a publicação atual do passeio e a versão válida do índice. Um documento obsoleto não deve sustentar condições de visitação que já foram alteradas. Catálogo vazio, índice desatualizado, falha de infraestrutura e ausência de correspondência relevante são situações diferentes e precisam ser identificadas separadamente.

## 5. Dados, permissões e comportamento

A estrutura proposta para os documentos deve manter, no mínimo: identificação da tabela de origem, código do passeio, conteúdo usado na busca, hash e versão do processamento, identificação do modelo, vetor e data de indexação. Fontes e data de verificação devem acompanhar a evidência recuperada, vinculadas ao catálogo.

O script de indexação precisará de uma credencial de escrita no ambiente de execução. Essa credencial não será colocada no frontend nem versionada. A consulta do aplicativo continuará sujeita às permissões de leitura e às políticas de RLS. A função de busca não deve permitir acesso a passeios despublicados.

Os modelos de embeddings e de geração executarão localmente. O catálogo e os vetores continuarão armazenados no Supabase remoto; portanto, o sistema completo dependerá de conexão com esse serviço.

As regras de roteiro continuam determinísticas: preço desconhecido não vira zero, dias e períodos devem ser válidos e, quando houver crianças no perfil, a adequação infantil precisa estar confirmada para incluir uma etapa. Essas restrições não devem bloquear perguntas informativas sobre um passeio com dados incompletos.

## 6. Implementação prevista

| Entrega | Resultado esperado |
| --- | --- |
| Migração SQL | Habilitar `pgvector`, criar armazenamento dos documentos e função de busca com permissões de leitura adequadas. |
| Configuração de embeddings | Separar modelo de embeddings, dimensão, versão de processamento, quantidade de resultados e limiar de relevância da configuração do Qwen. |
| Script de indexação | Gerar e atualizar os vetores dos passeios publicados, com rastreio das alterações. |
| Módulo de recuperação | Gerar o vetor da pergunta, consultar o Supabase e retornar evidências ordenadas com pontuações. |
| Comando de inspeção | Mostrar pergunta, registros recuperados e pontuações sem depender da resposta do Qwen. |
| Integração com o chat | Enviar ao gerador somente as evidências recuperadas e tratar ausência de evidência explicitamente. |

A implementação começa pela recuperação isolada. A demonstração inicial deve permitir conferir o que foi buscado antes de avaliar a qualidade da redação do modelo.

## 7. Critérios de validação da entrega

Preparar as 20 perguntas previstas no [plano da Semana 2](README.md), identificando previamente os códigos relevantes e os casos sem evidência suficiente. Reservar parte delas para validação depois da escolha do limiar, evitando avaliar apenas as perguntas usadas para ajustá-lo.

O conjunto deve conter nomes exatos, paráfrases, buscas por atividade ou região, mudanças de assunto no histórico, campos ausentes e perguntas fora do domínio. As expectativas devem ser sustentadas pelos registros reais; a avaliação não deve exigir informações que não existem na base.

Para cada caso, registrar pergunta, códigos esperados, códigos recuperados, pontuações, tempo da busca, modelo e parâmetros usados. Conferir a presença das evidências relevantes entre os três primeiros resultados, a proporção de resultados úteis e a rejeição de perguntas sem suporte. As metas numéricas serão definidas antes da avaliação final; não há resultados medidos de recuperação semântica até esta decisão.

O incremento estará demonstrável quando:

- Perguntas distintas recuperarem conjuntos pertinentes, sem enviar automaticamente todo o catálogo ao modelo.
- Paráfrases de um mesmo pedido recuperarem evidências coerentes com o conteúdo dos passeios.
- A falta de correspondência puder resultar em nenhum documento, sem substituição por locais aleatórios.
- Campos desconhecidos continuarem desconhecidos, mesmo quando um passeio for semanticamente relevante.
- A busca respeitar registros publicados e permitir identificar alterações que exigem reindexação.
- O conjunto de avaliação, os parâmetros e os resultados estiverem registrados e puderem ser reproduzidos.

Na integração completa do primeiro RAG, as respostas também precisarão apresentar fontes verificáveis. A qualidade dessas respostas é uma avaliação adicional à recuperação; os testes de contrato existentes não a substituem.

## 8. Consequências e condições de revisão

A decisão adiciona um modelo local e um processo de manutenção do índice, mas permite avaliar a recuperação separadamente do chat e reutiliza a arquitetura atual. Para o catálogo inicial pequeno, a prioridade será a correção da busca; índices aproximados e otimizações de escala dependerão de medições posteriores.

A equipe deverá rever o modelo ou a estratégia se a avaliação mostrar recuperação insatisfatória em português, falhas recorrentes em nomes de locais, rejeições incorretas ou custo de execução inadequado à máquina de demonstração. Busca híbrida, combinando palavras e vetores, é uma evolução possível se os testes justificarem.

Esta decisão registra o próximo incremento; não afirma que o modelo já foi instalado, que a migração foi aplicada ou que a recuperação semântica está funcionando. Login, novos agentes e serviços de transporte permanecem fora deste incremento.

## Referências

- [Planejamento da Semana 2](README.md).
- [Implementação e limites do assistente local](../../backend/README.md).
- [Métricas planejadas do projeto](../semana-1/4-metricas.md).
- [EmbeddingGemma no Ollama](https://ollama.com/library/embeddinggemma): características e distribuição do modelo candidato.
- [API de embeddings do Ollama](https://docs.ollama.com/api/embed): geração dos vetores e tratamento de entradas extensas.
- [Busca semântica no Supabase](https://supabase.com/docs/guides/ai/semantic-search): embeddings, similaridade e consulta com `pgvector`.
- [Primeiro RAG com Haystack](https://docs.haystack.deepset.ai/docs/3.2/get-started): exemplo de RAG com recuperação textual, alternativa considerada.
