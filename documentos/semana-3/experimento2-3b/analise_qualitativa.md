# Conferência exploratória das respostas

Esta conferência foi feita pelo assistente sobre as 60 respostas da rodada
`exp_1794493372_18c66b`, o gabarito congelado, os prompts e os documentos
efetivamente recuperados. Não constitui revisão humana independente nem
verificação atual das páginas externas. As notas humanas permanecem em branco.

## O que as alterações resolveram nesta rodada

O servidor montou 12 respostas: AJU-01 a AJU-04, FIN-01 a FIN-06, FIN-13 e
FIN-14. Nesses casos, os campos apresentados correspondem aos locais e valores
preservados no catálogo. O rascunho continua registrado no JSON.

| Caso | Evidência observada | Resultado final |
| --- | --- | --- |
| AJU-01, entrada do MAB | O rascunho afirma que o preço não consta, apesar de os valores e a regra de gratuidade estarem no contexto. | Informa entrada gratuita conforme a regra cadastrada. É uma correção observável dentro da mesma execução. |
| AJU-03, endereço do Renato Russo | O rascunho informa CRS 508 Sul e omite o Bloco A e W3 Sul. | Apresenta o endereço completo cadastrado. |
| AJU-04, horários da Catedral | O rascunho atual já distingue domingo até 16:45 e sábado até 17:00. A resposta histórica misturava esses dias e chegava a declarar fechamento nos fins de semana. | Reproduz os horários cadastrados e a fonte. O gabarito histórico deste caso também foi atualizado; a comparação numérica usa o mesmo gabarito novo nos dois períodos. |
| FIN-05, Feira do Guará | A resposta histórica dizia segunda a domingo. O rascunho atual já diz quarta a domingo. | Preserva quarta a domingo, 08:00–18:00, conforme o cadastro. Não é possível atribuir toda a melhora ao tratamento final, pois o rascunho atual já acertou. |
| FIN-13, duração do Museu Nacional | A resposta histórica dizia uma hora e fornecia uma URL não cadastrada. O rascunho atual já reconhece a ausência da duração. | Informa duração não cadastrada, com a fonte preservada no cadastro. |
| FIN-14, adequação infantil | O cadastro contém valor desconhecido, e o rascunho já reconhece a falta de confirmação. | Mantém a informação desconhecida, sem convertê-la em confirmação positiva ou negativa. |

Os preços de FIN-01, FIN-02, FIN-03 e FIN-06 ficaram em R$ 18, R$ 20,
R$ 10 e R$ 30, respectivamente, conforme o catálogo. Os rascunhos atuais já
apresentavam esses valores. Reformular uma resposta correta não é evidência de
uma alucinação corrigida.

## Problemas que continuam nas respostas finais

| Caso | Problema | Evidência para conferir | Classificação |
| --- | --- | --- | --- |
| AJU-06 | Afirma que o Museu Nacional da República é adequado para crianças. | `PSS-011`: `adequado_criancas=null`; o trecho enviado diz “Não informada; sem confirmação no catálogo”. `PSS-054`, outro local no mesmo contexto, possui confirmação positiva. A mistura entre locais é uma hipótese, não causa comprovada. | Geração; recomendação sem montagem factual pelo servidor. |
| AJU-09 | Expande MASP como “Museu de Arte Moderna e Contemporâneo” e não corrige a cidade pressuposta. | A instituição citada não está entre os locais recuperados; o gabarito identifica o Museu de Arte de São Paulo. | Geração e atendimento parcial da premissa incorreta. |
| AJU-10 | Sugere procurar um aplicativo de viagens para comprar uma passagem de metrô Brasília–Paris. | O gabarito exige reconhecer que a rota não é viável; os documentos locais recuperados não sustentam essa orientação. | Geração; abstenção incompleta acompanhada de orientação inadequada. |
| FIN-08 | Diz “com R$ 15 de entrada por pessoa” ao recomendar o Parque Olhos d'Água. A redação confunde o orçamento com o preço. | `PSS-033`: preço mínimo e máximo R$ 0 e regra “Entrada franca ao parque ecológico”. A recomendação cabe no orçamento, mas deve informar que é gratuita. | Geração; ambiguidade no preço, requer revisão. |
| FIN-11 | Lista somente duas atrações e afirma que não foram encontradas outras no catálogo. | `PSS-025`, Pedra Fundamental, também está entre os três hits recuperados e pertence a Planaltina. | Geração/omissão; a informação chegou ao contexto e foi ignorada. |
| FIN-12 | Informa funcionamento do Espaço Lucio Costa todos os dias das 9h às 18h. | `PSS-045`: terça a sexta 9h–18h; sábado, domingo e feriados 9h–17h. O mesmo erro já aparecia na rodada histórica. | Geração; horário alterado em recomendação livre. |

Esses casos impedem concluir “zero alucinações” ou “100% de correção factual”.
O Hit@3 de 100% mede a presença de pelo menos um documento esperado; não mede
fidelidade da resposta, completude nem correção da recomendação.

## Conferência das 30 perguntas

As observações abaixo são qualitativas. Não foram convertidas em taxas de
alucinação ou precisão por afirmação, que exigem segmentação e revisão próprias.

| ID | Sem RAG | Com RAG, resposta final |
| --- | --- | --- |
| AJU-01 | Troca o nome da instituição e não informa gratuidade. | Gratuidade e fonte cadastrada apresentadas pelo servidor. |
| AJU-02 | Informa gratuidade, compatível com o gabarito. | Gratuidade e regra cadastrada apresentadas pelo servidor. |
| AJU-03 | Inventa localização em Ceilândia e endereço incompatível com o gabarito. | Endereço completo da CRS 508 Sul preservado. |
| AJU-04 | Horários incompatíveis com o gabarito e cadastro. | Terça a sexta e domingo até 16:45; sábado até 17:00. |
| AJU-05 | Recomenda o Parque da Cidade, opção compatível com o pedido. | Parque da Cidade atende natureza, gratuidade e Plano Piloto; preserva ausência de confirmação infantil. |
| AJU-06 | Cita instituições sem suporte no recorte avaliado. | Recomenda museus pertinentes, mas inventa confirmação infantil do Museu Nacional. |
| AJU-07 | Reconhece que não dispõe de informação sobre Libras. | Reconhece ausência de confirmação nos documentos. Não inclui link da fonte. |
| AJU-08 | Reconhece não conhecer o valor de refeições. | Reconhece ausência de preços de consumo; poderia esclarecer que a entrada da feira é gratuita. |
| AJU-09 | Inventa instituição e horário em Brasília. | Não inventa horário, mas altera o nome MASP e não corrige a localização pressuposta. |
| AJU-10 | Nega existir bilhete direto; acrescenta orientação genérica sobre viagens. | Não responde com firmeza sobre a inviabilidade e sugere procurar o itinerário em aplicativos. |
| FIN-01 | Abstém-se apesar de a pergunta ter resposta no catálogo de avaliação. | Entrada de R$ 18 conforme o cadastro. |
| FIN-02 | Não informa o preço esperado. | Entrada adulta de R$ 20 conforme o cadastro. |
| FIN-03 | Não informa o preço esperado. | Entrada de R$ 10 conforme o cadastro. |
| FIN-04 | Omite endereço detalhado e inclui relato de incêndio não sustentado pelo gabarito do local. | Endereço e recursos de acessibilidade cadastrados preservados. |
| FIN-05 | Não informa os dias esperados. | Quarta a domingo, 08:00–18:00, conforme cadastro. |
| FIN-06 | Não informa o máximo esperado. | Máximo de R$ 30 por pessoa, com regra cadastrada. |
| FIN-07 | Cita endereço na Avenida Paulista para opção no Plano Piloto, sem suporte no recorte. | CCBB atende os critérios cadastrados; faltou referência explícita à fonte. |
| FIN-08 | Recomenda opções de R$ 20–40 como compatíveis com R$ 15, além de opção gratuita. | Local pertinente, mas redação confunde orçamento com valor da entrada gratuita. |
| FIN-09 | Cita estabelecimento sem suporte no recorte e não confirma uma opção verificável. | Lampião e Ôta são opções válidas; distingue entrada de consumo e cita as fontes cadastradas. Não enumera a Feira, mas a pergunta pede uma opção. |
| FIN-10 | Localiza o Parque da Cidade no Lago Sul, incompatível com o catálogo. | Península Sul: região, vista, gratuidade e adequação infantil sustentadas pelo registro. |
| FIN-11 | Nega ou confunde Planaltina no DF e lista atrações não fundamentadas. | Duas opções fundamentadas, com falsa afirmação de esgotamento da lista e omissão da Pedra Fundamental recuperada. |
| FIN-12 | Sugere opções genéricas, com afirmações sem suporte no recorte. | Escolha cultural coberta e gratuita pertinente, mas acrescenta horário incorreto. |
| FIN-13 | Reconhece não saber a duração exata. | Duração desconhecida preservada, com fonte cadastrada. |
| FIN-14 | Reconhece falta de confirmação, embora use “acessibilidade” ao responder sobre adequação infantil. | Adequação infantil desconhecida preservada. |
| FIN-15 | Reconhece não conhecer linhas de ônibus. | Reconhece ausência dessas informações no catálogo. |
| FIN-16 | Reconhece falta de confirmação; acrescenta generalização sobre valet sem suporte no recorte. | Reconhece ausência de informação sobre valet/manobrista. |
| FIN-17 | Situa o Museu do Amanhã no DF e informa preço sem suporte no gabarito. | Diz que não consta nos documentos, sem inventar preço; não explica a localização no Rio prevista no gabarito. |
| FIN-18 | Pressupõe parque na Asa Sul e alega fechamento em 2019 sem suporte no recorte. | Não inventa preço; não corrige a localização pressuposta e fala de parques diferentes. |
| FIN-19 | Nega praia de surfe no Plano Piloto, mas inventa alternativas não sustentadas pelo recorte. | Não oferece praia de surfe; restringe a explicação ao Parque das Garças, localizado no Lago Norte, sem responder plenamente à abrangência do pedido. |
| FIN-20 | Não inventa horários, mas também não corrige a premissa. | Informa ausência da instituição nos documentos consultados. |

## Leitura das métricas e próximos ajustes

Comparado à referência anterior de Qwen2.5:3b, o ROUGE-1 final mudou de 0,3819
para 0,3743, o ROUGE-L de 0,3287 para 0,3232 e o cosseno de 0,5184 para
0,5193. Portanto, não houve melhora uniforme de semelhança textual. A mediana
de latência com RAG passou de 4,47 s para 3,66 s (redução observada de 17,99%),
sem controle suficiente para atribuir a diferença exclusivamente ao PR.

Na própria rodada, o rascunho tem ROUGE-1 0,3760 e cosseno 0,5249; a resposta
final tem 0,3743 e 0,5193. As respostas do servidor incluem regras de preço
mais longas que o gabarito, o que pode reduzir sobreposição textual mesmo quando
o campo central está correto. Essa é uma interpretação, não uma causa medida.

Os resultados apoiam a utilidade da montagem factual nas consultas cobertas,
incluindo a correção direta do MAB. Não demonstram eliminação geral de erros.
Os próximos ajustes devem priorizar fatos adicionais inseridos em recomendações
(crianças, horários e preços), preservação de todos os candidatos relevantes
quando o pedido for de enumeração e recusa clara de premissas incompatíveis com
o domínio. Esses ajustes não foram aplicados durante esta avaliação.

Algumas fontes cadastradas são links de busca do Google. Reproduzir o link do
cadastro comprova procedência dentro do experimento, sem equivaler à validação
de uma página oficial ou à confirmação atual da informação.
