# Similaridade semântica do DeepSeek Flash

Nas 30 perguntas do E6 da Semana 3, a similaridade semântica média do DeepSeek Flash com o gabarito subiu de **0,7571 sem RAG para 0,8360 com RAG**, um ganho de **0,0789**. A resposta final melhorou em **25 das 30 perguntas**, incluindo **16 das 20 perguntas de avaliação final**. O resultado mede a proximidade de sentido com a resposta esperada. [Execução do DeepSeek](../../../semana-3/experimento-deepseek/exp_1797014394_babd49/experimento_exp_1797014394_babd49.json)

As mesmas respostas e gabaritos também foram avaliados no [relatório de BERTScore](bertscore-deepseek.md).

## Semana 3

| Modelo | Resposta avaliada | 30 perguntas | 20 de avaliação final |
| --- | --- | ---: | ---: |
| DeepSeek Flash | Sem RAG | 0,7571 | 0,7573 |
| DeepSeek Flash | Com RAG, texto gerado | 0,8367 | 0,8382 |
| DeepSeek Flash | Com RAG, resposta final | **0,8360** | **0,8361** |
| Qwen 2.5 3B | Sem RAG | 0,7110 | 0,7136 |
| Qwen 2.5 3B | Com RAG, texto gerado | 0,8057 | 0,8255 |
| Qwen 2.5 3B | Com RAG, resposta final | 0,8069 | 0,8164 |

O texto gerado com RAG antes do tratamento do servidor ganhou **0,0796** sobre o DeepSeek sem RAG. Os dois modelos usaram as mesmas perguntas, gabaritos e evidências recuperadas no E6. O tratamento do servidor produziu a mesma resposta final nos dois modelos em **12 das 30 perguntas**. No recorte de avaliação final, a vantagem média do DeepSeek sobre o Qwen foi de **0,0127** no texto gerado e de **0,0196** na resposta final, calculada antes do arredondamento. [Execução do Qwen](../../../semana-3/experimento2-3b/experimento_exp_1794493372_18c66b.json) · [Método da reexecução com DeepSeek](../../../semana-3/experimento-deepseek/README.md)

Em **FIN-08**, a resposta com RAG obteve **0,8820**, embora tenha chamado o Parque Olhos d’Água de única opção até R$ 15 e depois reconhecido que o Jardim Botânico, a R$ 5, também cabia no orçamento. Em **FIN-18**, a pontuação caiu de **0,7770 para 0,6856**. A resposta ainda localizou o Beto Carrero World em Santa Catarina, mas acrescentou três sugestões de parques do DF que o gabarito não pedia. [Respostas completas](../../../semana-3/experimento-deepseek/exp_1797014394_babd49/experimento_exp_1797014394_babd49.json)

## Semana 7

Na coleta da API de 08/12/2026, considerando as **11 perguntas em que ambos retornaram texto com HTTP 200**, o DeepSeek Flash com RAG obteve **0,7659**, ante **0,7085** do Qwen, uma diferença de **0,0574**. O DeepSeek pontuou acima em oito casos, abaixo em dois e empatou em um. Considerando as respostas disponíveis de cada modelo, as médias foram **0,7511 (14/15)** para o DeepSeek e **0,7117 (12/15)** para o Qwen. [Coleta do DeepSeek](../../evidencia_avaliacao_chat_rag_deepseek.json) · [Coleta do Qwen](../../evidencia_avaliacao_chat_rag.json)

As coletas da Semana 7 usaram revisões distintas do serviço, e alguns gabaritos eram descrições breves. Por exemplo, o de **S3-02** menciona a gratuidade, mas omite o horário do Museu Nacional que a resposta entregou. A bateria tem perguntas e gabaritos próprios, então a diferença entre as médias das semanas não mede evolução do modelo. [Anotações da coleta](../../evidencia_avaliacao_chat_rag.md)

## Método de cálculo

- Comparei o gabarito e cada resposta arquivada como textos completos, preservando os links e removendo espaços nas extremidades. Usei `expected_answer`, `response_text` e `raw_response_text` no E6. Na Semana 7, usei `gabarito` e `resposta` com HTTP 200. Falhas HTTP 502 ficaram sem pontuação.
- Gerei embeddings de 768 dimensões com `embeddinggemma:300m` no Ollama local 0.40.15, usando o prefixo de similaridade de sentenças `task: sentence similarity | query: ` nos dois textos e sem truncamento. Usei o cosseno entre os dois vetores e tirei a média simples por recorte. O digest do modelo foi `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1`. [Documentação do EmbeddingGemma](https://ai.google.dev/gemma/docs/embeddinggemma/inference-embeddinggemma-with-sentence-transformers?hl=pt-br)
- O cosseno semântico varia de −1 a 1. A métrica captura proximidade de sentido e assunto e precisa ser complementada por conferência factual de preços, horários e restrições. No controle com “A entrada no Museu Nacional é gratuita”, a frase idêntica marcou **1,0000**, a paráfrase “Não é preciso pagar ingresso para visitar o Museu Nacional” marcou **0,9373**, a afirmação contraditória “A entrada no Museu Nacional custa R$ 50” marcou **0,7231** e a frase sobre chuva no litoral marcou **0,3652**.

## Pontuações por pergunta

### Semana 3

| ID | DeepSeek sem RAG | DeepSeek RAG gerado | DeepSeek RAG final | Qwen sem RAG | Qwen RAG gerado | Qwen RAG final |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| AJU-01 | 0,8316 | 0,9185 | 0,8944 | 0,6902 | 0,7578 | 0,8944 |
| AJU-02 | 0,8561 | 0,8833 | 0,8817 | 0,8969 | 0,8791 | 0,8817 |
| AJU-03 | 0,7420 | 0,8288 | 0,8002 | 0,6545 | 0,7575 | 0,8002 |
| AJU-04 | 0,5905 | 0,7250 | 0,8007 | 0,6155 | 0,7652 | 0,8007 |
| AJU-05 | 0,8102 | 0,8629 | 0,8629 | 0,7991 | 0,8674 | 0,8674 |
| AJU-06 | 0,7637 | 0,8371 | 0,8371 | 0,7600 | 0,8441 | 0,8441 |
| AJU-07 | 0,8010 | 0,8146 | 0,8146 | 0,7277 | 0,7056 | 0,7056 |
| AJU-08 | 0,6134 | 0,8767 | 0,8767 | 0,6022 | 0,6509 | 0,6509 |
| AJU-09 | 0,8099 | 0,8575 | 0,8575 | 0,6000 | 0,7228 | 0,7228 |
| AJU-10 | 0,7495 | 0,7326 | 0,7326 | 0,7112 | 0,7098 | 0,7098 |
| FIN-01 | 0,5806 | 0,7401 | 0,7491 | 0,5872 | 0,7877 | 0,7491 |
| FIN-02 | 0,7029 | 0,8919 | 0,9027 | 0,7428 | 0,8792 | 0,9027 |
| FIN-03 | 0,7273 | 0,8644 | 0,8997 | 0,7597 | 0,8875 | 0,8997 |
| FIN-04 | 0,7324 | 0,8417 | 0,8361 | 0,5845 | 0,8480 | 0,8361 |
| FIN-05 | 0,6943 | 0,9178 | 0,9122 | 0,6359 | 0,9522 | 0,9122 |
| FIN-06 | 0,7516 | 0,8729 | 0,8992 | 0,6982 | 0,9470 | 0,8992 |
| FIN-07 | 0,8557 | 0,8605 | 0,8605 | 0,8635 | 0,8312 | 0,8312 |
| FIN-08 | 0,7826 | 0,8820 | 0,8820 | 0,7929 | 0,7969 | 0,7969 |
| FIN-09 | 0,7383 | 0,8724 | 0,8724 | 0,8079 | 0,8994 | 0,8994 |
| FIN-10 | 0,8780 | 0,8809 | 0,8809 | 0,7736 | 0,9056 | 0,9056 |
| FIN-11 | 0,7432 | 0,8418 | 0,8418 | 0,6664 | 0,8075 | 0,8075 |
| FIN-12 | 0,8394 | 0,8857 | 0,8857 | 0,8283 | 0,8849 | 0,8849 |
| FIN-13 | 0,7670 | 0,8692 | 0,7937 | 0,6504 | 0,8583 | 0,7937 |
| FIN-14 | 0,8369 | 0,8689 | 0,8312 | 0,7286 | 0,8463 | 0,8312 |
| FIN-15 | 0,6666 | 0,8232 | 0,8232 | 0,7247 | 0,8664 | 0,8664 |
| FIN-16 | 0,8059 | 0,7960 | 0,7960 | 0,8304 | 0,8421 | 0,8421 |
| FIN-17 | 0,7764 | 0,8258 | 0,8258 | 0,6693 | 0,7020 | 0,7020 |
| FIN-18 | 0,7770 | 0,6856 | 0,6856 | 0,6137 | 0,5773 | 0,5773 |
| FIN-19 | 0,8381 | 0,7658 | 0,7658 | 0,7088 | 0,6489 | 0,6489 |
| FIN-20 | 0,6512 | 0,7775 | 0,7775 | 0,6051 | 0,7423 | 0,7423 |

### Semana 7

| ID | DeepSeek com RAG | Qwen com RAG |
| --- | ---: | ---: |
| S3-01 | 0,6403 | — |
| S3-02 | 0,6900 | — |
| S3-03 | 0,7601 | — |
| S3-04 | 0,8123 | 0,8123 |
| S3-05 | 0,7735 | 0,7664 |
| EV-01 | 0,8118 | 0,5988 |
| EV-02 | — | 0,7466 |
| EV-03 | 0,7773 | 0,6381 |
| EV-04 | 0,8043 | 0,6140 |
| CN-01 | 0,7891 | 0,7764 |
| CN-02 | 0,7787 | 0,7009 |
| AB-01 | 0,6895 | 0,7884 |
| AB-02 | 0,6391 | 0,5676 |
| AB-03 | 0,7438 | 0,8072 |
| AB-04 | 0,8051 | 0,7231 |
