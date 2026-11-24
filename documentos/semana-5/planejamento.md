# Plano de implementação do assistente multimodal

[Semana 5](README.md)

Até **sexta-feira, 27 de novembro de 2026, às 18h**, o fluxo **Planejar com custos** deverá receber uma pergunta e a imagem de um cartaz. O assistente usará os dados extraídos da imagem para avaliar se o passeio cabe na disponibilidade e no orçamento informados pela pessoa.

## Cronograma

São **20 horas de trabalho**, no horário de Brasília.

### Terça-feira, 24/11

**8 horas de trabalho**, das 8h às 18h, com intervalo das 12h às 14h.

| Horário | Atividade | Resultado esperado |
| --- | --- | --- |
| 8h–10h | Definir os campos a extrair e preparar um cartaz fictício e uma versão com o preço cortado. | Imagens de teste e campos esperados definidos. |
| 10h–12h | Escolher e validar a ferramenta de reconhecimento óptico de caracteres (OCR) nas duas imagens, com atenção a horários e valores em reais. | Leitura real das imagens validada e erros registrados. |
| 14h–16h | Implementar no backend o recebimento da imagem e a extração de evento, data, local, horários e preço. | O backend retorna os campos legíveis e indica os que ficaram desconhecidos. |
| 16h–18h | Testar a extração e ajustar as mensagens para arquivo inválido e leitura incompleta. | Fluxo de leitura testado no backend. |

### Quinta-feira, 26/11

**8 horas de trabalho**, das 8h às 18h, com intervalo das 12h às 14h.

| Horário | Atividade | Resultado esperado |
| --- | --- | --- |
| 8h–10h | Adicionar o anexo de imagem no fluxo **Planejar com custos**, com opção de remover o arquivo e mensagens de erro. | A interface envia a pergunta e a imagem juntas. |
| 10h–12h | Cruzar os dados do cartaz com o catálogo e aplicar a disponibilidade informada na pergunta. | O Planejador seleciona a sessão compatível e identifica divergências com o catálogo. |
| 14h–16h | Integrar Transporte e Financeiro. Identificar na resposta a origem dos dados do evento e o custo estimado do deslocamento. | A resposta apresenta o total estimado e o saldo do orçamento. |
| 16h–18h | Executar o fluxo no navegador com os dois orçamentos e verificar uma consulta só com texto. | Fluxo principal validado de ponta a ponta e problemas pendentes registrados. |

### Sexta-feira, 27/11

**4 horas de trabalho**, das 14h às 18h.

| Horário | Atividade | Resultado esperado |
| --- | --- | --- |
| 14h–15h30 | Corrigir os problemas da integração e validar preço ilegível, evento ausente do catálogo, divergências e origem do deslocamento ausente. | Respostas orientam o usuário a confirmar ou complementar os dados necessários. |
| 15h30–17h | Registrar as execuções e atualizar a documentação com as modalidades, limitações, falhas observadas e mitigações. | Evidências e documentação reunidas na pasta da Semana 5. |
| 17h–18h | Reexecutar a demonstração seguindo as instruções documentadas e revisar o material. | Demonstração reproduzível pela equipe. |

## Critérios de aceite

Usar um cartaz fictício com sessões às **16h e 19h** e ingresso de **R$ 30**. Informar uma origem de teste em que seja possível sair após as 18h e chegar antes das 19h, com transporte de ida e volta estimado em **R$ 12**.

- [ ] Com a pergunta “Só posso sair depois das 18h e tenho R$ 50. Esse rolê cabe no meu plano?”, a resposta seleciona a sessão das **19h**, informa o total estimado de **R$ 42** e mostra que sobram **R$ 8**.
- [ ] Com o mesmo cartaz e a mesma pergunta, alterando apenas o orçamento para **R$ 35**, a resposta mostra que faltam **R$ 7** para a sessão das **19h**.
- [ ] Com o preço cortado no cartaz e indisponível no catálogo, a resposta pede o valor ou uma imagem mais legível antes de apresentar o total.
- [ ] As evidências mostram a imagem enviada, a pergunta, os campos extraídos e a resposta de cada execução. O cenário registra a configuração usada para estimar o transporte.
