# Semana 6 — Aplicação funcional ponta a ponta

**Entrega até segunda-feira, 7/12/2026, às 8h, horário de Brasília.** Enviar os artefatos para a pasta da equipe no Teams, dentro do canal **4_Second Challenge**.

Nesta semana, vamos integrar e validar o BSBora no navegador. A pessoa deve conseguir pedir uma recomendação com fontes e analisar um cartaz em **Planejar com custos**, recebendo uma resposta que considere seu horário, deslocamento e orçamento.

O [entrega da Semana 5](https://github.com/aleesousa/BsBora/blob/b762300fd69e2bc4f7f336fb7c485244f0a4bc65/documentos/semana-5/Entrega/README.md) já registra o envio do cartaz pela interface, o OCR real e os testes dos componentes. A prioridade é repetir a jornada com navegador, API e dependências reais e corrigir as falhas que aparecerem. O fluxo textual recupera evidências para o Ollama. O fluxo com cartaz lê a imagem, cruza os dados com o catálogo e avalia a viabilidade com os agentes. O ensaio deve mostrar onde cada componente participa.

## Cinco frentes de trabalho

| Responsável sugerido | Frente | O que fazer | Evidência de aceite |
| --- | --- | --- | --- |
| **Alexandre** | Interface, RAG, banco vetorial e Financeiro | Validar o chat e **Planejar com custos** no navegador, incluindo anexo, carregamento, mensagens de erro e nova tentativa. Conferir o índice `pgvector` no Supabase e verificar a soma de ingresso e transporte, o saldo e o valor faltante. | Capturas da jornada no navegador, evidência de `/api/retrieve` com similaridade e fonte e resultado financeiro para dois orçamentos no mesmo cenário. |
| **Eduarda** | OCR e avaliação do LLM | Preparar cartazes legível e cortado para uma data futura, validar os campos extraídos e confirmar que o chat chamou o Ollama e usou a fonte recuperada. | Extrações dos dois cartazes e resposta do chat acompanhada do evento `chat_response` com `model_called: true` e o modelo usado. |
| **Isabela** | API, Planejador e monitoramento | Validar o fluxo de texto e imagem na API, desde o OCR até Eventos, Transporte e Financeiro. Conferir `request_id`, duração e resultado nos logs. Exercitar imagem inválida e indisponibilidade de uma dependência. | Resposta do planejamento e logs correlacionados de sucesso e falha, com indicação de eventual fallback e sem credenciais ou conteúdo da entrada. |
| **Larissa** | Transporte e arquitetura | Validar tempo e custo estimados de ida e volta, a compatibilidade do deslocamento com o horário da sessão e o caso de origem ausente. Atualizar o diagrama e a stack da revisão testada. | Resultado do agente de Transporte para o cenário da demonstração e documentação técnica atualizada. [Guia técnico](arquitetura-e-execucao.md) |
| **Breno** | Eventos, implantação e demonstração | Validar a conciliação do cartaz com o catálogo para evento encontrado, ausente ou divergente. Reproduzir a instalação seguindo o guia, executar o roteiro com a equipe e reunir as evidências para o Teams. | Resultados da conciliação com as fontes disponíveis, revisão do Git, instrução de acesso ou endereço da instalação e gravação da jornada. [Roteiro de demonstração](demonstracao.md) |

Na terça, combinem um passeio para o chat e um cenário com cartaz que funcione para conciliação, transporte e orçamento. Na sexta, cruzem os resultados das cinco frentes usando os mesmos dados e a mesma versão da aplicação.

## Cronograma sugerido

Quarta-feira, 2/12, fica livre de atividades da equipe.

| Data | Trabalho | Resultado esperado |
| --- | --- | --- |
| Terça, 1/12 | Alinhar as cinco frentes, preparar o ambiente comum e ensaiar o chat e o anexo com a configuração atual. | Lista de falhas de integração, com responsável e ordem de correção. |
| Sexta, 4/12 | Preparar o ambiente, corrigir falhas dos fluxos principais, implantar na Azure, validar o endereço publicado e enviar as evidências e a gravação ao Teams. [Planejamento do deploy na Azure](planejamento-deploy-azure.md) | Endereço validado ou contingência acionada, com o pacote disponível no canal **4_Second Challenge**. |

## Checklist de entrega

- [ ] Aplicação funcional com os sete componentes obrigatórios validados.
- [ ] Arquitetura de alto nível, stack e instruções para executar e implantar. [Guia técnico](arquitetura-e-execucao.md)
- [ ] Demonstração da jornada no navegador, da solicitação à resposta final. [Roteiro de demonstração](demonstracao.md)
- [ ] Evidências de integração do RAG e pgvector das semanas 2 e 3, dos agentes da semana 4 e do fluxo com cartaz da semana 5.
- [ ] Revisão do código, documentação, demonstração e evidências reunidas e enviadas para a pasta da equipe no Teams.
