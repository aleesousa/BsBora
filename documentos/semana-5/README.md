# Semana 5 — Assistente multimodal do BsBora

A decisão para a Semana 5 é combinar **texto e imagem** na área **Planejar com custos**. A pessoa poderá anexar um cartaz ou print de um evento e perguntar se o passeio cabe no horário e no orçamento dela. Este documento registra a decisão, o fluxo previsto e o roteiro da demonstração.

O [plano de implementação](planejamento.md) reúne o cronograma de 24, 26 e 27 de novembro, os resultados esperados e os critérios de aceite da demonstração. O [contrato e exemplos de saída da leitura de cartazes (OCR)](contrato_leitura_cartazes.md) define o modelo `PosterExtraction`, as duas imagens de teste e os JSONs compartilhados para as demais frentes. O [relatório de conciliação de eventos e catálogo](relatorio_conciliacao_eventos.md) documenta os cenários canônicos de cruzamento entre cartaz e catálogo oficial, além da seleção da sessão e dos custos orçamentários.

## Modalidades e integração

- **Texto.** A pergunta informa a intenção da pessoa e pode trazer restrições como orçamento, disponibilidade e origem do deslocamento.
- **Imagem.** O assistente usará reconhecimento óptico de caracteres (OCR) para ler cartazes e prints em português e organizar os campos legíveis, como nome do evento, data, local, horários e preço do ingresso.

O Planejador receberá a pergunta e os dados extraídos. O agente de Eventos buscará a programação correspondente no catálogo. Com origem e destino disponíveis, Transporte estimará o custo de ida e volta, e Financeiro somará os valores conhecidos e calculará o saldo. A resposta indicará quais dados vieram do cartaz, quais foram confirmados no catálogo e quais são estimativas. [Fluxo multiagente da Semana 4](../semana-4/Entrega/README.md)

## Ordem sugerida de implementação

Começar pelo contrato compartilhado. Definir os campos que a leitura do cartaz devolve (evento, data, local, sessões e preço), como representar valores ilegíveis e o formato da requisição com pergunta e imagem. Compartilhar um exemplo de saída para que as frentes possam trabalhar em paralelo.

| Ordem de integração | Frente | Entrega |
| --- | --- | --- |
| 1 | Leitura de cartazes | Ler um cartaz de teste com OCR e devolver os campos extraídos. Validar também a versão com o preço cortado. |
| 2 | Eventos e catálogo | Usar os campos extraídos para localizar o evento e conferir horários e preço. Tratar evento ausente e divergências. [Relatório de conciliação](relatorio_conciliacao_eventos.md) |
| 3 | Interface e Transporte | Desenvolver o anexo em paralelo com a leitura. Estimar o tempo e o custo do deslocamento quando houver origem e destino. |
| 4 | Financeiro | Validar o cálculo do total e do saldo com dados de teste desde terça. Na quinta, integrar os valores do ingresso e do transporte. |
| 5 | API e Planejador | Definir a requisição na terça e integrar as frentes na quinta. Combinar a pergunta com os dados do cartaz, verificar se dá tempo de chegar à sessão e apresentar o resultado financeiro. |

Na **terça (24/11)**, fechar o contrato, validar a leitura e começar as frentes com dados de exemplo. Na **quinta (26/11)**, integrar e testar no navegador até as 18h. Na **sexta (27/11)**, corrigir falhas, repetir o teste com os dois orçamentos e registrar as evidências. [Cronograma e divisão das frentes](planejamento.md)

## Demonstração prevista

Usar um cartaz fictício com sessões às **16h** e às **19h** e ingresso de **R$ 30**. No cenário de demonstração, o deslocamento de ida e volta é estimado em **R$ 12** a partir da origem informada.

| Entrada de texto com o mesmo cartaz | Resposta esperada |
| --- | --- |
| “Tenho R$ 50 e só posso sair depois das 18h. Esse rolê cabe no meu plano?” | Selecionar a sessão das 19h. O total estimado é de R$ 42 e sobram R$ 8. |
| Repetir a pergunta com o orçamento de R$ 35. | Selecionar a mesma sessão e informar que faltam R$ 7. |

Registrar o cartaz, o texto enviado, os campos extraídos e a resposta de cada execução. A comparação mostra como a imagem fornece os dados do evento e como a pergunta determina a sessão e a avaliação do orçamento. O script reproduzível [`demonstrar_multimodal.py`](demonstrar_multimodal.py) executa os 4 cenários oficiais com OCR real sobre os cartazes de teste e salva a evidência completa em [`evidencia_demonstracao_multimodal.json`](evidencia_demonstracao_multimodal.json).

## Limitações e tratamento de falhas

O escopo inicial cobre cartazes e prints com texto legível. Baixa resolução, cortes e diagramação complexa podem comprometer a leitura. A programação e os preços anunciados na imagem podem estar desatualizados.

| Caso | Comportamento previsto |
| --- | --- |
| Preço ou horário cortado, ilegível ou ambíguo | Pedir uma imagem mais nítida ou confirmação do campo antes de usá-lo no planejamento. |
| Horário ou preço divergente entre cartaz e catálogo | Mostrar os dois valores com suas fontes e solicitar confirmação do dado necessário. |
| Evento ausente do catálogo | Usar os dados legíveis em uma avaliação preliminar e indicar que a programação aguarda confirmação. |
| Origem do deslocamento ausente | Mostrar o saldo após o ingresso, se o valor estiver disponível, e pedir a origem para estimar o custo total. |
