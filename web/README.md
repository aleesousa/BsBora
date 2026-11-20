# Protótipo web do BSBora

Interface responsiva em HTML, CSS e JavaScript, sem dependências de execução e sem etapa de build. Funciona no navegador do computador ou do celular.

Prévias: [desktop](previews/desktop.png), [desktop com menu recolhido](previews/desktop-recolhido.png) e [celular](previews/celular.png).

## Executar localmente

Para usar o chat com LLM local, configurar a [API FastAPI e o Ollama](../backend/README.md). Depois, com o ambiente Python ativado, executar na raiz:

```sh
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Abrir **http://127.0.0.1:8000**. A API serve os mesmos arquivos estáticos de `dist/`. Abrir `index.html` diretamente pelo Finder não permite carregar o catálogo com `fetch`.

Para usar somente o protótipo por regras, definir `assistantMode: 'rules'` em `dist/config.mjs` e executar `python3 -m http.server 4173 --directory web/dist`. Nesse modo não há inferência de LLM. No modo `local`, falhas da API são informadas sem substituição automática por filtros.

Com FastAPI também em execução na porta `8000`, o chat local funciona nas origens `http://localhost:4173` e `http://127.0.0.1:4173`: a chamada é direcionada à API na porta `8000`. Em outros endereços, `assistantEndpoint` continua sendo usado conforme configurado.

## O que pode ser demonstrado

- Explorar seis experiências fictícias; buscar e filtrar por categoria, região, gratuidade, ambiente e adequação infantil confirmada no exemplo.
- Ver detalhes, regras de preço, justificativa por regras e hipóteses da estimativa de transporte.
- Editar nome, região de partida, interesses, grupo, transporte, orçamento mensal e reserva.
- Marcar dias livres, navegar entre meses e incluir passeios em manhã, tarde ou noite, sem conflito de período.
- Gerar sugestões por regras para dias livres, respeitando interesses, orçamento e adequação infantil quando solicitada.
- Acompanhar gastos por mês, remover passeios e baixar um roteiro em texto.
- Salvar favoritos e restaurar as escolhas com `localStorage`, quando permitido pelo navegador.
- Usar o tema escuro por padrão e alternar para o claro pelo botão de sol/lua no cabeçalho. A preferência é salva neste navegador, quando o armazenamento está disponível.
- Recolher e expandir a barra lateral pelo botão ao lado da marca no topo da barra expandida; quando recolhida, o botão fica abaixo do símbolo. O menu recolhido mantém os atalhos por ícone, libera espaço para mais passeios por linha e salva a escolha no navegador. Em telas menores, o menu se adapta automaticamente; no celular, continua na parte inferior.
- Iniciar uma conversa pelo bloco de destaque na abertura, digitando uma mensagem ou escolhendo uma sugestão rápida. O botão Chat também fica no menu e no cabeçalho, inclusive no celular e nas outras telas. Em modo `local`, a API consulta o catálogo e conversa pelo Ollama, com `qwen3:8b` configurável, histórico por conversa salvo neste navegador e roteiro por dias/períodos. O modo `rules` mantém os filtros anteriores.
- Abrir o chat em uma tela própria pela rota `#chat`, com a aba ativa no menu e rolagem nas mensagens. A conversa permanece ao alternar entre as telas; voltar e avançar no navegador também funcionam. Os atalhos da abertura e do cabeçalho levam à mesma tela.
- Criar novas conversas e retomar as anteriores pelo botão Histórico no chat. As mensagens e as referências de cinema são salvas neste navegador, separadas por catálogo e modo do assistente. O contexto da IA usa as últimas doze mensagens respondidas com sucesso da conversa selecionada. No celular, o histórico abre sob demanda; no desktop, pode ser recolhido para ampliar a leitura.
- Abrir o botão de três pontos no chat para excluir a conversa atual, com confirmação, ou baixar seu último roteiro pronto em `.txt`, incluindo datas, valores, fontes e avisos. O download fica indisponível antes de um roteiro ser gerado e enquanto a IA responde. Roteiros gerados passam a ser salvos com a conversa para download após recarregar. A exclusão preserva as outras conversas e descarta respostas pendentes da conversa apagada.
- Consultar roteiros sugeridos pela IA em texto, com datas como “14 de novembro de 2026”, períodos, passeios, custos e fontes. Pedir “marque esse passeio no dia 14 à tarde” gera o roteiro e o adiciona em “Meu mês”, sem marcar o calendário manualmente. A interface valida horários, adequação infantil, conflitos e orçamento com transporte antes de salvar o roteiro inteiro. Datas em outro mês consultam automaticamente o contexto correto. Pedidos de sugestão continuam informativos.
- Fazer perguntas como “qual dia cai 14/11?”, “amanhã”, “quais são meus dias livres?” ou “quais os sábados de novembro?” para receber uma lista de datas com dia numérico, mês por extenso e ano numérico, mesmo sem roteiro. A consulta não altera os dias livres nem adiciona passeios à agenda.

O orçamento e a reserva são mensais e valem para todo o grupo. Os cálculos usam centavos inteiros; o maior valor da faixa é usado para a entrada. O saldo de cada mês desconta apenas seus passeios. Alterações no perfil são recusadas se tornarem um mês já planejado mais caro que o limite. Datas passadas e registros incompatíveis são descartados ao restaurar o estado.

## Planejar com custos — Agente Financeiro

Abra **Planejar com custos** no chat ou junto ao orçamento, ou acesse
`http://127.0.0.1:8000/#financeiro`. Essa área consulta as duas fases do Planejador
e a avaliação financeira completa, incluindo entradas, ida/volta, alimentação e
extras. No chat, um pedido como “Monte um roteiro cultural para amanhã” aciona os mesmos agentes. O roteiro sugerido e os tempos de resposta aparecem na conversa.

- Data, origem, participantes, transporte e teto são declarados para o passeio;
  as preferências atuais fornecem os valores iniciais quando disponíveis.
- Declare todos os gastos adicionais. Valor vazio significa desconhecido;
  gratuidade confirmada usa zero. Cada gasto identifica cobrança por pessoa/grupo
  e se o valor foi confirmado ou é uma estimativa.
- Opções aprovadas exibem itens, incidências, fontes, estimativas e total previsto.
  Opções caras ou incompletas ficam nas outras avaliações, sem botão de seleção.
  Se faltar custo, o subtotal conhecido é apresentado como parcial, com pendências.
- **Escolher e ver roteiro** preserva o `session_id` e chama o detalhamento. Os
  custos são reavaliados; a alternativa de chuva tem sua própria composição.
- Há estados de espera, cancelamento, erro e nova tentativa. Mudança no formulário
  ou saída da tela invalida respostas pendentes. Sessão expirada/reiniciada ou
  aprovação perdida pede novas opções, sem reutilizar o roteiro anterior.
- Resultados com agentes mock ou LLM fake são identificados como demonstração.
  O roteiro dessa área não é gravado automaticamente na agenda mensal.

`plannerEndpoint` em `dist/config.mjs` define o endereço das duas fases. Nas
origens locais da porta `4173`, o padrão usa a API na porta `8000`, como o chat.
Sessões ficam em memória no backend: use um worker; após reinício/recarregamento,
busque novas opções. A aritmética financeira é feita no servidor; o navegador
rejeita custos inválidos, aprovações contraditórias e inteiros sem precisão segura.

Prévia com serviços simulados: [desktop](previews/financeiro-desktop.png) e
[celular](previews/financeiro-celular.png). A validação controlada incluiu Chrome
em 1440 px e 390 px, teclado, foco, temas claro/escuro e ausência de overflow.

## Supabase

O site consulta as fontes publicadas pela Data API, usando URL, chave pública e `catalogTables` em [dist/config.mjs](dist/config.mjs). A configuração atual é `['passeios', 'sessoes_cinema']`; a API usa `SUPABASE_CATALOG_TABLES=passeios,sessoes_cinema`. Assim, natureza, cultura e os demais passeios continuam disponíveis junto dos cinemas. As fontes aceitas são `passeios`, `passeios_catalogo` e `sessoes_cinema`. Para combinar fontes já publicadas, usar a mesma lista no site e no backend. `catalogTable` continua aceito quando não há lista. As validações anteriores de `passeios` documentadas abaixo são históricas. O [guia do banco](../supabase/README.md) orienta a aplicação das migrações pelo SQL Editor.

As sessões usam um adaptador próprio em [dist/cinema.mjs](dist/cinema.mjs). A seção “Principais Passeios” consulta até seis registros da vibe selecionada; quando há menos, mostra os disponíveis. “Todos” reúne somente a soma dessas mesmas amostras, com no máximo 36 passeios nas seis vibes atuais. O total e a quantidade de páginas também consideram apenas essa seleção, sem liberar o restante do catálogo pela paginação. Em “Todos”, cada página consulta até seis registros, com navegação numérica abaixo dos cards e grade de três colunas por duas linhas no desktop. Telas menores adaptam a quantidade de colunas. `limit`, `offset`, filtros e contagem são aplicados pela Data API: o navegador recebe a página solicitada, sem carregar o catálogo completo ou antecipar outras páginas. Consultas `HEAD` obtêm as contagens sem transferir registros. Cada contagem é limitada a seis por vibe antes de calcular o total de “Todos”. A paginação percorre essa amostra na ordem das vibes; dentro de cada vibe, segue a ordem das fontes configuradas e a ordenação estável de cada fonte. A soma dos dados transferidos para renderizar uma página continua limitada a seis registros, inclusive quando ela cruza vibes ou fontes.

Favoritos são consultados pelos códigos salvos, com os mesmos limites de exibição. A restauração da agenda busca somente seus códigos, em lotes de até seis, para preservar o orçamento entre páginas e recargas. O filtro de local aceita digitação e oferece sugestões dos locais já carregados, além das regiões no catálogo de passeios; não precisa carregar todas as sessões para listar cinemas. Os cartões identificam data, horário, cinema e Ingresso.com. Somente sessões publicadas que ainda não começaram aparecem, no horário de Brasília. O catálogo não depende de acrescentar `publicado` ao CSV local.

Quando somente cinema está habilitado, os atalhos sugerem consultas de programação e as preferências iniciais incluem entretenimento. As respostas informativas do chat exibem as sessões retornadas em `cinema_references`, com horários, inteira por pessoa, condições e link da Ingresso.com. Os valores são preenchidos pelo servidor a partir dos registros consultados.

As respostas atuais usam `place_references` para exibir até três locais distintos de qualquer categoria em “Locais encontrados”, com descrição, região, endereço, funcionamento, preço e fonte. O histórico preserva esses resultados ao recarregar. Referências antigas de cinema continuam visíveis, e respostas com os dois formatos exibem somente os locais para evitar duplicação. O modelo recebe instruções para relacionar as características cadastradas ao pedido, inclusive quando o usuário procura locais parecidos.

Na agenda, a sessão só pode ser adicionada na sua data e no seu período cadastrado; o diálogo informa qual dia marcar como livre quando necessário. O orçamento usa a inteira com taxa online. A meia é identificada como estimativa, e preço desconhecido impede inclusão. Classificação etária permanece informativa; a adequação infantil e a RA não são inferidas. O assistente consulta as mesmas fontes, com busca textual e filtros para cinema e busca vetorial para passeios. Os resultados combinados não substituem uma fonte com erro silenciosamente.

Após aplicar o SQL, o catálogo começa vazio. Importar registros revisados pelo Table Editor e marcar `publicado = true` para exibi-los. O [guia do banco](../supabase/README.md) detalha a configuração e as permissões. Erros e respostas vazias não são substituídos por dados fictícios.

Para demonstrar os seis exemplos, trocar `catalogSource` para `'demo'` em `dist/config.mjs`. Preferências, favoritos e planos continuam no navegador, separados entre o modo demo e cada projeto Supabase. Login e sincronização por usuário ainda não estão implementados.

## Amostra de passeios

A seção “Principais Passeios” mostra até seis opções por vibe. “Todos” reúne somente a soma dessas seleções: no máximo 36 passeios nas seis vibes atuais, ou menos quando não há seis opções. A navegação numérica percorre essa amostra em páginas de seis cards, com três colunas por duas linhas no desktop e adaptação em telas menores. O menu recolhido mantém as três colunas no desktop.

Filtros, contagens e paginação são aplicados pela Data API. Consultas `HEAD` contam os publicados sem transferir registros; cada contagem é limitada a seis antes de calcular o total de “Todos”. Cada página transfere no máximo seis registros, inclusive ao cruzar vibes ou fontes. A ordem das fontes configuradas e a ordenação dentro de cada fonte definem quais registros entram na seleção. A configuração de fontes permanece independente desta alteração.

Favoritos são consultados pelos códigos salvos. A restauração da agenda busca somente seus passeios, em lotes de até seis, para preservar o orçamento entre páginas e recargas. O filtro de região aceita digitação e oferece sugestões sem carregar todo o catálogo. A busca da LLM permanece no backend e continua consultando o catálogo publicado, independentemente da amostra da interface.

## Dados e limitações

`dist/catalogo-demo.json` mantém os campos do catálogo SQL, com `publicado: false`. **Todos os seis locais são inventados**; preços, distâncias, regras de entrada e adequação infantil são cenários de demonstração. A data do registro representa a criação do exemplo, não uma verificação de visitação. Não importar estes dados no catálogo real. As fotos são ilustrativas e não representam os locais fictícios.

- `null` permanece desconhecido: não há conversão de preço desconhecido em gratuidade, nem inferência de acessibilidade, horários ou adequação infantil.
- Ônibus: R$ 5 por pessoa por trecho; carro: 10 km/L, combustível R$ 6,50/L e estacionamento R$ 5; aplicativo: R$ 8 + R$ 2,10/km por trecho. Todos são valores **fictícios**, sem consulta a tarifas ou cotações. Ida e volta estão incluídas. Carro e aplicativo consideram até quatro pessoas por veículo.
- A distância sintética varia com o passeio e a região de partida, sem mapas ou cálculo real de rotas. Alimentação e extras não estão incluídos.
- A agenda valida datas livres e conflitos; sessões de cinema também respeitam data e período fixos. Ainda não calcula conflitos pela duração completa, deslocamento ou funcionamento dos demais passeios.
- A integração Supabase somente lê o catálogo publicado. A API própria implementa a conversa com IA local e valida as sugestões de roteiro. Não há autenticação, gravação das escolhas no banco, mapas ou previsão do tempo. Transporte e distâncias continuam fictícios mesmo com passeios do banco. O roteiro do LLM totaliza entradas; na inclusão solicitada pelo chat, a interface valida também o transporte simulado e salva a agenda neste navegador.
- O estado pertence ao navegador e à origem do site. Outro dispositivo, outro endereço ou uma janela privada terá escolhas independentes. Se o armazenamento for bloqueado, a aplicação continua na sessão e informa a limitação.

## Estrutura

```text
web/
  dist/
    index.html          # Estrutura semântica, navegação e diálogos
    styles.css          # Estilos e responsividade
    theme.js            # Tema escuro/claro e preferência local antes da renderização
    sidebar.js          # Menu recolhível e preferência local antes da renderização
    app.mjs             # Interface, filtros e persistência local
    config.mjs          # Fonte do catálogo, URL e chave pública Supabase
    catalog.mjs         # Consulta de publicados, erros e modo demonstração
    assistant.mjs       # Contrato HTTP, contexto e formatação do roteiro do LLM local
    conversations.mjs   # Histórico local, conversas independentes e restauração
    model.mjs           # Regras de agenda e cálculo em centavos
    catalogo-demo.json  # Dados fictícios compatíveis com o catálogo
    assets/             # Fotos, fonte, licença e ícone locais
  tests/model.test.mjs   # Testes das regras de negócio
  tests/catalog.test.mjs # Contrato da consulta e falhas de integração
  tests/assistant.test.mjs # Contexto, histórico, erros e roteiro do chat local
  tests/conversations.test.mjs # Persistência, isolamento e restauração das conversas
```

`dist/` contém os próprios arquivos-fonte estáticos servidos; não é necessário gerar ou instalar pacotes para executar. `.openai/hosting.json` preserva a identificação reservada no Sites. O protótipo ainda não foi publicado nesse serviço; o envio para a prévia privada depende de autorização.

## Validação

Após integrar a `main` no PR da amostra por vibe, passaram 47 testes do frontend e 197 do backend, além da verificação de sintaxe dos dez módulos/scripts e `git diff --check`. No Chrome isolado, com as fontes reais de passeios e cinema, “Todos” reuniu 21 registros em quatro páginas, exatamente a união de até seis por vibe, transferindo no máximo seis registros por página. Foram conferidos cartões e detalhes de cinema, navegação para o chat, histórico, nova conversa e retorno ao catálogo. A grade manteve três colunas no desktop com o menu recolhido e não apresentou rolagem horizontal entre 320 e 1440 px nem erros de JavaScript. A inferência do Ollama não foi revalidada nesta integração.

O chat com histórico passou em 47 testes do frontend. No Chrome isolado, com catálogo de demonstração e API simulados somente para o teste, foram conferidos criação e retomada de conversas, persistência após recarga, referências de cinema, contexto isolado por conversa, respostas simultâneas e tardias, navegação entre abas, teclado e armazenamento bloqueado. O chat ocupa toda a seção, sem o título “Bora encontrar seu rolê?”, com rolagem nas mensagens e histórico recolhível. Foram validadas larguras de 320 a 1920 px nos dois temas, sem rolagem horizontal, rolagem da página ou sobreposição do campo de envio com o menu. Esta alteração não revalidou a inferência real do Ollama.

A limitação por vibe e a paginação passaram em 40 testes do frontend. A correção da amostra de “Todos” foi conferida no banco real: 21 passeios em quatro páginas, exatamente a união de Natureza (3), Cultura (6), Gastronomia (1), Esporte (1), Entretenimento (6) e Outros (4), sem erros de JavaScript ou rolagem horizontal em 1440 e 390 px. Os testes também verificam que milhares de registros de uma categoria não aumentam sua amostra além de seis. No Chrome isolado com o Supabase real, foram conferidos seis registros por página, até seis por vibe, consulta sob demanda da segunda página, favoritos entre páginas e retorno à primeira página. A configuração combinando passeios e cinema também foi validada, incluindo a restauração da agenda e dos favoritos após recarga com registros de outras páginas e a busca com ou sem acentos. A grade manteve três colunas em desktop, inclusive com o menu recolhido. Foram conferidas larguras de 1440, 1280, 1100, 1024, 768, 390 e 320 px, sem rolagem horizontal ou erros de JavaScript. As verificações históricas de carregamento integral e “Mostrar mais opções” abaixo descrevem a versão anterior.

A adaptação para cinema passou em 197 testes do backend e 37 do frontend. A leitura pública da tabela remota, o chat com o Ollama real e o catálogo com mais de 3.700 sessões futuras foram exercitados em 05/11/2026. No Chrome isolado, foram conferidos 24/48 cartões, busca por cinema, favoritos, inclusão de sessão na data/período fixos e três referências no chat. As telas de catálogo e chat não tiveram erros de JavaScript nem rolagem horizontal em 1440 e 390 px. As verificações históricas abaixo não substituem testes adicionais de acessibilidade e de conflitos pela duração completa.

Com Node.js instalado, na pasta `web/`:

```sh
node --check dist/app.mjs
node --check dist/model.mjs
node --check dist/theme.js
node --check dist/sidebar.js
node --check dist/catalog.mjs
node --check dist/config.mjs
node --test tests/*.test.mjs
```

Os testes cobrem regras de orçamento e agenda, preços desconhecidos, contrato da consulta Supabase, respostas vazias, falhas de acesso, configuração inválida, separação de armazenamento e contrato do chat local. As verificações visuais abaixo são do protótipo anterior à integração com LLM; a nova integração foi verificada por testes automatizados de contrato e backend, sem nova execução em navegador nesta etapa.

Os fluxos anteriores no Chrome passaram nas larguras 1512, 1280, 1024, 768, 390 e 375 px, sem rolagem horizontal. Foram exercitados filtros, estado vazio, favoritos, restauração após recarregar, inclusão e remoção, conflitos, mudança de preferências, download do roteiro, separação entre meses, sugestões e assistente por regras. O uso com `localStorage` bloqueado também foi verificado.

Na integração Supabase anterior, o Chrome validou catálogo publicado com respostas simuladas, categoria Outros, fonte nos detalhes, favoritos e agenda com restauração, imagens, celular de 390 px sem overflow, catálogo vazio, tabela ausente e modo demo. Nesta etapa, a leitura real confirmou 10 registros publicados; o chat foi exercitado por HTTP com esses dados e o Qwen local. Nenhum dado foi gravado no Supabase.

A auditoria automática com axe-core não apontou violações WCAG A/AA nas telas inicial (desktop e celular) e nos diálogos de preferências e informações. Ela não substitui uma avaliação completa com leitores de tela.

O destaque do chat foi conferido no Chrome em 1512, 1280, 1024, 900, 768, 500, 390, 375 e 320 px, sem rolagem horizontal. Com o catálogo de demonstração simulado apenas no navegador de teste, foram validados sugestões rápidas, envio por Enter, continuidade e reabertura da conversa, foco no campo, fechamento por Escape, acesso por Favoritos e Meu mês e aparência nos dois temas. Os estados de carregamento e falha do catálogo também foram simulados: o chat permanece acessível e informa a indisponibilidade sem erro de JavaScript. As prévias acima mostram esse modo de demonstração; a configuração de produção continua usando o Supabase.

O menu recolhível foi conferido no Chrome em 15 larguras entre 320 e 1650 px, nos estados expandido e recolhido quando disponíveis, sem rolagem horizontal. Foram verificados teclado, foco, nomes acessíveis dos ícones, restauração dos dois estados ao recarregar, navegação, chat, preferências, temas claro/escuro e armazenamento bloqueado. Em 1512 px, recolher o menu libera 144 px para o conteúdo e aumenta a grade de três para quatro passeios por linha.

A tela dedicada do chat foi validada no Chrome em 1440, 1024, 768, 500, 390 e 320 px, nos dois temas, sem rolagem horizontal nem sobreposição do campo de envio com o menu. Foram conferidos os acessos pelo menu, cabeçalho, formulário inicial e sugestões rápidas, envio por Enter, preservação da conversa, voltar/avançar e acesso direto por `#chat`. Com catálogo e API simulados somente no navegador de teste, foram verificados erro no catálogo e chegada de resposta após sair do chat, sem mudar a tela ou o foco. Os 24 testes existentes passaram; esta alteração não revalidou a inferência real do Ollama.

O HTML identifica a versão de `app.mjs` e `styles.css` na URL para evitar reutilizar arquivos anteriores à tela dedicada. A combinação do HTML novo com o JavaScript anterior reproduziu um erro de inicialização que impedia a troca das abas. Após versionar os arquivos, a navegação e Preferências foram conferidas no servidor real em `http://127.0.0.1:8000/`, em desktop e celular, incluindo recarga e simulação da versão antiga em cache.

A apresentação das datas no chat usa texto, no formato “14 de novembro de 2026”, tanto nas consultas quanto nas etapas do roteiro. Foi conferida no Chrome com consultas à API real e roteiro simulado, navegação entre abas e larguras de 1440, 390 e 320 px, sem calendário na resposta, rolagem horizontal ou erros de JavaScript. Os 32 testes do frontend e 56 testes do assistente/consultas de datas passaram.

## Recursos visuais

Logotipo fornecido pela equipe em `dist/assets/bsbora-logo-original.jpg`, preservado sem alterações. A interface enquadra a imagem com CSS: assinatura completa no menu de desktop, símbolo na barra lateral compacta e nome da marca no cabeçalho do celular. A paleta utiliza azul e verde-água da marca; tons mais escuros garantem contraste em botões e textos, com laranja como detalhe secundário.

Capa: [Ponte JK, por Eric Gaba / Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Brasilia_JK_bridge_pano_20101015.jpg), licenciada sob [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/), com enquadramento e sobreposição de cor em CSS. Crédito e licença também aparecem na capa. O arquivo da fotografia é redistribuído sem alteração, sob sua licença original.

Fotos ilustrativas dos cartões: [Unsplash](https://unsplash.com), arquivos via `images.unsplash.com` (identificadores `photo-1441974231531-c6227db76b6e`, `photo-1561214115-f2f134cc4912`, `photo-1470252649378-9c29740c9fa8`, `photo-1414235077428-338989a2e8c0`, `photo-1418065460487-3e41a6c84dc5` e `photo-1489599849927-2ee91cede3ba`). Fotos armazenadas localmente para não depender de servidores de imagem durante o uso. Créditos em `dist/assets/PHOTO-CREDITS.txt`.

Fonte [Plus Jakarta Sans](https://github.com/google/fonts/tree/main/ofl/plusjakartasans), sob SIL Open Font License; licença em `dist/assets/FONT-LICENSE.txt`. Ícones SVG desenhados no próprio código.

## Próxima integração

Completar os dados ausentes do catálogo, avaliar as respostas do modelo local com perguntas da equipe e evoluir a recuperação textual para busca semântica quando necessário. Implementar login e sincronização por usuário, e substituir as simulações de transporte por serviços reais. A API já valida o roteiro sugerido; a agenda persistida ainda existe somente no navegador.
