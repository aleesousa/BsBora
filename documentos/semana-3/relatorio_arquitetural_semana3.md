## 3. Resultados Observados (Piloto Real)

*(Nota da Arquiteta: Dados extraídos do relatório do piloto executado pelo MLOps em 10/11/2026).*

*   **Recuperação de Documentos (Hit@3):** 100% de acerto nos casos testados.
*   **Qualidade da Resposta:** O modo SEM RAG demonstrou alta taxa de alucinação (ex: inventou URL do MAB e inferiu gratuidade incorreta). O modo COM RAG ancorou as respostas no catálogo, zerando alucinações nos casos testados.
*   **Tempo Médio de Resposta (Latência):** 
    *   SEM RAG: ~21,8 segundos.
    *   COM RAG: ~27,2 segundos.

## 4. Análise de Trade-off (Arquitetura)

O modo COM RAG provou-se **tecnicamente superior** em precisão e segurança de dados (evitando alucinações de preços e fontes falsas). No entanto, a latência observada (média de 27 segundos) **viola o RNF07** (tempo de resposta aceitável de até 5 segundos).

**Riscos e Mitigações:**
*   **O Gargalo:** O tempo de geração do modelo `qwen3:8b` local (Ollama) rodando em hardware de estudante é o principal ofensor da latência.
*   **Mitigação 1 (Curto Prazo):** Implementar streaming de texto no frontend (o usuário começa a ler a resposta enquanto a IA ainda está gerando).
*   **Mitigação 2 (Médio Prazo):** Migrar a geração para uma API em nuvem (Groq, OpenAI) ou utilizar um modelo menor (ex: `qwen:1.8b` ou `llama3:8b-instruct-q4`).

## 5. Decisão Arquitetural Final

Declaramos o uso do RAG como **[APROVADO COM RESSALVAS]** para a versão MVP.

**Justificativa:** A precisão factual e a segurança contra alucinações superam o custo de latência no contexto de planejamento de lazer (onde o usuário pode esperar alguns segundos a mais por uma recomendação segura). Contudo, a arquitetura de infraestrutura deve ser revista para otimizar o tempo de resposta antes da entrega final do produto.
