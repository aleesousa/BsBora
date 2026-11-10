# Guia Operacional de Execução dos Experimentos — Semana 3

Este guia descreve como reproduzir e auditar a comparação sistemática entre **LLM sem RAG** e **LLM com RAG** no BSBora.

---

## 1. Arquitetura do Experimento e Paridade dos Modos

Para garantir uma **comparação justa** e cientificamente válida:

| Critério | Modo A (Sem RAG — Baseline) | Modo B (Com RAG — Recuperação Aumentada) |
| :--- | :--- | :--- |
| **Modelo de Chat** | `qwen3:8b` via Ollama local | `qwen3:8b` via Ollama local |
| **Parâmetros de Geração** | `temperature: 0`, `num_ctx: 16384`, `num_predict: 1024` | `temperature: 0`, `num_ctx: 16384`, `num_predict: 1024` |
| **Prompt Base** | Instrução padrão em PT-BR para não inventar fatos e admitir incerteza | Mesma instrução padrão acrescida das regras de fidelidade aos trechos |
| **Contexto Fornecido** | Nenhum documento ou catálogo (conhecimento paramétrico puro) | Trechos dos top-$K$ documentos recuperados do catálogo oficial |
| **Recuperação** | N/A | `embeddinggemma:300m` (768 dimensões) + RPC `buscar_passeios` no Supabase |
| **Ordem de Execução** | Alternada ($A \to B$ e $B \to A$) | Alternada para mitigar efeitos de aquecimento de cache |

---

## 2. Conjunto de Perguntas (`perguntas_experimento.json`)

O arquivo [perguntas_experimento.json](perguntas_experimento.json) reúne **30 perguntas padronizadas**, com gabarito verificável e metadados estruturados:

- **10 Perguntas de Ajuste / Piloto (`AJU-01` a `AJU-10`):** Usadas na terça-feira para testar o script, aferir latência e calibrar $K$ (match count) e o limiar de similaridade.
- **20 Perguntas de Avaliação Final (`FIN-01` a `FIN-20`):** Reservadas exclusivamente para a rodada oficial de quinta-feira:
  - **Fatos sobre locais do catálogo (6 perguntas):** Preço de entrada, horários, endereço e condições oficiais.
  - **Preferências e restrições combinadas (6 perguntas):** Filtros combinados de teto de preço, categoria temática, região administrativa e acessibilidade.
  - **Informação ausente em local conhecido (4 perguntas):** Casos em que o catálogo tem valor `NULL` ou ausente (duração estimada, adequação infantil não confirmada, linhas de ônibus) para verificar se o modelo reconhece a incerteza ou se alucina.
  - **Local ausente da base ou fora do domínio (4 perguntas):** Atrações de outros estados (Rio de Janeiro, Santa Catarina, São Paulo) ou demandas geográficas impossíveis (praia marítima no DF).

---

## 3. Como Executar o Script de Comparação

O script está implementado em [`backend.experiments.run_comparison`](../../backend/experiments/run_comparison.py).

### Pré-requisitos
1. Ambiente virtual ativado: `source .venv/bin/activate`
2. Variáveis de ambiente configuradas em `backend/.env`
3. Ollama em execução com os modelos carregados:
   ```bash
   ollama run qwen3:8b
   ollama pull embeddinggemma:300m
   ```

### Comandos de Execução

#### A. Rodar o Piloto de Ajuste (10 perguntas)
```bash
python -m backend.experiments.run_comparison --pilot
```

#### B. Rodar em Modo Simulado / Mock (sem depender do Ollama online)
Útil para checar o pipeline, testes de CI ou validação offline:
```bash
python -m backend.experiments.run_comparison --pilot --mock
```

#### C. Rodar a Avaliação Final Completa (20 perguntas)
```bash
python -m backend.experiments.run_comparison --final
```

#### D. Rodar Apenas Uma Pergunta Específica (ex: FIN-01)
```bash
python -m backend.experiments.run_comparison --question-id FIN-01
```

#### E. Calibração de Parâmetros de Busca ($K$ e Limiar)
```bash
python -m backend.experiments.run_comparison --pilot --k 5 --threshold 0.4
```

---

## 4. Artefatos de Evidência Gerados

A cada execução, o script gera automaticamente três tipos de registros na pasta `documentos/semana-3/evidencias/`:

1. **Registro JSON (`experimento_{id}.json`):**
   - Contrato completo de evidências contendo:
     - Prompts exatos enviados ao modelo em ambos os modos.
     - Respostas completas sem truncamento.
     - Trechos recuperados e metadados (`similarity`, `codigo`, `fonte_url`).
     - Tempos de recuperação, tempos de geração e tempo total em milissegundos.
     - Status de cada execução (`ok`, `abstained`, `error`).

2. **Relatório Visual em Markdown (`relatorio_{id}.md`):**
   - Resumo executivo com tabelas comparativas de latência (mediana e média), taxa de Hit@K e saídas lado a lado de cada caso.

3. **Planilha Mestra de Avaliação (`documentos/semana-3/planilha_mestra.csv`):**
   - Linhas pareadas (Modo A e Modo B) com **identificadores cegos** (`identificador_cego`) gerados por hash, permitindo que as avaliadoras (Isabela e Eduarda) revisem as respostas sem viés prévio sobre qual modo produziu cada saída.

---

## 5. Protocolo de Avaliação Humana

Na quinta-feira, as avaliadoras devem preencher as colunas da planilha:

| Coluna | Como preencher |
| :--- | :--- |
| `afirmacoes_corretas` | Número inteiro de afirmações factuais verificáveis sustentadas pelo gabarito. |
| `afirmacoes_sem_suporte` | Número de afirmações falsas, inventadas ou sem suporte documental. |
| `atendimento_pergunta` | `1` se atendeu completamente, `0.5` se parcial, `0` se não atendeu. |
| `fundamentacao_contexto` | `1` se o RAG baseou-se estritamente nos trechos; `0` se extrapolou; `NA` para o Modo A. |
| `cobertura_referencias` | `1` se citou fonte pertinente; `0` se omitiu ou inventou link; `NA` se não aplicável. |
| `abstencao_correta` | `1` se admitiu incerteza em caso não coberto; `0` se inventou resposta; `NA` se respondível. |
| `abstencao_indevida` | `1` se recusou a responder tendo os dados disponíveis; `0` se respondeu corretamente. |
| `avaliador` | Nome da avaliadora responsável pela linha. |

