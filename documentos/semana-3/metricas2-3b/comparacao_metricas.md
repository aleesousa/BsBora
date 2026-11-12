# Avaliação das métricas após o PR #20

Rodada real `exp_1794493372_18c66b`: Qwen2.5:3b, 30 perguntas, 60 resultados, K=3, limiar 0,3, política `validated`.

Erros técnicos: **0/60**; respostas vazias: **0/60**. Sucessos técnicos: 30/30 sem RAG e 30/30 com RAG.

## Resultados automáticos

| Métrica | Sem RAG | RAG: original do modelo | RAG: resposta final |
| --- | ---: | ---: | ---: |
| ROUGE-1 F1 | 0.1826 | 0.3760 | 0.3743 |
| ROUGE-L F1 | 0.1468 | 0.3319 | 0.3232 |
| Cosseno textual | 0.3204 | 0.5249 | 0.5193 |
| Mediana da latência total (ms) | 2088.39 | — | 3663.19 |
| Hit@3, antes da seleção | — | 24/24 | Mesmo conjunto recuperado |

O servidor montou **12/30** respostas com campos do catálogo, pediu esclarecimento em 0/30 e alterou o texto em 12/30. Uma alteração de texto não comprova erro no rascunho.

## Comparação com a rodada anterior do mesmo modelo

Referência: os dois JSONs de `referencia_anterior/`, com 10 e 20 perguntas. As métricas foram recalculadas com o gabarito congelado desta rodada. Os textos das 30 perguntas são iguais.

| Métrica com RAG | Anterior | Atual, resposta final |
| --- | ---: | ---: |
| ROUGE-1 | 0.3819 | 0.3743 |
| ROUGE-L | 0.3287 | 0.3232 |
| Cosseno textual | 0.5184 | 0.5193 |
| Mediana latência total (ms) | 4466.68 | 3663.19 |
| Hit@3 | 24/24 | 24/24 |

Gabaritos alterados desde os registros anteriores: AJU-04. Códigos recuperados na mesma ordem: 27/30 perguntas.

## Recortes

| Grupo | N | ROUGE-1 sem RAG | ROUGE-1 final RAG | Cosseno final RAG | Hit@3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| ajuste | 10 | 0.1649 | 0.3790 | 0.5150 | 8/8 |
| avaliacao_final | 20 | 0.1914 | 0.3720 | 0.5215 | 16/16 |

## Método e limites

- ROUGE usa a tokenização do calculador do projeto. O cosseno usa contagens de palavras (peso 2) e trigramas de caracteres (peso 1); não usa embeddings semânticos nem IDF.
- As três colunas usam o mesmo gabarito, congelado em `perguntas_experimento.json`; o modo sem RAG não recebe o gabarito nem o catálogo.
- A resposta final avalia o sistema com processamento factual pelo servidor. As métricas do rascunho mostram o texto do modelo com o contexto selecionado; não equivalem à política legacy.
- Hit@3 considera pelo menos um código esperado entre os três primeiros recuperados, antes da seleção. Perguntas sem códigos esperados não entram no denominador.
- Latência total inclui recuperação, geração e processamento. A rodada alterna a ordem dos modos; a primeira chamada de chat pode incluir carregamento. Não há controle de carga da máquina/rede entre rodadas.
- São perguntas já utilizadas no desenvolvimento: comparação exploratória, sem avaliação independente. A referência não registra digest do modelo nem hash completo da base.
- Semelhança textual não comprova correção factual ou ausência de alucinação. As notas humanas em `avaliacao.csv` estão pendentes; não foram copiadas da rodada antiga.
- Erros e respostas vazias permanecem nas métricas textuais. A mediana de latência inclui apenas sucessos técnicos. O resumo informa os denominadores.

Consulte `analise_qualitativa.md` para a conferência exploratória dos casos, e `guia_avaliacao.md` para a revisão humana.
