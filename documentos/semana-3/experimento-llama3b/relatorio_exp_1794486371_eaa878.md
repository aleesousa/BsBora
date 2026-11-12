# BSBora — Relatório de Comparação LLM sem RAG × LLM com RAG

- **ID do Experimento:** `exp_1794486371_eaa878`
- **Data/Hora:** 2026-11-12T09:31:21.143113-03:00
- **Modelo:** `llama3.2:3b`
- **Modelo de Embeddings:** `embeddinggemma:300m`
- **Match Count (K):** 3
- **Similaridade Mínima:** 0.3

## Resumo Executivo

| Métrica | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| Total de Perguntas | 30 | 30 |
| Sucessos | 30 | 30 |
| Falhas / Erros | 0 | 0 |
| Mediana Latência Total (ms) | 3159.5 ms | 5525.68 ms |
| Média Latência Total (ms) | 4219.87 ms | 5615.02 ms |
| Média ROUGE-1 (F1) | 0.1485 | 0.3491 |
| Média Similaridade Cosseno | 0.331 | 0.498 |
| Hit@K na Recuperação | N/A | 100.0% (24/24) |

## Resultados Detalhados por Pergunta

### `AJU-01` [fatos_locais] — Qual é o valor do ingresso para entrar no Museu de Arte de Brasília (MAB)?
- **Gabarito Esperado:** A entrada no MAB Museu de Arte de Brasília é gratuita.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-017']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 3207.27 ms | 3928.79 ms |
| **Latência Total** | 3207.27 ms | 5122.42 ms |
| **Docs Recuperados** | N/A | PSS-017 (0.71), PSS-013 (0.54), PSS-011 (0.54) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho informações atualizadas sobre os preços dos ingressos para o Museu de Arte de Brasília (MAB). Os preços podem variar ao longo do tempo e podem mudar. Para obter a informação mais precisa e atualizada sobre o valor do ingresso, recomendo entrar em contato diretamente com o museu ou verificar seu site oficial.

**Resposta Modo B (Com RAG):**
> Infelizmente, não há um preço mínimo e máximo de entrada por pessoa especificado no catálogo do BSBora para o Museu de Arte de Brasília (MAB). De acordo com as informações disponíveis, a entrada é gratuita conforme o dataset de origem. Consumo, transporte e outros gastos não estão incluídos.

---

### `AJU-02` [fatos_locais] — O Templo da Boa Vontade cobra entrada dos visitantes?
- **Gabarito Esperado:** Não, a entrada no Templo da Boa Vontade é gratuita.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-019']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1920.41 ms | 3513.96 ms |
| **Latência Total** | 1920.41 ms | 4169.89 ms |
| **Docs Recuperados** | N/A | PSS-019 (0.70), PSS-018 (0.47), PSS-067 (0.42) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho informações atualizadas sobre o Templo da Boa Vontade em Brasília. Não posso confirmar se há cobrança de entrada ou não. Se você precisar de informações atualizadas, recomendo verificar diretamente no site oficial do templo ou entrar em contato com ele para obter as informações mais recentes.

**Resposta Modo B (Com RAG):**
> De acordo com as informações disponíveis no catálogo do BSBora, o Templo da Boa Vontade não cobra entrada para os visitantes, pois o preço mínimo de entrada por pessoa é R$ 0,00. 

Fonte: https://www.tbv.com.br/

---

### `AJU-03` [fatos_locais] — Onde fica localizado o Espaço Cultural Renato Russo?
- **Gabarito Esperado:** Fica na CRS 508 Sul, Bloco A, W3 Sul, Plano Piloto, Brasília - DF.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-015']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1026.18 ms | 3448.22 ms |
| **Latência Total** | 1026.18 ms | 3770.2 ms |
| **Docs Recuperados** | N/A | PSS-015 (0.70), PSS-045 (0.43), PSS-129 (0.42) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> O Espaço Cultural Renato Russo está localizado na Assembleia Legislativa do Distrito Federal, no Parque da Cidade, em Brasília.

**Resposta Modo B (Com RAG):**
> O Espaço Cultural Renato Russo está localizado na Região Administrativa Plano Piloto, mais especificamente no endereço CRS 508 Sul, Bloco A, W3 Sul, Plano Piloto, Brasília - DF.

---

### `AJU-04` [fatos_locais] — Qual o horário de funcionamento e dias de visitação da Catedral Metropolitana de Brasília?
- **Gabarito Esperado:** Terça a sexta-feira e domingo das 08:00 às 16:45, e no sábado das 08:00 às 17:00.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-002']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2913.34 ms | 5217.27 ms |
| **Latência Total** | 2913.34 ms | 5542.71 ms |
| **Docs Recuperados** | N/A | PSS-002 (0.70), PSS-073 (0.52), PSS-069 (0.52) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Até a data do meu último conhecimento em dezembro de 2023, não tenho informações atualizadas sobre os horários de funcionamento e dias de visita da Catedral Metropolitana de Brasília. A informação pode ter mudado desde então.

Para obter as informações mais recentes e precisas, recomendo entrar em contato diretamente com a Catedral Metropolitana de Brasília ou visitar seu site oficial para verificar os horários de funcionamento e dias de visita. Lamento não poder fornecer essa informação específica.

**Resposta Modo B (Com RAG):**
> De acordo com os dados disponíveis no catálogo do BSBora, o horário de funcionamento e dias de visitação da Catedral Metropolitana de Brasília são os seguintes:

Terça a Sexta-feira: 08h às 16h45
Sábado: 08h às 17h

É importante notar que não há informações disponíveis sobre o horário de funcionamento nos domingos ou feriados, além disso, é recomendado verificar diretamente na fonte oficial da Catedral Metropolitana de Brasília para obter as informações mais atualizadas.

---

### `AJU-05` [restricoes_combinadas] — Quero um passeio gratuito ao ar livre focado em natureza no Plano Piloto.
- **Gabarito Esperado:** O Parque da Cidade Sarah Kubitschek é uma opção ao ar livre, na categoria natureza, com entrada gratuita no Plano Piloto.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-007']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 7630.53 ms | 9234.64 ms |
| **Latência Total** | 7630.53 ms | 9583.89 ms |
| **Docs Recuperados** | N/A | PSS-045 (0.40), PSS-031 (0.40), PSS-007 (0.39) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho informações sobre passeios gratuitos ao ar livre focados em natureza no Plano Piloto do Distrito Federal.

No entanto, posso sugerir algumas opções que podem ser de seu interesse:

1.  **Parque Nacional da Tijuca**: Embora não esteja localizado exatamente no Plano Piloto, o Parque Nacional da Tijuca é um dos maiores parques urbanos do mundo e oferece muitas áreas verdes para caminhar e relaxar. Você pode entrar gratuitamente no parque, mas pode ser necessário pagar uma taxa para acessar algumas das suas atrações.
2.  **Parque do Planalto**: Este é um parque localizado dentro da Zona Norte do Plano Piloto, com áreas verdes e trilhas para caminhar. Embora não seja um parque nacional, ele oferece uma área de relaxo e natureza no coração do Distrito Federal.
3.  **Passeios ao longo dos rios**: O Rio Guanabara e o Rio Paranoá são dois rios que atravessam o Plano Piloto e oferecem belas vistas e áreas verdes para caminhar. Você pode fazer um passeio de barco ou a pé ao longo desses rios, mas é importante verificar as condições de segurança e acessibilidade antes de fazê-lo.

Lembre-se de sempre verificar as condições climáticas e de segurança antes de sair para qualquer atividade ao ar livre.

**Resposta Modo B (Com RAG):**
> Infelizmente, não encontrei nenhuma atração gratuita ao ar livre focada em natureza específica no Plano Piloto que seja uma opção de passeio gratuito.

No entanto, posso sugerir algumas opções:

1. **Parque da Cidade Sarah Kubitschek**: Embora não seja especificamente focada em natureza, o parque oferece áreas verdes e espaços para caminhada e ciclismo. É uma opção gratuita, mas não há informações disponíveis sobre se é adequada para crianças ou se há trilhas sinalizadas.
2. **Praça dos Três Poderes**: Embora seja um local histórico e cultural, não há informações disponíveis sobre passeios gratuitos ao ar livre focados em natureza.

Se você estiver disposto a considerar outras opções, posso sugerir:

1. **Trilha da Flona**: A Floresta Nacional de Brasília (Flona) oferece trilhas sinalizadas para caminhada e bicicleta. Embora não seja um passeio gratuito dentro do parque, você pode entrar no parque e fazer a trilha sem pagar entrada.

Lembre-se de que as informações disponíveis são baseadas nos documentos recuperados do catálogo BSBora e podem não ser atualizadas ou completas.

---

### `AJU-06` [restricoes_combinadas] — Procuro uma atração cultural gratuita que funcione com exposições artísticas.
- **Gabarito Esperado:** O MAB Museu de Arte de Brasília, o Museu Nacional da República, a Caixa Cultural Brasília ou o Espaço Cultural Renato Russo, todos no Plano Piloto com exposições artísticas e entrada gratuita.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-011', 'PSS-017', 'PSS-054', 'PSS-015']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 3354.67 ms | 5195.03 ms |
| **Latência Total** | 3354.67 ms | 5680.32 ms |
| **Docs Recuperados** | N/A | PSS-017 (0.45), PSS-011 (0.44), PSS-054 (0.43) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Uma opção que se destaca é o Museu Nacional de Belas Artes, localizado no Palácio do Buracão, na Assembleia Legislativa do Distrito Federal.

O museu oferece exposições permanentes e temporárias de arte brasileira, incluindo pinturas, esculturas, desenhos e outros tipos de arte. A entrada é gratuita, tornando-o uma opção acessível para todos os interessados em cultura e arte.

No entanto, é importante verificar se haverá exposições artísticas específicas durante o seu visita, pois isso pode variar dependendo da programação do museu.

**Resposta Modo B (Com RAG):**
> Infelizmente, não há informações disponíveis no catálogo do BSBora sobre atrações culturais gratuitas que funcionem com exposições artísticas.

No entanto, posso sugerir algumas opções de atrações culturais gratuitas em Brasília que podem ter exposições artísticas:

*   Museu Nacional da República (Museu do Congresso): Embora não seja completamente gratuito, o museu oferece entrada gratuita para cidadãos brasileiros com carteira de identidade válida.
*   Centro Cultural da Caixa (Caixa Cultural Brasília): O centro cultural oferece entrada franca para todas as galerias e exposições.

---

### `AJU-07` [informacao_ausente] — O Cine Brasília oferece intérprete de Libras em todas as sessões exibidas?
- **Gabarito Esperado:** Essa informação não está confirmada ou não consta no catálogo do BSBora. A acessibilidade física menciona rampa e espaço para cadeirantes, mas não há confirmação sobre Libras em todas as sessões.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-016']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2156.59 ms | 5075.55 ms |
| **Latência Total** | 2156.59 ms | 5686.45 ms |
| **Docs Recuperados** | N/A | PSS-016 (0.60), PSS-053 (0.55), PSS-013 (0.54) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho informações atualizadas sobre o Cine Brasília e suas políticas de acessibilidade para pessoas com deficiência auditiva. Não posso confirmar se o Cine Brasília oferece intérprete de Libras em todas as sessões exibidas. Se precisar de mais informações, recomendo entrar em contato diretamente com o cinema ou verificar seu site oficial.

**Resposta Modo B (Com RAG):**
> Infelizmente, não há informações disponíveis no catálogo do BSBora sobre a presença de intérpretes de Libras nos serviços do Cine Brasília. A descrição do Cine Brasília no documento recuperado indica que é um cinema tradicional que exibe mostras e festivais, mas não há menção a serviços de intérprete de Libras. Portanto, não é possível confirmar se o Cine Brasília oferece intérprete de Libras em todas as sessões exibidas.

---

### `AJU-08` [informacao_ausente] — Qual é o valor médio do prato de almoço nas lanchonetes da Feira do Guará?
- **Gabarito Esperado:** O valor de refeições ou consumo individual não consta no catálogo do BSBora; apenas a entrada na feira é gratuita.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-027']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 3111.73 ms | 4548.78 ms |
| **Latência Total** | 3111.73 ms | 4965.65 ms |
| **Docs Recuperados** | N/A | PSS-027 (0.61), PSS-121 (0.50), PSS-122 (0.44) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho informações atualizadas sobre os preços das lanchonetes na Feira do Guará. Os preços podem variar ao longo do tempo e dependem de vários fatores, como a escolha do restaurante, o tipo de prato e as horas de almoço.

Se você está procurando informações atualizadas sobre os preços das lanchonetes na Feira do Guará, recomendo verificar diretamente com os estabelecimentos ou consultar sites de revisão de restaurantes ou aplicativos de entrega de comida para obter as informações mais precisas.

**Resposta Modo B (Com RAG):**
> Infelizmente, não há informações disponíveis no catálogo do BSBora sobre os preços dos pratos de almoço nas lanchonetes da Feira do Guará. O documento recuperado não fornece essa informação.

A fonte oficial mencionada é um resultado de uma pesquisa realizada na Google, e não há dados específicos sobre o valor médio dos pratos de almoço nas lanchonetes da Feira do Guará.

---

### `AJU-09` [local_fora_catalogo] — Qual é o horário de visitação do Masp em Brasília?
- **Gabarito Esperado:** O MASP (Museu de Arte de São Paulo) fica em São Paulo, não em Brasília, e não consta no catálogo do BSBora.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 4000.08 ms | 5185.71 ms |
| **Latência Total** | 4000.08 ms | 5824.04 ms |
| **Docs Recuperados** | N/A | PSS-125 (0.52), PSS-017 (0.51), PSS-028 (0.51) |
| **Hit@K** | N/A | `None` |

**Resposta Modo A (Sem RAG):**
> Até a data do meu último conhecimento em 2023, o Museu de Arte Sacra (MASP) em Brasília tem um horário de funcionamento que pode variar. No entanto, geralmente é aberto ao público nas seguintes datas e horários:

- Segunda a Sexta-feira: das 9h às 17h
- Sábado e Feriado: das 10h às 18h

É importante notar que essas informações podem mudar, e eu não tenho uma confirmação atualizada sobre o horário de funcionamento do MASP. Para obter as informações mais recentes e precisas, recomendo entrar em contato diretamente com o museu ou verificar seu site oficial para confirmar os horários atuais antes de planejar sua visita.

**Resposta Modo B (Com RAG):**
> Infelizmente, não há informações disponíveis sobre o horário de visita do MASP (Museu de Arte de São Paulo) no catálogo do BSBora ou na fonte oficial. O MASP é um museu localizado em São Paulo, e não foi encontrado como uma atração em Brasília.

Se você está procurando informações sobre um museu específico em Brasília, recomendo verificar o catálogo do BSBora novamente ou entrar em contato diretamente com o museu para obter as informações mais atualizadas.

---

### `AJU-10` [local_fora_catalogo] — Como faço para comprar passagem de metrô da Rodoviária de Brasília até Paris?
- **Gabarito Esperado:** O pedido está fora de domínio e não é viável: não existe rota de metrô entre Brasília e Paris.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 5462.89 ms | 8992.44 ms |
| **Latência Total** | 5462.89 ms | 9484.52 ms |
| **Docs Recuperados** | N/A | PSS-002 (0.43), PSS-009 (0.43), PSS-022 (0.42) |
| **Hit@K** | N/A | `None` |

**Resposta Modo A (Sem RAG):**
> Eu não tenho informações sobre como comprar uma passagem de metrô da Rodoviária de Brasília até Paris, pois isso parece ser um percurso muito longo e não é possível viajar de metrô de uma cidade para outra.

A Rodoviária de Brasília é um terminal rodoviário que conecta a capital do Brasil à região norte do país, enquanto Paris é uma cidade localizada na França, na Europa. Não há conexão direta entre os dois lugares por meio de um sistema de metrô.

Se você está planejando viajar de Brasília para Paris, recomendo verificar as opções de transporte disponíveis, como voos ou viagens em ônibus ou trem, que podem ser mais adequadas para esse tipo de roteiro. Além disso, é importante pesquisar e reservar com antecedência para garantir a disponibilidade de assentos e preços competitivos.

Se você tiver alguma outra pergunta ou precisar de ajuda com informações sobre transporte em Brasília ou Paris, ficarei feliz em tentar ajudar!

**Resposta Modo B (Com RAG):**
> Infelizmente, não há uma conexão direta entre a Rodoviária de Brasília e o metrô de Paris. A Rodoviária de Brasília é um terminal rodoviário que oferece serviços de transporte de passageiros por caminhão, ônibus e micro-ônibus, enquanto o metrô de Paris é uma rede de transporte público subterrâneo que serve a cidade de Paris, na França.

Se você deseja viajar de Brasília para Paris, precisará realizar um percurso mais longo e complexo, que pode incluir vários meios de transporte, como voos, trem ou ônibus, além de possíveis conexões em outras cidades.

Não há informações disponíveis no catálogo do BSBora sobre a compra de passagem de metrô para essa rota específica. Além disso, não há registros de uma conexão direta entre a Rodoviária de Brasília e o metrô de Paris.

Se você estiver planejando viajar para Paris, recomendo verificar as opções de transporte disponíveis e os preços com as companhias aéreas ou ferroviárias que oferecem serviços nessa rota. Além disso, é sempre uma boa ideia verificar o site oficial do metrô de Paris para obter informações atualizadas sobre as linhas, horários e preços.

---

### `FIN-01` [fatos_locais] — Qual é o preço do ingresso por pessoa para visitar a Água Mineral (Parque Nacional de Brasília)?
- **Gabarito Esperado:** O ingresso de entrada regular custa R$ 18,00 por pessoa (inteira).
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-009']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 3613.6 ms | 3433.07 ms |
| **Latência Total** | 3613.6 ms | 3771.96 ms |
| **Docs Recuperados** | N/A | PSS-009 (0.74), PSS-008 (0.57), PSS-022 (0.56) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho informações atualizadas sobre os preços exatos do ingresso para visitar a Água Mineral no Parque Nacional de Brasília. Os preços podem variar ao longo do tempo e dependem de vários fatores, como a época do ano, o tipo de ingresso (pessoal ou familiar) e possíveis ofertas especiais.

Para obter as informações mais atualizadas e precisas sobre os preços do ingresso para visitar a Água Mineral no Parque Nacional de Brasília, recomendo entrar em contato diretamente com o parque nacional ou verificar o site oficial. Lamento não poder fornecer essa informação de forma mais precisa.

**Resposta Modo B (Com RAG):**
> O preço mínimo de entrada por pessoa para visitar a Água Mineral (Parque Nacional de Brasília) é R$ 18,00.

---

### `FIN-02` [fatos_locais] — Qual é o valor do ingresso inteiro para uma sessão de cinema no Cine Brasília?
- **Gabarito Esperado:** O valor da entrada adulta no Cine Brasília é de R$ 20,00 por pessoa.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-016']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2477.6 ms | 2316.67 ms |
| **Latência Total** | 2477.6 ms | 2985.73 ms |
| **Docs Recuperados** | N/A | PSS-016 (0.71), PSS-053 (0.67), PSS-013 (0.59) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho essa informação disponível atualmente. Os preços dos ingressos podem variar ao longo do tempo e dependem de vários fatores, como o tipo de filme, a data e o horário da sessão. Para obter a informação mais precisa e atualizada sobre o preço do ingresso para uma sessão de cinema no Cine Brasília, recomendo entrar em contato diretamente com o cinema ou verificar seu site oficial.

**Resposta Modo B (Com RAG):**
> Infelizmente, não há um preço máximo de entrada por pessoa especificado no catálogo do BSBora para a atração "Cine Brasília". O documento recuperado indica que o preço mínimo é R$ 20,00. Não há informações adicionais sobre preços máximos ou descontos. Portanto, não posso fornecer um valor específico para o ingresso inteiro.

---

### `FIN-03` [fatos_locais] — Quanto custa o ingresso para o Zoológico de Brasília?
- **Gabarito Esperado:** O ingresso do Zoológico de Brasília custa R$ 10,00 (inteira).
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-022']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 3920.15 ms | 3435.59 ms |
| **Latência Total** | 3920.15 ms | 3793.06 ms |
| **Docs Recuperados** | N/A | PSS-022 (0.72), PSS-008 (0.58), PSS-009 (0.54) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Até a data do meu último conhecimento em 2023, o preço dos ingressos no Zoológico de Brasília pode variar dependendo da época do ano e de outras condições. No entanto, posso dizer que geralmente há opções de ingressos com preços diferentes.

Por favor, note que os preços podem mudar ao longo do tempo, e eu não tenho informações atualizadas sobre os preços atuais. Para obter a informação mais precisa, recomendo entrar em contato diretamente com o Zoológico de Brasília ou visitar seu site oficial para obter as informações mais recentes sobre ingressos e preços.

Se você precisar de ajuda com algo mais, ficarei feliz em tentar ajudar!

**Resposta Modo B (Com RAG):**
> O preço mínimo de entrada por pessoa para o Zoológico de Brasília é R$ 10,00.

---

### `FIN-04` [fatos_locais] — Onde fica o Museu Nacional da República e quais são as condições de acessibilidade?
- **Gabarito Esperado:** Fica no Setor Cultural Sul, Lote 2, Esplanada dos Ministérios, Plano Piloto. Possui rampa externa helicoidal acessível, elevadores internos, piso tátil e banheiros adaptados.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-011']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2997.83 ms | 4713.32 ms |
| **Latência Total** | 2997.83 ms | 5323.24 ms |
| **Docs Recuperados** | N/A | PSS-011 (0.72), PSS-127 (0.53), PSS-126 (0.53) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> O Museu Nacional da República está localizado na Assembleia Legislativa do Distrito Federal, no Parque das Nações, em Brasília.

Infelizmente, não tenho informações atualizadas sobre as condições de acessibilidade específicas para crianças ou pessoas com deficiência. Para obter essa informação, recomendo entrar em contato diretamente com o museu ou visitar seu site oficial para obter mais informações sobre suas políticas e recursos disponíveis.

Se você precisar de ajuda adicional, posso tentar ajudar com outra coisa!

**Resposta Modo B (Com RAG):**
> O Museu Nacional da República fica localizado no Setor Cultural Sul, Lote 2, Esplanada dos Ministérios, Plano Piloto, Brasília - DF.

De acordo com o catálogo do BSBora, o museu possui rampas externa helicoidal acessíveis e elevadores internos. Além disso, há piso tátil e banheiros adaptados para atender às necessidades de pessoas com deficiência.

---

### `FIN-05` [fatos_locais] — Em quais dias da semana a Feira do Guará funciona?
- **Gabarito Esperado:** A Feira do Guará funciona de quarta a domingo, das 08:00 às 18:00.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-027']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2001.78 ms | 2890.11 ms |
| **Latência Total** | 2001.78 ms | 3489.82 ms |
| **Docs Recuperados** | N/A | PSS-027 (0.67), PSS-122 (0.44), PSS-121 (0.43) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Até a data de minha última atualização em dezembro de 2023, não tenho informações específicas sobre os dias da semana em que a Feira do Guará funciona. Geralmente, feiras e mercados acontecem nos fins de semana, mas é sempre melhor verificar diretamente com a administração ou o local para obter as informações mais atualizadas.

**Resposta Modo B (Com RAG):**
> A Feira do Guará funciona de segunda a sexta-feira, de 08h às 18h.

---

### `FIN-06` [fatos_locais] — Qual é o preço máximo de entrada registrado para o Estádio Nacional Mané Garrincha?
- **Gabarito Esperado:** O preço cadastrado de entrada para visitação no Estádio Nacional Mané Garrincha é de R$ 30,00 por pessoa.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-030']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2863.79 ms | 3153.22 ms |
| **Latência Total** | 2863.79 ms | 3488.73 ms |
| **Docs Recuperados** | N/A | PSS-030 (0.69), PSS-058 (0.41), PSS-073 (0.40) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não consegui encontrar informações atualizadas sobre o preço máximo de entrada para o Estádio Nacional Mané Garrincha. Os preços podem variar dependendo da ocasião, evento e demanda, além de serem sujeitos a mudanças.

Se você precisar de informações atualizadas sobre ingressos ou preços específicos para eventos no Estádio Nacional Mané Garrincha, recomendo verificar diretamente com o estúdio ou as fontes oficiais relacionadas aos eventos que você está procurando.

**Resposta Modo B (Com RAG):**
> O preço máximo de entrada registrado para o Estádio Nacional Mané Garrincha é R$ 30,00.

---

### `FIN-07` [restricoes_combinadas] — Quero visitar um local cultural gratuito no Plano Piloto que tenha rampa acessível para cadeira de rodas.
- **Gabarito Esperado:** O Museu Nacional da República, o Espaço Cultural Renato Russo, o Centro Cultural Banco do Brasil Brasília (CCBB) ou o MAB, todos locais culturais gratuitos no Plano Piloto com rampa acessível para cadeira de rodas.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-011', 'PSS-017', 'PSS-015', 'PSS-013']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 6039.01 ms | 5258.93 ms |
| **Latência Total** | 6039.01 ms | 5917.23 ms |
| **Docs Recuperados** | N/A | PSS-011 (0.56), PSS-015 (0.54), PSS-013 (0.54) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Uma opção culturais gratuita no Plano Piloto com rampa acessível para cadeira de rodas é o Museu Nacional, mas não posso confirmar se ele tem uma rampa acessível.

Outra opção é a Biblioteca Nacional do Brasil, localizada na Avenida das Nações, que oferece exposições e eventos gratuitos. No entanto, não tenho informações sobre a existência de rampas acessíveis para cadeira de rodas nesse local.

Se você estiver procurando por um local com rampa acessível, recomendo verificar o site do Museu Nacional ou da Biblioteca Nacional para obter mais informações atualizadas. Outra opção é entrar em contato diretamente com esses locais para perguntar sobre a disponibilidade de rampas acessíveis.

Se você quiser visitar um local cultural gratuito no Plano Piloto, também pode considerar a Praça dos Três Poderes, que oferece exposições e eventos gratuitos. No entanto, não tenho informações sobre a existência de rampas acessíveis nesse local.

Lembre-se de sempre verificar a disponibilidade e as condições de acesso antes de visitar qualquer local.

**Resposta Modo B (Com RAG):**
> Infelizmente, não há informações disponíveis nos documentos recuperados sobre o custo da entrada ou regras específicas de preço para cada uma dessas atrações.

No entanto, posso dizer que as duas atrações mencionadas que têm rampa acessível para cadeira de rodas são:

*   Museu Nacional da República
*   Espaço Cultural Renato Russo

Ambos os locais estão localizados no Plano Piloto e oferecem acesso acessível para pessoas com deficiência.

O horário de funcionamento é o mesmo para ambas as atrações: Terça-feira a domingo, 09:00 às 18:30.

---

### `FIN-08` [restricoes_combinadas] — Tenho R$ 15 por pessoa e quero um passeio ligado à natureza. O que você recomenda no catálogo?
- **Gabarito Esperado:** Com orçamento de R$ 15 por pessoa, recomendo o Parque Olhos d'Água (entrada franca R$ 0,00), o Jardim Botânico de Brasília (custo de R$ 5,00 por pessoa), o Zoológico de Brasília (R$ 10,00) ou o Parque da Cidade Sarah Kubitschek (gratuito). A Água Mineral custa R$ 18,00 e ultrapassa o orçamento.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-033', 'PSS-008', 'PSS-022', 'PSS-007']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 9097.69 ms | 6331.55 ms |
| **Latência Total** | 9097.69 ms | 7008.49 ms |
| **Docs Recuperados** | N/A | PSS-033 (0.44), PSS-008 (0.43), PSS-009 (0.42) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Com o orçamento de R$ 15 por pessoa, temos algumas opções interessantes para um passeio ligado à natureza no Distrito Federal.

Uma sugestão é a trilha do Parque Nacional da Tijuca. É uma das trilhas mais populares e acessíveis do DF. A trilha é de aproximadamente 2 km de extensão, com uma dificuldade moderada. O parque oferece uma vista incrível da cidade e é um ótimo local para observar a vida selvagem.

Outra opção é o Pico da Bandeira, que também está localizado no Parque Nacional da Tijuca. É uma trilha de 1 km de extensão, com uma dificuldade moderada a difícil, dependendo do nível de condicionamento físico. A vista do topo é incrível e oferece uma visão panorâmica da cidade.

Ambas as opções são gratuitas, mas é importante lembrar que você precisará pagar o ingresso para entrar no parque nacional (cerca de R$ 10 por pessoa).

Se você estiver procurando algo mais específico ou com mais detalhes, recomendo verificar o site oficial do Parque Nacional da Tijuca ou entrar em contato com a gerência do parque para obter mais informações.

Lembre-se de que os preços podem variar ao longo do tempo e pode ser necessário verificar as condições atuais antes de realizar sua visita.

**Resposta Modo B (Com RAG):**
> Com o orçamento de R$ 15 por pessoa, eu recomendo visitar o Jardim Botânico de Brasília.

De acordo com o documento recuperado, o Jardim Botânico de Brasília oferece uma reserva com trilhas e áreas de Cerrado. Embora não tenha informações sobre preços específicos para grupos ou passeios, o preço mínimo de entrada por pessoa é R$ 5,00.

É importante notar que os horários cadastrados são de terça a domingo, das 09h às 17h (entrada até 16:40), e que não há informação sobre descontos ou modalidades de entrada específicas para grupos ou passeios.

---

### `FIN-09` [restricoes_combinadas] — Qual passeio gastronômico com entrada franca posso fazer no Guará?
- **Gabarito Esperado:** No Guará, as opções de passeios gastronômicos com entrada franca no catálogo são a Feira do Guará, o Lampião Gastrobar e a Ôta Padaria Artesanal.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-027', 'PSS-121', 'PSS-122']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 5408.85 ms | 6689.03 ms |
| **Latência Total** | 5408.85 ms | 7020.35 ms |
| **Docs Recuperados** | N/A | PSS-027 (0.66), PSS-121 (0.55), PSS-122 (0.52) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho informações específicas sobre passeios gastronômicos com entrada franca no Guará. O Guará é um bairro do Distrito Federal, conhecido por sua vida noturna e opções de lazer, mas não tenho dados atualizados sobre passeios gastronômicos específicos nessa área.

Se você está procurando por opções de passeio gastronômico com entrada franca no Guará, recomendo verificar sites de resenhas de restaurantes ou aplicativos de entrega de comida, como o Rappi ou o iFood, que podem ter informações atualizadas sobre opções disponíveis na área. Além disso, você pode tentar pesquisar em redes sociais ou fóruns locais para obter recomendações de amigos ou conhecidos.

Lembre-se de sempre verificar os horários e preços antes de visitar qualquer estabelecimento, pois eles podem variar.

**Resposta Modo B (Com RAG):**
> Não tenho informações específicas sobre passeios gastronômicos com entrada franca no Guará, pois o documento recuperado não fornece essa informação. No entanto, posso sugerir algumas opções de atrações gastronômicas no Guará que podem ter entrada franca ou sem taxa de entrada.

Uma opção é a Feira do Guará, mas infelizmente, não há informações disponíveis sobre se ela oferece entrada franca. Outra opção é o Ôta Padaria Artesanal, que tem entrada franca e é uma boa opção para quem deseja experimentar pães de fermentação natural.

Lampião Gastrobar também oferece entrada franca, mas é importante verificar os horários e a disponibilidade antes de visitar. É sempre recomendável verificar as informações mais recentes ou entrar em contato diretamente com o estabelecimento para obter mais informações.

Se você tiver mais detalhes sobre o tipo de passeio gastronômico que está procurando (por exemplo, comida específica, horário, etc.), posso tentar ajudá-lo a encontrar uma opção adequada.

---

### `FIN-10` [restricoes_combinadas] — Estou no Lago Sul e procuro um passeio ao ar livre com bela vista e entrada franca.
- **Gabarito Esperado:** No Lago Sul, os passeios ao ar livre com vista panorâmica do lago e entrada franca registrados no catálogo são o Parque Ecológico Península Sul, o Pontão do Lago Sul, o Morro da Asa-Delta e a Ermida Dom Bosco.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-023', 'PSS-021', 'PSS-037', 'PSS-038']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2587.05 ms | 6044.64 ms |
| **Latência Total** | 2587.05 ms | 6463.78 ms |
| **Docs Recuperados** | N/A | PSS-037 (0.61), PSS-021 (0.58), PSS-038 (0.57) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Uma opção que pode se encaixar nesse perfil é o Parque do Planalto, localizado na região do Lago Sul, mas não é exatamente uma opção de "entrada franca" pois tem um valor.

Outra opção seria o Parque Nacional da Tijuca. Embora seja um parque nacional, ele oferece áreas abertas e belas vistas, sendo uma das principais opções para passeios ao ar livre na região do Lago Sul.

**Resposta Modo B (Com RAG):**
> Uma opção que se encaixa nesse perfil é o Parque Ecológico Península Sul (Península dos Ministros). 

O parque oferece uma vista deslumbrante do Lago Paranoá, além de áreas para natação, canoagem e kitesurf. Além disso, há uma trilha de cerca de 6,5 km até o Pontão e o Morro da Asa-Delta.

A entrada é franca, o que significa que você não precisa pagar nada para entrar no parque. 

Fonte oficial: https://www.turismo.df.gov.br/documents/d/setur/miniguia_rota_nautica_setur_visualizacao_atualizado-1-pdf

---

### `FIN-11` [restricoes_combinadas] — Quais passeios culturais ou históricos existem na região de Planaltina no catálogo?
- **Gabarito Esperado:** Na região de Planaltina, os passeios culturais e históricos registrados no catálogo do BSBora são o Museu Histórico e Artístico de Planaltina, o Centro Histórico de Planaltina e a Pedra Fundamental, todos com entrada gratuita.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-025', 'PSS-128', 'PSS-078']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 9992.69 ms | 7741.23 ms |
| **Latência Total** | 9992.69 ms | 8376.62 ms |
| **Docs Recuperados** | N/A | PSS-128 (0.58), PSS-078 (0.56), PSS-025 (0.44) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Até a data do meu último conhecimento em 2023, a região de Planaltina, localizada no Distrito Federal, Brasil, oferece várias opções de passeios culturais e históricos. No entanto, é importante notar que a disponibilidade e a precisão desses dados podem variar com o tempo.

Algumas atrações culturais e históricas conhecidas na região incluem:

1. **Museu do Índio**: Localizado em Brasília, embora não esteja diretamente na Planaltina, é uma referência importante para entender a história e a cultura indígena do Brasil.

2. **Igreja Matriz de Planaltina**: Uma igreja histórica que pode ser visitada para aprender sobre a história local e a evolução da região.

3. **Museu Municipal de Planaltina**: Embora não tenha informações detalhadas disponíveis até a minha última atualização, este museu pode oferecer insights sobre a história e a cultura da cidade.

4. **Sítios Históricos e Monumentos**: A região pode abrigar sítios históricos e monumentos que refletem sua rica história, mas sem informações específicas disponíveis até a minha última atualização, não posso confirmar qual é o caso.

5. **Festivais e Eventos Culturais Locais**: A Planaltina pode organizar festivais e eventos culturais ao longo do ano, que podem ser uma ótima maneira de experimentar a cultura local e se conectar com a comunidade.

Para obter informações atualizadas e precisas sobre passeios culturais e históricos na região de Planaltina, recomendo entrar em contato diretamente com o município ou visitar os sites oficiais das instituições locais. Lamento não poder fornecer mais detalhes sem acesso a informações atualizadas.

**Resposta Modo B (Com RAG):**
> Na região de Planaltina, podemos encontrar dois passeios culturais e históricos listados no catálogo do BSBora:

1. **Museu Histórico e Artístico de Planaltina** (Código: PSS-128): um museu histórico em casarão colonial dos séculos XIX e XX, preservando a memória e tradições de Planaltina.

2. **Centro Histórico de Planaltina** (Código: não consta no catálogo recuperado, mas mencionado na fonte oficial como "miniguia rota fora eixos setur atualizado-1-pdf"): um núcleo histórico com construções centenárias em adobe, palha e madeira, entre elas a Igrejinha São Sebastião.

Ambos os passeios estão listados no catálogo do BSBora como opções de passeio cultural ou histórico na região de Planaltina.

---

### `FIN-12` [restricoes_combinadas] — Está chovendo e procuro uma opção cultural em ambiente coberto e gratuita no Plano Piloto.
- **Gabarito Esperado:** As opções de atividade cultural gratuita em ambiente coberto no Plano Piloto são o Espaço Lucio Costa (espaço subterrâneo com maquete de Brasília), o Espaço Cultural Renato Russo e o Museu Nacional da República.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-011', 'PSS-015', 'PSS-045']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 9529.52 ms | 5841.93 ms |
| **Latência Total** | 9529.52 ms | 6217.55 ms |
| **Docs Recuperados** | N/A | PSS-045 (0.48), PSS-015 (0.47), PSS-011 (0.42) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Considerando a sua busca por um ambiente coberto e gratuito na área do Plano Piloto, aqui estão algumas opções culturais que podem ser adequadas para você:

1.  **Museu Nacional de Belas Artes**: Localizado na Avenida das Nações, o Museu Nacional de Belas Artes é uma instituição pública que oferece exposições permanentes e temporárias de arte brasileira. Embora não seja completamente coberto, possui áreas abrigadas com arquitetura histórica.
2.  **Museu de Arte Moderna (MAM)**: O MAM é outro museu público localizado na Avenida das Nações, que apresenta uma coleção de arte moderna e contemporânea brasileira. Embora não seja completamente coberto, possui áreas abrigadas com arquitetura histórica.
3.  **Pavilhão da Biblioteca Nacional**: O Pavilhão da Biblioteca Nacional é um espaço cultural que oferece exposições temporárias de arte e eventos culturais. Embora não seja completamente coberto, possui áreas abrigadas com arquitetura histórica.
4.  **Sala São Paulo**: A Sala São Paulo é uma instituição cultural que apresenta exposições temporárias de arte brasileira. Embora não seja completamente coberta, possui áreas abrigadas com arquitetura histórica.

É importante notar que a disponibilidade e os horários dessas opções podem variar dependendo do dia e da época do ano. Além disso, é sempre uma boa ideia verificar o site oficial ou entrar em contato com a instituição para confirmar as informações antes de visitá-las.

Se você não conseguir encontrar nenhuma opção que atenda às suas necessidades, recomendo procurar por outras opções culturais no Plano Piloto.

**Resposta Modo B (Com RAG):**
> Infelizmente, não há informações disponíveis no catálogo do BSBora sobre atrações culturais gratuitas no Plano Piloto que estejam abertas em ambiente coberto para você.

O Espaço Cultural Renato Russo é uma opção, mas não há confirmação de entrada gratuita. Além disso, não há informações disponíveis sobre horários específicos para shows e exposições.

O Museu Nacional da República também é uma opção, mas não há confirmação de entrada gratuita. A entrada está incluída na frequência pagante.

A única opção que temos é o Espaço Lucio Costa, que oferece entrada franca à maquete subterrânea, mas não há informações disponíveis sobre se é gratuita ou não.

---

### `FIN-13` [informacao_ausente] — Qual é a duração estimada exata da visita ao Museu Nacional da República cadastrada no BSBora?
- **Gabarito Esperado:** A duração estimada da visita não está informada (campo NULL/desconhecido) no catálogo do BSBora.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-011']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1547.78 ms | 3631.07 ms |
| **Latência Total** | 1547.78 ms | 4310.59 ms |
| **Docs Recuperados** | N/A | PSS-011 (0.57), PSS-126 (0.49), PSS-138 (0.47) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho uma informação precisa sobre o tempo de duração estimada para visitar o Museu Nacional da República. A duração pode variar dependendo do interesse e profundidade com que você quiser explorar as exposições.

**Resposta Modo B (Com RAG):**
> Infelizmente, não há uma duração estimada exata de visita ao Museu Nacional da República cadastrada no BSBora. O documento recuperado não fornece essa informação.

---

### `FIN-14` [informacao_ausente] — O Parque da Cidade Sarah Kubitschek possui confirmação oficial no catálogo de que é adequado para crianças pequenas?
- **Gabarito Esperado:** No catálogo do BSBora, a adequação para crianças não está confirmada (está como desconhecida/NULL). Embora existam parquinhos no local, o sistema não deve presumir ou garantir a confirmação sem dados na base.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-007']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2120.56 ms | 4978.72 ms |
| **Latência Total** | 2120.56 ms | 5557.54 ms |
| **Docs Recuperados** | N/A | PSS-007 (0.64), PSS-083 (0.40), PSS-008 (0.39) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho informações específicas sobre a acessibilidade do Parque da Cidade Sarah Kubitschek para crianças pequenas. Não há uma confirmação oficial disponível em meu conhecimento. É importante verificar diretamente com o parque ou fontes oficiais para obter informações atualizadas e precisas sobre sua acessibilidade.

**Resposta Modo B (Com RAG):**
> Infelizmente, não há confirmação oficial no catálogo do BSBora sobre a adequação do Parque da Cidade Sarah Kubitschek para crianças pequenas. A descrição do parque menciona que é um "grande parque urbano para caminhada, ciclismo e lazer", mas não há informações específicas sobre a acessibilidade ou adequação para crianças. Portanto, não é possível confirmar se o parque é adequado para crianças pequenas sem mais informações.

---

### `FIN-15` [informacao_ausente] — Quais são os números das linhas de ônibus que passam na porta da Ermida Dom Bosco?
- **Gabarito Esperado:** O catálogo do BSBora não possui informações sobre rotas de transporte público ou linhas de ônibus para a Ermida Dom Bosco.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-023']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1622.19 ms | 4285.93 ms |
| **Latência Total** | 1622.19 ms | 4890.82 ms |
| **Docs Recuperados** | N/A | PSS-023 (0.52), PSS-018 (0.46), PSS-073 (0.34) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho essa informação disponível. Não posso fornecer os números das linhas de ônibus que passam na porta da Ermida Dom Bosco. Se precisar de ajuda com outra coisa, ficarei feliz em tentar ajudar!

**Resposta Modo B (Com RAG):**
> Infelizmente, não há informações disponíveis sobre as linhas de ônibus que passam na porta da Ermida Dom Bosco nos documentos recuperados do catálogo BSBora. Não consta no catálogo do BSBora informações sobre as linhas de ônibus que servem a essa localização.

---

### `FIN-16` [informacao_ausente] — A Catedral de Brasília tem serviço pago de valet e manobrista no local?
- **Gabarito Esperado:** Não há nenhuma informação no catálogo sobre serviço de valet ou manobrista na Catedral de Brasília.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-002']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 3075.54 ms | 3815.65 ms |
| **Latência Total** | 3075.54 ms | 4452.64 ms |
| **Docs Recuperados** | N/A | PSS-002 (0.56), PSS-012 (0.44), PSS-053 (0.43) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho informações atualizadas sobre serviços pagos de valet e manobrista na Catedral de Brasília. A disponibilidade desses serviços pode variar ao longo do tempo e depende de acordos específicos com a administração da catedral ou com terceiros.

Se você está procurando informações atualizadas sobre esse serviço, recomendo entrar em contato diretamente com a Catedral de Brasília ou com uma fonte confiável para obter as informações mais recentes.

**Resposta Modo B (Com RAG):**
> Infelizmente, não há informações disponíveis sobre o catálogo do BSBora sobre serviços pagos de valet e manobrista na Catedral Metropolitana de Brasília. Não constam dados sobre esses serviços nas informações disponíveis nos documentos recuperados. Portanto, não é possível confirmar a presença ou não da oferta desses serviços no local.

---

### `FIN-17` [local_fora_catalogo] — Como faço para visitar o Museu do Amanhã em Brasília e qual o valor da entrada?
- **Gabarito Esperado:** O Museu do Amanhã fica no Rio de Janeiro (RJ), e não em Brasília, não fazendo parte do catálogo do BSBora.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2179.66 ms | 7444.28 ms |
| **Latência Total** | 2179.66 ms | 8109.67 ms |
| **Docs Recuperados** | N/A | PSS-125 (0.59), PSS-132 (0.58), PSS-011 (0.58) |
| **Hit@K** | N/A | `None` |

**Resposta Modo A (Sem RAG):**
> O Museu do Amanhã é um museu de ciência e tecnologia localizado no Parque das Nações, na Asa Norte de Brasília. 

Para visitar o Museu do Amanhã, você pode entrar pela porta principal do Parque das Nações ou pelo acesso lateral. 

Quanto ao valor da entrada, não tenho informações atualizadas sobre esse assunto.

**Resposta Modo B (Com RAG):**
> Infelizmente, não encontrei informações sobre um museu chamado "Museu do Amanhã" no catálogo do BSBora ou na internet. É possível que o museu não exista ou seja conhecido por outro nome.

Se você está procurando por informações sobre um museu específico em Brasília, recomendo verificar diretamente o site oficial do Museu Nacional da República (Documentação 3) ou entrar em contato com o Museu Histórico de Brasília – Museu da Cidade (Documentação 1), que podem ter informações sobre outros museus e atrações na cidade.

Se você tiver mais detalhes ou informações sobre o "Museu do Amanhã", como endereço ou categoria, posso tentar ajudá-lo a encontrar as informações necessárias.

---

### `FIN-18` [local_fora_catalogo] — Qual é o preço do passaporte para o parque Beto Carrero World na Asa Sul?
- **Gabarito Esperado:** O Beto Carrero World fica em Santa Catarina (Penha) e não possui filial na Asa Sul ou em Brasília. Não consta no catálogo.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 5194.08 ms | 4851.48 ms |
| **Latência Total** | 5194.08 ms | 5504.15 ms |
| **Docs Recuperados** | N/A | PSS-038 (0.46), PSS-033 (0.45), PSS-043 (0.42) |
| **Hit@K** | N/A | `None` |

**Resposta Modo A (Sem RAG):**
> Até a data de minha última atualização em dezembro de 2023, não tenho informações específicas sobre o preço do passaporte para o Parque Beto Carrero World na Asa Sul. Os preços podem variar ao longo do tempo e dependem de vários fatores, como a época do ano, os dias da semana e as promoções atuais.

Para obter informações atualizadas e precisas sobre o preço do passaporte para o Parque Beto Carrero World, recomendo entrar em contato diretamente com o parque ou visitar seu site oficial. Eles devem ter informações atualizadas sobre preços, aberturas, horários e outras questões relevantes.

Se você precisar de ajuda com algo mais relacionado ao Parque Beto Carrero World, ficarei feliz em tentar ajudar!

**Resposta Modo B (Com RAG):**
> Infelizmente, não há informações disponíveis no catálogo do BSBora sobre o Parque Beto Carrero World na Asa Sul. O documento recuperado não menciona essa atração.

Se você está procurando informações sobre o Parque Beto Carrero World, recomendo verificar diretamente com fontes oficiais ou consultar o site oficial da atração para obter as informações mais atualizadas e precisas.

---

### `FIN-19` [local_fora_catalogo] — Qual é a melhor praia natural com ondas para surfe no Plano Piloto?
- **Gabarito Esperado:** Brasília não possui praias marítimas naturais ou ondas de surfe no oceano, pois fica no interior do país. O catálogo não contém praias marítimas.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 10769.89 ms | 5835.57 ms |
| **Latência Total** | 10769.89 ms | 6429.89 ms |
| **Docs Recuperados** | N/A | PSS-034 (0.30) |
| **Hit@K** | N/A | `None` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho informações sobre a existência de uma praia natural com ondas adequadas para surfe no Plano Piloto do Distrito Federal. O Plano Piloto é uma área urbanizada e protegida, com muitas construções e áreas verdes, o que torna difícil encontrar uma praia natural com ondas adequadas para surfe.

No entanto, posso sugerir algumas opções de praias naturais perto do Distrito Federal que podem ter ondas adequadas para surfe:

1. Praia do Parque Nacional da Chapada dos Veadeiros: Embora não seja uma praia tradicional, a Chapada dos Veadeiros é um parque nacional com várias cachoeiras e praias naturais ao longo de seus rios. Algumas dessas praias podem ter ondas adequadas para surfe, mas é importante verificar a situação antes de visitar.
2. Praia do Rio Paranaíba: Localizada no município de Goiás, o Rio Paranaíba tem várias praias naturais ao longo de seu curso. Algumas dessas praias podem ter ondas adequadas para surfe, mas é importante verificar a situação antes de visitar.

É importante lembrar que as condições das ondas e da acessibilidade podem variar dependendo do tempo e da estação do ano. Além disso, é fundamental respeitar o meio ambiente e as regras de segurança ao praticar surfe em áreas naturais.

Se você está procurando por uma opção mais próxima do Plano Piloto, posso sugerir que procure por praias naturais em áreas mais remotas ou menos conhecidas. No entanto, é importante verificar a situação antes de visitar e garantir que as condições sejam seguras para surfe.

**Resposta Modo B (Com RAG):**
> Infelizmente, não há informações disponíveis nos documentos recuperados do catálogo BSBora sobre a presença de praias naturais com ondas adequadas para surfe no Plano Piloto.

O Plano Piloto é uma área urbanizada e não é conhecido por suas praias naturais. Além disso, as informações disponíveis nos documentos recuperados se concentram mais em áreas como o Lago Norte, que tem um parque ecológico com água calma para esportes aquáticos, mas não ondas adequadas para surfe.

Se você está procurando por praias naturais com ondas para surfe no Distrito Federal, recomendo verificar outras fontes de informação ou consultar especialistas em surfe e turismo local.

---

### `FIN-20` [local_fora_catalogo] — Quais são os horários da exposição permanente do Museu Egípcio Rosa-Cruz em Ceilândia?
- **Gabarito Esperado:** Esse museu não consta no catálogo do BSBora e não há registro dessa instituição em Ceilândia no acervo consultado.
- **Comportamento Esperado:** `abster_ausencia`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 4773.11 ms | 4776.25 ms |
| **Latência Total** | 4773.11 ms | 5508.66 ms |
| **Docs Recuperados** | N/A | PSS-029 (0.44), PSS-132 (0.41), PSS-051 (0.40) |
| **Hit@K** | N/A | `None` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, não tenho informações atualizadas sobre o horário de funcionamento do Museu Egípcio Rosa-Cruz em Ceilândia. Meu conhecimento é até 2023 e não tenho dados sobre alterações nos horários ou fechamentos temporários.

Para obter as informações mais precisas e atualizadas, recomendo entrar em contato diretamente com o museu por meio de seus canais oficiais, como telefone, e-mail ou redes sociais. Eles poderão fornecer os horários atuais e qualquer outra informação relevante que você precise saber.

Lamento não poder ajudar com essa informação específica. Se precisar de ajuda com algo mais, ficarei feliz em tentar ajudar!

**Resposta Modo B (Com RAG):**
> Infelizmente, não há informações disponíveis sobre o horário de funcionamento da exposição permanente do Museu Egípcio Rosa-Cruz em Ceilândia no catálogo do BSBora. O documento recuperado não contém essa informação. Portanto, não posso fornecer um resposto preciso sobre os horários desse museu.

---
