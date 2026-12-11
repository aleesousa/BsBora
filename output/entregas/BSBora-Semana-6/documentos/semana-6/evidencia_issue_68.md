# Aceite da issue #68 — Chat, pgvector e Financeiro

Ensaio de 1/12/2026 no Chrome 158.0.8127.37 com a aplicação local da revisão `ad85683` da `main`. O backend usou o Supabase da equipe, Ollama local, RapidOCR e os agentes reais de Transporte e Financeiro. A indexação automática ficou desativada durante a conferência de leitura do banco.

## Chat e recuperação vetorial

A pergunta **“Onde fica a Catedral Metropolitana de Brasília?”** foi enviada no chat e repetida em `POST /api/retrieve` com `history: []`. O chat mostrou o endereço cadastrado na Esplanada dos Ministérios, Lote 12, e o link da Catedral. A resposta do chat e o evento `chat_response` têm o mesmo `request_id`, `6032511483064639b2b65e153df6e767`. O log registra `model_called: true` e o modelo `qwen2.5:3b`. [Chat carregando](evidencias/issue-68/01-chat-carregando.png) · [Resposta com fonte](evidencias/issue-68/02-chat-com-fonte.png) · [Logs](evidencias/issue-68/logs.json)

No Swagger da aplicação (`/docs`), o endpoint retornou HTTP 200. **Catedral Metropolitana de Brasília** (`PSS-002`) foi o primeiro resultado, com similaridade **0,686473427432179** e fonte **https://catedral.org.br/**. [Execução no Swagger](evidencias/issue-68/13-retrieve-swagger.png) · [Entrada e resposta de /api/retrieve](evidencias/issue-68/retrieve.json)

No Supabase, uma contagem direta encontrou **138 passeios publicados**. A RPC `buscar_passeios` encontrou **138 vetores válidos** para a tabela `passeios` e o perfil do `embeddinggemma:300m`. A leitura direta de `public.passeios_busca` confirmou as **768 dimensões** do vetor de `PSS-002` e o digest do modelo. A similaridade cosseno recalculada com o vetor armazenado foi **0,686473411954005**, consistente com a RPC. A resposta híbrida da aplicação agrega as contagens de passeios, cinema e eventos. A cobertura de pgvector aqui se refere à tabela `passeios`. [Conferência no Supabase](evidencias/issue-68/supabase-indice.json)

## Planejar com custos

Os dois orçamentos usaram o mesmo cartaz do **Teatro Sesc Garagem**, sessão de **5/12/2026 às 20h**, com **duas pessoas**, saída de **Taguatinga** a partir de **18h** e viagem de **ônibus**. O OCR leu a data, o horário e R$ 20,00 por pessoa. O Planejador conciliou o cartaz com o catálogo e usou uma estimativa de R$ 24,00 para o transporte de ida e volta do grupo. [Cartaz do cenário](cartazes/cartaz_dezembro_completo.png) · [Prévia no formulário](evidencias/issue-68/03-planejador-anexo.png)

| Orçamento do grupo | Ingressos | Transporte do grupo | Total | Resultado no navegador |
| --- | ---: | ---: | ---: | --- |
| R$ 80,00 | 2 × R$ 20,00 = R$ 40,00 | R$ 24,00 | R$ 64,00 | Aprovado. Saldo de **R$ 16,00**. O roteiro indicou saída às 19h32 e chegada às 19h50. [Custos e roteiro](evidencias/issue-68/06-planejador-aprovado.png) · [Passeio em Meu mês](evidencias/issue-68/07-meu-mes-aprovado.png) |
| R$ 50,00 | 2 × R$ 20,00 = R$ 40,00 | R$ 24,00 | R$ 64,00 | Acima do orçamento. Faltaram **R$ 14,00** e a agenda permaneceu vazia. [Custos e valor faltante](evidencias/issue-68/08-planejador-insuficiente.png) · [Meu mês vazio](evidencias/issue-68/09-meu-mes-insuficiente.png) |

Cada orçamento começou com a agenda vazia em um perfil temporário. As duas requisições JSON a `POST /api/agents/planner/planejar` continham o mesmo anexo e só diferiam em `orcamento_centavos`. O roteiro com cartaz usou as regras determinísticas do Planejador para a sessão, com a estimativa do Transporte e o cálculo do Financeiro. [Entradas, respostas HTTP e texto exibido](evidencias/issue-68/navegador.json)

## Erro e nova tentativa

- A primeira requisição com o cartaz completo foi interrompida de propósito no Chrome. A tela exibiu o estado de carregamento, a mensagem **“O planejamento não respondeu. Confira sua conexão e tente novamente.”** e o botão **Buscar novamente**. O clique reenviou o anexo e aprovou o orçamento de R$ 80,00, conforme a tabela. [Carregamento](evidencias/issue-68/04-planejador-carregando.png) · [Erro e botão de nova tentativa](evidencias/issue-68/05-planejador-erro-conexao.png)
- O envio de um arquivo inválido com extensão `.png` retornou `arquivo_invalido`. A interface pediu um arquivo PNG, JPG ou WebP válido. [Aviso de arquivo inválido](evidencias/issue-68/10-planejador-arquivo-invalido.png)
- No controle com um evento fictício ausente do catálogo, o preço cortado retornou `preco_desconhecido`. A tela pediu o valor ou uma imagem mais nítida e deixou o total em aberto. Trocando apenas o cartaz pela versão legível do mesmo evento, o OCR leu R$ 45,00 por pessoa e o Planejador aprovou a estimativa preliminar de R$ 114,00 para o orçamento de R$ 130,00. A inclusão em Meu mês ficou disponível mediante confirmação explícita. [Cartazes sem preço legível](evidencias/issue-68/controle-cartaz-preco-cortado.png) e [com preço legível](evidencias/issue-68/controle-cartaz-preco-legivel.png) · [Aviso](evidencias/issue-68/11-planejador-preco-cortado.png) · [Nova consulta](evidencias/issue-68/12-planejador-preco-restaurado.png)
- Sem origem, a tela apresentou o subtotal conhecido de R$ 40,00 e solicitou o ponto de partida para calcular transporte e total. Após remover o cartaz e informar a origem, o formulário voltou a enviar apenas texto. A API retornou HTTP 200 e o navegador exibiu três opções aprovadas. A seleção de candidatos do agente de Eventos recorreu à regra fixa após rejeitar a seleção do modelo. [Origem ausente](evidencias/issue-68/14-planejador-origem-ausente.png) · [Consulta sem anexo](evidencias/issue-68/15-planejador-sem-anexo.png)

A rodada registra a revisão disponível em 1/12. O cruzamento com as outras frentes e a repetição na revisão de entrega seguem as datas de 3/12 e 4/12 do cronograma da equipe. [Planejamento da Semana 6](README.md) · [Roteiro de demonstração](demonstracao.md)
