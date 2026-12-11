# Avaliação do DeepSeek Flash — Semana 7

Nas **mesmas 15 perguntas da Semana 7**, o DeepSeek Flash com RAG obteve **ROUGE-1 de 0,1283**, **ROUGE-L de 0,1106** e **cosseno textual de 0,3088**. O Qwen teve ROUGE maior e cosseno menor nessa bateria. Na revisão manual, o DeepSeek entregou exemplos úteis de eventos gratuitos e sessões de cinema que o Qwen omitiu. As 30 perguntas do E6 da Semana 3 são diferentes e usam outro gabarito. [Coleta do Qwen](../evidencia_avaliacao_chat_rag.json) · [Coleta do DeepSeek](../evidencia_avaliacao_chat_rag_deepseek.json) · [Entrega da Semana 3](../../semana-3/Entrega/entregavel-semana-3.md)

As respostas das Semanas 3 e 7 também foram avaliadas com [cosseno usando EmbeddingGemma](deepseek/similaridade-semantica.md) e [BERTScore](deepseek/bertscore-deepseek.md).

A [auditoria de fidelidade e restrições](deepseek/fidelidade-e-restricoes.md) verifica preço, horário, endereço, orçamento e calendário contra os trechos e registros históricos disponíveis.

O [ensaio da demonstração em 11/12](deepseek/rodada-demo-deepseek-2026-12-11.md) registra 11 chamadas reais ao DeepSeek com o catálogo publicado no Supabase, incluindo o contexto enviado e as respostas finais do chat.

A [bateria do projeto final](deepseek/projeto-final-deepseek-2026-12-11.md) registra uma nova execução das 15 perguntas e calcula ROUGE-1, ROUGE-L, cosseno textual e BERTScore.

A [bateria do projeto final com a Semana 3](deepseek/projeto-final-deepseek-semana-3-2026-12-11.md) repete as 30 perguntas do E6 e calcula as mesmas quatro métricas com os gabaritos originais.

## Métricas textuais recalculadas

| Rodada | Modo | N | ROUGE-1 F1 | ROUGE-L F1 | Cosseno textual |
| --- | --- | ---: | ---: | ---: | ---: |
| Semana 3 · Qwen 2.5 3B (E6) | Sem RAG | 30 | 0,1826 | 0,1468 | 0,3204 |
| Semana 3 · Qwen 2.5 3B (E6) | Com RAG | 30 | 0,3743 | 0,3232 | 0,5193 |
| Semana 7 · Qwen 2.5 3B · API 08/12 | Com RAG | 15 | 0,1662 | 0,1389 | 0,2414 |
| Semana 7 · DeepSeek Flash · API 08/12 | Com RAG | 15 | 0,1283 | 0,1106 | 0,3088 |
| Semana 7 · DeepSeek · capturas 10/12 | Com RAG | 8 | 0,3639 | 0,3103 | 0,4990 |
| Semana 7 · DeepSeek | Sem RAG | — | Sem dados | Sem dados | Sem dados |

Recalculei as médias dos registros brutos com o calculador da Semana 3 e conferi as contas dos JSONs com uma implementação independente. O ROUGE-1 mede a sobreposição de palavras, o ROUGE-L considera a maior subsequência comum de palavras e o cosseno usa contagens de palavras e trigramas de caracteres. As falhas receberam zero nas métricas textuais da API. Os valores das capturas foram corrigidos após preservar os acentos dos gabaritos digitados e conferir a transcrição nas imagens. [Calculador de métricas](../../../backend/experiments/calculate_metrics.py) · [Execução bruta E6](../../semana-3/experimento2-3b/experimento_exp_1794493372_18c66b.json) · [Gabarito E6](../../semana-3/experimento2-3b/perguntas_experimento.json)

As duas coletas de 08/12 têm as mesmas 15 perguntas e os mesmos gabaritos, com revisões distintas (`d48b76c` e `c97346e`). Considerando apenas as 11 perguntas em que ambos retornaram HTTP 200, o padrão se mantém. O ROUGE-1 foi **0,2108 → 0,1458**, o ROUGE-L foi **0,1736 → 0,1216** e o cosseno foi **0,3064 → 0,3501**, do Qwen para o DeepSeek. [Registros do Qwen](../evidencia_avaliacao_chat_rag.json) · [Registros do DeepSeek](../evidencia_avaliacao_chat_rag_deepseek.json)

## O que a leitura das respostas mostrou

- **Eventos gratuitos (EV-01).** Os três códigos recuperados coincidem nas duas coletas. O Qwen disse que não havia eventos gratuitos confirmados e teve **ROUGE-1 de 0,2105**. O DeepSeek nomeou o encontro da AWS, o AI Brasília Meetup e o Eixão do Lazer, com horários, e marcou **0,0750**. O gabarito genérico tem seis palavras relevantes. A resposta do DeepSeek tem 74, com três palavras em comum, o que resulta em `2 × 3 / (6 + 74) = 0,0750`. O ROUGE penalizou a sobreposição proporcional menor mesmo com os detalhes pedidos.
- **Museu Nacional (S3-02).** O DeepSeek informou visitação de terça a domingo, das 9h às 18h30, e entrada gratuita. O gabarito do JSON cita endereço e gratuidade, mas omite o horário pedido. O ROUGE-1 foi **0,0952**.
- **Cinema (CN-01 e CN-02).** O texto do Qwen deixou as sessões sem confirmação. O DeepSeek informou filme, cinema, horário e preço, incluindo o Kinoplex Pátio Brasil às 15h por R$ 47,88. Os códigos específicos de sessões recuperadas diferem nas duas coletas.
- **CCBB (EV-02).** O Qwen entregou a indicação de um evento. O DeepSeek recuperou registros do CCBB no top 3 e falhou ao gerar a resposta (HTTP 502).

[Respostas do Qwen](../evidencia_avaliacao_chat_rag.json) · [Respostas do DeepSeek](../evidencia_avaliacao_chat_rag_deepseek.json) · [Anotações por pergunta](../evidencia_avaliacao_chat_rag.md)

## Hit@3, latência e sucesso técnico com RAG

| Rodada | Hit@3 | Mediana de todas as chamadas | Mediana dos sucessos | Sucesso técnico |
| --- | --- | ---: | ---: | ---: |
| Semana 3 · Qwen (E6) | **24/24** pelo código esperado | 3,663 s | 3,663 s | **30/30 (100%)** com status `ok` e texto |
| Semana 7 · Qwen · API 08/12 | **5/5** estrito | 9,825 s | 9,330 s | **12/15 (80,0%)** com HTTP 200 e texto |
| Semana 7 · DeepSeek · API 08/12 | **5/5** estrito | **5,557 s** | **5,717 s** | **14/15 (93,3%)** com HTTP 200 e texto |
| Semana 7 · Qwen · homologação 10/12 | **5/5** estrito | 9,996 s | 9,996 s | **15/15 (100%)** com HTTP 200 |
| Semana 7 · DeepSeek · homologação 10/12 | **5/5** estrito | **6,264 s** | **6,264 s** | **15/15 (100%)** com HTTP 200 |

Na API de 08/12, as anotações de pertinência dão **11/11 (100%)** para ambos, com dois casos limítrofes e quatro perguntas de abstenção fora do denominador. O Hit@3 estrito da Semana 7 exige o alvo do gabarito no top 3 em cinco perguntas. Em 08/12, **5/15 (33,3%)** tiveram HTTP 200 em até 5 s no DeepSeek. O resumo bruto conta seis chamadas até esse prazo porque inclui o erro 502. [Critérios de Hit@3](../evidencia_issue_131.md) · [Anotações de pertinência](../evidencia_avaliacao_chat_rag.md)

A homologação de **10/12** comparou os dois provedores com as mesmas 15 perguntas e a mesma revisão (`3cd5632`). A mediana caiu **37,3%**, de **9,996 s** para **6,264 s**, com **15/15 HTTP 200** e **5/5 no Hit@3 estrito** em cada configuração. A coleta guardou status, tempos e recuperação. Para métricas textuais e revisão de conteúdo, a evidência vem dos registros de 08/12, que guardaram o corpo das respostas. [Homologação Qwen](../evidencias/issue-131/coleta_shadow_ollama_3cd5632.json) · [Homologação DeepSeek](../evidencias/issue-131/coleta_shadow_deepseek_3cd5632.json)

## Conferência manual das capturas de 10/12

As referências dos oito casos foram redigidas a partir dos critérios do roteiro. Calculei as métricas sobre o texto da resposta acima de “Datas consultadas” e “Locais encontrados”. No CHAT-08, usei a resposta ao segundo turno. O CHAT-06 ficou sem pontuação porque a sessão de referência não foi registrada. O CHAT-09 retornou os quatro sábados de dezembro por regra de calendário. [Roteiro de teste](situacoes-de-teste.MD) · [Capturas do DeepSeek](deepseek/)

| Caso | O que aparece na captura | ROUGE-1 | ROUGE-L | Cosseno |
| --- | --- | ---: | ---: | ---: |
| [CHAT-01](deepseek/chat01.png) | Informa o endereço pedido da Catedral e a fonte. | 0,6400 | 0,6400 | 0,7310 |
| [CHAT-02](deepseek/chat02.png) | Informa horário e entrada gratuita. O link cadastrado é uma busca genérica. | 0,4889 | 0,4000 | 0,5313 |
| [CHAT-03](deepseek/chat03.png) | Informa R$ 5,00 sem explicitar a gratuidade de domingo. | 0,2254 | 0,2254 | 0,4153 |
| [CHAT-04](deepseek/chat04.png) | Recomenda o Parque da Cidade para caminhada e oferece outras opções. | 0,1818 | 0,0992 | 0,4381 |
| [CHAT-05](deepseek/chat05.png) | Mostra oficinas e visitas mediadas, sem confirmar a exposição pedida para a data. | 0,2222 | 0,2222 | 0,3162 |
| [CHAT-07](deepseek/chat07.png) | Distingue o preço inicial de R$ 50,00 do preço final a confirmar. | 0,5915 | 0,3662 | 0,7444 |
| [CHAT-08](deepseek/chat08%282%29.png) | Mantém a referência ao Parque da Cidade e detalha caminhada, ciclismo e acessibilidade. | 0,4000 | 0,4000 | 0,5167 |
| [CHAT-10](deepseek/chat10.png) | Informa a tarifa geral do Cine Brasília sem esclarecer a ausência de confirmação do evento fictício. | 0,1613 | 0,1290 | 0,2987 |

As capturas mostram resposta em **9/9 casos de chat que consultaram o catálogo**. O indicador é visual. A mediana parcial de **7,705 s** usa quatro tempos legíveis (9,26 s, 8,37 s, 7,04 s e 6,89 s). Os dois tempos do CHAT-08 correspondem a turnos distintos. O Hit@3 dessa rodada depende do registro dos três itens retornados pela recuperação. [CHAT-01](deepseek/chat01.png) · [CHAT-02](deepseek/chat02.png) · [CHAT-08, primeiro turno](deepseek/chat08.png) · [CHAT-08, segundo turno](deepseek/chat08%282%29.png)

<details>
<summary>Referências textuais usadas no cálculo das capturas</summary>

| Caso | Referência |
| --- | --- |
| CHAT-01 | A Catedral Metropolitana de Brasília fica na Esplanada dos Ministérios, Lote 12. A fonte é https://catedral.org.br/ |
| CHAT-02 | O Museu Nacional da República funciona de terça a domingo, das 09:00 às 18:30, com entrada gratuita. |
| CHAT-03 | No Jardim Botânico de Brasília, o adulto sem isenção paga R$ 5,00 no sábado. No domingo, a entrada é gratuita no horário normal de visitação. |
| CHAT-04 | O Parque da Cidade Sarah Kubitschek, no Plano Piloto, é gratuito e tem pistas ao ar livre para caminhada. |
| CHAT-05 | O CCBB Brasília tem a exposição gratuita Corpos-Territórios: Cuidados e Bem-Viver Indígena em 12 de dezembro de 2026. Consulte o link da programação da exposição. |
| CHAT-07 | O ingresso do Treino Livre de Escalada Esportiva na UBT Escalada é anunciado a partir de R$ 50,00 por pessoa, sem preço máximo informado. Confirme o valor final na fonte oficial. |
| CHAT-08 | No Parque da Cidade Sarah Kubitschek é possível caminhar e pedalar. O parque tem pistas asfaltadas planas, vagas PCD demarcadas e sanitários acessíveis. |
| CHAT-10 | As fontes consultadas não confirmam a Mostra de Cinema Lunar BsBora XYZ no Cine Brasília em 12 de dezembro de 2026. Preço, sessão e link de compra estão sem confirmação. |

</details>
