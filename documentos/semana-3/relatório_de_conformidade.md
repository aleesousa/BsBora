# Relatório de Conformidade e Gaps: LLM com RAG × Requisitos BSBora

- **Data:** 10 de novembro de 2026
- **Responsável:** Larissa (Arquiteta de Software)
- **Objetivo:** Auditar as respostas do modelo `qwen3:8b` (utilizando o RAG) contra os Requisitos Funcionais (RF) e Não Funcionais (RNF) do projeto, identificando o que já está excelente e o que precisa de correção antes da entrega final.

---

## 1. O que já está funcionando (Pontos Fortes)
*O sistema com RAG resolveu problemas críticos mapeados no piloto.*

- **Eliminação de Alucinações:** O modelo parou de inventar URLs falsas, preços irreais e locais que não existem no DF. Ele agora se mantém estritamente ancorado no catálogo (Cumprimento do RNF03).
- **Recuperação de Dados (Hit@3):** A busca vetorial no Supabase está 100% funcional. Para todas as perguntas testadas, o documento correto foi retornado entre os 3 primeiros.
- **Citação de Fontes:** O modelo está retornando as fontes oficiais e a data de verificação nas respostas, conforme o RF44.
- **Abstenção Correta:** Quando questionado sobre locais fora do domínio (ex: MASP, Beto Carrero), o modelo reconhece que não está no catálogo e não tenta inventar (Cumprimento do RF50).

---

## 2. Gaps Identificados (O que não está conforme os Requisitos)

### 🔴 Gap 1: Ausência da Regra de Transporte Público no Feriado (RF54)
- **Requisito:** RF54 — O sistema deve retornar custo de transporte R$ 0 quando o deslocamento ocorrer em domingo ou feriado e o meio escolhido for transporte público.
- **Comportamento Observado:** Durante os testes, ao perguntar sobre o custo do transporte no feriado, a LLM não aplicou a regra de gratuidade. Ela retornou uma resposta genérica e perguntou a data ao usuário, demonstrando que não leu a regra de negócio determinística.
- **Causa Provável:** A regra determinística não está sendo injetada no contexto do prompt ou a validação está falhando no backend (FastAPI) antes de chamar o Qwen.
- **Ação Corretiva:** A equipe de engenharia deve garantir que o backend aplique a regra de R$ 0 antes de enviar o contexto para a IA, ou incluir a regra no prompt do sistema.

### 🔴 Gap 2: Latência e Desempenho (RNF07)
- **Requisito:** RNF07 — O sistema deve apresentar tempo de resposta de até 5 segundos para gerar recomendações em condições normais de uso.
- **Comportamento Observado:** O tempo médio de resposta está em torno de 27 segundos (mediana de 27,2s).
- **Causa Provável:** O modelo `qwen3:8b` rodando localmente em hardware sem GPU dedicada ou sem otimização de quantização.
- **Ação Corretiva:** Aceito como Dívida Técnica temporária para a Semana 3 (foco na precisão), mas deve ser resolvido na Semana 7 (com Streaming de texto, redução do modelo ou uso de APIs em nuvem como Groq).


---

## 3. Conclusão da Auditoria
O sistema com RAG provou ser **superior e necessário** para o projeto. Os gaps encontrados são de natureza técnica (ajuste de prompt e tempo de processamento) e não comprometem a arquitetura geral, mas devem ser documentados como pendências a serem resolvidas pela equipe técnica (Alexandre e Breno) na Semana 3.
