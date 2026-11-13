# Relatório de Entrega — Semana 3: Comparação LLM × RAG

> **Versão consolidada em 13/11/2026:** [PDF da entrega](Entrega/BsBora_Semana_3.pdf)
> e [relatório detalhado](Entrega/entregavel-semana-3.md). A versão consolidada
> inclui seis baterias e todas as doze execuções únicas, com denominadores,
> limitações e correções de interpretação. A síntese inicial abaixo foi preservada
> como histórico; afirmações sobre zero alucinações, precisão de leitura e aprovação
> integral do RNF07 devem ser interpretadas conforme a revisão consolidada.

- **Projeto:** BSBora — Plataforma de Recomendação de Lazer no DF
- **Data de Entrega:** 13 de novembro de 2026
- **Equipe:** Larissa (Arquiteta de Software), Eduarda (Ciência de Dados), Alexandre (Engenharia de Dados), Breno (MLOps/Operação) e Isabela (Operação).

---

## 1. Objetivo e Metodologia

O objetivo desta semana foi avaliar o impacto do uso do RAG (Retrieval-Augmented Generation) em comparação com uma LLM pura, além de testar diferentes configurações de modelos e parâmetros para encontrar a arquitetura ideal para o produto.

**Metodologia de Teste:**
- **Base de Perguntas:** 30 perguntas divididas em 4 categorias (Fatos locais, Restrições combinadas, Informação ausente e Fora do domínio).
- **Avaliação Cega:** As respostas foram pareadas e avaliadas sem a identificação do modo (com ou sem RAG), usando identificadores cegos na planilha mestra.
- **Métricas:** Similaridade de Cosseno, ROUGE-1/L (para fidelidade textual), Hit@K (acerto da busca vetorial), Latência (tempo de resposta) e Taxa de Alucinação (via auditoria humana).
- **Infraestrutura:** Modelos rodando localmente via Ollama, com banco vetorial no Supabase (`pgvector`).

---

## 2. Os 4 Testes Comparativos (Resultados)

Para atender ao critério de avaliar diferentes formas de usar o RAG, a equipe estruturou **4 experimentos principais**:

### Teste 1: O Impacto do RAG (Com vs. Sem)
- **Configuração:** Modelo `qwen3:8b` testado de duas formas (sem catálogo e com recuperação K=3).
- **Resultado:** Sem RAG, o modelo alucinou em **63,3% das perguntas** (inventando locais como "Parque da Tijuca no DF" e preços falsos). Com RAG, a alucinação caiu para **0%** e a precisão factual subiu de 31,4% para **100%**.
- **Conclusão:** O RAG é obrigatório e provou seu valor na ancoragem de fatos.

### Teste 2: Ajuste de Parâmetros de Busca (K e Limiar)
- **Configuração:** Testamos trazer 3 documentos (K=3, limiar 0.3) vs. 5 documentos (K=5, limiar 0.5).
- **Resultado:** Aumentar o limiar para 0.5 fez o sistema deixar de encontrar documentos corretos (o Hit@K caiu de 100% para 83,3%). 
- **Conclusão:** A configuração `K=3` com limiar `0.3` foi comprovadamente a mais eficiente para este catálogo.

### Teste 3: Troca de Modelos de Geração (8B vs 3B vs Llama)
- **Configuração:** Comparamos o `qwen3:8b` (pesado), o `qwen2.5:3b` (leve) e o `llama3.2:3b` (leve).
- **Resultado:** O `qwen3:8b` foi perfeito (30/30 acertos), mas demorou **30 segundos** para responder. O `llama3.2:3b` foi rápido, mas se confundiu com o português (70% de acerto). O `qwen2.5:3b` foi rápido (4,4s) e manteve 90% de precisão.
- **Conclusão:** O `llama3.2` foi descartado. O `qwen3:8b` é muito lento para produção. O `qwen2.5:3b` mostrou o melhor equilíbrio.

### Teste 4: Validação no Backend (O Diferencial de Arquitetura)
- **Configuração:** A LLM pura (gerando o texto inteiro) vs. a política `validated` (onde o backend do FastAPI usa o banco de dados para formatar a resposta factual direta, usando a IA apenas como apoio).
- **Resultado:** O `qwen2.5:3b` com validação no backend (E6) reduziu a latência para **3,66 segundos** e manteve os 30/30 sucessos técnicos, corrigindo pequenos erros de leitura da IA.

---

## 3. Decisão Arquitetural Final

Após análise do *Trade-off* (equilíbrio entre precisão e tempo de resposta), a equipe de Arquitetura e Dados decidiu adotar a seguinte configuração como oficial para o MVP:

- **Modelo de Geração:** `qwen2.5:3b`
- **Modelo de Embeddings:** `embeddinggemma:300m`
- **Política de Resposta:** `validated` (Backend formata respostas factuais com base no catálogo).
- **Busca Vetorial:** `K=3` e limiar de similaridade `0.3`.

**Justificativa (O "Porquê"):**
O RNF07 do projeto exige que as respostas sejam entregues em até 5 segundos. O modelo `qwen2.5:3b` com validação no backend foi o único que atingiu uma mediana de **3,66 segundos**, garantindo a usabilidade do sistema. Apesar do modelo `qwen3:8b` ser 100% preciso, sua latência de 30 segundos inviabiliza o uso no produto real. O RAG com `qwen2.5:3b` ainda garante 0% de alucinações de preços e horários em consultas diretas.

---

## 4. Limitações e Próximos Passos (Dívida Técnica)

Conforme avaliado na auditoria, os seguintes pontos devem ser trabalhados na Semana 4:
1. **Latência Residual:** Apesar da mediana de 3,66s, 8 de 30 respostas ainda ultrapassaram 5 segundos. Precisamos otimizar o tempo de geração do Ollama ou implementar *Streaming* de texto no frontend.
2. **Recomendações Complexas:** A validação do backend garante dados exatos para fatos (ex: preços), mas a IA ainda pode falhar em recomendações que combinam múltiplas restrições. O prompt do sistema precisa ser refinado.
3. **Avaliação Independente:** Os testes foram exploratórios usando perguntas já conhecidas. Uma nova rodada com perguntas "inéditas" deve ser feita para consolidar a aprovação.

---

## 5. Links e Evidências (Repositório GitHub)

- **Repositório Oficial:** [aleesousa/BsBora](https://github.com/aleesousa/BsBora)
- **Documentação e ADRs:**
  - [ADR-001: Escolha do Modelo de Embeddings](https://github.com/aleesousa/BsBora/tree/main/documentos/ADRs)
  - [ADR-002: Contrato JSON de Evidências](https://github.com/aleesousa/BsBora/tree/main/documentos/ADRs)
- **Relatórios e Métricas de Teste:**
  - [Comparativo Geral de Experimentos](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/comparativo_geral_experimentos_metricas.md)
  - [Protocolo de Avaliação e Gabarito](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/protocolo_avaliacao_e_gabarito.md)
  - [Guia de Execução dos Experimentos](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/guia_execucao_experimentos.md)
- **Código do Experimento:** [`backend/experiments/run_comparison.py`](https://github.com/aleesousa/BsBora/tree/main/backend/experiments)

---
**Assinado:** Equipe BSBora.
