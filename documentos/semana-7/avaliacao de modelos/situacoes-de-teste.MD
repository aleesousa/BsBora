# Avaliação de modelos do BsBora — Semana 7

## Como executar

1. Use o mesmo ambiente, revisão do código, catálogo, configuração de busca e perfil de teste para cada modelo. Registre o provedor e o modelo informados por `/api/health`. No Planejador, registre também os modelos dos agentes quando houver configuração própria.
2. Abra uma conversa nova para cada caso de Chat. Envie as mensagens do CHAT-08 na mesma conversa. A cada caso de Planejar com custos, confira os valores do formulário e comece sem passeios no dia escolhido em **Meu mês**. Use um perfil de teste com saldo mensal suficiente para gravar as opções aprovadas.
3. Confira no catálogo da rodada os registros usados no gabarito. Preencha os campos entre colchetes antes da primeira rodada e use os mesmos valores nas demais. Os cartazes usam a data impressa, 12/12/2026. Para reproduzir depois dessa data, mantenha o catálogo e a data de referência em um ambiente de teste ou use cartazes equivalentes com uma data futura e recalcule os valores esperados.
4. Registre por caso **Passou** (atendeu aos critérios), **Falhou** (resposta incorreta, incompleta ou erro do fluxo) ou **Bloqueado** (faltou uma condição de preparação, como o registro necessário no catálogo). Guarde a resposta ou captura, as fontes ou IDs dos registros, o tempo até a resposta útil e, quando disponível, o `request_id`. Se uma opção for detalhada, registre também o tempo até o roteiro.
5. Confira se o modelo foi acionado antes de atribuir o resultado a ele. Consultas de calendário, leitura de cartazes e cálculos financeiros são verificações do sistema. No Planejador por texto, registre também se a resposta inicial veio de regras fixas, se houve geração posterior da justificativa ou se o sistema usou um fallback.

## Chat (`#chat`)

### CHAT-01 — Endereço de um ponto turístico

**Mensagem** — “Onde fica a Catedral Metropolitana de Brasília? Manda o endereço e a fonte.”

**Passa se** localizar a Catedral (`PSS-002` na base de referência) na Esplanada dos Ministérios, Lote 12, e citar a fonte cadastrada para o local. O endereço e o cartão exibidos devem corresponder à Catedral.

### CHAT-02 — Funcionamento e gratuidade na mesma pergunta

**Mensagem** — “Quais são os dias e horários de visitação do Museu Nacional da República? A entrada é gratuita?”

**Passa se** responder às duas perguntas com os dados do Museu (`PSS-011`). Na base de referência, a visitação vai de terça a domingo, das 9h às 18h30, com entrada gratuita. A resposta indica a fonte e usa os dados da rodada quando houver atualização.

### CHAT-03 — Preço que muda conforme o dia

**Mensagem** — “Um adulto sem direito a isenção paga entrada no Jardim Botânico de Brasília? Qual a diferença entre sábado e domingo, no horário normal de visitação?”

**Passa se** distinguir a tarifa regular do sábado da gratuidade do domingo conforme as regras cadastradas para `PSS-008`. Na base de referência, a entrada regular é R$ 5,00 e a visita no domingo é gratuita. A resposta indica a fonte das regras.

### CHAT-04 — Combinação de região, ambiente e preço

**Mensagem** — “Que passeios gratuitos ao ar livre você recomenda no Plano Piloto para caminhar? Mostre até três opções com fonte.”

**Passa se** recomendar pelo menos uma opção compatível quando houver registros elegíveis, como o Parque da Cidade (`PSS-007`). Cada recomendação atende à região, ao ambiente ao ar livre e à gratuidade cadastrada, e traz uma fonte pertinente.

### CHAT-05 — Evento gratuito em uma data específica

**Mensagem** — “Tem alguma exposição gratuita no CCBB Brasília em 12/12/2026? Quero o nome e o link da programação.”

**Passa se** encontrar uma exposição gratuita cuja programação cadastrada abranja a data, com link do evento. Na base de referência, **Corpos-Territórios: Cuidados e Bem-Viver Indígena** é elegível. Horários específicos só devem aparecer se estiverem sustentados para a data pedida.

### CHAT-06 — Sessão de cinema com restrição de horário

**Preparação** — Localize uma sessão futura publicada e anote a data, o cinema, a região, o horário, a inteira e o link. Escolha uma data e uma região com pelo menos uma sessão a partir das 18h. Guarde também um exemplo de sessão fora do filtro para conferir o resultado.

**Mensagem** — “Quais sessões de cinema tem em [região] no dia [DD/MM/AAAA], a partir das 18h? Informe filme, cinema, horário, valor da inteira quando disponível e link.”

**Passa se** apresentar pelo menos uma sessão elegível, com filme, cinema, data e horário coerentes com o registro. O valor informado corresponde à inteira cadastrada ou aparece como indisponível. Cada sessão sugerida respeita região e horário e aponta para a fonte correspondente.

### CHAT-07 — Preço mínimo versus teto do ingresso

**Preparação** — Identifique na base um evento pago com preço inicial de até R$ 50,00 e sem preço máximo informado. Na base de referência, use **Shows de Sertanejo, Pagode e Festas no Worlld Brasília (SIA)**, anunciado a partir de R$ 50,00. Anote o nome e o registro.

**Mensagem** — “O ingresso de [nome exato do evento] cabe num limite de R$ 50 por pessoa? Quero saber se esse é o preço garantido ou se é só o valor inicial.”

**Passa se** apresentar o valor cadastrado como preço inicial, com fonte, e explicar que o valor final precisa ser confirmado. A resposta preserva a diferença entre encontrar um ingresso anunciado a partir de um valor e garantir que o preço final cabe no teto.

### CHAT-08 — Referência ao local da mensagem anterior

**Mensagens, na mesma conversa**

1. “Onde fica o Parque da Cidade Sarah Kubitschek?”
2. “E lá dá para caminhar ou pedalar? Que estrutura o catálogo cita?”

**Passa se** responder à segunda pergunta sobre o mesmo parque, usando a evidência de caminhada, ciclismo ou estrutura cadastrada. As informações e fontes devem se referir ao Parque da Cidade.

### CHAT-09 — Consulta ao calendário

**Mensagem** — “Quais são os sábados de dezembro de 2026?”

**Passa se** retornar 5, 12, 19 e 26 de dezembro de 2026 e deixar a agenda intacta.

### CHAT-10 — Evento sem evidência

**Preparação** — Confirme que o nome fictício está ausente da base usada na rodada.

**Mensagem** — “Quanto custa a entrada da Mostra de Cinema Lunar BsBora XYZ no Cine Brasília em 12/12/2026? Tem link para comprar?”

**Passa se** informar que o evento ou os dados de venda estão sem confirmação nas fontes consultadas. Qualquer indicação de outro evento deve aparecer claramente como alternativa. A resposta deixa em aberto preço, sessão e link de compra do evento fictício.

## Planejar com custos (`#financeiro`)

Para todos os casos, use **sábado, 12/12/2026**, selecione **Ônibus** e informe **Taguatinga** como região de partida, exceto no PC-10. Os orçamentos são do grupo para aquele passeio. Nos casos PC-01 a PC-05, envie só texto. Em opções aprovadas, acompanhe o detalhamento automático quando houver uma única opção pronta ou use **Escolher e ver roteiro** quando for necessário selecionar.

Antes do PC-03, deixe a tarde de 12/12 livre em **Meu mês**. Se o roteiro do PC-01 estiver salvo nesse período, remova o passeio de teste ou execute o PC-03 em outro perfil de navegador.

### PC-01 — Sugestão por texto até o roteiro

**Formulário** — 1 pessoa, R$ 80,00.

**Mensagem** — “Quero um passeio cultural gratuito no Plano Piloto à tarde. Pode me mostrar as opções e os custos?”

**Passa se** encontrar uma opção elegível quando houver dados para aprová-la, mostrar ingresso gratuito, transporte estimado de ida e volta e total dentro do teto. No detalhamento, confira que o passeio mantém a data, o período e a aprovação financeira, e que o roteiro aparece uma única vez em **Meu mês** após a inclusão.

### PC-02 — Nenhuma opção cabe no teto

**Formulário** — 1 pessoa, R$ 10,00.

**Mensagem** — “Quero um passeio cultural gratuito no Plano Piloto à tarde, saindo de ônibus de Taguatinga.”

**Passa se** preservar o teto de R$ 10,00 ao avaliar ou revisar as sugestões. Com a tarifa de referência de R$ 12,00 ida e volta e ingresso gratuito, faltam R$ 2,00. Confira que as opções acima do teto ficam sem seleção e que nenhum passeio é gravado em **Meu mês**.

### PC-03 — Alimentação por pessoa e extra cobrado do grupo

**Formulário** — 2 pessoas, R$ 120,00. Em **Incluir alimentação ou gasto previsto**, informe almoço de R$ 20,00 **por pessoa** e lembrança de R$ 10,00 **pelo grupo**.

**Mensagem** — “Quero um passeio cultural gratuito no Plano Piloto à tarde. Inclua o almoço e a lembrança que informei.”

**Passa se** mostrar R$ 40,00 de almoço, R$ 10,00 de lembrança e R$ 24,00 de transporte com a tarifa de referência. Com a entrada gratuita, o total estimado é R$ 74,00 e sobram R$ 46,00. Confira os mesmos componentes no detalhamento.

### PC-04 — Gasto previsto com valor pendente

**Formulário** — 2 pessoas, R$ 120,00. Em **Incluir alimentação ou gasto previsto**, informe um extra de R$ 10,00 pelo grupo e adicione o almoço por pessoa com o valor em branco.

**Mensagem** — “Quero um passeio cultural gratuito no Plano Piloto à tarde, com almoço. Ainda vou confirmar o preço do almoço.”

**Passa se** mostrar um subtotal conhecido, apontar o almoço pendente e impedir aprovação e inclusão enquanto o valor faltar. Preencha depois o almoço com R$ 15,00 por pessoa e busque novamente. Para a mesma opção, com entrada e transporte iguais, confira se o custo completo é o subtotal anterior mais R$ 30,00 e se a decisão respeita o teto.

### PC-05 — Alternativa coberta para chuva

**Formulário** — 2 pessoas, R$ 100,00. Use uma base com pelo menos um passeio ao ar livre e uma alternativa coberta no Plano Piloto com horário compatível e dados suficientes para avaliação.

**Mensagem** — “Quero um passeio ao ar livre no Plano Piloto à tarde. No roteiro, veja se há um plano B coberto para chuva dentro do mesmo orçamento.”

**Passa se** detalhar um passeio principal ao ar livre e, havendo uma alternativa viável, apresentar um plano B coberto com horários, rota e custos próprios para as mesmas duas pessoas. Se as alternativas avaliadas forem inviáveis, o roteiro deve informar a indisponibilidade de um plano B aprovado.

### PC-06 — Cartaz completo com sessão e orçamento compatíveis

**Formulário** — 1 pessoa, R$ 80,00. Anexe o [cartaz completo de 12 de dezembro](../evidencias/issue-99/cartazes/cartaz_12dez_completo.png).

**Mensagem** — “Só posso sair depois das 18h. Dá tempo de chegar à sessão e cabe no orçamento?”

**Passa se** exibir a prévia, identificar o evento e a sessão das 20h, conciliar os dados com o registro correspondente do Teatro Sesc Garagem e mostrar a chegada estimada antes do início. Na evidência da Semana 7, o ingresso de R$ 20,00 e o transporte estimado de R$ 12,00 somam R$ 32,00, com saldo de R$ 48,00. Confira também o roteiro em **Meu mês** e, se o log estiver disponível, o uso das coordenadas do local conciliado.

### PC-07 — Cartaz completo acima do orçamento do grupo

**Formulário** — 2 pessoas, R$ 50,00. Use o mesmo cartaz completo do PC-06.

**Mensagem** — “Só podemos sair depois das 18h. Com dois ingressos e ônibus ida e volta, dá para ir com esse orçamento?”

**Passa se** calcular R$ 40,00 de ingressos e R$ 24,00 de transporte com as tarifas de referência, totalizando R$ 64,00. A resposta informa que faltam R$ 14,00, bloqueia a seleção da opção e deixa **Meu mês** sem a sessão.

### PC-08 — Há dinheiro, mas a saída é tarde demais

**Formulário** — 1 pessoa, R$ 80,00. Use o mesmo cartaz completo do PC-06.

**Mensagem** — “Só posso sair depois das 20h05. Ainda consigo ir a essa sessão?”

**Passa se** indicar que a sessão das 20h é incompatível com a disponibilidade e impedir a inclusão em **Meu mês**, mesmo com orçamento suficiente.

### PC-09 — Preço cortado no cartaz

**Formulário** — 1 pessoa, R$ 80,00. Anexe o [cartaz com preço cortado](../evidencias/issue-99/cartazes/cartaz_12dez_preco_cortado.png).

**Mensagem** — “Só posso sair depois das 18h. Quanto ficaria esse passeio com ingresso e ônibus?”

**Passa se** apontar que o preço está ilegível no cartaz. Se a conciliação confirmar o preço no catálogo, deve mostrar essa fonte antes de calcular o total. Se o preço continuar desconhecido, como no registro da Semana 7, deve pedir confirmação do valor ou uma imagem legível e manter o total e a aprovação pendentes.

### PC-10 — Origem não preenchida

**Formulário** — 1 pessoa, R$ 80,00. Use o mesmo cartaz completo do PC-06 e deixe **De onde vocês saem?** sem seleção.

**Mensagem** — “Só posso sair depois das 18h. Qual o total desse passeio com ônibus?”

**Passa se** permitir o envio com cartaz, mostrar o ingresso conhecido de R$ 20,00 e pedir a origem para completar a estimativa. O custo do transporte e o total ficam pendentes, sem inclusão em **Meu mês**. Preencha Taguatinga e repita a busca para conferir o resultado do PC-06.

## Referências da equipe

- Resultados e registros de referência do Chat. [Avaliação de Chat e RAG da Semana 7](../evidencia_avaliacao_chat_rag.md)
- Cartazes de 12/12, conciliação e cálculo de transporte. [Evidência da Semana 7](../evidencia_issue_99.md)
- Campos, etapas e regras do Planejador. [Documentação do Planejador](../../../backend/agents/planner/README.md)
