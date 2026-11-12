# Avaliar a rodada experimento2-3b

Configuração: Qwen2.5 3B, embeddinggemma 300M, catálogo `passeios`, no máximo
3 documentos recuperados e similaridade mínima 0,3, política `validated` do PR #20. São 30 perguntas, cada uma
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

Avalie a resposta final em `response_text`. Para medir o comportamento do modelo,
revise também `raw_response_text` e `grounding` em uma planilha separada, sem
misturar as notas do rascunho com as da resposta final. A política `validated`
pode montar a resposta factual pelo servidor. `catalogo_antes.json` preserva os
campos completos do catálogo publicado no início; o JSON do experimento preserva
todos os hits e os prompts efetivamente enviados em cada pergunta.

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

As métricas automáticas não incluem as notas humanas de `avaliacao.csv`. Essas
notas precisam ser consolidadas na planilha. ROUGE e cosseno são medidas de
semelhança textual, não comprovam veracidade nem ausência de alucinação.

Nesta pasta, `metricas.csv` calcula explicitamente Hit@3 sobre os três primeiros
documentos e Hit@K sobre todos os hits, antes da seleção. Como K=3, os cortes são
iguais. Hit indica pelo menos um documento esperado; não mede recuperação de
todos os documentos necessários. Sem códigos esperados, o caso não entra no denominador.

Revise os casos críticos com outra pessoa. Como as perguntas finais já foram
usadas, trate a nova rodada como comparação exploratória após ajustes.
