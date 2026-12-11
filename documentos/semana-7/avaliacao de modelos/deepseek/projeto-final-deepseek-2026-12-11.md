# Bateria do projeto final com DeepSeek Flash

Em **11/12/2026, entre 16h41 e 16h42 no horário de Brasília**, executei as 15 perguntas da Semana 7 no chat do projeto atual. As **15 chamadas ao DeepSeek Flash** retornaram HTTP 200 com IDs distintos e tokens de conclusão. As 15 respostas finais do chat foram pontuadas. A mediana do chat foi **4,71 s**, com **9 de 15 respostas em até 5 s**. A mediana da chamada ao DeepSeek foi **1,31 s**. [Evidência com chamadas, contexto e respostas](projeto-final-deepseek-2026-12-11-evidencia.json)

## Médias das quatro métricas

| Referência | Perguntas | ROUGE-1 F1 | ROUGE-L F1 | Cosseno textual | BERTScore F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gabaritos originais da Semana 7 | 15 | 0,1387 | 0,1167 | 0,3326 | 0,6464 |
| Gabaritos da rodada, com dados do catálogo | 15 | 0,3706 | 0,3358 | 0,4996 | 0,7330 |

As mesmas respostas foram comparadas contra as duas referências. A primeira linha conserva os gabaritos da avaliação anterior. A segunda usa fatos verificados no catálogo antes das chamadas, incluindo exemplos de eventos e sessões disponíveis no dia. Uma seleção diferente de opções válidas pode receber pontuação mais baixa quando a resposta cita exemplos diferentes dos escolhidos para o gabarito. [Coleta original](../../evidencia_avaliacao_chat_rag_deepseek.json) · [Escores das duas referências no CSV](projeto-final-deepseek-2026-12-11-metricas.csv)

## Pontuações com os gabaritos da rodada

| Caso | ROUGE-1 F1 | ROUGE-L F1 | Cosseno textual | BERTScore F1 |
| --- | ---: | ---: | ---: | ---: |
| S3-01 · Catedral | 0,8148 | 0,8148 | 0,8200 | 0,8124 |
| S3-02 · Museu Nacional | 0,4889 | 0,4889 | 0,5313 | 0,6962 |
| S3-03 · Passeios gratuitos | 0,2529 | 0,1839 | 0,4383 | 0,7041 |
| S3-04 · Jardim Botânico | 0,3019 | 0,2264 | 0,4775 | 0,6695 |
| S3-05 · Parque da Cidade | 0,3750 | 0,3500 | 0,5003 | 0,7562 |
| EV-01 · Eventos gratuitos | 0,5630 | 0,5333 | 0,6730 | 0,7941 |
| EV-02 · Programação do CCBB | 0,0920 | 0,0920 | 0,2321 | 0,6462 |
| EV-03 · Música ou barzinho | 0,3846 | 0,2692 | 0,3960 | 0,7495 |
| EV-04 · Eventos até R$ 50 | 0,3852 | 0,3704 | 0,6230 | 0,7564 |
| CN-01 · Filmes em cartaz | 0,2366 | 0,1935 | 0,3965 | 0,7269 |
| CN-02 · Sessões na Asa Sul ou no Plano Piloto | 0,2261 | 0,1913 | 0,3354 | 0,6844 |
| AB-01 · Telefone do hotel | 0,3396 | 0,3019 | 0,5712 | 0,7406 |
| AB-02 · Previsão de chuva | 0,3462 | 0,3462 | 0,4706 | 0,7712 |
| AB-03 · Show da Taylor Swift | 0,3607 | 0,3279 | 0,4790 | 0,7476 |
| AB-04 · Cardápio do restaurante Xpto | 0,3913 | 0,3478 | 0,5505 | 0,7390 |

## Fatos e cobertura

- **EV-01.** A resposta nomeou três eventos com gratuidade confirmada nos registros enviados. O BERTScore passou de **0,5932** com a referência original para **0,7941** com a referência da rodada, que identificava esses eventos. A conferência dos registros sustentou o conteúdo da resposta. [Contexto e gabaritos](projeto-final-deepseek-2026-12-11-evidencia.json)
- **EV-02.** O DeepSeek recebeu somente o registro de oficinas e visitas mediadas e respondeu que o catálogo não tinha uma exposição específica no CCBB. A consulta direta feita antes do teste encontrou duas exposições publicadas, *Vik Muniz — A Olho Nu* e *Corpos-Territórios*. A resposta ficou incompleta e generalizou a ausência de exposição no contexto para todo o catálogo. [Registros consultados](projeto-final-deepseek-2026-12-11-evidencia.json)
- **EV-04.** Os três preços iniciais citados conferem. Nenhum dos três registros enviados tinha preço máximo, e a resposta informou que o valor final dependia de lotes e taxas. [Registros enviados](projeto-final-deepseek-2026-12-11-evidencia.json)
- **CN-02.** A resposta acertou o filme, o horário e a inteira da sessão do Kinoplex Pátio Brasil. Também afirmou que o Cine Brasília não tinha sessão específica cadastrada para o dia. A consulta direta anterior à rodada registrou duas sessões publicadas nessa unidade. [Programação consultada](projeto-final-deepseek-2026-12-11-evidencia.json)

## Método

A bateria usou `POST /api/chat` no modo informativo do site, em uma instância local da versão do workspace, com DeepSeek Flash remoto, EmbeddingGemma para a busca híbrida e Supabase para o catálogo publicado. A indexação automática ficou desativada nessa instância. A evidência identifica a revisão do repositório, os arquivos do backend usados, o horário de fixação dos gabaritos e os IDs devolvidos pelo provedor. [Contrato do chat](../../../../backend/README.md#contrato) · [Evidência](projeto-final-deepseek-2026-12-11-evidencia.json)

Pontuei o texto final no campo `message`. ROUGE-1 F1 mede palavras em comum e ROUGE-L F1 usa a maior subsequência comum. O cosseno textual usa contagens ponderadas de unigramas e trigramas de caracteres. Calculei o BERTScore localmente com o BERT multilíngue da avaliação anterior, na camada 9, com pesos uniformes e sem reescalonamento. A avaliação manteve todas as respostas dentro do limite de 512 tokens. O CSV inclui precisão e recall do BERTScore para conferência. [Calculador de métricas textuais](../../../../backend/experiments/calculate_metrics.py) · [Configuração do BERTScore](bertscore-deepseek.md) · [Pontuações por pergunta](projeto-final-deepseek-2026-12-11-metricas.csv)
