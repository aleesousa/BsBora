# Projeto final com DeepSeek Flash · 30 perguntas da Semana 3

Em 11/12/2026, executei as 30 perguntas do E6 pela rota `POST /api/chat` do projeto final, no modo informativo com RAG e com o catálogo publicado no Supabase. Cada pergunta gerou uma requisição real ao DeepSeek Flash. O provedor retornou HTTP 200 nas 30 chamadas iniciais, e o chat entregou **29 respostas válidas**. A mediana inicial do chat foi **5,35 s**, com **3 de 30 respostas válidas em até 5 s**. A mediana da chamada ao provedor foi **1,20 s**. [Requisições e respostas](projeto-final-deepseek-semana-3-2026-12-11-evidencia.json)

## Médias das métricas

| Recorte | Respostas pontuadas | ROUGE-1 F1 | ROUGE-L F1 | Cosseno textual | BERTScore F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bateria completa | 29/30 | 0,3633 | 0,3030 | 0,5214 | 0,7090 |
| Perguntas de ajuste | 10/10 | 0,3879 | 0,3012 | 0,5354 | 0,7040 |
| Avaliação final | 19/20 | 0,3503 | 0,3039 | 0,5141 | 0,7116 |

Usei os gabaritos originais do E6, fixados antes das chamadas, e pontuei o texto final em `message`. ROUGE-1 compara palavras em comum e ROUGE-L usa a maior subsequência comum. O cosseno textual usa unigramas e trigramas de caracteres ponderados. O BERTScore usa a camada 9 do BERT multilíngue, com pesos uniformes e sem reescalonamento. Todos os pares pontuados couberam no limite de 512 tokens. O CSV inclui também precisão e recall do BERTScore. [Gabaritos do E6](../../../semana-3/experimento2-3b/perguntas_experimento.json) · [Métricas por pergunta](projeto-final-deepseek-semana-3-2026-12-11-metricas.csv)

## Ocorrências

- **FIN-17, Museu do Amanhã.** O DeepSeek retornou HTTP 200 com quebra de linha literal dentro de uma string JSON. O backend recusou o conteúdo com HTTP 502. Repeti a mesma pergunta em uma requisição real adicional, e o erro se repetiu. O CSV deixa o caso sem pontuação, e as médias usam as 29 respostas disponíveis. [Tentativa inicial e reteste](projeto-final-deepseek-semana-3-2026-12-11-evidencia.json)
- **FIN-08, natureza até R$ 15.** A resposta obteve **BERTScore F1 de 0,6882**. As três opções recomendadas estavam dentro do teto, conforme os registros enviados. O Parque Olhos d’Água e a observação de aves no Parque das Garças eram gratuitos, e o Jardim Botânico custava R$ 5. O passeio de observação de aves era uma opção válida adicional aos exemplos do gabarito original. [Resposta e registros enviados](projeto-final-deepseek-semana-3-2026-12-11-evidencia.json)

A execução usou a versão local do projeto e a recuperação atual sobre passeios, cinema e eventos, com indexação automática desativada para manter a coleta somente de leitura. O E6 histórico usou um catálogo de passeios e contexto congelado, e o catálogo ao vivo pode recuperar opções diferentes.
