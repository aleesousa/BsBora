# Comparação de métricas — nova rodada

Referência: K=3, limiar 0,3. Nova rodada: K=5, limiar 0,5.

As métricas históricas foram recalculadas com o gabarito atual. Os textos das 30 perguntas são iguais; o gabarito mudou em 7 casos desde os registros históricos. Não há nova avaliação humana preenchida.

| Métrica | Anterior | Nova |
| --- | ---: | ---: |
| ROUGE-1 com RAG | 0.3764 | 0.3438 |
| ROUGE-L com RAG | 0.3277 | 0.2892 |
| Cosseno textual com RAG | 0.5202 | 0.4926 |
| Mediana de latência com RAG (ms) | 30144.97 | 23754.99 |
| ROUGE-1 sem RAG | 0.1872 | 0.1872 |
| Cosseno textual sem RAG | 0.3689 | 0.3689 |
| Mediana de latência sem RAG (ms) | 26485.49 | 27251.82 |
| Hit@3, mesmo corte nas duas rodadas | 24/24 (100.0%) | 20/24 (83.3%) |
| Hit@5 | Não disponível: referência recuperou no máximo 3 | 20/24 (83.3%) |

Erros técnicos: 0 de 60 resultados. Respostas vazias: 0.

## Recortes da nova rodada

| Grupo | Perguntas | ROUGE-1 com RAG | Cosseno com RAG | Hit@5 |
| --- | ---: | ---: | ---: | --- |
| ajuste | 10 | 0.3540 | 0.4990 | 6/8 (75.0%) |
| avaliacao_final | 20 | 0.3387 | 0.4894 | 14/16 (87.5%) |

## Limites de interpretação

- ROUGE e cosseno medem semelhança textual. A correção factual, as referências e as abstenções exigem a revisão descrita em guia_avaliacao.md.
- O campo legado hit_at_3 do calculador representa Hit@K, portanto Hit@5 nesta rodada. A tabela acima recalcula separadamente o corte comum Hit@3.
- Duas configurações de recuperação foram alteradas simultaneamente. Esta rodada não separa o efeito de K do efeito do limiar.
- A referência é histórica; condições de carga, aquecimento e rede não foram controladas entre as rodadas. Os tempos não isolam o efeito do RAG.
- As perguntas finais já foram usadas. A comparação é exploratória e não constitui avaliação independente após a calibração.
- A presença de um documento esperado não garante a presença de todos os fatos necessários. Erros e respostas vazias permanecem registrados.

## Casos para revisão

Documentos esperados não recuperados em Hit@5: AJU-05, AJU-06, FIN-08, FIN-12.

Confira esses casos em comparacao_por_pergunta.csv e nos trechos do JSON. A ausência do código esperado pelo gabarito não substitui a revisão de alternativas válidas.
