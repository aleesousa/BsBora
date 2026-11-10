# ADR-001: Escolha do Modelo de Embeddings e Banco Vetorial

*   **Status:** Aprovado
*   **Data:** 10 de novembro de 2026
*   **Responsável:** Larissa (Arquiteta de Software)
*   **Contexto:** Semanas 2 e 3 (Base de Conhecimento e primeiro RAG)

## 1. Contexto e Problema
O BSBora necessita de um mecanismo de busca que recupere passeios com base na intenção do usuário, e não apenas por correspondência exata de palavras (busca léxica). Para viabilizar o RAG (Retrieval-Augmented Generation), precisamos transformar os textos do catálogo em vetores (embeddings) e armazená-los para consulta.

## 2. Alternativas Consideradas
1.  **Busca textual simples (palavras-chave):** Já implementada. Baixa eficácia para sinônimos (ex: "gratuito" vs "entrada franca").
2.  **Embeddings em nuvem (OpenAI/Google):** Alta qualidade, mas introduz custos financeiros e dependência de APIs externas.
3.  **Embeddings locais (Ollama):** Custo zero de API, privacidade total dos dados e independência de rede.

## 3. Decisão
Fica definido o uso do modelo **`embeddinggemma:300m`** executado localmente via **Ollama** para a geração de vetores, e o armazenamento desses vetores no **Supabase (PostgreSQL)** utilizando a extensão **`pgvector`**. A similaridade será calculada por distância de cosseno.

## 4. Justificativa Arquitetural (O "Porquê")
*   **Alinhamento com Restrições:** Atende ao requisito de viabilidade do MVP (zero custo de API) e à privacidade dos dados (LGPD).
*   **Infraestrutura:** O Supabase já era o banco relacional escolhido. A extensão `pgvector` permite unir banco relacional e vetorial no mesmo serviço, simplificando a arquitetura.
*   **Separação de Modelos:** O modelo de embeddings (`embeddinggemma`) atua apenas na busca. O modelo de geração (`qwen3:8b`) atua apenas na redação da resposta. Isso permite trocar a IA de escrita no futuro sem precisar recalcular todo o banco de vetores.

## 5. Consequências
*   **Positivas:** Independência de serviços pagos de IA, busca semântica precisa, tempo de resposta rápido para o tamanho atual do catálogo.
*   **Negativas / Riscos:** O processo de ingestão exige que a máquina local gere os vetores (exige poder de processamento). Se o modelo for alterado, todo o banco de vetores precisará ser reindexado.

---
**Aprovação:** Larissa (Arquiteta de Software)
