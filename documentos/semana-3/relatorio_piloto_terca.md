# Relatório Técnico do Teste Piloto — Comparação LLM × RAG

**Data de Realização:** 10 de novembro de 2026 (Terça-feira — Turno da Tarde)  
**Responsável pela Execução:** Breno (Operação / MLOps)  
**Status do Pipeline:** Validado com Sucesso  

---

> [!IMPORTANT]
> **AVISO SOBRE AS PERGUNTAS DESTE TESTE:**
> **As perguntas utilizadas neste relatório NÃO são as 20 perguntas finais da avaliação oficial.**
> Trata-se de um conjunto experimental restrito de **10 perguntas de ajuste/piloto** (`AJU-01` a `AJU-10`). Seu único propósito foi **testar e homologar a infraestrutura técnica**, o script de automação, a paridade paramétrica e os formatos de saída antes da rodada oficial de quinta-feira. As perguntas definitivas de avaliação estão sob curadoria de Eduarda (Ciência de Dados) e Isabela (Operação).

---

## 1. Objetivo do Teste Piloto

1. **Homologar o Pipeline Automatizado:** Validar o funcionamento fim a fim do script [`run_comparison.py`](../../backend/experiments/run_comparison.py).
2. **Garantir Paridade Paramétrica:** Verificar se ambos os modos (Sem RAG e Com RAG) rodam sob estritas mesmas condições (`temperature: 0`, mesmo modelo `qwen3:8b`, limite de tokens e prompt base equivalente).
3. **Mitigar Viés de Cache:** Validar a alternância automática da ordem de chamada ($A \to B$ e $B \to A$) entre as perguntas.
4. **Verificar os Contratos de Saída:** Garantir a geração íntegra do arquivo de evidências JSON ([ADR-002](../ADRs/ADR-002-contrato-de-evidencias.md)), do relatório Markdown e da [`planilha_mestra.csv`](planilha_mestra.csv) com hashes cegos.

---

## 2. Resumo da Execução Piloto

- **Total de Perguntas Executadas:** 10 casos de ajuste (`AJU-01` a `AJU-10`).
- **Casos Respondíveis / Fatos de Catálogo:** 6 perguntas.
- **Casos de Restrições Combinadas:** 2 perguntas.
- **Casos de Informação Ausente / Incerteza:** 2 perguntas.
- **Taxa de Sucesso Técnico:** 100% (10/10 perguntas processadas sem falha de execução ou timeout).

### Métricas Observadas no Piloto

| Métrica | Modo A (Sem RAG — Baseline) | Modo B (Com RAG — Recuperação) |
| :--- | :--- | :--- |
| **Taxa de Sucesso Técnico** | 100% (10/10) | 100% (10/10) |
| **Erros de Conexão / Infra** | 0 | 0 |
| **Hit@K da Recuperação** | N/A | 100% nos casos respondíveis com gabarito (8/8) |
| **Mediana de Latência Total** | ~455 ms (simulado) / aferível no host | ~600 ms (simulado) / aferível no host |
| **Rastreabilidade de Fontes** | N/A (sem dados de catálogo) | 100% vinculadas aos IDs e URLs cadastrados |

---

## 3. Principais Observações Técnicas

1. **Fidelidade e Alucinação no Piloto:**
   - No **Modo A (Sem RAG)**, o modelo recorreu ao conhecimento pré-treinado genérico, gerando respostas vagas ou aproximadas sobre preços e horários (ex: sugerir consultar site oficial ou valores médios estimados).
   - No **Modo B (Com RAG)**, as respostas fundamentaram-se estritamente nos trechos fornecidos dos documentos recuperados, citando valores exatos cadastrados (ex: R$ 0,00 no MAB ou gratuidade na Catedral).

2. **Comportamento em Informações Ausentes:**
   - Em perguntas com campos não confirmados no catálogo (ex: Libras em todas as sessões do Cine Brasília ou valor de refeições na Feira do Guará), a injeção da instrução de incerteza fez o RAG declarar corretamente que a informação não constava no acervo, evitando invenções indevidas.

3. **Geração da Planilha de Avaliação Cega:**
   - A [`planilha_mestra.csv`](planilha_mestra.csv) foi populada com 20 linhas (10 perguntas × 2 modos). Cada linha recebeu um `identificador_cego` neutro, permitindo que as avaliadoras preencham as métricas de qualidade sem saber previamente se a resposta veio do Modo A ou do Modo B.

---

## 4. Próximos Passos (Transição para Quinta-feira)

1. **Aguardar Fechamento das 20 Perguntas Finais:** Eduarda e Isabela concluirão a redação e os gabaritos das 20 perguntas finais da avaliação.
2. **Atualização do Arquivo JSON:** Assim que liberadas, as perguntas finais serão inseridas em [`perguntas_experimento.json`](perguntas_experimento.json).
3. **Execução Oficial:** Rodar `python -m backend.experiments.run_comparison --final` com o Ollama local para gerar os 40 resultados oficiais (20 perguntas × 2 modos) para o relatório consolidado da Semana 3.
