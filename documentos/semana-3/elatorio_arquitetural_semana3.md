# Relatório Arquitetural: Comparação LLM sem RAG × LLM com RAG

- **Data:** 13 de novembro de 2026
- **Responsável:** Larissa (Arquiteta de Software)
- **Contexto:** Entrega da Semana 3 do Challenge 2 (Residência em IA).

## 1. Objetivo do Experimento

Este relatório tem como objetivo avaliar e documentar a decisão arquitetural sobre o uso do mecanismo RAG (Retrieval-Augmented Generation) no BSBora. O experimento compara o desempenho do modelo de linguagem (`qwen3:8b`) operando de duas formas:

*   **Modo SEM RAG:** O modelo responde apenas com seu conhecimento prévio, sem acesso ao catálogo do BSBora.
*   **Modo COM RAG:** O modelo responde baseando-se estritamente nos passeios recuperados do banco de dados (Supabase/pgvector).

## 2. Metodologia e Protocolo de Avaliação

Para garantir uma comparação justa e isenta, adotamos o seguinte protocolo:

*   **Conjunto de Testes:** 20 perguntas divididas em categorias (fatos, restrições, informações ausentes e perguntas fora do domínio).
*   **Avaliação Cega:** As respostas foram avaliadas sem que os juízes (Eduarda e Isabela) soubessem qual modo gerou qual resposta.
*   **Métricas Quantitativas:** Similaridade de Cosseno e ROUGE (para medir a proximidade com o gabarito).
*   **Métricas Qualitativas:** Taxa de Alucinação (invenção de dados), Acerto Factual e Citação de Fontes.

## 3. Resultados Observados

*(Nota da Arquiteta: Os dados abaixo serão preenchidos com os resultados do script da Eduarda e da planilha de avaliação).*

*   **Média de Similaridade de Cosseno:** [Preencher] (SEM RAG) vs. [Preencher] (COM RAG)
*   **Média ROUGE:** [Preencher] (SEM RAG) vs. [Preencher] (COM RAG)
*   **Acerto do Local:** [Preencher] (SEM RAG) vs. [Preencher] (COM RAG)
*   **Taxa de Alucinação (Preços/Horários):** [Preencher] (SEM RAG) vs. [Preencher] (COM RAG)
*   **Citação de Fontes:** [Preencher] (SEM RAG) vs. [Preencher] (COM RAG)
*   **Tempo Médio de Resposta:** [Preencher] (SEM RAG) vs. [Preencher] (COM RAG)

## 4. Análise de Trade-off (Arquitetura)

*(Nota da Arquiteta: Aqui vou analisar o equilíbrio entre precisão e tempo de resposta).*

Observou-se que o uso do RAG [aumentou/diminuiu] consideravelmente a precisão e [reduziu/aumentou] as alucinações. No entanto, o tempo de resposta do modo COM RAG foi de [X segundos]. Considerando o RNF07 (tempo de resposta de até 5 segundos), avaliamos que [a latência está aceitável / precisamos otimizar o banco vetorial].

## 5. Decisão Arquitetural Final

Com base nos dados coletados e no alinhamento com o objetivo do projeto (garantir informações seguras e evitar endividamento do usuário), declaramos o uso do RAG como **[APROVADO / APROVADO COM RESSALVAS / REPROVADO]** para a versão MVP do BSBora.

**Justificativa:** A arquitetura com RAG garante que a IA não invente preços de ingressos ou locais fechados, mantendo a rastreabilidade das fontes exigida pelos mentores.

---
**Assinatura:** Larissa (Arquiteta de Software)
