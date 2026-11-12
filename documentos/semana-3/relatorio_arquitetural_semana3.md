## 3. Resultados Observados (Piloto Real e Benchmark de Modelos)

*(Nota da Arquiteta: Dados consolidados a partir dos experimentos executados pelo time de MLOps com os modelos `qwen3:8b`, `llama3.2:3b` e `qwen2.5:3b` no acervo de 138 passeios do Supabase).*

*   **Recuperação de Documentos (Hit@3):** 100% de acerto nas buscas com `embeddinggemma:300m` e threshold 0.3.
*   **Qualidade da Resposta:** O modo SEM RAG demonstrou alta taxa de alucinação (inventou URLs, distorceu preços e horários). O modo COM RAG ancorou com rigor as respostas no catálogo do BSBora.
*   **Tempo de Resposta (Mediana Latência com RAG):** 
    *   `qwen3:8b` (Baseline inicial): ~24,9 a 30,5 segundos *(violava o RNF07)*.
    *   `llama3.2:3b` (Desafiante): ~5,53 segundos *(limítrofe)*.
    *   `qwen2.5:3b` (Otimizado): **4,52 segundos** ⚡ *(cumpre o RNF07 com folga de ~500ms)*.

## 4. Análise de Trade-off e Otimização

O modo COM RAG provou-se **tecnicamente superior** em precisão e segurança de dados, zerando alucinações críticas. 

O gargalo inicial de latência (27s a 30s) causado pela execução local do `qwen3:8b` foi **plenamente mitigado e superado** através da homologação do modelo **`qwen2.5:3b`**:
*   A latência caiu para **4,52s**, aprovando o **RNF07 (< 5 segundos)** sem necessidade de infraestrutura de nuvem paga no MVP.
*   A fidelidade semântica (ROUGE-1 de 0.3737 e Similaridade Cosseno de 0.5114) superou a do modelo de 8B, eliminando a verbosidade e riscos de estouro de tokens.
*   A regra de negócio do **RF54 (Programa Vai de Graça do DF)** foi integrada de forma determinística no frontend e no prompt do assistente, garantindo gratuidade de transporte público (R$ 0) aos domingos e feriados oficiais.

## 5. Decisão Arquitetural Final

Declaramos o uso da arquitetura RAG como **[APROVADO]** para o BSBora.

**Justificativa:** A ancoragem factual do RAG é indispensável para a confiabilidade de um guia de turismo e lazer. Com a adoção do `qwen2.5:3b`, eliminamos integralmente o gap de desempenho, atendendo tanto aos requisitos de precisão (RNF03, RF44, RF50) quanto de latência (RNF07) e regras de negócio distritais (RF54).
