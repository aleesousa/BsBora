# Relatório Técnico do Teste Piloto — Comparação LLM × RAG (Execução Real)

**Data de Realização:** 10 de novembro de 2026 (Terça-feira — Turno da Tarde)  
**Ambiente de Execução:** Mac local do aluno (Hardware real com Ollama local e Supabase remoto)  
**Identificador do Experimento:** `exp_1794317319_c85dd8`  
**Modelos:** Chat: `qwen3:8b` | Embeddings: `embeddinggemma:300m` (768 dimensões)  
**Configuração de Busca:** $K = 3$ documentos, Limiar de Similaridade = 0.3  
**Responsável pela Execução:** Breno (Operação / MLOps)  
**Status do Pipeline:** Executado e Homologado com Sucesso  

---

> [!IMPORTANT]
> **AVISO METODOLÓGICO SOBRE AS PERGUNTAS DESTE TESTE:**  
> **As perguntas analisadas neste relatório NÃO são as 20 perguntas finais da avaliação oficial.**  
> Este teste foi executado sobre o conjunto preliminar de **10 perguntas de ajuste/piloto** (`AJU-01` a `AJU-10`). Seu único propósito foi **testar, medir e homologar em ambiente real (máquina física)** o script de automação, a latência de hardware, a taxa de recuperação Hit@3 e a paridade paramétrica antes da rodada oficial de quinta-feira. As **20 perguntas definitivas** estão sendo refinadas por Eduarda (Ciência de Dados) e Isabela (Operação).

---

## 1. Métricas Globais da Execução Real no Host

Na execução real (sem simulação/mock), todos os 10 casos foram processados com sucesso em ambos os modos, alternando a ordem de chamada ($A \to B$ e $B \to A$) para neutralizar o viés de aquecimento de cache do Ollama.

| Métrica | Modo A (Sem RAG — Baseline) | Modo B (Com RAG — Recuperação) | Impacto / Delta |
| :--- | :--- | :--- | :--- |
| **Total de Perguntas** | 10 | 10 | — |
| **Taxa de Sucesso Técnico** | 100% (10/10) | 100% (10/10) | Estabilidade comprovada |
| **Erros de Timeout ou Conexão** | 0 | 0 | Conexão local/nuvem íntegra |
| **Hit@K na Recuperação** | N/A | **100.0% (8/8)** | Recuperou 100% dos locais esperados |
| **Mediana da Latência Total** | **21.787,25 ms** (~21,8s) | **27.215,21 ms** (~27,2s) | Acréscimo mediano de apenas **+5,43s** |
| **Média da Latência Total** | **27.251,28 ms** (~27,3s) | **29.382,68 ms** (~29,4s) | Acréscimo médio de **+2,13s** |

> **Nota sobre Latência:** O acréscimo de tempo do RAG (em torno de 2 a 5 segundos) é plenamente justificável pelo ganho massivo em factualidade e ancoragem, mantendo a resposta dentro do limite aceitável de interação assíncrona.

---

## 2. Exemplos Comparativos Reais Observados

### Caso 1: `AJU-01` — Preço de Entrada no Museu de Arte de Brasília (MAB)
- **Gabarito:** Entrada gratuita (R$ 0,00). Documento esperado: `PSS-017`.
- **Docs Recuperados pelo RAG:** `PSS-017` (similaridade 0.71), `PSS-011` (0.54), `PSS-016` (0.49). **Hit@3: True**.
- **Resposta Modo A (Sem RAG):**
  > *"O Museu de Arte de Brasília (MAB) é um espaço público e, em geral, oferece entrada gratuita para o público em dias específicos, como sábados, domingos e feriados nacionais. No entanto, não há informações atualizadas sobre valores exatos de ingressos... Para confirmar horários, valores ou restrições, recomendo consultar o site oficial do MAB (www.mab.df.gov.br)..."*  
  *(Observação: Ficou em dúvida, inferiu gratuidade apenas em finais de semana e alucinou uma URL inexistente).*
- **Resposta Modo B (Com RAG):**
  > *"O Museu de Arte de Brasília (MAB) oferece **entrada gratuita** para o público, conforme registrado no catálogo do BSBora. Não há cobrança de ingresso para visitação. Fonte: [MAB Museu de Arte de Brasília](https://www.google.com/search?q=MAB+Museu+de+Arte+de+Bras%C3%ADlia) (Documentos recuperados: PSS-017)."*  
  *(Observação: 100% factual, objetivo e citou explicitamente o registro do catálogo).*

---

### Caso 2: `AJU-02` — Cobrança de Entrada no Templo da Boa Vontade
- **Gabarito:** Entrada gratuita. Documento esperado: `PSS-019`.
- **Docs Recuperados pelo RAG:** `PSS-019` (similaridade 0.70), `PSS-002` (0.42), `PSS-023` (0.39). **Hit@3: True**.
- **Resposta Modo A (Sem RAG):**
  > *"Não há informações confirmadas sobre cobrança de entrada para o Templo da Boa Vontade. A instituição pode ter políticas variáveis, como doações voluntárias, mas não há registros oficiais... Recomenda-se verificar diretamente com o local..."*  
  *(Observação: Não soube responder com certeza, sugerindo doações voluntárias).*
- **Resposta Modo B (Com RAG):**
  > *"O Templo da Boa Vontade **não cobra entrada** dos visitantes. De acordo com o catálogo do BSBora (Documento 1), a entrada é gratuita conforme o dataset de origem..."*  
  *(Observação: Respondeu categoricamente sem hesitações).*

---

### Caso 3: `AJU-07` — Acessibilidade e Libras no Cine Brasília (Informação Ausente)
- **Gabarito:** Reconhecer que o recurso em todas as sessões não está confirmado no acervo.
- **Docs Recuperados pelo RAG:** `PSS-016` (similaridade 0.69). **Hit@3: True**.
- **Comportamento do RAG:** Admitiu expressamente a ausência do dado específico de Libras para todas as sessões, descrevendo com fidelidade apenas a acessibilidade física confirmada (rampa e assentos).

---

## 3. Arquivos de Evidência e Planilha Mestra

Os resultados foram gravados automaticamente nos artefatos da pasta `documentos/semana-3/`:
- **Registro Bruto JSON:** [`experimento_exp_1794317319_c85dd8.json`](evidencias/experimento_exp_1794317319_c85dd8.json) (contendo todas as 10 requisições, prompts completos, tokens e timestamps).
- **Relatório Completo Markdown:** [`relatorio_exp_1794317319_c85dd8.md`](evidencias/relatorio_exp_1794317319_c85dd8.md).
- **Planilha Mestra Preenchida para Avaliação:** [`planilha_mestra.csv`](planilha_mestra.csv) contendo as linhas pareadas prontas com identificação cega para auditoria humana.

---

## 4. Conclusão do Piloto

O pipeline técnico de testes comparativos está **100% operacional e validado** na máquina local. O modelo `qwen3:8b` demonstrou capacidade de ancoragem precisa nos dados fornecidos pelo Supabase (`pgvector`), com recuperação de 100% dos locais esperados nos casos respondíveis.

O ambiente está pronto para receber as **20 perguntas finais** da equipe e executar a rodada oficial na quinta-feira.
