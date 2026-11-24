# Semana 5 — Assistente multimodal do BsBora

A decisão para a Semana 5 é combinar **texto e imagem** na área **Planejar com custos**. A pessoa poderá anexar um cartaz ou print de um evento e perguntar se o passeio cabe no horário e no orçamento dela. Este documento registra a decisão, o fluxo previsto e o roteiro da demonstração.

O [plano de implementação](planejamento.md) reúne o cronograma de 24, 26 e 27 de novembro, os resultados esperados e os critérios de aceite da demonstração.

## Modalidades e integração

- **Texto.** A pergunta informa a intenção da pessoa e pode trazer restrições como orçamento, disponibilidade e origem do deslocamento.
- **Imagem.** O assistente usará reconhecimento óptico de caracteres (OCR) para ler cartazes e prints em português e organizar os campos legíveis, como nome do evento, data, local, horários e preço do ingresso.

O Planejador receberá a pergunta e os dados extraídos. O agente de Eventos buscará a programação correspondente no catálogo. Com origem e destino disponíveis, Transporte estimará o custo de ida e volta, e Financeiro somará os valores conhecidos e calculará o saldo. A resposta indicará quais dados vieram do cartaz, quais foram confirmados no catálogo e quais são estimativas. [Fluxo multiagente da Semana 4](../semana-4/Entrega/README.md)

## Demonstração prevista

Usar um cartaz fictício com sessões às **16h** e às **19h** e ingresso de **R$ 30**. No cenário de demonstração, o deslocamento de ida e volta é estimado em **R$ 12** a partir da origem informada.

| Entrada de texto com o mesmo cartaz | Resposta esperada |
| --- | --- |
| “Tenho R$ 50 e só posso sair depois das 18h. Esse rolê cabe no meu plano?” | Selecionar a sessão das 19h. O total estimado é de R$ 42 e sobram R$ 8. |
| Repetir a pergunta com o orçamento de R$ 35. | Selecionar a mesma sessão e informar que faltam R$ 7. |

Registrar o cartaz, o texto enviado, os campos extraídos e a resposta de cada execução. A comparação mostra como a imagem fornece os dados do evento e como a pergunta determina a sessão e a avaliação do orçamento.

## Limitações e tratamento de falhas

O escopo inicial cobre cartazes e prints com texto legível. Baixa resolução, cortes e diagramação complexa podem comprometer a leitura. A programação e os preços anunciados na imagem podem estar desatualizados.

| Caso | Comportamento previsto |
| --- | --- |
| Preço ou horário cortado, ilegível ou ambíguo | Pedir uma imagem mais nítida ou confirmação do campo antes de usá-lo no planejamento. |
| Horário ou preço divergente entre cartaz e catálogo | Mostrar os dois valores com suas fontes e solicitar confirmação do dado necessário. |
| Evento ausente do catálogo | Usar os dados legíveis em uma avaliação preliminar e indicar que a programação aguarda confirmação. |
| Origem do deslocamento ausente | Mostrar o saldo após o ingresso, se o valor estiver disponível, e pedir a origem para estimar o custo total. |
