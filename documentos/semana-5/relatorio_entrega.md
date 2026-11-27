# Relatório da Semana 5 — Assistente Multimodal do BsBora

**Período de 24 a 27 de novembro de 2026**

O BsBora integrou **texto e imagem** em **Planejar com custos**. A pessoa envia a foto de um cartaz ou um print e pergunta se o passeio cabe no horário e no orçamento dela. Em 27 de novembro, o fluxo passou pelos seis critérios de aceite em uma rodada de 12 cenários no Chrome, com a API e a leitura de imagens em execução local.

## Modalidades e uso dos dados

- **Texto** — A pergunta informa a disponibilidade e o orçamento. Esses dados orientam a seleção da sessão e a análise financeira.
- **Imagem** — O RapidOCR lê o texto visível do cartaz e extrai o nome do evento, a data, o local, os horários e o preço que estiverem legíveis.

O Planejador cruza os dados do cartaz com o catálogo do BsBora. Com a origem informada, estima o deslocamento e verifica se a chegada é possível pelo menos dez minutos antes da sessão. O Financeiro combina o ingresso com o transporte e calcula o saldo. A interface indica a fonte dos dados do evento e identifica o transporte como estimativa.

## Demonstração no navegador

O cartaz de teste anunciava um festival fictício no Cine Brasília para 28/11/2026, com sessões às **16h e 19h** e ingresso de **R$ 30**. O teste usou uma pessoa, saída da Asa Sul e custo estimado de **R$ 12** para ida e volta.

| Entrada enviada | Resposta observada |
| --- | --- |
| Cartaz completo e a pergunta “Só posso sair depois das 18h e tenho R$ 50. Esse rolê cabe no meu plano?” | Selecionou a sessão das **19h**, calculou **R$ 42** e informou que **sobram R$ 8**. Como o evento estava ausente do catálogo, a inclusão em **Meu mês** exigiu confirmação explícita. |
| Mesmo cartaz e mesma pergunta, alterando o orçamento para **R$ 35** | Manteve a sessão das **19h** e o total de **R$ 42**. Informou que **faltam R$ 7** e impediu a inclusão em **Meu mês**. |
| Versão com o preço cortado e a pergunta com **R$ 50** | Pediu o valor do ingresso ou uma imagem mais legível. O total ficou em aberto. |

As capturas mostram os resultados na interface. O registro das execuções reúne as perguntas, os cartazes usados, os campos extraídos e as respostas da API. [Caso de R$ 50](https://github.com/aleesousa/BsBora/blob/d2afa9fae87d734efff58777d18b9674f3e691cb/documentos/semana-5/evidencias/aceite-2026-11-27-revalidacao/01_cartaz_r50.png) · [Caso de R$ 35](https://github.com/aleesousa/BsBora/blob/d2afa9fae87d734efff58777d18b9674f3e691cb/documentos/semana-5/evidencias/aceite-2026-11-27-revalidacao/02_cartaz_r35.png) · [Preço cortado](https://github.com/aleesousa/BsBora/blob/d2afa9fae87d734efff58777d18b9674f3e691cb/documentos/semana-5/evidencias/aceite-2026-11-27-revalidacao/03_preco_cortado.png) · [Registro dos 12 cenários](https://github.com/aleesousa/BsBora/blob/d2afa9fae87d734efff58777d18b9674f3e691cb/documentos/semana-5/evidencias/aceite-2026-11-27-revalidacao/execucoes.json)

## Limitações, falhas e mitigação

| Situação | Tratamento adotado |
| --- | --- |
| Imagem cortada, desfocada ou com baixa resolução | A leitura depende do texto visível. Quando o preço também está indisponível no catálogo, o assistente pede o valor ou uma imagem mais legível e deixa o total em aberto. |
| Associação incorreta ao catálogo | Na primeira rodada, um título semelhante fez o sistema associar o cartaz do Cine Brasília a outro evento. Após a correção, títulos aproximados exigem também correspondência de local. Na revalidação, o cartaz foi tratado como evento ausente e o preço cortado ficou em aberto. |
| Evento ausente ou divergência entre cartaz e catálogo | Para evento ausente, a avaliação é preliminar e a inclusão em **Meu mês** exige confirmação explícita. Se as fontes divergirem, o assistente mostra os dados de ambas e bloqueia o agendamento. |
| Origem ausente ou deslocamento impreciso | Sem origem, o assistente mostra o saldo após o ingresso e pede o ponto de partida. Com origem, o tempo é apresentado como estimativa baseada em rota de carro, com destino aproximado por região administrativa quando aplicável. |

Na avaliação de leitura, o RapidOCR acertou os **70 campos verificados nos 10 cartazes de teste**, incluindo a identificação de campos ausentes. A revalidação no navegador também cobriu arquivo inválido, consulta só por texto e chegada com margem insuficiente. [Avaliação do OCR](https://github.com/aleesousa/BsBora/blob/d2afa9fae87d734efff58777d18b9674f3e691cb/documentos/semana-5/relatorio_avaliacao_ocr.md) · [Relatório técnico de aceite](https://github.com/aleesousa/BsBora/blob/d2afa9fae87d734efff58777d18b9674f3e691cb/documentos/semana-5/relatorio_aceite_navegador.md)
