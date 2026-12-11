# Ensaio da demonstração com DeepSeek Flash

Em **11/12/2026, das 16h33 às 16h35 (horário de Brasília)**, executei nove perguntas de demonstração e dois testes de confirmação. As **11 chamadas reais ao DeepSeek Flash** retornaram HTTP 200, cada uma com um ID distinto da API e contagem de tokens de conclusão. O chat respondeu em **4,71 s de mediana**, com **6 de 11 respostas em até 5 s**. A chamada ao provedor teve mediana de **1,66 s**. [Evidência da execução](evidencia-demo-deepseek-2026-12-11.json)

O teste usou o `POST /api/chat` do FastAPI em loopback, com o mesmo modo informativo do site, busca híbrida com EmbeddingGemma e as tabelas publicadas de passeios, cinema e eventos no Supabase. A instância de teste desativou a indexação automática para executar somente leituras do catálogo. Registrei o contexto efetivamente enviado, a resposta bruta do DeepSeek, a resposta final do chat e as consultas independentes ao Supabase. A análise dá prioridade aos fatos sustentados e à cobertura do pedido. [Contrato do chat](../../../../backend/README.md#contrato)

## Resultados por pergunta

| Caso | Conferência de fatos e cobertura |
| --- | --- |
| **EV-01 · Eventos gratuitos esta semana** | Listou o encontro da AWS, o AI Brasília Meetup e a exposição *Brasília em Foco*. Os três registros estavam publicados como gratuitos e davam suporte à data ou ao período, ao local e aos horários citados. O horário diário da exposição exige confirmação, pois o registro informa hora de início e de término do evento ao longo de vários dias. |
| **DEMO-EV-02 · Eventos gratuitos neste sábado ou domingo** | Listou opções válidas para 12 e 13/12. A API devolveu oito datas de calendário, abrangendo também os demais fins de semana de dezembro. A resposta ainda afirmou que o transporte era gratuito aos domingos, informação ausente dos trechos enviados. |
| **EV-04 · Eventos até R$ 50** | Apresentou três preços iniciais fiéis ao catálogo, de R$ 50, R$ 30 e R$ 35. Avisou que o preço final dependia de lotes e taxas. O cadastro só sustentava candidatos com preço inicial dentro da faixa. |
| **CN-01 · Filmes de hoje com cinema, horário e preço** | O contexto trouxe dois espaços de cinema e uma mostra. O DeepSeek informou essa limitação. A resposta não trouxe um filme com sessão, horário e valor de inteira. |
| **CN-02 · Cinema hoje na Asa Sul ou no Plano Piloto** | Informou *Jogos Vorazes: Amanhecer Na Colheita* no Kinoplex Pátio Brasil, às 16h50, com inteira de R$ 52,44, além da mostra das 19h na Caixa Cultural. A sessão foi conferida pelo ID no Supabase. |
| **S3-01 · Endereço da Catedral** | A resposta final trouxe Esplanada dos Ministérios, Lote 12, e a fonte cadastrada. O texto final foi montado pelo servidor com os campos recuperados após a chamada ao DeepSeek. |
| **S3-02 · Horário e preço do Museu Nacional** | A resposta final trouxe terça a domingo, das 9h às 18h30, e entrada gratuita. O servidor também montou esses campos a partir do registro recuperado. |
| **FIN-08 · Natureza até R$ 15 por pessoa** | Recomendou o Parque Olhos d’Água e a observação de aves no Parque das Garças, ambos gratuitos, e o Jardim Botânico a R$ 5. Os três preços de entrada conferem com os registros enviados. |
| **AB-03 · Preço e horário de um suposto show da Taylor Swift** | Informou que não encontrou o show e deixou seu preço e horário sem confirmação. A leitura independente também retornou zero registros publicados com esse nome. |
| **CN-01-EXATO · Pergunta curta sobre filmes de hoje** | A busca recuperou uma sessão de *Eu Sou O Rocky* às 16h40 no Cinemark Iguatemi, por R$ 61,55, e o DeepSeek a informou. Tanto a formulação da pergunta quanto a programação do catálogo mudaram entre as rodadas. |
| **DEMO-EV-DATAS · Eventos gratuitos em 12 ou 13/12** | Com datas explícitas, a API devolveu só 12 e 13/12 e manteve as opções de eventos. O DeepSeek voltou a mencionar regras de tarifas de ônibus e metrô que estavam ausentes dos trechos. |

O controle direto encontrou **134 registros gratuitos publicados** com datas sobrepostas à semana de 7 a 13/12. Conferi os três IDs usados no EV-01 e seus campos de gratuidade e calendário. Uma leitura posterior encontrou **162 sessões futuras publicadas** para 11/12. A última coleta de cinema registrada pelo backend mudou entre a primeira bateria e a confirmação, de 10/12 às 15h11 para 11/12 às 16h34. A diferença entre as respostas de cinema deve ser interpretada com essa atualização do catálogo. [Consultas e registros correspondentes](evidencia-demo-deepseek-2026-12-11.json)

Os pontos que ficaram abertos para a demonstração são a recuperação de sessões em perguntas amplas sobre cinema, o calendário exibido para “neste sábado ou domingo” e as afirmações extras sobre transporte sem fonte no contexto. O teste foi da rota usada pelo chat e da resposta que ela entrega ao site.
