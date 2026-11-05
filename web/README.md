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
- Iniciar uma conversa pelo bloco de destaque na abertura, digitando uma mensagem ou escolhendo uma sugestão rápida. O botão Chat também fica no menu e no cabeçalho, inclusive no celular e nas outras telas. Em modo `local`, a API consulta o catálogo e conversa pelo Ollama, com `qwen3:8b` configurável, histórico salvo neste navegador e roteiro por dias/períodos. O modo `rules` mantém os filtros anteriores.

- Abrir o chat pela aba Chat ou pela rota `#chat`, ocupando toda a seção disponível, sem o título “Bora encontrar seu rolê?”. O campo de envio fica fixo na parte inferior e as mensagens têm rolagem própria.
- Criar uma Nova conversa e retomar conversas anteriores pelo Histórico, salvo neste navegador. No desktop o painel pode ser recolhido; no celular abre sob demanda. Cada conversa mantém seu próprio contexto, inclusive ao recarregar a página ou receber uma resposta depois de trocar de conversa.

O orçamento e a reserva são mensais e valem para todo o grupo. Os cálculos usam centavos inteiros; o maior valor da faixa é usado para a entrada. O saldo de cada mês desconta apenas seus passeios. Alterações no perfil são recusadas se tornarem um mês já planejado mais caro que o limite. Datas passadas e registros incompatíveis são descartados ao restaurar o estado.

## Supabase

O site consulta os passeios publicados pela Data API, usando URL, chave pública e `catalogTable` em [dist/config.mjs](dist/config.mjs). A tabela pode ser `passeios` ou `passeios_catalogo`; escolher aquela validada no projeto remoto e configurar a mesma tabela na API. A leitura real de `passeios` respondeu HTTP 200 com 10 registros publicados; `passeios_catalogo` respondeu HTTP 404. O [guia do banco](../supabase/README.md) orienta a aplicação das migrações pelo SQL Editor.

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
- A agenda valida datas livres e conflitos; não valida horário real de funcionamento.
- A integração Supabase somente lê o catálogo publicado. A API própria implementa a conversa com IA local e valida as sugestões de roteiro. Não há autenticação, gravação das escolhas no banco, mapas ou previsão do tempo. Transporte e distâncias continuam fictícios mesmo com passeios do banco; o roteiro do LLM totaliza somente entradas e não altera a agenda.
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
    conversations.mjs   # Histórico local e restauração de conversas independentes
    cinema-references.mjs # Referências de sessões preservadas nas conversas
    model.mjs           # Regras de agenda e cálculo em centavos
    catalogo-demo.json  # Dados fictícios compatíveis com o catálogo
    assets/             # Fotos, fonte, licença e ícone locais
  tests/model.test.mjs   # Testes das regras de negócio
  tests/catalog.test.mjs # Contrato da consulta e falhas de integração
  tests/assistant.test.mjs # Contexto, histórico, erros e roteiro do chat local
  tests/conversations.test.mjs # Persistência, isolamento e respostas tardias
```

`dist/` contém os próprios arquivos-fonte estáticos servidos; não é necessário gerar ou instalar pacotes para executar. `.openai/hosting.json` preserva a identificação reservada no Sites. O protótipo ainda não foi publicado nesse serviço; o envio para a prévia privada depende de autorização.

## Validação

A amostra limitada, junto do histórico de conversas da main, passou em 42 testes do frontend. Na branch isolada a partir da `main`, o Chrome conferiu que “Todos” contém exatamente a união de até seis opções por vibe, transfere no máximo seis registros por página e preserva agenda e favoritos de outras páginas após recarregar. A configuração da `main` retornou 15 passeios em três páginas. Foram verificadas larguras de 1440, 1280, 1100, 1024, 768, 390 e 320 px, sem rolagem horizontal ou erros de JavaScript, além das três colunas no desktop com o menu recolhido.

O histórico e a tela ampliada do chat passaram em 31 testes do frontend. No Chrome isolado, com catálogo e API simulados, foram conferidos criação e retomada de conversas, restauração após recarga, contexto independente, referências, respostas simultâneas e tardias, teclado e armazenamento bloqueado. O layout foi validado entre 320 e 1920 px, nos dois temas, sem rolagem horizontal ou sobreposição do campo de envio com o menu. A inferência real do Ollama não foi revalidada nesta alteração.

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

## Recursos visuais

Logotipo fornecido pela equipe em `dist/assets/bsbora-logo-original.jpg`, preservado sem alterações. A interface enquadra a imagem com CSS: assinatura completa no menu de desktop, símbolo na barra lateral compacta e nome da marca no cabeçalho do celular. A paleta utiliza azul e verde-água da marca; tons mais escuros garantem contraste em botões e textos, com laranja como detalhe secundário.

Capa: [Ponte JK, por Eric Gaba / Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Brasilia_JK_bridge_pano_20101015.jpg), licenciada sob [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/), com enquadramento e sobreposição de cor em CSS. Crédito e licença também aparecem na capa. O arquivo da fotografia é redistribuído sem alteração, sob sua licença original.

Fotos ilustrativas dos cartões: [Unsplash](https://unsplash.com), arquivos via `images.unsplash.com` (identificadores `photo-1441974231531-c6227db76b6e`, `photo-1561214115-f2f134cc4912`, `photo-1470252649378-9c29740c9fa8`, `photo-1414235077428-338989a2e8c0`, `photo-1418065460487-3e41a6c84dc5` e `photo-1489599849927-2ee91cede3ba`). Fotos armazenadas localmente para não depender de servidores de imagem durante o uso. Créditos em `dist/assets/PHOTO-CREDITS.txt`.

Fonte [Plus Jakarta Sans](https://github.com/google/fonts/tree/main/ofl/plusjakartasans), sob SIL Open Font License; licença em `dist/assets/FONT-LICENSE.txt`. Ícones SVG desenhados no próprio código.

## Próxima integração

Completar os dados ausentes do catálogo, avaliar as respostas do modelo local com perguntas da equipe e evoluir a recuperação textual para busca semântica quando necessário. Implementar login e sincronização por usuário, e substituir as simulações de transporte por serviços reais. A API já valida o roteiro sugerido; a agenda persistida ainda existe somente no navegador.
