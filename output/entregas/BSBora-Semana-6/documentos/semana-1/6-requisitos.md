# REQUISITOS FUNCIONAIS

| ID | Requisito | Prioridade |
|---|---|---|
| RF01 | O sistema deve permitir que o usuário se cadastre com e-mail e senha, informando nome (obrigatório) e sobrenome (opcional). | Alta |
| RF02 | O sistema deve permitir que o usuário se cadastre com a conta Google, usando o nome fornecido pela conta Google, sem solicitar senha. | Baixa |
| RF03 | O sistema deve validar a senha no cadastro por e-mail/senha com no mínimo 8 caracteres, exibindo mensagem de erro quando não atender. | Alta |
| RF04 | O sistema deve exigir confirmação de senha no cadastro por e-mail/senha, bloqueando o cadastro quando os dois campos forem diferentes e exibindo mensagem de erro. | Alta |
| RF05 | O sistema deve recusar cadastro com e-mail já existente, exibindo mensagem de erro. | Alta |
| RF06 | O sistema deve ativar a conta imediatamente após o cadastro, sem confirmação de e-mail. | Alta |
| RF07 | O sistema deve permitir que o usuário faça login com e-mail e senha. | Alta |
| RF08 | O sistema deve exibir mensagem genérica ("e-mail ou senha inválidos") quando o login falhar, sem informar qual dado está incorreto. | Alta |
| RF09 | O sistema deve permitir que o usuário faça login com a conta Google por meio de botão "Entrar com Google". | Média |
| RF10 | O sistema deve manter a sessão persistente após o login, até que o usuário clique em "sair" ou feche a sessão. | Alta |
| RF11 | O sistema deve permitir que o usuário encerre a sessão (logout). | Alta |
| RF12 | O sistema deve permitir que usuários não autenticados (visitantes) visualizem o catálogo e apliquem filtros, sem acesso a dados salvos (perfil, histórico e recomendações salvas). | Média |
| RF13 | O sistema deve permitir que o usuário solicite recuperação de senha por e-mail, enviando um link para redefinição. | Média |
| RF14 | O sistema deve apresentar, após o cadastro ou ao pular o cadastro, um formulário de perfil com 7 perguntas: perfil do público, meio de transporte, número de pessoas, faixa de valor por passeio, tipo de passeio, distância máxima e acessibilidade. | Alta |
| RF15 | O sistema deve exigir o preenchimento do perfil do público e do meio de transporte para gerar recomendações, permitindo que os demais campos fiquem em branco. | Alta |
| RF16 | O sistema deve exibir mensagem informando que campos em branco podem reduzir a qualidade das recomendações. | Média |
| RF17 | O sistema deve preencher campos não informados usando cálculos determinísticos (mediana/opção mais usada), sem uso de IA. | Média |
| RF18 | O sistema deve aceitar o valor da faixa por passeio em campo livre, formatando automaticamente o valor digitado (ex.: "1500" → "1.500,00"). | Média |
| RF19 | O sistema deve atualizar o perfil do usuário a cada escolha, registrando, por regra determinística (contagem), o tipo de passeio, o meio de transporte, a faixa de valor e a região mais escolhidos, sem uso de IA. | Média |
| RF20 | O sistema não deve aplicar fallback ao teto mensal: sem teto informado, o sistema não calcula saldo mensal e exibe "informe seu teto para ver o saldo". O orçamento por passeio continua funcionando normalmente. | Alta |
| RF21 | Quando o usuário não informar a faixa de valor, o sistema deve apresentar três recomendações de passeio (barata, média e cara), sem aplicar o fallback de mediana (RF17) ao campo de valor. | Média |
| RF22 | O sistema deve selecionar os passeios de cada faixa de preço com base na média do que o sistema mais recomenda para aquela faixa. | Média |
| RF23 | O sistema deve manter um catálogo de passeios do DF, com cada passeio contendo: nome, categoria (lista fixa), público-alvo (múltipla escolha), preço, se oferece meia-entrada (e valor), se há estacionamento, se há acesso por transporte público (ônibus/metrô), recursos de acessibilidade, região, coordenadas, fonte e data de verificação. | Alta |
| RF24 | O sistema deve exibir fotos do local na recomendação de passeio (exibição em carrossel). | Média |
| RF25 | O sistema deve permitir que o usuário abra a localização do passeio no Google Maps. | Média |
| RF26 | O sistema deve permitir que a equipe de dados adicione, edite, desative e atualize a data de verificação dos passeios do catálogo, incluindo a revisão trimestral de restaurantes, clubes e eventos, e a dispensa de revisão periódica para locais públicos e gratuitos. | Alta |
| RF27 | O sistema deve calcular o custo estimado de deslocamento ida e volta para cada passeio, considerando os meios de transporte informados no perfil (metrô, ônibus, moto, carro e aplicativo). | Alta |
| RF28 | O sistema deve calcular rotas combinadas entre meios de transporte (ex.: ônibus + aplicativo), quando o passeio não for acessível por um único meio. | Média |
| RF29 | O sistema deve considerar a capacidade do veículo no cálculo por aplicativo: 1 veículo para até 4 pessoas, adicionando outro veículo quando o número de participantes exceder 4. | Média |
| RF30 | O sistema deve exibir o custo de transporte como estimativa, com aviso explícito de que o valor pode variar. | Alta |
| RF31 | O sistema deve exibir "estimativa indisponível" quando não houver dados suficientes para calcular o transporte. | Alta |
| RF32 | O sistema deve calcular o custo de deslocamento por carro a combustão usando distância, consumo médio padrão e preço médio do combustível. | Alta |
| RF33 | O sistema deve calcular o custo de deslocamento por carro elétrico usando distância, consumo médio padrão (kWh/km) e preço médio da energia. | Média |
| RF34 | O sistema deve calcular o custo de deslocamento por moto usando distância, consumo médio padrão e preço médio da gasolina. | Média |
| RF35 | O sistema deve considerar a capacidade do veículo pessoal: 5 pessoas por carro e 2 pessoas por moto, calculando veículos adicionais quando o número de participantes exceder a capacidade. | Média |
| RF36 | O sistema não deve calcular valor de estacionamento nem pedágio. | Alta |
| RF37 | O sistema deve informar se o passeio possui estacionamento e, quando o dado estiver disponível, se é gratuito. Quando não houver informação, deve exibir a mensagem "consulte os valores de estacionamento". | Média |
| RF38 | O sistema deve permitir filtrar passeios por categoria, região, público-alvo, tipo de passeio, acessibilidade e faixa de preço. | Alta |
| RF39 | O sistema deve permitir filtrar passeios por distância máxima a partir da região de partida do usuário. | Média |
| RF40 | O sistema deve permitir que visitantes apliquem todos os filtros, sem necessidade de login. | Alta |
| RF41 | O sistema deve exibir mensagem quando nenhum passeio atender aos filtros aplicados. | Média |
| RF42 | O sistema deve gerar recomendações de passeio com base no perfil do usuário (público-alvo, transporte, pessoas, valor, tipo, distância, acessibilidade). | Alta |
| RF43 | O sistema deve explicar o motivo de cada recomendação (ex.: "combina com seu perfil: família, até 50 km, ar livre"). | Alta |
| RF44 | O sistema deve exibir, em cada recomendação, a fonte e a data de verificação do passeio. | Alta |
| RF45 | O sistema deve apresentar alternativas quando nenhum passeio atender ao perfil. | Média |
| RF46 | O sistema deve aplicar o fallback determinístico (RF17) quando o usuário não informar campos opcionais. | Média |
| RF47 | O sistema deve calcular o custo total do passeio(entrada + transporte + comida quando aplicável) e exibir o valor por pessoa e o valor para o grupo. | Alta |
| RF48 | O sistema deve exibir o custo detalhado do passeio, apresentando cada área de custo separadamente com seu valor (transporte ida e volta, entrada/ingresso, meia-entrada quando houver, comida quando aplicável), indicando o que está incluído e o que não está, e exibindo ao final o custo total (por pessoa e para o grupo). | Alta |
| RF49 | O sistema deve impedir que a recomendação ultrapasse a faixa de valor informada pelo usuário, considerando transporte ida e volta, entrada/ingresso e comida quando aplicável. | Alta |
| RF50 | O sistema deve exibir mensagem amigável quando nenhum passeio couber na faixa de valor informada ("não encontramos passeio nessa faixa de valor"). | Alta |
| RF51 | O sistema deve somar os custos dos passeios aprovados (RF62) e exibir o total acumulado. | Média |
| RF52 | O sistema deve calcular o custo de comida obrigatoriamente quando o tipo de passeio for restaurante, incluindo o tipo de comida escolhido pelo usuário (lista fixa). | Alta |
| RF53 | O sistema deve exibir informação opcional de valores médios de comida/bebida para passeios que não sejam restaurante, com aviso de que não estão inclusos no custo da recomendação. | Média |
| RF54 | O sistema deve retornar custo de transporte R$ 0 quando o deslocamento ocorrer em domingo ou feriado e o meio escolhido for transporte público (ônibus/metrô), em conformidade com o programa distrital "Vai de Graça" do DF. | Alta |
| RF55 | O sistema deve exibir link direto para compra/retirada de ingresso quando o passeio exigir ingresso (pago ou gratuito com retirada antecipada), a partir de campo preenchido pela equipe de dados no catálogo. | Média |
| RF56 | O sistema deve exibir "não confirmado" quando uma informação factual não tiver fonte verificada. | Alta |
| RF57 | O sistema deve exibir "estimativa" em todo valor calculado (transporte, custo) e "estimativa indisponível"quando faltarem dados. | Alta |
| RF58 | O sistema deve exibir mensagens de erro claras para falha de cadastro, login e filtros sem resultado. | Média |
| RF59 | O sistema deve identificar cada visitante por um ID único, separado do ID de usuário cadastrado, armazenado em cookie/localStorage. | Média |
| RF60 | O sistema deve registrar as ações do visitante (filtros, campos preenchidos, passeios visualizados) vinculadas ao ID de visitante, para estatística agregada. | Média |
| RF61 | O sistema deve exibir aviso de privacidade ao visitante e definir regra de retenção dos dados coletados. | Alta |
| RF62 | O sistema deve permitir que o usuário aprove um passeio recomendado, registrando a escolha no seu histórico. | Alta |
| RF63 | O sistema deve salvar no histórico do usuário cadastrado os passeios aprovados e as recomendações visualizadas. | Alta |
| RF64 | O sistema deve, quando o tipo de passeio for restaurante, apresentar uma pergunta adicional de tipo de comida (lista fixa: hambúrguer, japonês, chinês, lanche etc.) antes de gerar a recomendação. | Alta |
| RF65 | O sistema deve exibir a opção de informar o teto mensal de lazer (planejamento mensal) exclusivamente para usuários autenticados. Para usuários visitantes ou no fluxo inicial de recomendação do dia, o sistema deve considerar apenas a faixa de valor por passeio. | Média |

# REQUISITOS NÃO FUNCIONAIS

| ID | Requisito (não funcional) |
|---|---|
| RNF01 | O sistema deve ser web responsivo, acessível pelo navegador do computador e do celular. |
| RNF02 | Somas, limites de orçamento, cálculo de transporte e validações de datas devem ser feitos por regras determinísticas e testes, nunca pela IA. |
| RNF03 | Toda informação factual exibida deve ter fonte e data de verificação; sem evidência, o sistema informa "não confirmado". |
| RNF04 | O sistema deve fazer coleta mínima de dados pessoais e usar localização aproximada, em conformidade com a LGPD. |
| RNF05 | O sistema deve ter funcionamento parcial quando uma API externa estiver indisponível, avisando o usuário. |
| RNF06 | Conteúdo vindo de fontes externas deve ser tratado como dado, nunca como instrução (proteção contra prompt injection). |
| RNF07 | O sistema deve apresentar tempo de resposta de até 5 segundos para gerar recomendações em condições normais de uso. |
| RNF08 | O sistema deve ser acessível via navegador, com navegação por teclado e compatibilidade com leitores de tela nas telas principais (perfil, catálogo, recomendação). |
| RNF09 | O sistema deve ter código documentado e testável, com testes automatizados para as regras determinísticas (orçamento, transporte, datas). |
| RNF10 | O sistema deve validar as entradas do usuário (perfil, filtros, cadastro) para evitar dados inválidos ou maliciosos. |
| RNF11 | O sistema deve seguir a LGPD no tratamento de dados pessoais, incluindo aviso de privacidade, coleta mínima e regra de retenção (complementa o RNF04). |
| RNF12 | O sistema deve manter atualização contínua do catálogo: revisão trimestral para restaurantes, clubes e eventos; sem revisão periódica obrigatória para locais públicos e gratuitos (ex.: Parque da Cidade). |
