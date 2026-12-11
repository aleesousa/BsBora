# BERTScore do DeepSeek Flash

Nas 30 perguntas da Semana 3, o BERTScore F1 médio do DeepSeek Flash passou de **0,6947 sem RAG para 0,6973 com RAG** na resposta final. Nas 20 perguntas reservadas para avaliação final, caiu de **0,7030 para 0,6939**. Com RAG, o Qwen teve F1 médio maior nas duas semanas. [Pontuações por pergunta](bertscore-pontuacoes.csv)

## Semana 3

| Modelo | Resposta avaliada | Precisão (30) | Recall (30) | F1 (30) | Precisão (20) | Recall (20) | F1 (20) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DeepSeek Flash | Sem RAG | 0,6491 | 0,7489 | 0,6947 | 0,6610 | 0,7518 | 0,7030 |
| DeepSeek Flash | Com RAG, texto gerado | 0,6207 | 0,8107 | 0,7019 | 0,6201 | 0,8131 | 0,7023 |
| DeepSeek Flash | Com RAG, resposta final | 0,6205 | 0,7985 | 0,6973 | 0,6154 | 0,7978 | 0,6939 |
| Qwen 2.5 3B | Sem RAG | 0,6651 | 0,7404 | 0,7002 | 0,6697 | 0,7386 | 0,7021 |
| Qwen 2.5 3B | Com RAG, texto gerado | 0,7049 | 0,8053 | 0,7504 | 0,7193 | 0,8174 | 0,7638 |
| Qwen 2.5 3B | Com RAG, resposta final | 0,6620 | 0,7869 | 0,7177 | 0,6639 | 0,7894 | 0,7201 |

Com RAG, a resposta final do DeepSeek cobriu mais do conteúdo dos gabaritos, como indica o recall de **0,7489 para 0,7985** no conjunto completo. A precisão caiu de **0,6491 para 0,6205**, o que limitou o ganho em F1. A resposta final aumentou o F1 do DeepSeek em 17 de 30 perguntas e em 10 das 20 de avaliação final. Os dois modelos receberam o mesmo contexto recuperado no E6. [Execução do DeepSeek](../../../semana-3/experimento-deepseek/exp_1797014394_babd49/experimento_exp_1797014394_babd49.json) · [Execução do Qwen](../../../semana-3/experimento2-3b/experimento_exp_1794493372_18c66b.json)

## Semana 7

| Recorte da coleta de 08/12/2026 | Modelo com RAG | N | Precisão | Recall | F1 |
| --- | --- | ---: | ---: | ---: | ---: |
| Perguntas respondidas por ambos | DeepSeek Flash | 11 | 0,5792 | 0,7308 | 0,6457 |
| Perguntas respondidas por ambos | Qwen 2.5 3B | 11 | 0,6632 | 0,6980 | 0,6792 |
| Respostas disponíveis do modelo | DeepSeek Flash | 14 | 0,5807 | 0,7242 | 0,6440 |
| Respostas disponíveis do modelo | Qwen 2.5 3B | 12 | 0,6628 | 0,6947 | 0,6775 |

Nas 11 perguntas respondidas por ambos, o DeepSeek teve F1 maior em três, menor em sete e igual em uma. Em **EV-01**, o DeepSeek listou três eventos gratuitos e marcou **0,5996**. O Qwen afirmou que não havia eventos gratuitos confirmados e marcou **0,6995**. O gabarito curto descreve o tipo de evento, e a avaliação da afirmação depende dos registros recuperados. As duas coletas usaram revisões distintas do serviço, o que limita atribuir a diferença apenas ao modelo. [Coleta do DeepSeek](../../evidencia_avaliacao_chat_rag_deepseek.json) · [Coleta do Qwen](../../evidencia_avaliacao_chat_rag.json) · [Revisão das respostas](../../evidencia_avaliacao_chat_rag.md)

## Método

- Calculei o BERTScore localmente com o pacote `bert-score==0.3.13`, `transformers==4.52.4` e PyTorch `2.7.1+cpu`. Usei o BERT multilíngue com caixa preservada, camada 9, tokenizador padrão em Python, ponderação uniforme dos tokens e escores brutos, sem ajuste de linha de base. A precisão mede a correspondência dos tokens da resposta com o gabarito, o recall mede a cobertura dos tokens do gabarito e o F1 é a média harmônica dos dois valores por par. As tabelas mostram as médias simples por recorte. [Implementação do BERTScore](https://github.com/Tiiiger/bert_score) · [Revisão dos pesos do BERT multilíngue](https://huggingface.co/google-bert/bert-base-multilingual-cased/tree/3f076fdb1ab68d5b2880cb87a0886f315b8146f8)
- Usei as mesmas respostas arquivadas e os mesmos gabaritos do relatório de EmbeddingGemma, preservando os links e removendo espaços nas extremidades. Atribuí escores a 206 pares de resposta e gabarito em 45 perguntas. Os quatro registros HTTP 502 ficaram com as células de pontuação vazias. O BERTScore compara tokens, enquanto a avaliação anterior compara os vetores dos textos inteiros. [Avaliação por EmbeddingGemma](similaridade-semantica.md)
- O limite de 512 tokens truncou oito registros do DeepSeek com RAG, correspondentes ao texto gerado e à resposta final de quatro perguntas (AJU-06, FIN-09, FIN-10 e FIN-12). Excluindo essas perguntas de todos os modos, o F1 da resposta final do DeepSeek passou de **0,6969 para 0,7051** com RAG nas 26 restantes. Nas 17 restantes da avaliação final, passou de **0,7052 para 0,7018**. O Qwen manteve o F1 médio maior com RAG nesses recortes. O CSV registra o comprimento original incluindo os tokens especiais. [Pontuações e marcação de truncamento](bertscore-pontuacoes.csv)
- Com a referência “A entrada no Museu Nacional é gratuita”, o F1 foi **1,0000** para a frase idêntica, **0,8384** para a paráfrase “Não é preciso pagar ingresso para visitar o Museu Nacional”, **0,8243** para a contradição “A entrada no Museu Nacional custa R$ 50” e **0,7202** para “A previsão para amanhã é de chuva no litoral”. A pontuação da contradição ilustra por que a métrica precisa de revisão factual quando a resposta contém valores ou restrições.
