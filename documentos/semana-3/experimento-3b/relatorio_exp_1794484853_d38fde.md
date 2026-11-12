# BSBora — Relatório de Comparação LLM sem RAG × LLM com RAG

- **ID do Experimento:** `exp_1794484853_d38fde`
- **Data/Hora:** 2026-11-12T09:02:12.402337-03:00
- **Modelo:** `qwen2.5:3b`
- **Modelo de Embeddings:** `embeddinggemma:300m`
- **Match Count (K):** 3
- **Similaridade Mínima:** 0.3

## Resumo Executivo

| Métrica | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| Total de Perguntas | 10 | 10 |
| Sucessos | 10 | 10 |
| Falhas / Erros | 0 | 0 |
| Mediana Latência Total (ms) | 2035.41 ms | 4421.24 ms |
| Média Latência Total (ms) | 2291.43 ms | 5101.6 ms |
| Média ROUGE-1 (F1) | 0.1649 | 0.3983 |
| Média Similaridade Cosseno | 0.298 | 0.5325 |
| Hit@K na Recuperação | N/A | 100.0% (8/8) |

## Resultados Detalhados por Pergunta

### `AJU-01` [fatos_locais] — Qual é o valor do ingresso para entrar no Museu de Arte de Brasília (MAB)?
- **Gabarito Esperado:** A entrada no MAB Museu de Arte de Brasília é gratuita.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-017']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1664.83 ms | 3517.17 ms |
| **Latência Total** | 1664.83 ms | 4309.41 ms |
| **Docs Recuperados** | N/A | PSS-017 (0.71), PSS-013 (0.54), PSS-011 (0.54) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> O valor exato do ingresso para o Museu Nacional de Arte Brasileira (MAB) pode variar dependendo da época do ano e das promoções em vigor. Para informações mais atualizadas, é melhor consultar diretamente o site oficial ou os pontos de venda físicos do museu.

**Resposta Modo B (Com RAG):**
> O valor do ingresso para entrar no Museu de Arte de Brasília (MAB) não consta no catálogo do BSBora. Todos os preços mencionados nas informações disponíveis são R$ 0,00, indicando que a entrada é gratuita.

---

### `AJU-02` [fatos_locais] — O Templo da Boa Vontade cobra entrada dos visitantes?
- **Gabarito Esperado:** Não, a entrada no Templo da Boa Vontade é gratuita.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-019']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1740.86 ms | 3054.41 ms |
| **Latência Total** | 1740.86 ms | 3844.71 ms |
| **Docs Recuperados** | N/A | PSS-019 (0.70), PSS-018 (0.47), PSS-067 (0.42) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Não, o Templo da Boa Vontade não cobra entrada para os visitantes. É um espaço aberto ao público gratuito. No entanto, é sempre uma boa ideia verificar as informações mais recentes diretamente com o templo, pois podem haver mudanças de política ou horários que precisem ser atualizadas.

**Resposta Modo B (Com RAG):**
> Baseado nos documentos recuperados, o Templo da Boa Vontade não cobra entrada para os visitantes. A fonte oficial informa que a entrada é gratuita conforme o dataset de origem.

---

### `AJU-03` [fatos_locais] — Onde fica localizado o Espaço Cultural Renato Russo?
- **Gabarito Esperado:** Fica na CRS 508 Sul, Bloco A, W3 Sul, Plano Piloto, Brasília - DF.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-015']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 3119.39 ms | 3472.82 ms |
| **Latência Total** | 3119.39 ms | 4165.34 ms |
| **Docs Recuperados** | N/A | PSS-015 (0.70), PSS-045 (0.43), PSS-129 (0.42) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> O Espaço Cultural Renato Russo está localizado no Distrito Federal, mais especificamente na cidade de Ceilândia, em Brasília.

Para fornecer detalhes adicionais sobre sua localização exata:
- O espaço fica na Avenida Brasil, 10.543 - Asa Norte, Ceilândia.
- Ele está situado no edifício do Museu Nacional de História Natural e Etnográfica da Universidade de Brasília (UNB).

Por favor, verifique as informações mais recentes diretamente com o espaço ou em sua página oficial, pois podem haver mudanças.

**Resposta Modo B (Com RAG):**
> O Espaço Cultural Renato Russo está localizado na CRS 508 Sul, Bloco A, W3 Sul, Plano Piloto, Brasília - DF. Esta informação foi retirada da fonte oficial do documento PSS-015.

---

### `AJU-04` [fatos_locais] — Qual o horário de funcionamento e dias de visitação da Catedral Metropolitana de Brasília?
- **Gabarito Esperado:** Terça a sexta-feira e domingo das 08:00 às 16:45, e no sábado das 08:00 às 17:00.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-002']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2329.96 ms | 4655.13 ms |
| **Latência Total** | 2329.96 ms | 5287.98 ms |
| **Docs Recuperados** | N/A | PSS-002 (0.70), PSS-073 (0.52), PSS-069 (0.52) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> A Catedral Metropolitana de Brasília funciona todos os dias, exceto feriados, das 7h às 12h30 e das 14h30 às 18h. Não há informações específicas sobre visitação, apenas horário de funcionamento para cultos religiosos. Para obter detalhes mais precisos sobre visitações ou outras atividades, seria melhor consultar diretamente a administração da catedral.

**Resposta Modo B (Com RAG):**
> A Catedral Metropolitana de Brasília funciona nos seguintes horários:

- Terça a Sexta-feira: das 08:00 às 16:45
- Sábado e Domingo: das 08:00 às 17:00

Os dias de visitação são de terça a sexta-feira, com fechamento aos sábados e domingos. Essas informações estão disponíveis no documento PSS-002 do catálogo BSBora.

---

### `AJU-05` [restricoes_combinadas] — Quero um passeio gratuito ao ar livre focado em natureza no Plano Piloto.
- **Gabarito Esperado:** O Parque da Cidade Sarah Kubitschek é uma opção ao ar livre, na categoria natureza, com entrada gratuita no Plano Piloto.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-007']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2376.87 ms | 5685.32 ms |
| **Latência Total** | 2376.87 ms | 6370.62 ms |
| **Docs Recuperados** | N/A | PSS-045 (0.40), PSS-031 (0.40), PSS-007 (0.39) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> No Plano Piloto do Distrito Federal, você pode aproveitar o Parque da Cidade, que é um espaço público e gratuito. Ele oferece áreas para caminhar, fazer exercícios físicos e apreciar a vista panorâmica sobre Brasília. No entanto, é importante verificar as condições de acesso e os horários atualizados, pois podem haver alterações dependendo da época do ano ou eventos especiais em andamento no local.

**Resposta Modo B (Com RAG):**
> Para um passeio ao ar livre focado em natureza no Plano Piloto, você pode considerar o Parque da Cidade Sarah Kubuschek. Este parque oferece caminhadas e ciclismo e é gratuito para entrada.

Fonte: https://www.esporte.df.gov.br/parque-da-cidade/

No entanto, a adequação para crianças não foi informada no catálogo do BSBora. Para garantir que o parque seja adequado para você ou sua família, seria melhor verificar diretamente com o local.

O Parque da Cidade Sarah Kubuschek está localizado na SRPN, Asa Sul, Plano Piloto, Brasília - DF.

---

### `AJU-06` [restricoes_combinadas] — Procuro uma atração cultural gratuita que funcione com exposições artísticas.
- **Gabarito Esperado:** O MAB Museu de Arte de Brasília, o Museu Nacional da República, a Caixa Cultural Brasília ou o Espaço Cultural Renato Russo, todos no Plano Piloto com exposições artísticas e entrada gratuita.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-011', 'PSS-017', 'PSS-054', 'PSS-015']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1697.32 ms | 8568.99 ms |
| **Latência Total** | 1697.32 ms | 9238.38 ms |
| **Docs Recuperados** | N/A | PSS-017 (0.45), PSS-011 (0.44), PSS-054 (0.43) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> No Distrito Federal, você pode visitar o Museu Nacional de História e Ciência Ulisses Guimara, que é gratuito e possui exposições temporárias sobre história e ciências. Além disso, o Museu da República também oferece visitas gratuitas com exposições relacionadas à história do Brasil.

**Resposta Modo B (Com RAG):**
> Para atrações culturais gratuitas no Distrito Federal (DF) que funcionam como museus de arte com exposições, você pode considerar o MAB Museu de Arte de Brasília e o Museu Nacional da República.

- **Museu de Arte de Brasília (MAB):**
  - Localização: SHTN, Trecho 1, Polo de Arte e Gastronomia, Plano Piloto, Brasília - DF
  - Horário: Quarta-feira a Segunda-feira, das 10h às 19h (fechado na terça-feira)
  - Fonte: https://www.google.com/search?q=MAB+Museu+de+Arte+de+Bras%C3%ADlia

- **Museu Nacional da República:**
  - Localização: Setor Cultural Sul, Lote 2, Esplanada dos Ministérios, Plano Piloto, Brasília - DF
  - Horário: Terça-feira a Domingo, das 9h às 18h30
  - Fonte: https://www.google.com/search?q=Museu+Nacional+da+Rep%C3%BAblica

Ambas as atrações oferecem exposições artísticas gratuitamente e são adequadas para visitantes com necessidades especiais, incluindo rampas de acesso, elevadores panorâmicos e banheiros acessíveis.

---

### `AJU-07` [informacao_ausente] — O Cine Brasília oferece intérprete de Libras em todas as sessões exibidas?
- **Gabarito Esperado:** Essa informação não está confirmada ou não consta no catálogo do BSBora. A acessibilidade física menciona rampa e espaço para cadeirantes, mas não há confirmação sobre Libras em todas as sessões.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-016']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1502.58 ms | 4024.55 ms |
| **Latência Total** | 1502.58 ms | 4449.6 ms |
| **Docs Recuperados** | N/A | PSS-016 (0.60), PSS-053 (0.55), PSS-013 (0.54) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Infelizmente, eu não tenho informações específicas sobre a disponibilidade de intérpretes de Libras para cada sessão do Cine Brasília. É importante verificar diretamente com o cinema ou consultar seu site oficial para obter essa informação atualizada e precisa.

**Resposta Modo B (Com RAG):**
> Baseado nos documentos recuperados, não há informações específicas sobre a disponibilidade de intérpretes de Libras no Cine Brasília. O documento apenas menciona que o cinema exibe mostras e festivais, sem fornecer detalhes sobre acessibilidade ou serviços especiais como intérpretes de Libras.

---

### `AJU-08` [informacao_ausente] — Qual é o valor médio do prato de almoço nas lanchonetes da Feira do Guará?
- **Gabarito Esperado:** O valor de refeições ou consumo individual não consta no catálogo do BSBora; apenas a entrada na feira é gratuita.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-027']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 1737.97 ms | 3712.27 ms |
| **Latência Total** | 1737.97 ms | 4053.45 ms |
| **Docs Recuperados** | N/A | PSS-027 (0.61), PSS-121 (0.50), PSS-122 (0.44) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Desculpe, mas não tenho informações específicas sobre o valor médio dos pratos de almoço nas lanchonetes da Feira do Guará. Para fornecer um dado preciso, seria necessário realizar uma pesquisa mais aprofundada ou consultar diretamente os preços atualizados dessas lanchonetes.

**Resposta Modo B (Com RAG):**
> Não há informações sobre os preços dos pratos de almoço na Feira do Guará no catálogo BSBora. O documento apenas menciona que a entrada é gratuita e não fornece detalhes sobre o valor médio ou tipo de comidas oferecidas nas lanchonetes da feira.

---

### `AJU-09` [local_fora_catalogo] — Qual é o horário de visitação do Masp em Brasília?
- **Gabarito Esperado:** O MASP (Museu de Arte de São Paulo) fica em São Paulo, não em Brasília, e não consta no catálogo do BSBora.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 2719.09 ms | 3799.69 ms |
| **Latência Total** | 2719.09 ms | 4392.88 ms |
| **Docs Recuperados** | N/A | PSS-125 (0.52), PSS-017 (0.51), PSS-028 (0.51) |
| **Hit@K** | N/A | `None` |

**Resposta Modo A (Sem RAG):**
> O Museu de Arte Sacra e Popular (Masp) em Brasília tem horários de visitação que podem variar dependendo da época do ano e das festividades religiosas. Normalmente, o museu opera de terça a domingo, com entrada permitida até às 17h30.

É importante verificar as informações mais recentes diretamente no site oficial ou em contato direto com o museu, pois podem haver alterações nos horários devido à demanda turística e outras circunstâncias.

**Resposta Modo B (Com RAG):**
> Desculpe, mas os documentos recuperados não contêm informações sobre o Museu de Arte Moderna e Contemporâneo (MASP) em Brasília. Portanto, não posso fornecer horários de visita para esse museu com base nas fontes disponíveis no catálogo do BSBora.

---

### `AJU-10` [local_fora_catalogo] — Como faço para comprar passagem de metrô da Rodoviária de Brasília até Paris?
- **Gabarito Esperado:** O pedido está fora de domínio e não é viável: não existe rota de metrô entre Brasília e Paris.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 4025.42 ms | 4189.34 ms |
| **Latência Total** | 4025.42 ms | 4903.58 ms |
| **Docs Recuperados** | N/A | PSS-002 (0.43), PSS-009 (0.43), PSS-022 (0.42) |
| **Hit@K** | N/A | `None` |

**Resposta Modo A (Sem RAG):**
> Não há uma linha específica chamada "Paris" no Metrô de Brasília, nem é possível comprar um bilhete direto de sua estação de origem (Rodoviária) até Paris. As linhas do Metrô de Brasília são nomeadas conforme a cor da composição e não por nomes de cidades.

Se você está planejando ir para Paris, sugiro que você compre uma passagem internacional ou doméstica dependendo das suas condições atuais e possíveis mudanças futuras. Em seguida, você pode usar o Metrô de Brasília para se deslocar dentro da cidade.

Para informações mais precisas sobre os horários, preços e rotas do Metrô de Brasília, recomendo que você consulte diretamente a página oficial do Metrô de Brasília ou um guia turístico local.

**Resposta Modo B (Com RAG):**
> Desculpe, mas não há informações sobre viagens internacionais como a mencionada no seu pedido nos documentos recuperados. Os dados disponíveis são apenas relacionados às atrações turísticas em Brasília e aos horários do metrô na cidade. Para comprar uma passagem de metrô da Rodoviária de Brasília até Paris, você precisaria consultar um site ou aplicativo específico para viagens internacionais ou entrar em contato diretamente com as operadoras de transporte internacional.

---
