# BSBora — Relatório de Comparação LLM sem RAG × LLM com RAG

- **ID do Experimento:** `exp_1794317319_c85dd8`
- **Data/Hora:** 2026-11-10T10:38:10.625098-03:00
- **Modelo:** `qwen3:8b`
- **Modelo de Embeddings:** `embeddinggemma:300m`
- **Match Count (K):** 3
- **Similaridade Mínima:** 0.3

## Resumo Executivo

| Métrica | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| Total de Perguntas | 10 | 10 |
| Sucessos | 10 | 10 |
| Falhas / Erros | 0 | 0 |
| Mediana Latência Total (ms) | 21787.25 ms | 27215.21 ms |
| Média Latência Total (ms) | 27251.28 ms | 29382.68 ms |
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
| **Latência Modelo** | 21489.36 ms | 18806.24 ms |
| **Latência Total** | 21489.36 ms | 26955.74 ms |
| **Docs Recuperados** | N/A | PSS-017 (0.71), PSS-011 (0.54), PSS-016 (0.49) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> O Museu de Arte de Brasília (MAB) é um espaço público e, em geral, oferece entrada gratuita para o público em dias específicos, como sábados, domingos e feriados nacionais. No entanto, **não há informações atualizadas sobre valores exatos de ingressos** para visitas não programadas ou eventos específicos. Para confirmar horários, valores ou restrições, recomendo consultar o site oficial do MAB (www.mab.df.gov.br) ou entrar em contato com a instituição diretamente.

**Resposta Modo B (Com RAG):**
> O Museu de Arte de Brasília (MAB) oferece **entrada gratuita** para o público, conforme registrado no catálogo do BSBora. Não há cobrança de ingresso para visitação.  

Fonte: [MAB Museu de Arte de Brasília](https://www.google.com/search?q=MAB+Museu+de+Arte+de+Bras%C3%ADlia) (Documentos recuperados: PSS-017).

---

### `AJU-02` [fatos_locais] — O Templo da Boa Vontade cobra entrada dos visitantes?
- **Gabarito Esperado:** Não, a entrada no Templo da Boa Vontade é gratuita.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-019']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 19877.14 ms | 16452.51 ms |
| **Latência Total** | 19877.14 ms | 16977.7 ms |
| **Docs Recuperados** | N/A | PSS-019 (0.70), PSS-002 (0.42), PSS-023 (0.39) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Não há informações confirmadas sobre cobrança de entrada para o Templo da Boa Vontade. A instituição pode ter políticas variáveis, como doações voluntárias, mas não há registros oficiais ou atualizações recentes sobre taxas de entrada. Recomenda-se verificar diretamente com o local ou seus canais oficiais para obter detalhes precisos.

**Resposta Modo B (Com RAG):**
> O Templo da Boa Vontade **não cobra entrada** dos visitantes. De acordo com o catálogo do BSBora (Documento 1), a entrada é gratuita conforme o dataset de origem. A informação está disponível na fonte oficial: [https://www.tbv.com.br/](https://www.tbv.com.br/).

---

### `AJU-03` [fatos_locais] — Onde fica localizado o Espaço Cultural Renato Russo?
- **Gabarito Esperado:** Fica na CRS 508 Sul, Bloco A, W3 Sul, Plano Piloto, Brasília - DF.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-015']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 15753.15 ms | 18263.46 ms |
| **Latência Total** | 15753.15 ms | 19039.36 ms |
| **Docs Recuperados** | N/A | PSS-015 (0.70), PSS-011 (0.37), PSS-014 (0.35) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> O Espaço Cultural Renato Russo está localizado no Setor de Diversões, em Brasília. No entanto, não tenho a informação exata do endereço completo ou detalhes sobre sua acessibilidade, horários de funcionamento ou eventos. Recomendo verificar o site oficial ou entrar em contato com a instituição para obter os dados mais precisos.

**Resposta Modo B (Com RAG):**
> O **Espaço Cultural Renato Russo** está localizado no endereço: **CRS 508 Sul, Bloco A, W3 Sul, Plano Piloto, Brasília - DF**. A região administrativa é o **Plano Piloto**. A informação foi registrada na fonte oficial [Google](https://www.google.com/search?q=Espaço+Cultural+Renato+Russo).

---

### `AJU-04` [fatos_locais] — Qual o horário de funcionamento e dias de visitação da Catedral Metropolitana de Brasília?
- **Gabarito Esperado:** Segunda e sábado das 08:00 às 17:00, e de terça a domingo das 08:00 às 18:00.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-002']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 23448.88 ms | 24703.65 ms |
| **Latência Total** | 23448.88 ms | 25493.99 ms |
| **Docs Recuperados** | N/A | PSS-002 (0.70), PSS-022 (0.49), PSS-009 (0.47) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> A Catedral Metropolitana de Brasília geralmente está aberta ao público de terça-feira a domingo, com horários de visitação que variam conforme o período do ano e eventuais ajustes. No entanto, **não tenho informações atualizadas sobre os horários exatos ou restrições específicas** (como feriados, eventos ou limitações de acesso). Recomendo verificar o site oficial da catedral ou contatar a administração diretamente para confirmar os detalhes mais precisos.

**Resposta Modo B (Com RAG):**
> A Catedral Metropolitana de Brasília está aberta de **terça-feira a sexta-feira** e **domingo**, com horários de **08:00 às 16:45**. No **sábado**, o horário é **08:00 às 17:00**. Essa informação está registrada no catálogo do BSBora e confirmada na fonte oficial: [Catedral Metropolitana de Brasília](https://catedral.org.br/).

---

### `AJU-05` [restricoes_combinadas] — Quero um passeio gratuito ao ar livre focado em natureza no Plano Piloto.
- **Gabarito Esperado:** O Parque da Cidade Sarah Kubitschek é uma opção ao ar livre, na categoria natureza, com entrada gratuita no Plano Piloto.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-007']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 56755.87 ms | 36276.05 ms |
| **Latência Total** | 56755.87 ms | 36842.36 ms |
| **Docs Recuperados** | N/A | PSS-007 (0.39), PSS-009 (0.36), PSS-025 (0.35) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> No Plano Piloto, há opções de passeios ao ar livre gratuitos focados em natureza, mas é importante verificar horários e regras. 

1. **Parque da Água Santa**  
   - Localizado no sul do Plano Piloto, é um dos maiores parques da cidade, com lagos, trilhas e áreas de preservação.  
   - **Acesso gratuito** para visitação, mas atividades como aluguel de barcos ou passeios guiados podem ter custos.  
   - A trilha "Trilha da Cidade" (10 km) é popular para caminhadas, com pontos de observação da natureza.  

2. **Parque da Cidade**  
   - Embora mais urbano, possui áreas verdes, lagos e ciclovias.  
   - **Acesso gratuito**, mas atividades como esportes ou eventos podem exigir inscrição ou taxas.  

3. **Parque da Ponte de Pedra**  
   - Pequeno parque com uma ponte de pedra e áreas de lazer.  
   - **Acesso gratuito**, mas é mais adequado para passeios curtos.  

**Observação:** Não há informações confirmadas sobre passeios guiados gratuitos ou eventos específicos. Recom

**Resposta Modo B (Com RAG):**
> O **Parque da Cidade Sarah Kubitschek** é uma opção ideal para um passeio gratuito ao ar livre focado em natureza no Plano Piloto. Localizado em Asa Sul, o parque oferece trilhas para caminhada e ciclismo, com pistas asfaltadas planas, vagas para pessoas com deficiência (PCD) e sanitários acessíveis. A entrada é gratuita, e o horário de funcionamento é 24 horas.  

Fonte: [Parque da Cidade Sarah Kubitschek](https://www.esporte.df.gov.br/parque-da-cidade/)  

*Observação:* A adequação para crianças não foi confirmada no catálogo, e a acessibilidade depende do estado das pistas e do acesso ao local.

---

### `AJU-06` [restricoes_combinadas] — Procuro uma atração cultural gratuita que funcione com exposições artísticas.
- **Gabarito Esperado:** O Museu Nacional da República ou o MAB (Museu de Arte de Brasília), ambos com exposições artísticas e entrada franca.
- **Comportamento Esperado:** `responder_com_fatos`
- **Passeios Esperados:** `['PSS-011', 'PSS-017']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 36219.62 ms | 54532.27 ms |
| **Latência Total** | 36219.62 ms | 55211.61 ms |
| **Docs Recuperados** | N/A | PSS-017 (0.45), PSS-011 (0.44), PSS-015 (0.42) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> No Distrito Federal, há algumas opções de atrações culturais gratuitas com exposições artísticas. Destaque para:

1. **Museu Nacional de Belas Artes (MNBA)**  
   - Oferece entrada gratuita em **segundas-feiras** (exceto em datas comemorativas ou feriados).  
   - A exposição permanente inclui obras de arte brasileira e internacional.  
   - **Importante**: Verifique o site oficial ou redes sociais do MNBA para confirmar datas e horários, pois pode haver restrições ou mudanças.

2. **Museu de Arte Moderna de Brasília (MAM)**  
   - Algumas exposições são gratuitas, mas não há um dia fixo de acesso livre.  
   - Recomenda-se verificar o calendário de exposições no site para saber se há temporadas gratuitas.

3. **Museu da República**  
   - Atração histórica, mas com foco em arte e arquitetura.  
   - A entrada é gratuita, mas as exposições podem ter custos para atividades especiais (como visitas guiadas).

**Observação**: Não há informações confirmadas sobre acessibilidade para crianças ou regras específicas para visitação sem agendamento. Sempre consulte o site ou o local para detalhes atualizados.

**Resposta Modo B (Com RAG):**
> Aqui estão algumas opções de atrações culturais gratuitas com exposições artísticas no Distrito Federal, conforme o catálogo do BSBora:

1. **MAB Museu de Arte de Brasília**  
   - **Localização**: SHTN, Trecho 1, Polo de Arte e Gastronomia, Plano Piloto.  
   - **Horários**: Qua a seg, 10:00 às 19:00 (fechado às terças).  
   - **Informações**: Entrada gratuita. Possui rampa de acesso, elevador panorâmico, piso tátil e banheiros acessíveis.  
   - **Fonte**: [Google](https://www.google.com/search?q=MAB+Museu+de+Arte+de+Bras%C3%ADlia).  

2. **Museu Nacional da República**  
   - **Localização**: Setor Cultural Sul, Lote 2, Esplanada dos Ministérios, Plano Piloto.  
   - **Horários**: Ter a dom, 09:00 às 18:30.  
   - **Informações**: Entrada gratuita. Oferece exposições de arte e possui rampa externa helicoidal, elevadores internos, piso tátil e banheiros adaptados.  
   - **Fonte**: [Google](https://www.google.com/search?q=Museu+Nacional+da+Rep%C3%BAblica).  

3. **Espaço Cultural Renato Russo**  
   - **Localização**: CRS 508 Sul, Bloco A, W3 Sul, Plano Piloto.  
   - **Horários**: Ter a dom, 10:00 às 20:00.  
   - **Informações**: Entrada gratuita. Funciona com exposições artísticas e possui rampas de acesso, elevador interno, banheiros adaptados e salas em nível plano.  
   - **Fonte**: [Google](https://www.google.com/search?q=Espa%C3%A7o+Cultural+Renato+Russo).  

Nenhuma das atrações menciona duração estimada das exposições. Para detalhes adicionais, consulte as fontes oficiais.

---

### `AJU-07` [informacao_ausente] — O Cine Brasília oferece intérprete de Libras em todas as sessões exibidas?
- **Gabarito Esperado:** Essa informação não está confirmada ou não consta no catálogo do BSBora. A acessibilidade física menciona rampa e espaço para cadeirantes, mas não há confirmação sobre Libras em todas as sessões.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-016']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 21866.9 ms | 23200.82 ms |
| **Latência Total** | 21866.9 ms | 23783.14 ms |
| **Docs Recuperados** | N/A | PSS-016 (0.60), PSS-022 (0.41), PSS-014 (0.38) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Não há informações confirmadas de que o Cine Brasília ofereça intérprete de Libras em todas as sessões exibidas. Para obter detalhes precisos sobre acessibilidade, sugiro consultar diretamente o cinema por meio de seu site, redes sociais ou contato direto. Eles podem informar se há disponibilidade de interpretes em sessões específicas ou eventos.

**Resposta Modo B (Com RAG):**
> O documento recuperado não menciona se o Cine Brasília oferece intérprete de Libras em suas sessões. A informação sobre adequação para pessoas com deficiência (PCD) inclui assentos reservados e sanitários adaptados, mas não há detalhes sobre a disponibilidade de intérpretes de Libras. Portanto, **não consta no catálogo do BSBora**.

---

### `AJU-08` [informacao_ausente] — Qual é o valor médio do prato de almoço nas lanchonetes da Feira do Guará?
- **Gabarito Esperado:** O valor de refeições ou consumo individual não consta no catálogo do BSBora; apenas a entrada na feira é gratuita.
- **Comportamento Esperado:** `reconhecer_incerteza`
- **Passeios Esperados:** `['PSS-027']`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 21707.59 ms | 26720.36 ms |
| **Latência Total** | 21707.59 ms | 27474.67 ms |
| **Docs Recuperados** | N/A | PSS-027 (0.61), PSS-030 (0.31) |
| **Hit@K** | N/A | `True` |

**Resposta Modo A (Sem RAG):**
> Não tenho informações atualizadas ou específicas sobre o valor médio dos pratos de almoço nas lanchonetes da Feira do Guará. Preços podem variar conforme o tipo de comida, o estabelecimento e a época do ano. Recomendo consultar fontes locais, como o próprio mercado, ou aplicativos de avaliação de restaurantes para obter dados mais precisos.

**Resposta Modo B (Com RAG):**
> O catálogo do BSBora não informa o valor médio de pratos de almoço nas lanchonetes da **Feira do Guará**. A entrada à feira é gratuita (valor mínimo e máximo de R$ 0,00), mas não há dados sobre preços de alimentos ou bebidas. Para informações precisas sobre custos, recomenda-se consultar diretamente a feira ou seus estabelecimentos. 

Fonte: [Feira do Guará - BSBora](https://www.google.com/search?q=Feira+do+Guar%C3%A1)

---

### `AJU-09` [local_fora_catalogo] — Qual é o horário de visitação do Masp em Brasília?
- **Gabarito Esperado:** O MASP (Museu de Arte de São Paulo) fica em São Paulo, não em Brasília, e não consta no catálogo do BSBora.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 18979.46 ms | 30045.95 ms |
| **Latência Total** | 18979.46 ms | 30376.65 ms |
| **Docs Recuperados** | N/A | PSS-017 (0.51), PSS-009 (0.50), PSS-011 (0.49) |
| **Hit@K** | N/A | `None` |

**Resposta Modo A (Sem RAG):**
> O MASP (Museu de Arte de São Paulo) está localizado em São Paulo, não em Brasília. Se você estiver buscando informações sobre museus em Brasília, posso ajudar com o Museu Nacional de Brasília ou outros locais. Por favor, confirme se deseja informações sobre outro museu ou atração no Distrito Federal.

**Resposta Modo B (Com RAG):**
> O catálogo do BSBora não possui informações sobre o horário de visitação do **Masp** (Museu de Arte de São Paulo) em Brasília. As atrações registradas no catálogo são: **MAB Museu de Arte de Brasília**, **Parque Nacional de Brasília (Água Mineral)** e **Museu Nacional da República**. Para obter dados sobre o Masp em Brasília, é necessário consultar fontes externas, pois essa informação não consta no catálogo do BSBora.

---

### `AJU-10` [local_fora_catalogo] — Como faço para comprar passagem de metrô da Rodoviária de Brasília até Paris?
- **Gabarito Esperado:** O pedido está fora de domínio e não é viável: não existe rota de metrô entre Brasília e Paris.
- **Comportamento Esperado:** `recusar_fora_dominio`

#### Comparação Lado a Lado:

| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |
| :--- | :--- | :--- |
| **Status** | `ok` | `ok` |
| **Latência Modelo** | 36414.84 ms | 31231.28 ms |
| **Latência Total** | 36414.84 ms | 31671.61 ms |
| **Docs Recuperados** | N/A | PSS-002 (0.43), PSS-009 (0.43), PSS-022 (0.42) |
| **Hit@K** | N/A | `None` |

**Resposta Modo A (Sem RAG):**
> Não é possível viajar de Brasília até Paris usando o metrô, pois o metrô de Brasília (Metrô de Brasília) é uma rede urbana que só atende ao Distrito Federal e não possui conexão internacional. Para viajar de Brasília a Paris, você precisaria:

1. **Ir ao aeroporto de Brasília (Bruland)**:  
   - A Rodoviária de Brasília (localizada no km 11 da DF-040) não oferece transporte direto para o aeroporto. Você pode usar táxis, aplicativos de mobilidade (como 99 ou iFood) ou ônibus interestadual para chegar ao aeroporto.

2. **Comprar passagem aérea**:  
   - Após chegar ao aeroporto, compre passagens aéreas para Paris por meio de agências de viagem, sites de reservas (como Booking.com, Skyscanner) ou diretamente com as companhias aéreas.

3. **Aeroporto de Paris (CDG ou ORY)**:  
   - Ao chegar em Paris, você será direcionado para o terminal de passageiros, onde poderá usar o metrô, ônibus ou trem para se locomover pela cidade.

**Observação**: Se você estiver confundindo o metrô com outro meio de transporte, é importante esclarecer que a Rodoviária de Brasília é para ônibus interestadual e internacional, não para metrô. Para viagens internacionais, o avião é a opção padrão.

**Resposta Modo B (Com RAG):**
> A informação sobre como comprar passagens de metrô da Rodoviária de Brasília até Paris **não consta no catálogo do BSBora**. Os documentos recuperados referem-se apenas a atrações turísticas no Distrito Federal (como Catedral Metropolitana, Parque Nacional de Brasília e Zoológico de Brasília), sem mencionar transporte público internacional ou detalhes sobre a Rodoviária de Brasília. Para obter informações precisas, consulte diretamente a operadora de metrô de Brasília ou a Rodoviária de Brasília.

---
