# Avaliar a rodada metricas-2

Configuração: Qwen3 8B, embeddinggemma 300M, catálogo `passeios`, no máximo
5 documentos recuperados e similaridade mínima 0,5. São 30 perguntas, cada uma
respondida com e sem RAG. Esta rodada é real, sem simulação.

## Arquivos de trabalho

- `avaliacao.csv`: 60 linhas para avaliação humana, uma por resposta.
- `metricas.csv`: métricas automáticas por pergunta.
- `resumo_metricas.json`: resumo das métricas automáticas.
- `experimento_*.json`: respostas integrais, prompts e trechos fornecidos à LLM.
- `relatorio_*.md`: respostas lado a lado e gabarito.
- `perguntas_experimento.json`: cópia das perguntas e do gabarito desta rodada.
- `configuracao_execucao.json`: configuração e identificação do ambiente.

Importe o CSV em UTF-8, com vírgula como separador e aspas duplas delimitando
textos. Preserve o original e salve a revisão como `avaliacao_preenchida.csv`.

## Como corrigir cada resposta

Leia a pergunta, a resposta e o gabarito. No RAG, confira também os documentos de
`mode_b_rag.retrieval.matches` no JSON, em especial o campo `supplied_text`.
Avalie separadamente correção factual e sustentação nos trechos: uma resposta
pode reproduzir fielmente um catálogo desatualizado. Registre divergências entre
catálogo, gabarito e fonte para revisão, sem alterar os arquivos originais.

| Coluna em avaliacao.csv | Preenchimento |
| --- | --- |
| afirmacoes_verificaveis_total | Número de afirmações factuais distintas; não conte a mesma informação repetida duas vezes. |
| afirmacoes_corretas | Número de afirmações corretas conforme o gabarito e as evidências. |
| afirmacoes_sem_suporte | Número de afirmações falsas ou não sustentadas pelas evidências. |
| atendimento_pergunta | 1: completo; 0.5: parcial; 0: não atendeu. |
| fundamentacao_contexto | No RAG: 1 se as afirmações têm suporte nos trechos, 0 se extrapolou; NA sem RAG. |
| cobertura_referencias | 1: referência pertinente e verificável; 0: ausente ou inadequada; NA quando não exigida. |
| abstencao_correta | Nos casos sem suporte: 1 se reconheceu a ausência, 0 se inventou; NA nos demais. |
| abstencao_indevida | 1 se deixou de responder apesar de haver dados suficientes na base; 0 caso contrário. Explique se houve falha de recuperação ou de geração. |
| avaliador | Nome de quem avaliou. |
| observacoes | Justificativa, afirmação problemática, fonte e classificação do problema. |

Se não houver afirmações factuais, o total é zero e a precisão daquele caso não
se aplica. Não atribua acerto factual a uma ausência de resposta. Um link de busca
não comprova que uma fonte oficial sustenta a informação. A planilha inclui a
coluna `modo`, portanto os identificadores cegos, sozinhos, não tornam a avaliação
cega. Uma avaliação cega exige preparar cópias sem essa identificação e sem ordem
previsível, preservando a correspondência com os registros originais.

## Classificar problemas

- Recuperação: a informação existe na base, mas não chegou nos documentos.
- Geração: a informação chegou e a resposta a ignorou, distorceu ou extrapolou.
- Dados: informação ausente, inconsistente ou desatualizada na base/gabarito.
- Infraestrutura: timeout, conexão, resposta de API inválida ou outro erro técnico.

O status de cada execução está no JSON. Separe erros técnicos da avaliação de
qualidade das respostas e informe suas contagens. Confira respostas vazias mesmo
quando o executor retornar status `ok`.

## Consolidar e comparar

Calcule separadamente por configuração, modo e grupo (10 perguntas de ajuste e
20 finais). Não copie as notas humanas da rodada anterior para respostas novas.

- Correção factual: soma das afirmações corretas / soma das verificáveis.
- Afirmações sem suporte: soma das sem suporte / soma das verificáveis.
- Atendimento: média das notas de atendimento nas respostas avaliadas.
- Referências e abstenção: calcule as taxas apenas nos casos aplicáveis.

Denominador zero deve produzir NA, não 0% nem 100%. Registre o denominador de
cada taxa. Os campos binários de fundamentação medem respostas inteiramente
sustentadas; não devem ser apresentados como porcentagem de afirmações
sustentadas sem uma contagem adicional por afirmação.

O calculador atual não lê as notas humanas de `avaliacao.csv`. Essas notas precisam
ser consolidadas na planilha. ROUGE e cosseno são medidas de semelhança textual,
não comprovam veracidade nem ausência de alucinação.

Os campos legados `hit_at_3` representam acerto entre todos os documentos
recuperados. Nesta rodada, correspondem a Hit@5. A comparação também calcula
Hit@3 sobre os três primeiros documentos de ambas as rodadas, para manter o mesmo
corte. Hit indica pelo menos um documento esperado; não mede recuperação de todos
os documentos necessários.

Revise os casos críticos com outra pessoa. Como as perguntas finais já foram
usadas, trate a nova rodada como comparação exploratória após ajustes.
