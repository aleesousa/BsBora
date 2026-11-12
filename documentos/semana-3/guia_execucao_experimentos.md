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

### Seleção de local e validação dos campos (nova versão)

O executor agora usa `--rag-policy validated` por padrão. Há três políticas para
comparar as mudanças, mantendo modelo, K, limiar e perguntas iguais:

| Política | Contexto do modelo | Resposta apresentada |
| --- | --- | --- |
| `legacy` | Todos os hits, como na versão anterior | Texto original do modelo |
| `selected` | Locais citados reconhecidos; vários candidatos em recomendações | Texto original do modelo |
| `validated` | Mesma seleção de `selected` | Campos do catálogo nas consultas diretas cobertas; texto do modelo nos demais casos |

A seleção usa somente a pergunta e os metadados recuperados, nunca o gabarito,
tipo ou ID da pergunta. Nomes, códigos, siglas e aliases são derivados do cadastro.
Não procura um local ausente do top-K em outra fonte nem escolhe automaticamente
o primeiro hit como identidade. Nomes ambíguos exigem esclarecimento.

Na política `validated`, preço de entrada, horários de funcionamento, endereço,
acessibilidade, duração e adequação infantil de um local identificado são
apresentados diretamente a partir dos campos completos do catálogo. A duração
desconhecida continua desconhecida mesmo que outro museu tenha duração conhecida.
A fonte é anexada pelo servidor. Isso não valida semanticamente qualquer texto:
recomendações, serviços específicos, programação de eventos/sessões e consultas
sem identidade reconhecida ainda exigem revisão humana. No chat, a mesma seleção
e montagem de respostas se aplica às consultas diretas, preservando a validação
existente dos roteiros e sessões de cinema.

#### Preço e regras textuais do Supabase (`local-campos-v2`)

O campo `regras_preco` dos metadados recuperados também é evidência sobre a entrada.
A resposta não depende apenas do preenchimento de `preco_minimo` e `preco_maximo`.
Exemplos de comportamento na política `validated`:

| Cadastro do local | Resposta |
| --- | --- |
| Mínimo 0, máximo desconhecido, regra `Entrada de graça` | Informa entrada gratuita, conforme a regra cadastrada |
| Ambos os limites desconhecidos, regra `Entrada franca` | Informa a gratuidade documentada |
| Regra `Entrada gratuita para crianças até 5 anos` | Apresenta a regra completa sem afirmar gratuidade para todos |
| Regra `Entrada gratuita, mediante agendamento` | Preserva a exigência de agendamento |
| Limites desconhecidos, regra `Inteira R$ 20; meia R$ 10` | Apresenta os valores e condições do texto, sem inventar limites numéricos |
| Regra de gratuidade geral com algum limite numérico positivo | Informa a divergência e preserva os valores e a regra para conferência |
| Mínimo 0, máximo desconhecido e regra ausente | Continua sem confirmar o preço completo ou a gratuidade |

Expressões como `de graça`, `grátis`, `entrada franca` e `sem taxa de entrada`
passam a ser reconhecidas nas perguntas e/ou nas regras de gratuidade geral.
O reconhecimento é conservador: textos não reconhecidos como gratuidade geral
são apresentados integralmente nas consultas com dados numéricos incompletos ou
com ambos os limites iguais a zero. Assim, isenções de dias/públicos específicos,
negativas e gratuidade de serviços acessórios não viram gratuidade geral de entrada.
Faixas numéricas completas e consistentes continuam disponíveis junto das regras.

Essa interpretação usa o próprio registro recuperado do Supabase, sem dados do
gabarito, sem pesquisa externa e sem alterar o banco. O máximo desconhecido
permanece `null` nas referências e nas regras de orçamento/agendamento. Uma pergunta
específica pelo limite máximo pode informar a gratuidade documentada e, ao mesmo
tempo, esclarecer que o campo numérico máximo não foi preenchido.

Exemplo para executar a nova versão em uma pasta separada:

```sh
.venv/bin/python -m backend.experiments.run_comparison --pilot \
  --model qwen2.5:3b --k 3 --threshold 0.3 --rag-policy validated \
  --output-dir resultados/rag-validado --csv-file resultados/rag-validado/avaliacao.csv
```

Use outras pastas e `--rag-policy legacy` ou `--rag-policy selected` para isolar
o efeito de cada alteração. `repeat_all` também aceita `--rag-policy`.
Cada JSON/Markdown do executor recebe um ID novo; os arquivos históricos não são
reescritos. O CSV é acrescentado ao arquivo escolhido, por isso use um caminho
separado por política ou `--no-export-csv` para evitar misturar avaliações.

Os novos registros guardam `raw_response_text` (resposta original), `response_text`
(resposta final), `grounding` (seleção, campos consultados e tratamento aplicado),
política, versão e tamanho de contexto. Hit@K continua sendo calculado sobre todos
os documentos recuperados, antes da seleção. As métricas principais avaliam a
resposta final do sistema; `rouge1_b_raw`/`cosine_b_raw` por pergunta e suas médias
no resumo permitem conferir a saída original. Uma diferença entre os textos não
comprova que havia erro: o servidor pode reformular uma resposta já correta.

Essa versão avalia um sistema RAG com processamento pelo servidor, não apenas a
capacidade do modelo de ler o contexto. O modo sem RAG permanece inalterado.
Rodadas com as perguntas já utilizadas são exploratórias; uma avaliação
independente requer perguntas novas. `--mock` continua sendo uma simulação e não
exercita a seleção ou a validação real dos campos; esses caminhos têm testes com
transporte HTTP simulado e metadados reais do contrato.

### Repetir todas as perguntas em outra máquina com o RAG ajustado

As evidências reais existentes incluem as 10 perguntas de ajuste e as 20 finais,
com `K=3` e limiar `0.3`. Para repetir as 30 perguntas nos dois modos, usando
`K=5` e aumentando o limiar para `0.5`, execute na raiz do projeto:

```powershell
# Windows, após a preparação de COMO_RODAR_WINDOWS.md:
.\.venv\Scripts\python.exe -X utf8 -m backend.experiments.repeat_all
```

```sh
# macOS/Linux, com o ambiente e as dependências instalados:
.venv/bin/python -m backend.experiments.repeat_all
```

O comando usa os executores existentes, faz 60 avaliações (30 perguntas em cada
modo) e recalcula as métricas. Não altera o `.env`, os modelos ou o índice.
Por padrão, aplica a política `validated` descrita acima; use `--rag-policy legacy`
para reproduzir a montagem de contexto anterior. Cada execução cria uma pasta exclusiva em `resultados/rag-k5-<id>/`,
contendo o JSON de evidências, o relatório Markdown, `avaliacao.csv` para revisão
humana, `metricas.csv` e `resumo_metricas.json`. Erros nas respostas ficam
registrados e fazem o comando terminar com código diferente de zero.

Na outra máquina, use a mesma versão do projeto, o mesmo catálogo/índice do
Supabase, o mesmo conjunto de perguntas e os mesmos modelos do Ollama. Crie uma
nova `.venv` e configure `backend/.env`; no Windows, instale também `tzdata`, como
explicado no guia de instalação. O aplicativo Ollama deve estar em execução. Não
é necessário iniciar o servidor FastAPI. A compatibilidade do modelo de
embeddings com o índice é verificada durante a recuperação.

Para medir o efeito de K sem misturar diferenças de hardware, repita também a
configuração original nessa máquina, em uma pasta automaticamente separada:

```sh
python -m backend.experiments.repeat_all --k 3 --threshold 0.3
```

Nesse último comando, `python` é o interpretador da `.venv` ativada; também pode
usar o caminho completo do interpretador mostrado acima para seu sistema.
Os nomes legados `hit_at_3` nos CSVs e no resumo do calculador indicam, na prática,
acerto entre todos os documentos recuperados: com `K=5`, interprete como Hit@5.
Compare também a correção das respostas por revisão humana, pois aumentar K pode
elevar Hit@K sem melhorar a resposta. Os novos CSVs não herdam avaliações humanas
anteriores; ROUGE e cosseno textual não comprovam factualidade.

Como as perguntas finais já foram executadas, esta repetição é uma comparação
exploratória após ajustes. Use as perguntas de ajuste para escolher parâmetros;
uma nova avaliação independente exige perguntas ainda não usadas na calibração.
Para verificar apenas o funcionamento do comando, existe `--mock`; seus resultados
são simulados e não devem ser usados como medida de melhora do RAG.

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

