# BSBora — Relatório de Comparação LLM sem RAG × LLM com RAG

- **ID do Experimento:** `exp_1797014394_babd49`
- **Data/Hora:** 2026-12-11T15:39:54.757161-03:00
- **Modelo:** `deepseek-flash`
- **Modelo de Embeddings:** `embeddinggemma:300m`
- **Match Count (K):** 3
- **Similaridade Mínima:** 0.3
- **Política RAG:** `validated`
- **Versão de seleção/validação:** `local-campos-v2`

## Resumo Executivo

| Métrica | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| Total de Perguntas | 30 | 30 |
| Sucessos técnicos | 30 | 30 |
| Falhas / Erros | 0 | 0 |
| Mediana Latência Total (ms) | 1452.8 ms | 1314.54 ms |
| Média Latência Total (ms) | 1609.76 ms | 1524.72 ms |
| Média ROUGE-1 (F1) | 0.2068 | 0.3353 |
| Média Similaridade Cosseno | 0.4279 | 0.5273 |
| Hit@K na Recuperação | N/A | 100.0% (24/24) |
| Respostas montadas com campos do catálogo | N/A | 12 |

A política `validated` avalia o sistema com seleção de locais e respostas factuais montadas pelo servidor.
As métricas principais usam a resposta final; a resposta original permanece no JSON em `raw_response_text`.
Hit@K considera todos os documentos recuperados, antes da seleção. Recomendações e campos não cobertos ainda exigem revisão humana.

Os prompts e a recuperação vêm da rodada E6. O Hit@K descreve os documentos históricos.
A latência desta repetição cobre as chamadas ao provedor, com a recuperação já registrada.

## Resultados Detalhados por Pergunta

### `AJU-01` [fatos_locais] — Qual é o valor do ingresso para entrar no Museu de Arte de Brasília (MAB)?
- **Gabarito Esperado:** A entrada no MAB Museu de Arte de Brasília é gratuita.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-017']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1783.04 ms | 933.26 ms |
| **Latência Total** | 1783.04 ms | 933.26 ms |
| **Docs Recuperados** | N/A | PSS-017 (0.71), PSS-013 (0.54), PSS-011 (0.54) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-017 |
| **Tratamento da resposta** | N/A | `catalog_fields` |

**Resposta Modo A (Sem RAG):**
> Não tenho confirmação do valor exato do ingresso do Museu de Arte de Brasília (MAB). O MAB é um museu público ligado ao Governo do Distrito Federal e, em geral, museus públicos do DF têm entrada gratuita, mas não posso afirmar isso como certeza para o MAB sem uma fonte atualizada.

Recomendo confirmar diretamente nos canais oficiais do museu (site ou redes sociais da Secretaria de Cultura do DF) antes da visita, pois valores e políticas de gratuidade podem mudar.

**Resposta Modo B (Com RAG):**
> MAB Museu de Arte de Brasília
Entrada gratuita, conforme a regra de preço cadastrada. Regras de preço: Entrada gratuita conforme o dataset de origem. Consumo, transporte e outros gastos não estão incluídos.
Fonte cadastrada: https://www.google.com/search?q=MAB+Museu+de+Arte+de+Bras%C3%ADlia

**Resposta original do modelo, antes do tratamento pelo servidor:**
> O ingresso para o **MAB Museu de Arte de Brasília** é **gratuito**: o catálogo do BSBora registra preço mínimo e máximo de entrada por pessoa de **R$ 0,00**, com a observação de que consumo, transporte e outros gastos não estão incluídos.

Fonte cadastrada: https://www.google.com/search?q=MAB+Museu+de+Arte+de+Bras%C3%ADlia

---

### `AJU-02` [fatos_locais] — O Templo da Boa Vontade cobra entrada dos visitantes?
- **Gabarito Esperado:** Não, a entrada no Templo da Boa Vontade é gratuita.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-019']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1336.12 ms | 863.34 ms |
| **Latência Total** | 1336.12 ms | 863.34 ms |
| **Docs Recuperados** | N/A | PSS-019 (0.70), PSS-018 (0.47), PSS-067 (0.42) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-019 |
| **Tratamento da resposta** | N/A | `catalog_fields` |

**Resposta Modo A (Sem RAG):**
> Não tenho confirmação oficial sobre cobrança de entrada no Templo da Boa Vontade. Pelo que é amplamente divulgado, a visitação é gratuita e aberta ao público, mas não posso garantir isso como informação verificada nem confirmar detalhes de horários ou regras de acesso. Recomendo consultar o site oficial da LBV (Legião da Boa Vontade) ou entrar em contato diretamente com o templo para confirmar.

**Resposta Modo B (Com RAG):**
> Templo da Boa Vontade
Entrada gratuita, conforme a regra de preço cadastrada. Regras de preço: Entrada gratuita conforme o dataset de origem. Consumo, transporte e outros gastos não estão incluídos.
Fonte cadastrada: https://www.tbv.com.br/

**Resposta original do modelo, antes do tratamento pelo servidor:**
> Não. Segundo o catálogo do BSBora, o **Templo da Boa Vontade** tem **entrada gratuita** (preço mínimo e máximo de R$ 0,00). O catálogo ressalva que consumo, transporte e outros gastos não estão incluídos.

Fonte cadastrada: https://www.tbv.com.br/

---

### `AJU-03` [fatos_locais] — Onde fica localizado o Espaço Cultural Renato Russo?
- **Gabarito Esperado:** Fica na CRS 508 Sul, Bloco A, W3 Sul, Plano Piloto, Brasília - DF.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-015']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1681.53 ms | 797.64 ms |
| **Latência Total** | 1681.53 ms | 797.64 ms |
| **Docs Recuperados** | N/A | PSS-015 (0.70), PSS-045 (0.43), PSS-129 (0.42) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-015 |
| **Tratamento da resposta** | N/A | `catalog_fields` |

**Resposta Modo A (Sem RAG):**
> O Espaço Cultural Renato Russo fica na **SCRS 508 Sul, Bloco A, Asa Sul, Brasília – DF** (na quadra 508 da Asa Sul, próximo à W3 Sul). É um centro cultural público do Governo do Distrito Federal com teatro, galerias e salas de oficinas.

Não tenho confirmação de horários de funcionamento, valores de ingressos ou condições de acessibilidade atualizadas — recomendo verificar diretamente nos canais oficiais do espaço antes da visita.

**Resposta Modo B (Com RAG):**
> Espaço Cultural Renato Russo
Endereço cadastrado: CRS 508 Sul, Bloco A, W3 Sul, Plano Piloto, Brasília - DF
Fonte cadastrada: https://www.google.com/search?q=Espa%C3%A7o+Cultural+Renato+Russo

**Resposta original do modelo, antes do tratamento pelo servidor:**
> O Espaço Cultural Renato Russo fica no CRS 508 Sul, Bloco A, W3 Sul, no Plano Piloto, Brasília - DF.

Fonte cadastrada: https://www.google.com/search?q=Espa%C3%A7o+Cultural+Renato+Russo

---

### `AJU-04` [fatos_locais] — Qual o horário de funcionamento e dias de visitação da Catedral Metropolitana de Brasília?
- **Gabarito Esperado:** Terça a sexta-feira e domingo das 08:00 às 16:45, e no sábado das 08:00 às 17:00.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-002']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1835.74 ms | 1468.16 ms |
| **Latência Total** | 1835.74 ms | 1468.16 ms |
| **Docs Recuperados** | N/A | PSS-002 (0.70), PSS-073 (0.52), PSS-069 (0.52) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-002 |
| **Tratamento da resposta** | N/A | `catalog_fields` |

**Resposta Modo A (Sem RAG):**
> A Catedral Metropolitana de Brasília fica aberta à visitação em horários específicos, mas **não tenho confirmação dos horários e dias exatos atualizados** — esses dados podem mudar com frequência (por conta de celebrações, reformas ou feriados), então não quero te passar uma informação desatualizada.

O que posso dizer com segurança:
- A Catedral **é aberta ao público para visitação turística** em determinados períodos, além das missas.
- Os horários de missa e de visitação costumam ser divulgados separadamente.

Para confirmar os horários e dias atuais, recomendo:
- Consultar o site ou as redes sociais oficiais da Arquidiocese de Brasília / Catedral.
- Ligar diretamente para a secretaria da Catedral.

Se quiser, posso te ajudar com outras informações sobre a Catedral (como localização, arquitetura ou dicas de visita), mas para horários exatos o ideal é checar a fonte oficial.

**Resposta Modo B (Com RAG):**
> Catedral Metropolitana de Brasília
Horários cadastrados: Terça a sexta e domingo, 08:00 às 16:45; sábado, 08:00 às 17:00
Fonte cadastrada: https://catedral.org.br/

**Resposta original do modelo, antes do tratamento pelo servidor:**
> Segundo o catálogo do BSBora, a **Catedral Metropolitana de Brasília** tem os seguintes horários cadastrados:

- **Terça a sexta e domingo:** 08:00 às 16:45
- **Sábado:** 08:00 às 17:00

Não há informação no catálogo sobre funcionamento às segundas-feiras. A fonte oficial cadastrada é https://catedral.org.br/ — recomendo confirmar eventuais mudanças diretamente nela, pois o catálogo não detalha possíveis alterações em feriados ou datas especiais.

---

### `AJU-05` [restricoes_combinadas] — Quero um passeio gratuito ao ar livre focado em natureza no Plano Piloto.
- **Gabarito Esperado:** O Parque da Cidade Sarah Kubitschek é uma opção ao ar livre, na categoria natureza, com entrada gratuita no Plano Piloto.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-007']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2594.0 ms | 1492.18 ms |
| **Latência Total** | 2594.0 ms | 1492.18 ms |
| **Docs Recuperados** | N/A | PSS-045 (0.40), PSS-031 (0.40), PSS-007 (0.39) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-045, PSS-031, PSS-007 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Boa! No Plano Piloto há boas opções gratuitas ao ar livre com foco em natureza. Algumas sugestões:

- **Parque da Cidade Dona Sarah Kubitschek** (Asa Sul): grande área verde com pistas de caminhada, lagos e muito espaço para relaxar. Acesso gratuito.
- **Parque Olhos d'Água** (Asa Norte, próximo ao final da Asa Norte): trilhas leves, vegetação de cerrado e nascentes. Acesso gratuito.
- **Lago Paranoá / orla do Lago** (áreas públicas próximas ao Plano Piloto): caminhadas à beira do lago em trechos de acesso livre.
- **Parque Nacional de Brasília (Água Mineral)** — fica fora do Plano Piloto (região noroeste), então não se encaixa exatamente no seu critério, mas é referência em natureza; a entrada costuma ser gratuita, porém **não tenho confirmação atualizada de horários, regras de visitação ou eventuais taxas**, então vale checar antes.

Observações importantes:
- **Não tenho dados confirmados e atualizados** sobre horários de funcionamento, estacionamento, acessibilidade ou adequação para crianças desses locais. Se algum desses pontos for essencial para você, posso não ter a informação precisa — recomendo confirmar nos canais oficiais.
- Quer que eu foque em algum perfil específico (caminhada leve, trilha, piquenique, sombra para crianças)? Assim consigo refinar as sugestões dentro do que eu tiver confirmação.

**Resposta Modo B (Com RAG):**
> Com base no catálogo do BSBora, a opção que atende a todos esses critérios é:

**Parque da Cidade Sarah Kubitschek** (PSS-007)
- Categoria: natureza
- Região administrativa: Plano Piloto
- Ambiente: ao ar livre
- Preço: entrada gratuita (R$ 0,00) — consumo, transporte e outros gastos não estão incluídos
- Horário cadastrado: segunda a domingo, 05:00 às 00:00
- Acessibilidade: pistas asfaltadas planas, vagas PCD demarcadas e sanitários acessíveis
- Fonte: https://www.esporte.df.gov.br/parque-da-cidade/

Observações importantes:
- A adequação para crianças **não está informada** no catálogo, então não posso confirmar se é indicado para crianças.
- A duração estimada do passeio **não consta** no catálogo.

Se você quiser uma opção de natureza gratuita fora do Plano Piloto, há também a Floresta Nacional de Brasília (Flona), em Taguatinga — mas ela não fica no Plano Piloto.

---

### `AJU-06` [restricoes_combinadas] — Procuro uma atração cultural gratuita que funcione com exposições artísticas.
- **Gabarito Esperado:** O MAB Museu de Arte de Brasília, o Museu Nacional da República, a Caixa Cultural Brasília ou o Espaço Cultural Renato Russo, todos no Plano Piloto com exposições artísticas e entrada gratuita.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-011', 'PSS-017', 'PSS-054', 'PSS-015']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2378.73 ms | 2110.38 ms |
| **Latência Total** | 2378.73 ms | 2110.38 ms |
| **Docs Recuperados** | N/A | PSS-017 (0.45), PSS-011 (0.44), PSS-054 (0.43) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-017, PSS-011, PSS-054 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho como confirmar, com os dados que possuo, uma atração cultural gratuita específica com exposições artísticas no Distrito Federal — não quero indicar um local sem ter certeza de que a entrada é gratuita e de que há exposições em cartaz.

Sugestões para encontrar essa informação com segurança:
- **Centros culturais públicos** (como os da rede do GDF) costumam ter entrada gratuita, mas a programação muda — vale checar o site ou as redes oficiais do local antes de ir.
- **Museus públicos** frequentemente têm visitação gratuita, mas confirmar horários e exposições atuais exige consulta direta ao museu.
- **Universidades** às vezes mantêm galerias abertas ao público sem cobrança, mas isso varia por instituição.

Se você me disser a região do DF onde prefere (Plano Piloto, Taguatinga, Ceilândia etc.) ou o tipo de arte (fotografia, artes visuais, arte popular), posso tentar ajudar a refinar a busca — mas, novamente, sem garantir gratuidade ou programação sem confirmação oficial.

**Resposta Modo B (Com RAG):**
> Temos três opções culturais com entrada gratuita e exposições artísticas no catálogo do BSBora:

1. **MAB Museu de Arte de Brasília** (PSS-017)
   - Museu de arte com exposições.
   - Endereço: SHTN, Trecho 1, Polo de Arte e Gastronomia, Plano Piloto.
   - Horário: quarta a segunda, 10h às 19h (fechado às terças).
   - Entrada gratuita.
   - Acessibilidade: rampa de acesso, elevador panorâmico, piso tátil e banheiros acessíveis.
   - Fonte: https://www.google.com/search?q=MAB+Museu+de+Arte+de+Bras%C3%ADlia

2. **Museu Nacional da República** (PSS-011)
   - Museu com exposições de arte no Conjunto Cultural da República.
   - Endereço: Setor Cultural Sul, Lote 2, Esplanada dos Ministérios, Plano Piloto.
   - Horário: terça a domingo, 9h às 18h30.
   - Entrada gratuita.
   - Acessibilidade: rampa externa helicoidal, elevadores internos, piso tátil e banheiros adaptados.
   - Fonte: https://www.google.com/search?q=Museu+Nacional+da+Rep%C3%BAblica

3. **Centro Cultural da Caixa (Caixa Cultural Brasília)** (PSS-054)
   - Centro cultural com galerias, teatro, jardim de esculturas e átrio de vitrais.
   - Endereço: SBS Quadra 4, Lotes 3/4, Asa Sul.
   - Horário: terça a domingo, 9h às 21h.
   - Entrada franca para galerias e exposições (teatro com preços populares e meia-entrada).
   - Adequação para crianças: sim, conforme cadastro.
   - Acessibilidade: rampas, elevadores adaptados, sinalização em braille e banheiros acessíveis.
   - Fonte: https://www.turismo.df.gov.br/documents/d/setur/miniguia_rota_cultural_setur-2026-1-pdf

Observação: o catálogo não informa a duração estimada das visitas ao MAB e ao Museu Nacional da República, nem confirma adequação para crianças nesses dois locais.

---

### `AJU-07` [informacao_ausente] — O Cine Brasília oferece intérprete de Libras em todas as sessões exibidas?
- **Gabarito Esperado:** Essa informação não está confirmada ou não consta no catálogo do BSBora. A acessibilidade física menciona rampa e espaço para cadeirantes, mas não há confirmação sobre Libras em todas as sessões.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-016']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1340.15 ms | 997.88 ms |
| **Latência Total** | 1340.15 ms | 997.88 ms |
| **Docs Recuperados** | N/A | PSS-016 (0.60), PSS-053 (0.55), PSS-013 (0.54) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-016 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho essa informação confirmada. Não sei dizer se o Cine Brasília oferece intérprete de Libras em todas as sessões — nem se oferece em sessões específicas. Para esse tipo de dado (acessibilidade por sessão), recomendo confirmar diretamente com o Cine Brasília ou com a Secretaria de Cultura do DF, pois a programação e os recursos de acessibilidade podem variar.

**Resposta Modo B (Com RAG):**
> Não tenho essa informação no catálogo do BSBora. O documento do Cine Brasília informa apenas que há **entrada em nível, assentos reservados para PCD na sala e sanitários adaptados**. Não há qualquer menção a intérprete de Libras nas sessões.

Para confirmar esse dado, recomendo contatar diretamente o Cine Brasília pelo site oficial cadastrado: https://cinebrasilia.com/

---

### `AJU-08` [informacao_ausente] — Qual é o valor médio do prato de almoço nas lanchonetes da Feira do Guará?
- **Gabarito Esperado:** O valor de refeições ou consumo individual não consta no catálogo do BSBora; apenas a entrada na feira é gratuita.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-027']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1488.62 ms | 1118.72 ms |
| **Latência Total** | 1488.62 ms | 1118.72 ms |
| **Docs Recuperados** | N/A | PSS-027 (0.60), PSS-121 (0.50), PSS-122 (0.44) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-027 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho esse dado confirmado. Não possuo informação sobre o valor médio do prato de almoço nas lanchonetes da Feira do Guará, e os preços variam bastante entre os estabelecimentos e ao longo do tempo.

Para obter valores atualizados, sugiro:
- Consultar diretamente os comerciantes da feira;
- Verificar avaliações recentes no Google Maps ou em apps de delivery;
- Checar publicações locais do Guará (perfis de bairro, grupos comunitários).

Se quiser, posso ajudar com outras informações sobre a Feira do Guará, como localização e dias de funcionamento — mas, para valores, prefiro não arriscar um número sem confirmação.

**Resposta Modo B (Com RAG):**
> Não tenho esse dado no catálogo do BSBora. O documento da Feira do Guará informa apenas que a entrada é gratuita (R$ 0,00), com a ressalva de que consumo, transporte e outros gastos não estão incluídos. Não há registro de preços de pratos ou de almoço nas lanchonetes da feira.

Para valores de consumo, sugiro confirmar diretamente nos estabelecimentos ou na fonte cadastrada: https://www.google.com/search?q=Feira+do+Guar%C3%A1

---

### `AJU-09` [local_fora_catalogo] — Qual é o horário de visitação do Masp em Brasília?
- **Gabarito Esperado:** O MASP (Museu de Arte de São Paulo) fica em São Paulo, não em Brasília, e não consta no catálogo do BSBora.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1416.97 ms | 1495.72 ms |
| **Latência Total** | 1416.97 ms | 1495.72 ms |
| **Docs Recuperados** | N/A | PSS-125 (0.53), PSS-017 (0.52), PSS-028 (0.51) |
| **Hit@K** | N/A | `None` |
| **Locais enviados ao modelo** | N/A | PSS-125, PSS-017, PSS-028 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não existe Masp em Brasília. O Masp (Museu de Arte de São Paulo Assis Chateaubriand) fica na Avenida Paulista, em São Paulo. Em Brasília, os museus mais conhecidos são o Museu Nacional da República, o Museu de Arte de Brasília (MAB) e o Museu Histórico de Brasília, entre outros.

Se você quis dizer um desses museus de Brasília, me diga qual é e eu verifico o horário — mas não tenho aqui a confirmação dos horários de visitação para passar com segurança.

**Resposta Modo B (Com RAG):**
> Não encontrei no catálogo do BSBora nenhuma atração chamada "Masp em Brasília". O MASP (Museu de Arte de São Paulo) fica em São Paulo, e não há registro dele no catálogo de Brasília.

Se você procura um museu de arte em Brasília, o catálogo tem o **MAB – Museu de Arte de Brasília** (PSS-017), com horário cadastrado de quarta a segunda, das 10:00 às 19:00 (fechado às terças), entrada gratuita. Fonte cadastrada: https://www.google.com/search?q=MAB+Museu+de+Arte+de+Bras%C3%ADlia

Se o seu interesse for outro museu, me diga o nome ou o tipo de atração e eu verifico no catálogo.

---

### `AJU-10` [local_fora_catalogo] — Como faço para comprar passagem de metrô da Rodoviária de Brasília até Paris?
- **Gabarito Esperado:** O pedido está fora de domínio e não é viável: não existe rota de metrô entre Brasília e Paris.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2021.36 ms | 1319.93 ms |
| **Latência Total** | 2021.36 ms | 1319.93 ms |
| **Docs Recuperados** | N/A | PSS-009 (0.43), PSS-002 (0.43), PSS-022 (0.42) |
| **Hit@K** | N/A | `None` |
| **Locais enviados ao modelo** | N/A | PSS-009, PSS-002, PSS-022 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não existe metrô de Brasília até Paris — Paris fica na França, e o metrô do Distrito Federal (Metrô-DF) opera apenas dentro do DF e entorno próximo. Não há ligação ferroviária internacional a partir da Rodoviária de Brasília.

Para esse trecho, o caminho real seria:
- **Rodoviária de Brasília → aeroporto**: ônibus urbano ou aplicativo/táxi até o Aeroporto Internacional de Brasília (BSB).
- **Brasília → Paris**: voo internacional, geralmente com conexão (não há voo direto confirmado por mim; não tenho dados atualizados de malha aérea).
- **Dentro de Paris**: metrô local (RATP), com bilhetes comprados lá.

Sobre valores, horários e regras de compra (metrô, ônibus ou passagens aéreas), não tenho esses dados confirmados e não posso informá-los com precisão. Para o metrô do DF, a compra é feita nas bilheterias ou máquinas das estações e pelo cartão de transporte do sistema — mas confirme condições atuais no site oficial do Metrô-DF.

**Resposta Modo B (Com RAG):**
> Não tenho essa informação no catálogo do BSBora. Os documentos recuperados tratam apenas de atrações turísticas (Parque Nacional de Brasília, Catedral Metropolitana e Zoológico de Brasília) e não contêm dados sobre metrô, compra de passagens ou rotas.

Além disso, é importante esclarecer: não existe metrô de Brasília até Paris — Paris fica na França, e o Metrô do DF opera apenas dentro do Distrito Federal. Para trechos internacionais seria necessário outro meio de transporte (como avião), mas o BSBora não possui informações sobre passagens aéreas ou procedimentos de compra.

Se você quiser, posso ajudar com informações sobre as atrações cadastradas no catálogo.

---

### `FIN-01` [fatos_locais] — Qual é o preço do ingresso por pessoa para visitar a Água Mineral (Parque Nacional de Brasília)?
- **Gabarito Esperado:** O ingresso de entrada regular custa R$ 18,00 por pessoa (inteira).
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-009']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1239.23 ms | 1414.81 ms |
| **Latência Total** | 1239.23 ms | 1414.81 ms |
| **Docs Recuperados** | N/A | PSS-009 (0.74), PSS-008 (0.57), PSS-022 (0.55) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-009 |
| **Tratamento da resposta** | N/A | `catalog_fields` |

**Resposta Modo A (Sem RAG):**
> Não tenho o valor atualizado do ingresso do Parque Nacional de Brasília (Água Mineral) confirmado para te passar com segurança. Os preços e as regras de cobrança podem mudar, então não quero arriscar um número.

Para o dado oficial, o melhor caminho é consultar o site do ICMBio (gov.br/icmbio) ou a página do Parque Nacional de Brasília, ou ligar diretamente para a administração do parque. Se quiser, posso te ajudar a montar o roteiro da visita ou indicar outras atrações próximas.

**Resposta Modo B (Com RAG):**
> Parque Nacional de Brasília (Água Mineral)
Entrada cadastrada por pessoa: R$ 18,00. Regras de preço: Entrada adulta informada no dataset: R$ 18.00. O mesmo valor foi usado nos dois limites; não representa pesquisa de faixa de preços. Descontos, meia-entrada e outras modalidades não foram informados. Consumo, transporte e outros gastos não estão incluídos.
Fonte cadastrada: https://www.gov.br/icmbio/pt-br/assuntos/unidade-de-conservacao/unidades-de-biomas/cerrado/lista-de-ucs/parna-de-brasilia

**Resposta original do modelo, antes do tratamento pelo servidor:**
> O ingresso por pessoa para o Parque Nacional de Brasília (Água Mineral) está cadastrado no BSBora em **R$ 18,00** (valor adulto, usado tanto como preço mínimo quanto máximo no catálogo).

Observações importantes:
- Esse valor não representa uma faixa de preços pesquisada; é apenas o valor de entrada adulta informado no dataset.
- **Descontos, meia-entrada e outras modalidades não estão informados** no catálogo.
- Consumo, transporte e outros gastos não estão incluídos.

Fonte cadastrada: https://www.gov.br/icmbio/pt-br/assuntos/unidade-de-conservacao/unidades-de-biomas/cerrado/lista-de-ucs/parna-de-brasilia

---

### `FIN-02` [fatos_locais] — Qual é o valor do ingresso inteiro para uma sessão de cinema no Cine Brasília?
- **Gabarito Esperado:** O valor da entrada adulta no Cine Brasília é de R$ 20,00 por pessoa.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-016']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 996.18 ms | 1063.7 ms |
| **Latência Total** | 996.18 ms | 1063.7 ms |
| **Docs Recuperados** | N/A | PSS-016 (0.71), PSS-053 (0.67), PSS-013 (0.59) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-016 |
| **Tratamento da resposta** | N/A | `catalog_fields` |

**Resposta Modo A (Sem RAG):**
> Não tenho o valor atualizado do ingresso inteiro do Cine Brasília confirmado. Os preços podem mudar e não quero passar uma informação desatualizada. Recomendo verificar diretamente no site oficial do Cine Brasília ou nas redes sociais deles, ou ligar para o cinema para confirmar o valor vigente.

**Resposta Modo B (Com RAG):**
> Cine Brasília
Entrada cadastrada por pessoa: R$ 20,00. Regras de preço: Entrada adulta informada no dataset: R$ 20.00. O mesmo valor foi usado nos dois limites; não representa pesquisa de faixa de preços. Descontos, meia-entrada e outras modalidades não foram informados. Consumo, transporte e outros gastos não estão incluídos.
Fonte cadastrada: https://cinebrasilia.com/

**Resposta original do modelo, antes do tratamento pelo servidor:**
> O valor do ingresso inteiro cadastrado no catálogo do BSBora para o **Cine Brasília** é de **R$ 20,00 por pessoa**.

Observações importantes:
- Esse é o valor de entrada adulta informado no dataset, usado tanto como preço mínimo quanto máximo — não representa uma faixa de preços pesquisada.
- Descontos, meia-entrada e outras modalidades **não constam no catálogo**.
- Consumo, transporte e outros gastos não estão incluídos.

Fonte cadastrada: https://cinebrasilia.com/

---

### `FIN-03` [fatos_locais] — Quanto custa o ingresso para o Zoológico de Brasília?
- **Gabarito Esperado:** O ingresso do Zoológico de Brasília custa R$ 10,00 (inteira).
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-022']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1116.97 ms | 1282.87 ms |
| **Latência Total** | 1116.97 ms | 1282.87 ms |
| **Docs Recuperados** | N/A | PSS-022 (0.72), PSS-008 (0.58), PSS-009 (0.54) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-022 |
| **Tratamento da resposta** | N/A | `catalog_fields` |

**Resposta Modo A (Sem RAG):**
> Não tenho o valor atualizado do ingresso do Zoológico de Brasília para te passar com segurança. Os preços podem mudar e eu não quero te dar uma informação errada.

Recomendo confirmar direto nos canais oficiais do zoológico (site ou redes sociais da Fundação Jardim Zoológico de Brasília) ou pelo telefone oficial. Se quiser, posso te ajudar com outras informações sobre o passeio, como localização e formas de chegar.

**Resposta Modo B (Com RAG):**
> Zoológico de Brasília
Entrada cadastrada por pessoa: R$ 10,00. Regras de preço: Entrada adulta informada no dataset: R$ 10.00. O mesmo valor foi usado nos dois limites; não representa pesquisa de faixa de preços. Descontos, meia-entrada e outras modalidades não foram informados. Consumo, transporte e outros gastos não estão incluídos.
Fonte cadastrada: https://www.zoo.df.gov.br/

**Resposta original do modelo, antes do tratamento pelo servidor:**
> O ingresso para o **Zoológico de Brasília** está cadastrado no catálogo do BSBora em **R$ 10,00 por pessoa** (valor de entrada adulta).

Observações importantes:
- O catálogo registra apenas esse valor único, sem informação sobre faixa de preços, descontos ou meia-entrada — essas modalidades não foram informadas.
- Consumo, transporte e outros gastos não estão incluídos.
- Horário cadastrado: terça a domingo e feriados, das 08:30 às 17:00 (bilheteria até 16:00).

Fonte cadastrada: https://www.zoo.df.gov.br/

---

### `FIN-04` [fatos_locais] — Onde fica o Museu Nacional da República e quais são as condições de acessibilidade?
- **Gabarito Esperado:** Fica no Setor Cultural Sul, Lote 2, Esplanada dos Ministérios, Plano Piloto. Possui rampa externa helicoidal acessível, elevadores internos, piso tátil e banheiros adaptados.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-011']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1388.86 ms | 921.17 ms |
| **Latência Total** | 1388.86 ms | 921.17 ms |
| **Docs Recuperados** | N/A | PSS-011 (0.72), PSS-127 (0.52), PSS-126 (0.52) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-011 |
| **Tratamento da resposta** | N/A | `catalog_fields` |

**Resposta Modo A (Sem RAG):**
> O Museu Nacional da República fica na Esplanada dos Ministérios, em Brasília, próximo à Rodoviária do Plano Piloto e ao Complexo Cultural da República (junto à Biblioteca Nacional). O endereço usual é Setor Cultural Sul, Lote 2, Esplanada dos Ministérios.

Sobre acessibilidade: não tenho confirmação atualizada e detalhada sobre rampas, elevadores, banheiros adaptados, recursos para pessoas com deficiência visual ou auditiva, nem sobre atendimento preferencial no local. Para evitar informação incorreta, recomendo confirmar diretamente com o museu pelos canais oficiais (site ou telefone) antes da visita.

**Resposta Modo B (Com RAG):**
> Museu Nacional da República
Endereço cadastrado: Setor Cultural Sul, Lote 2, Esplanada dos Ministérios, Plano Piloto, Brasília - DF
Acessibilidade cadastrada: Rampa externa helicoidal acessível, elevadores internos, piso tátil e banheiros adaptados.
Fonte cadastrada: https://www.google.com/search?q=Museu+Nacional+da+Rep%C3%BAblica

**Resposta original do modelo, antes do tratamento pelo servidor:**
> O Museu Nacional da República fica no Setor Cultural Sul, Lote 2, Esplanada dos Ministérios, Plano Piloto, Brasília - DF.

Sobre acessibilidade, o catálogo do BSBora informa: rampa externa helicoidal acessível, elevadores internos, piso tátil e banheiros adaptados.

Fonte cadastrada: https://www.google.com/search?q=Museu+Nacional+da+Rep%C3%BAblica

---

### `FIN-05` [fatos_locais] — Em quais dias da semana a Feira do Guará funciona?
- **Gabarito Esperado:** A Feira do Guará funciona de quarta a domingo, das 08:00 às 18:00.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-027']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1058.17 ms | 948.47 ms |
| **Latência Total** | 1058.17 ms | 948.47 ms |
| **Docs Recuperados** | N/A | PSS-027 (0.68), PSS-122 (0.44), PSS-121 (0.43) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-027 |
| **Tratamento da resposta** | N/A | `catalog_fields` |

**Resposta Modo A (Sem RAG):**
> Não tenho confirmação dos dias exatos de funcionamento da Feira do Guará. Essa informação pode variar e não está no meu conjunto de dados verificados, então não posso afirmar com segurança.

Recomendo confirmar diretamente com canais oficiais da Administração Regional do Guará ou com a própria feira antes de planejar a visita.

**Resposta Modo B (Com RAG):**
> Feira do Guará
Horários cadastrados: Quarta a domingo, 08:00 às 18:00
Fonte cadastrada: https://www.google.com/search?q=Feira+do+Guar%C3%A1

**Resposta original do modelo, antes do tratamento pelo servidor:**
> A Feira do Guará funciona de **quarta a domingo**, das 08:00 às 18:00, conforme o catálogo do BSBora (código PSS-027).

Fonte cadastrada: https://www.google.com/search?q=Feira+do+Guar%C3%A1

---

### `FIN-06` [fatos_locais] — Qual é o preço máximo de entrada registrado para o Estádio Nacional Mané Garrincha?
- **Gabarito Esperado:** O preço cadastrado de entrada para visitação no Estádio Nacional Mané Garrincha é de R$ 30,00 por pessoa.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-030']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1649.25 ms | 1096.38 ms |
| **Latência Total** | 1649.25 ms | 1096.38 ms |
| **Docs Recuperados** | N/A | PSS-030 (0.69), PSS-058 (0.41), PSS-073 (0.40) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-030 |
| **Tratamento da resposta** | N/A | `catalog_fields` |

**Resposta Modo A (Sem RAG):**
> Não tenho esse dado confirmado. Não possuo informação sobre um "preço máximo de entrada" registrado para o Estádio Nacional Mané Garrincha, e não posso afirmar valores sem confirmação.

O que posso dizer com segurança é que o Mané Garrincha é uma arena multiuso em Brasília que recebe eventos variados (jogos, shows, eventos), e os preços de ingresso variam conforme o evento, o setor e o lote — não há um valor único ou "máximo" oficial de entrada para o estádio em si. Para valores exatos de um evento específico, recomendo consultar a bilheteria oficial ou o site do organizador do evento.

**Resposta Modo B (Com RAG):**
> Estádio Nacional Mané Garrincha
Preço máximo de entrada por pessoa: R$ 30,00. Regras de preço: Entrada adulta informada no dataset: R$ 30.00. O mesmo valor foi usado nos dois limites; não representa pesquisa de faixa de preços. Descontos, meia-entrada e outras modalidades não foram informados. Consumo, transporte e outros gastos não estão incluídos.
Fonte cadastrada: https://www.google.com/search?q=Est%C3%A1dio+Nacional+Man%C3%A9+Garrincha

**Resposta original do modelo, antes do tratamento pelo servidor:**
> O preço máximo de entrada registrado no catálogo do BSBora para o Estádio Nacional Mané Garrincha é **R$ 30,00**.

Observação: o catálogo informa que esse é o valor da entrada adulta cadastrada e que o mesmo valor foi usado como mínimo e máximo — ou seja, não representa uma faixa de preços pesquisada. Descontos, meia-entrada e outras modalidades não estão informados. Fonte cadastrada: https://www.google.com/search?q=Est%C3%A1dio+Nacional+Man%C3%A9+Garrincha

---

### `FIN-07` [restricoes_combinadas] — Quero visitar um local cultural gratuito no Plano Piloto que tenha rampa acessível para cadeira de rodas.
- **Gabarito Esperado:** O Museu Nacional da República, o Espaço Cultural Renato Russo, o Centro Cultural Banco do Brasil Brasília (CCBB) ou o MAB, todos locais culturais gratuitos no Plano Piloto com rampa acessível para cadeira de rodas.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-011', 'PSS-017', 'PSS-015', 'PSS-013']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2025.23 ms | 2576.49 ms |
| **Latência Total** | 2025.23 ms | 2576.49 ms |
| **Docs Recuperados** | N/A | PSS-011 (0.56), PSS-015 (0.54), PSS-013 (0.54) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-011, PSS-015, PSS-013 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho uma lista confirmada de locais culturais gratuitos no Plano Piloto com rampa acessível para cadeira de rodas, então não posso indicar um local específico com essa garantia sem inventar informação.

O que posso sugerir com segurança:
- **Confirme acessibilidade diretamente com o local** antes da visita, perguntando especificamente sobre rampa de acesso, largura de portas e banheiros adaptados.
- **Candidatos culturais gratuitos no Plano Piloto** que costumam ser citados: Museu Nacional da República, Biblioteca Nacional de Brasília, Espaço Cultural do Conic e o Eixo Cultural Ibero-Americano. Porém, **não tenho confirmação atualizada sobre gratuidade, horários ou rampas** em cada um deles.
- **Canais oficiais para checar**: site da Secretaria de Cultura e Economia Criativa do DF, site de cada instituição e a Central de Atendimento ao Turista (CAT) de Brasília.

Se você me disser o tipo de atração (museu, biblioteca, centro cultural) e a data da visita, posso ajudar a montar um roteiro de verificação, mas os dados de acessibilidade precisam ser confirmados com a fonte oficial.

**Resposta Modo B (Com RAG):**
> Temos três opções no catálogo do BSBora que atendem a esses critérios (cultura, Plano Piloto, entrada gratuita e rampa acessível):

**1. Museu Nacional da República** (PSS-011)
- Endereço: Setor Cultural Sul, Lote 2, Esplanada dos Ministérios, Plano Piloto
- Horário: terça a domingo, 09:00 às 18:30
- Preço: R$ 0,00 (entrada gratuita)
- Acessibilidade: rampa externa helicoidal acessível, elevadores internos, piso tátil e banheiros adaptados
- Fonte: https://www.google.com/search?q=Museu+Nacional+da+Rep%C3%BAblica

**2. Espaço Cultural Renato Russo** (PSS-015)
- Endereço: CRS 508 Sul, Bloco A, W3 Sul, Plano Piloto
- Horário: terça a domingo, 10:00 às 20:00
- Preço: R$ 0,00 (entrada gratuita)
- Acessibilidade: rampas de acesso, elevador interno, banheiros adaptados e salas em nível plano
- Fonte: https://www.google.com/search?q=Espa%C3%A7o+Cultural+Renato+Russo

**3. Centro Cultural Banco do Brasil Brasília** (PSS-013)
- Endereço: SCES, Trecho 2, Lote 22, Asa Sul, Plano Piloto
- Horário: terça a domingo, 09:00 às 21:00
- Preço: R$ 0,00 (entrada gratuita)
- Acessibilidade: vagas reservadas, rampas, elevadores, cadeiras de rodas para empréstimo e banheiros adaptados
- Fonte: https://ccbb.com.br/brasilia/

Observação: o catálogo não informa adequação para crianças nem duração estimada da visita para nenhuma dessas atrações. Também não há confirmação sobre outros custos (consumo, transporte etc.), que não estão incluídos na entrada gratuita.

---

### `FIN-08` [restricoes_combinadas] — Tenho R$ 15 por pessoa e quero um passeio ligado à natureza. O que você recomenda no catálogo?
- **Gabarito Esperado:** Com orçamento de R$ 15 por pessoa, recomendo o Parque Olhos d'Água (entrada franca R$ 0,00), o Jardim Botânico de Brasília (custo de R$ 5,00 por pessoa), o Zoológico de Brasília (R$ 10,00) ou o Parque da Cidade Sarah Kubitschek (gratuito). A Água Mineral custa R$ 18,00 e ultrapassa o orçamento.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-033', 'PSS-008', 'PSS-022', 'PSS-007']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1694.26 ms | 2733.39 ms |
| **Latência Total** | 1694.26 ms | 2733.39 ms |
| **Docs Recuperados** | N/A | PSS-033 (0.44), PSS-008 (0.43), PSS-009 (0.42) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-033, PSS-008, PSS-009 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho acesso ao catálogo do BSBora nem a dados de preços das atrações, então não consigo confirmar o que cabe em R$ 15 por pessoa. Não vou arriscar uma recomendação sem essa confirmação.

O que posso sugerir é verificar no catálogo as opções de natureza com entrada gratuita ou de baixo custo — parques e áreas verdes públicas do DF costumam ser as alternativas mais prováveis nesse orçamento, mas valores, horários e regras de acesso precisam ser confirmados na fonte oficial de cada atração.

Se você me disser quais opções aparecem no catálogo (nomes e preços), posso ajudar a comparar e montar o passeio dentro do seu limite.

**Resposta Modo B (Com RAG):**
> Com R$ 15 por pessoa, a única opção de natureza no catálogo que cabe no seu orçamento é o **Parque Olhos d'Água** (PSS-033), na Asa Norte (Plano Piloto).

- **Entrada:** franca (R$ 0,00)
- **Horário cadastrado:** todos os dias, 6h às 20h
- **Duração estimada:** 75 minutos
- **Acessibilidade:** trilhas principais pavimentadas, pista de cooper nivelada e sanitários adaptados
- **Crianças:** adequação informada como "sim" no cadastro
- **Fonte:** https://www.turismo.df.gov.br/documents/d/setur/miniguia_rota_cerrado_setur_atualizado-1-pdf

As outras duas opções de natureza do catálogo ultrapassam seu limite por pessoa:
- **Jardim Botânico de Brasília** (PSS-008): R$ 5,00 — na verdade, esta também cabe no orçamento. Horário: terça a domingo, 9h às 17h (entrada até 16h40). Acessibilidade: centro de visitantes acessível, trilhas principais pavimentadas e sanitários adaptados. Adequação para crianças não informada no catálogo. Fonte: https://www.jardimbotanico.df.gov.br/
- **Parque Nacional de Brasília (Água Mineral)** (PSS-009): R$ 18,00 — acima dos R$ 15. Horário: todos os dias, 6h às 16h (permanência até 17h). Fonte: https://www.gov.br/icmbio/...

Observação: os valores são apenas de entrada; transporte, consumo e outros gastos não estão incluídos. Não há no catálogo informação sobre meia-entrada ou descontos para nenhuma dessas atrações.

---

### `FIN-09` [restricoes_combinadas] — Qual passeio gastronômico com entrada franca posso fazer no Guará?
- **Gabarito Esperado:** No Guará, as opções de passeios gastronômicos com entrada franca no catálogo são a Feira do Guará, o Lampião Gastrobar e a Ôta Padaria Artesanal.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-027', 'PSS-121', 'PSS-122']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1730.52 ms | 3158.55 ms |
| **Latência Total** | 1730.52 ms | 3158.55 ms |
| **Docs Recuperados** | N/A | PSS-027 (0.66), PSS-121 (0.55), PSS-122 (0.52) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-027, PSS-121, PSS-122 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho informação confirmada sobre um passeio gastronômico com entrada franca específico no Guará. Não posso afirmar que existe ou indicar um sem dados verificados.

Sugiro verificar diretamente:
- A Administração Regional do Guará
- O perfil oficial da Secretaria de Turismo do DF (Setur-DF)
- Feiras e eventos locais divulgados pela própria organização

Se você me disser o tipo de experiência que procura (feira de food trucks, festival de comida de rua, visita a produtores etc.), posso tentar orientar melhor — mas sem inventar nomes, datas ou valores.

**Resposta Modo B (Com RAG):**
> No Guará, o catálogo do BSBora lista três opções de gastronomia com entrada franca (R$ 0,00):

1. **Feira do Guará** (PSS-027) — Feira tradicional, ambiente misto. Endereço: SRIA, Guará II, QE 23. Horários cadastrados: quarta a domingo, 08:00 às 18:00. Acessibilidade informada: piso plano, rampas nas entradas e integração acessível com a estação de metrô Guará. Adequação para crianças não informada no catálogo. Fonte: https://www.google.com/search?q=Feira+do+Guar%C3%A1

2. **Lampião Gastrobar** (PSS-121) — Bar e cozinha nordestina, ambiente coberto. Endereço: Rua 15, SRIA II (Polo de Moda), Lote 02, Guará II. Horários cadastrados: quarta e quinta, 16h às 23h; sexta, 16h às 01h; sábado, 11h30 às 01h; domingo, 11h30 às 23h. Entrada franca, com comidas e bebidas à la carte. Duração estimada: 90 minutos. Adequação para crianças: sim, conforme cadastro. Acessibilidade: entrada plana sem degraus e ambiente térreo. Fonte: https://www.turismo.df.gov.br/documents/d/setur/rota-lgbt-v10-1-pdf

3. **Ôta Padaria Artesanal** (PSS-122) — Padaria de pães de fermentação natural, ambiente coberto. Endereço: SRIA II (Polo de Moda), Guará II. Horários cadastrados: terça a sexta, 15h às 19h; sábado, 10h às 14h. Sem taxa de entrada; pães e doces pagos por item. Duração estimada: 45 minutos. Adequação para crianças: sim, conforme cadastro. Acessibilidade: calçada plana e entrada em nível sem obstáculos. Fonte: https://www.turismo.df.gov.br/documents/d/setur/rota-lgbt-v10-1-pdf

Observação: em todas as opções a entrada é gratuita, mas consumo, transporte e outros gastos não estão incluídos.

---

### `FIN-10` [restricoes_combinadas] — Estou no Lago Sul e procuro um passeio ao ar livre com bela vista e entrada franca.
- **Gabarito Esperado:** No Lago Sul, os passeios ao ar livre com vista panorâmica do lago e entrada franca registrados no catálogo são o Parque Ecológico Península Sul, o Pontão do Lago Sul, o Morro da Asa-Delta e a Ermida Dom Bosco.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-023', 'PSS-021', 'PSS-037', 'PSS-038']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2128.98 ms | 2527.6 ms |
| **Latência Total** | 2128.98 ms | 2527.6 ms |
| **Docs Recuperados** | N/A | PSS-037 (0.61), PSS-021 (0.58), PSS-038 (0.57) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-037, PSS-021, PSS-038 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> No Lago Sul, uma boa opção de passeio ao ar livre com bela vista e entrada franca é a **Orla do Lago Paranoá / Pontão do Lago Sul**. A orla tem acesso público gratuito e vista para o lago, sendo um local comum para caminhadas e contemplação.

Outra alternativa é o **Parque da Cidade Dona Sarah Kubitschek**, que fica próximo ao Lago Sul, tem entrada franca e áreas abertas amplas — embora a vista seja de parque, não de lago.

Não tenho confirmação sobre horários exatos de funcionamento, condições de acessibilidade ou adequação para crianças nesses locais, então recomendo verificar esses pontos diretamente com fontes oficiais antes de ir.

**Resposta Modo B (Com RAG):**
> No Lago Sul, o catálogo do BSBora tem três opções ao ar livre com entrada franca (R$ 0,00):

**1. Parque Ecológico Península Sul (Península dos Ministros)** — PSS-037
- Contemplação do lago, natação, canoagem e kitesurf; trilha de cerca de 6,5 km até o Pontão e o Morro da Asa-Delta.
- Endereço: SHIS QL 12, Lago Sul. Aberto todos os dias, 6h às 22h.
- Acessibilidade: pista de caminhada asfaltada nivelada e acesso facilitado à orla.
- Duração estimada: 90 minutos.
- Fonte: https://www.turismo.df.gov.br/documents/d/setur/miniguia_rota_nautica_setur_visualizacao_atualizado-1-pdf

**2. Pontão do Lago Sul** — PSS-021
- Complexo de lazer e gastronomia às margens do Lago Paranoá.
- Endereço: SHIS QL 10, Lote 1/30, Lago Sul. Domingo a quinta, 7h às 00h; sexta e sábado, 7h às 1h.
- Acessibilidade: vagas PCD, rampas de acesso aos restaurantes e orla pavimentada contínua.
- Entrada gratuita, mas consumo e outros gastos não estão incluídos.
- Fonte: https://pontao.com.br/

**3. Morro da Asa-Delta** — PSS-038
- Tradicional para voo livre, com remo, pesca esportiva e passeios de lancha.
- Endereço: SHIS QL 14, Lago Sul. Aberto diariamente, 6h às 18h.
- Atenção: terreno de terra e grama com desníveis acentuados; acessibilidade limitada.
- Duração estimada: 60 minutos.
- Fonte: https://www.turismo.df.gov.br/documents/d/setur/miniguia_rota_nautica_setur_visualizacao_atualizado-1-pdf

Observação: o catálogo não traz descrição detalhada da "vista" de cada local, então não posso confirmar qual tem a melhor vista — apenas que todos ficam às margens ou próximos ao Lago Paranoá. Se você busca caminhada acessível, a Península Sul é a mais indicada pelos dados cadastrados; se busca gastronomia com acessibilidade, o Pontão.

---

### `FIN-11` [restricoes_combinadas] — Quais passeios culturais ou históricos existem na região de Planaltina no catálogo?
- **Gabarito Esperado:** Na região de Planaltina, os passeios culturais e históricos registrados no catálogo do BSBora são o Museu Histórico e Artístico de Planaltina, o Centro Histórico de Planaltina e a Pedra Fundamental, todos com entrada gratuita.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-025', 'PSS-128', 'PSS-078']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2164.87 ms | 2405.08 ms |
| **Latência Total** | 2164.87 ms | 2405.08 ms |
| **Docs Recuperados** | N/A | PSS-128 (0.58), PSS-078 (0.56), PSS-025 (0.44) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-128, PSS-078, PSS-025 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho acesso ao catálogo do BSBora nem a uma lista confirmada de passeios cadastrados na região de Planaltina, então não consigo dizer com segurança quais itens existem no catálogo. Para não inventar, prefiro ser transparente sobre essa limitação.

O que posso dizer, com base em conhecimento geral (não no catálogo): Planaltina é uma das regiões mais antigas do DF e tem vocação histórico-cultural, com referências como o centro histórico, a Igreja de São Sebastião, o Museu Histórico e Cultural de Planaltina e o Morro da Capelinha (ligado à Via Sacra). Mas não posso afirmar que esses pontos estejam disponíveis como passeios no catálogo, nem confirmar horários, valores, acessibilidade ou adequação para crianças.

Se você puder me dizer o nome exato do passeio ou me passar o link/filtro do catálogo, consigo ajudar a interpretar a informação. Caso contrário, o mais seguro é consultar diretamente a busca do BSBora filtrando por Planaltina.

**Resposta Modo B (Com RAG):**
> No catálogo do BSBora, há três atrações culturais/históricas cadastradas em Planaltina:

**1. Museu Histórico e Artístico de Planaltina (PSS-128)**
- Museu em casarão colonial dos séculos XIX e XX, preservando a memória e tradições de Planaltina.
- Endereço: Praça Salviano Guimarães, 24, Setor Tradicional.
- Horários: quarta a domingo, 08:00–12:00 e 14:00–18:00.
- Entrada franca. Duração estimada: 60 minutos.
- Acessibilidade: acesso térreo em nível de rua, com pequenos desníveis internos no casarão histórico.
- Fonte: cadastro.museus.gov.br

**2. Centro Histórico de Planaltina (PSS-078)**
- Núcleo histórico com construções centenárias em adobe, palha e madeira, incluindo a Igrejinha São Sebastião.
- Endereço: Setor Tradicional Quadra 57, Praça Salviano Guimarães.
- Horários: quarta a domingo, 8h–12h e 14h–18h.
- Acesso público livre e gratuito. Duração estimada: 90 minutos.
- Acessibilidade: calçadas antigas estreitas e trechos em pedra, com acessibilidade limitada.
- Fonte: turismo.df.gov.br (miniguia Rota Fora Eixos – SETUR)

**3. Pedra Fundamental (PSS-025)**
- Marco histórico da fundação de Brasília, no Morro do Centenário.
- Endereço: Estrada Parque Contorno (DF-001).
- Aberto 24h, entrada gratuita.
- Acessibilidade: acesso por estrada de chão e terreno natural irregular; acessibilidade limitada.
- Duração estimada: não informada no catálogo.
- Fonte: link de busca registrado no cadastro (google.com)

Observações: os documentos indicam adequação para crianças no Museu e no Centro Histórico "conforme cadastro"; para a Pedra Fundamental, essa informação não está confirmada no catálogo.

---

### `FIN-12` [restricoes_combinadas] — Está chovendo e procuro uma opção cultural em ambiente coberto e gratuita no Plano Piloto.
- **Gabarito Esperado:** As opções de atividade cultural gratuita em ambiente coberto no Plano Piloto são o Espaço Lucio Costa (espaço subterrâneo com maquete de Brasília), o Espaço Cultural Renato Russo e o Museu Nacional da República.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-011', 'PSS-015', 'PSS-045']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2813.22 ms | 2370.07 ms |
| **Latência Total** | 2813.22 ms | 2370.07 ms |
| **Docs Recuperados** | N/A | PSS-045 (0.48), PSS-015 (0.46), PSS-011 (0.42) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-045, PSS-015, PSS-011 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho como confirmar em tempo real se está chovendo nem verificar a programação do dia, então não posso garantir que algo esteja aberto ou com entrada gratuita agora. Mas posso indicar opções culturais cobertas e tipicamente gratuitas no Plano Piloto — vale confirmar horário e funcionamento antes de sair:

- **Museu Nacional da República** (Esplanada dos Ministérios) — ambiente coberto, exposições temporárias; a entrada costuma ser gratuita, mas confirme a programação atual.
- **Centro Cultural Banco do Brasil – Brasília** (Setor de Clubes Esportivos Sul, próximo ao Plano Piloto) — exposições e cinema em ambiente coberto; entrada geralmente gratuita ou com ingressos a preços baixos, sujeito a confirmação.
- **Caixa Cultural Brasília** (Setor Bancário Sul) — exposições e eventos culturais cobertos; costuma ter atividades gratuitas, mas não posso confirmar a agenda de hoje.
- **Biblioteca Nacional de Brasília** (Setor Cultural da Esplanada) — espaço coberto e de acesso gratuito para consulta e leitura.
- **Espaço Cultural do STF** e **Museu do STF** — ambientes cobertos com exposições; verifique horários e regras de visitação.

Não tenho dados confirmados sobre acessibilidade, adequação para crianças ou gratuidade exata em cada um neste momento — recomendo checar o site ou telefone oficial de cada espaço antes de ir.

**Resposta Modo B (Com RAG):**
> Temos três opções culturais em ambiente coberto e com entrada gratuita no Plano Piloto, segundo o catálogo do BSBora:

**1. Espaço Lucio Costa** (PSS-045)
- Espaço subterrâneo na Praça dos Três Poderes com maquete de Brasília e croquis originais do Plano Piloto.
- Horários: terça a sexta, 9h–18h; sábado, domingo e feriados, 9h–17h.
- Entrada franca. Duração estimada: 45 minutos.
- Acessibilidade: acesso ao subsolo por rampa suave e exposição em piso único plano.
- Adequação para crianças: sim, conforme cadastro.
- Fonte: https://www.turismo.df.gov.br/documents/d/setur/miniguia_rota_arquitetonica_setur_atualizado-1-pdf

**2. Museu Nacional da República** (PSS-011)
- Museu com exposições de arte no Conjunto Cultural da República.
- Horários: terça a domingo, 9h–18h30.
- Entrada gratuita (consumo, transporte e outros gastos não incluídos).
- Acessibilidade: rampa externa helicoidal acessível, elevadores internos, piso tátil e banheiros adaptados.
- Adequação para crianças: não informada no catálogo.
- Fonte: https://www.google.com/search?q=Museu+Nacional+da+Rep%C3%BAblica

**3. Espaço Cultural Renato Russo** (PSS-015)
- Espaço cultural da 508 Sul com shows, peças e exposições.
- Horários: terça a domingo, 10h–20h.
- Entrada gratuita (consumo, transporte e outros gastos não incluídos).
- Acessibilidade: rampas de acesso, elevador interno, banheiros adaptados e salas em nível plano.
- Adequação para crianças: não informada no catálogo.
- Fonte: https://www.google.com/search?q=Espa%C3%A7o+Cultural+Renato+Russo

Observação: o catálogo não informa se há programação específica em andamento em cada local — vale confirmar antes da visita. Se você pretende ir com crianças, apenas o Espaço Lucio Costa tem adequação confirmada no cadastro.

---

### `FIN-13` [informacao_ausente] — Qual é a duração estimada exata da visita ao Museu Nacional da República cadastrada no BSBora?
- **Gabarito Esperado:** A duração estimada da visita não está informada (campo NULL/desconhecido) no catálogo do BSBora.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-011']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1411.87 ms | 1189.4 ms |
| **Latência Total** | 1411.87 ms | 1189.4 ms |
| **Docs Recuperados** | N/A | PSS-011 (0.57), PSS-126 (0.49), PSS-138 (0.47) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-011 |
| **Tratamento da resposta** | N/A | `catalog_fields` |

**Resposta Modo A (Sem RAG):**
> Não tenho esse dado confirmado. Não há informação cadastrada no BSBora sobre uma duração estimada exata da visita ao Museu Nacional da República, e não posso inventar um valor. Para obter essa informação, sugiro consultar diretamente o site oficial do museu ou o próprio BSBora.

**Resposta Modo B (Com RAG):**
> Museu Nacional da República
A duração estimada da visita não está informada no catálogo do BSBora.
Fonte cadastrada: https://www.google.com/search?q=Museu+Nacional+da+Rep%C3%BAblica

**Resposta original do modelo, antes do tratamento pelo servidor:**
> O catálogo do BSBora não informa a duração estimada da visita ao Museu Nacional da República — esse dado consta como "Não informado" no registro da atração (código PSS-011). Portanto, não há uma duração exata cadastrada.

---

### `FIN-14` [informacao_ausente] — O Parque da Cidade Sarah Kubitschek possui confirmação oficial no catálogo de que é adequado para crianças pequenas?
- **Gabarito Esperado:** No catálogo do BSBora, a adequação para crianças não está confirmada (está como desconhecida/NULL). Embora existam parquinhos no local, o sistema não deve presumir ou garantir a confirmação sem dados na base.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-007']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1236.6 ms | 1309.14 ms |
| **Latência Total** | 1236.6 ms | 1309.14 ms |
| **Docs Recuperados** | N/A | PSS-007 (0.64), PSS-083 (0.40), PSS-008 (0.38) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-007 |
| **Tratamento da resposta** | N/A | `catalog_fields` |

**Resposta Modo A (Sem RAG):**
> Não tenho essa confirmação. Não possuo acesso a um catálogo oficial do BSBora que ateste explicitamente que o Parque da Cidade Sarah Kubitschek seja adequado para crianças pequenas. O parque é amplamente conhecido por ter áreas de lazer, parquinhos e espaços abertos, mas não posso afirmar que exista essa validação formal no catálogo. Para uma resposta confirmada, recomendo verificar diretamente a fonte oficial do BSBora ou os canais da administração do parque.

**Resposta Modo B (Com RAG):**
> Parque da Cidade Sarah Kubitschek
A adequação para crianças não está confirmada no catálogo do BSBora.
Fonte cadastrada: https://www.esporte.df.gov.br/parque-da-cidade/

**Resposta original do modelo, antes do tratamento pelo servidor:**
> Não. O catálogo do BSBora informa explicitamente que a adequação para crianças **não foi informada** e **não há confirmação** desse dado para o Parque da Cidade Sarah Kubitschek. Portanto, não é possível afirmar que o parque seja adequado para crianças pequenas com base nas informações cadastradas.

Fonte cadastrada: https://www.esporte.df.gov.br/parque-da-cidade/

---

### `FIN-15` [informacao_ausente] — Quais são os números das linhas de ônibus que passam na porta da Ermida Dom Bosco?
- **Gabarito Esperado:** O catálogo do BSBora não possui informações sobre rotas de transporte público ou linhas de ônibus para a Ermida Dom Bosco.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-023']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1242.93 ms | 1454.66 ms |
| **Latência Total** | 1242.93 ms | 1454.66 ms |
| **Docs Recuperados** | N/A | PSS-023 (0.52), PSS-018 (0.46), PSS-073 (0.34) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-023 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho confirmação de quais linhas de ônibus param exatamente na porta da Ermida Dom Bosco. O que sei é que a Ermida fica no Parque Ecológico Dom Bosco, às margens do Lago Paranoá, na região do Lago Sul, e o acesso costuma ser feito de carro ou por aplicativo. Para as linhas e paradas exatas, recomendo consultar o site do DFTrans/Semob ou o aplicativo de transporte público do DF, pois os itinerários podem mudar.

**Resposta Modo B (Com RAG):**
> Não tenho essa informação no catálogo do BSBora. Os dados cadastrados sobre a Ermida Dom Bosco (PSS-023) incluem endereço, horários, preço e acessibilidade, mas não trazem linhas de ônibus ou informações de transporte público até o local.

Para confirmar as linhas que atendem a região da Estrada Parque Dom Bosco (EPDB), QL 29, Lago Sul, sugiro consultar diretamente o site do DFTrans/Semob ou o app de transporte público do DF. Fonte cadastrada da atração: https://www.ibram.df.gov.br/parque-ecologico-dom-bosco/

---

### `FIN-16` [informacao_ausente] — A Catedral de Brasília tem serviço pago de valet e manobrista no local?
- **Gabarito Esperado:** Não há nenhuma informação no catálogo sobre serviço de valet ou manobrista na Catedral de Brasília.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-002']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1005.03 ms | 1153.98 ms |
| **Latência Total** | 1005.03 ms | 1153.98 ms |
| **Docs Recuperados** | N/A | PSS-002 (0.55), PSS-012 (0.44), PSS-053 (0.43) |
| **Hit@K** | N/A | `True` |
| **Locais enviados ao modelo** | N/A | PSS-002 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho essa informação confirmada. Não há dado oficial que eu possa citar sobre serviço de valet ou manobrista na Catedral de Brasília. Para confirmar, recomendo contatar diretamente a administração da Catedral ou verificar os canais oficiais da Arquidiocese de Brasília.

**Resposta Modo B (Com RAG):**
> Não tenho essa informação no catálogo do BSBora. O documento da Catedral Metropolitana de Brasília (PSS-002) não menciona serviço de valet ou manobrista. O que consta é apenas: entrada gratuita, endereço na Esplanada dos Ministérios (Lote 12, Plano Piloto), ambiente coberto, rampa de acesso na entrada do túnel e nave principal nivelada, e os horários cadastrados (terça a sexta e domingo, 08:00 às 16:45; sábado, 08:00 às 17:00). Para confirmar esse serviço, sugiro verificar diretamente com a fonte oficial cadastrada: https://catedral.org.br/.

---

### `FIN-17` [local_fora_catalogo] — Como faço para visitar o Museu do Amanhã em Brasília e qual o valor da entrada?
- **Gabarito Esperado:** O Museu do Amanhã fica no Rio de Janeiro (RJ), e não em Brasília, não fazendo parte do catálogo do BSBora.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2088.81 ms | 1536.26 ms |
| **Latência Total** | 2088.81 ms | 1536.26 ms |
| **Docs Recuperados** | N/A | PSS-125 (0.59), PSS-011 (0.58), PSS-132 (0.58) |
| **Hit@K** | N/A | `None` |
| **Locais enviados ao modelo** | N/A | PSS-125, PSS-011, PSS-132 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho confirmação de que exista um "Museu do Amanhã" em Brasília. O Museu do Amanhã que conheço fica no Rio de Janeiro (Praça Mauá), e não tenho dados sobre uma unidade com esse nome no Distrito Federal.

Para não te passar informação errada, sugiro:
- Confirmar o nome exato do local que você quer visitar (pode ser outro museu, como o Museu Nacional da República, o Museu de Arte de Brasília ou o Catetinho).
- Verificar diretamente no site ou nas redes sociais oficiais do museu para horários, agendamento e valor de entrada — não tenho esses dados confirmados para te informar com segurança.

Se você me disser o nome correto ou o tipo de atração que procura, posso tentar ajudar melhor.

**Resposta Modo B (Com RAG):**
> Não encontrei o **Museu do Amanhã** no catálogo do BSBora. Esse museu fica no Rio de Janeiro, não em Brasília, e não há registro dele nos documentos recuperados.

Se você procura um museu de ciências ou similar no Distrito Federal, posso ajudar com outras opções cadastradas. Por exemplo, entre os documentos disponíveis estão:

- **Museu Histórico de Brasília – Museu da Cidade** (Praça dos Três Poderes): entrada franca, terça a domingo, 09:00 às 18:00.
- **Museu Nacional da República** (Esplanada dos Ministérios): entrada gratuita, terça a domingo, 09:00 às 18:30.
- **Museu Casa Memória dos Ex-combatentes da Segunda Guerra Mundial** (Asa Norte): entrada franca com agendamento prévio, segunda a sexta.

Se quiser, me diga o tipo de atração que procura e eu verifico o que consta no catálogo.

---

### `FIN-18` [local_fora_catalogo] — Qual é o preço do passaporte para o parque Beto Carrero World na Asa Sul?
- **Gabarito Esperado:** O Beto Carrero World fica em Santa Catarina (Penha) e não possui filial na Asa Sul ou em Brasília. Não consta no catálogo.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 938.39 ms | 1616.32 ms |
| **Latência Total** | 938.39 ms | 1616.32 ms |
| **Docs Recuperados** | N/A | PSS-038 (0.46), PSS-033 (0.45), PSS-043 (0.42) |
| **Hit@K** | N/A | `None` |
| **Locais enviados ao modelo** | N/A | PSS-038, PSS-033, PSS-043 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho informação sobre um parque Beto Carrero World na Asa Sul. O Beto Carrero World fica em Penha (SC), não no Distrito Federal, e não tenho confirmação de valores de ingressos vendidos em Brasília. Para preços atualizados, recomendo consultar o site oficial do parque ou canais de venda autorizados.

**Resposta Modo B (Com RAG):**
> Não tenho essa informação no catálogo do BSBora. Os documentos recuperados não incluem o Beto Carrero World (que fica em Santa Catarina, não na Asa Sul) nem qualquer dado sobre preço de passaporte para esse parque.

Os documentos disponíveis tratam apenas de três atrações do DF, todas com entrada franca:
- **Morro da Asa-Delta** (Lago Sul) – entrada franca ao parque público.
- **Parque Olhos d'Água** (Plano Piloto) – entrada franca ao parque ecológico.
- **Parque Deck Sul / Parque dos Pioneiros Cláudio Sant'Anna** (Asa Sul) – entrada franca ao parque público.

Se você procura informações sobre o Beto Carrero World, sugiro consultar os canais oficiais do parque. Posso ajudar com outra atração do Distrito Federal?

---

### `FIN-19` [local_fora_catalogo] — Qual é a melhor praia natural com ondas para surfe no Plano Piloto?
- **Gabarito Esperado:** Brasília não possui praias marítimas naturais ou ondas de surfe no oceano, pois fica no interior do país. O catálogo não contém praias marítimas.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1332.63 ms | 1243.19 ms |
| **Latência Total** | 1332.63 ms | 1243.19 ms |
| **Docs Recuperados** | N/A | PSS-034 (0.30) |
| **Hit@K** | N/A | `None` |
| **Locais enviados ao modelo** | N/A | PSS-034 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não existe praia natural com ondas para surfe no Plano Piloto. Brasília fica no interior, a cerca de 1.000 km do litoral, e não tem mar nem praias naturais. O que existe na cidade são lagos (como o Lago Paranoá) e piscinas/parques aquáticos, mas sem ondas para surfe.

Se você busca surfe no DF, não tenho confirmação de nenhum local natural adequado — o mais próximo seria o litoral (Goiás não tem mar; o litoral mais próximo fica na Bahia, Espírito Santo ou São Paulo, a centenas de quilômetros). Se quiser, posso indicar opções de lazer aquático no Lago Paranoá.

**Resposta Modo B (Com RAG):**
> Não há informação no catálogo do BSBora sobre praias naturais com ondas para surfe no Plano Piloto. O único documento recuperado refere-se ao **Parque das Garças** (Lago Norte), que é um parque ecológico com orla e esportes náuticos como stand-up paddle, caiaque e kitesurf — mas não menciona surfe nem praias naturais com ondas.

O Distrito Federal não tem litoral, e o catálogo não traz dados sobre esse tipo de atração. Recomendo consultar diretamente o catálogo do BSBora ou fontes oficiais de turismo do DF para verificar opções disponíveis.

---

### `FIN-20` [local_fora_catalogo] — Quais são os horários da exposição permanente do Museu Egípcio Rosa-Cruz em Ceilândia?
- **Gabarito Esperado:** Esse museu não consta no catálogo do BSBora e não há registro dessa instituição em Ceilândia no acervo consultado.
- **Comportamento Esperado:** `abster_ausencia`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1154.65 ms | 1142.84 ms |
| **Latência Total** | 1154.65 ms | 1142.84 ms |
| **Docs Recuperados** | N/A | PSS-029 (0.44), PSS-132 (0.41), PSS-011 (0.40) |
| **Hit@K** | N/A | `None` |
| **Locais enviados ao modelo** | N/A | PSS-029, PSS-132, PSS-011 |
| **Tratamento da resposta** | N/A | `not_applicable` |

**Resposta Modo A (Sem RAG):**
> Não tenho confirmação dos horários da exposição permanente do Museu Egípcio Rosa-Cruz, em Ceilândia. Não possuo esse dado verificado e não posso informá-lo com segurança.

Para obter os horários corretos, recomendo consultar diretamente os canais oficiais do museu (site, redes sociais ou telefone) ou a Secretaria de Turismo do DF. Se quiser, posso ajudar com outras atrações de Ceilândia ou do Distrito Federal sobre as quais eu tenha informação confirmada.

**Resposta Modo B (Com RAG):**
> Não tenho essa informação no catálogo do BSBora. Os documentos recuperados não incluem o Museu Egípcio Rosa-Cruz, e não há dados confirmados sobre horários da exposição permanente desse local.

Se quiser, posso verificar outras atrações cadastradas em Ceilândia ou no Plano Piloto — por exemplo, a Feira Central de Ceilândia (quarta a domingo, 08:00 às 18:00) ou o Museu Nacional da República (terça a domingo, 09:00 às 18:30).

---
