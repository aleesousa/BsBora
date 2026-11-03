# Protótipo web do BSBora

Interface responsiva em HTML, CSS e JavaScript, sem dependências de execução e sem etapa de build. Funciona no navegador do computador ou do celular.

Prévias: [desktop](previews/desktop.png) e [celular](previews/celular.png).

## Executar localmente

Na raiz do repositório:

```sh
python3 -m http.server 4173 --directory web/dist
```

Abrir **http://localhost:4173**. Usar um servidor HTTP: abrir `index.html` diretamente pelo Finder não permite carregar o catálogo com `fetch`.

## O que pode ser demonstrado

- Explorar seis experiências fictícias; buscar e filtrar por categoria, região, gratuidade, ambiente e adequação infantil confirmada no exemplo.
- Ver detalhes, regras de preço, justificativa por regras e hipóteses da estimativa de transporte.
- Editar nome, região de partida, interesses, grupo, transporte, orçamento mensal e reserva.
- Marcar dias livres, navegar entre meses e incluir passeios em manhã, tarde ou noite, sem conflito de período.
- Gerar sugestões por regras para dias livres, respeitando interesses, orçamento e adequação infantil quando solicitada.
- Acompanhar gastos por mês, remover passeios e baixar um roteiro em texto.
- Salvar favoritos e restaurar as escolhas com `localStorage`, quando permitido pelo navegador.
- Usar o tema escuro por padrão e alternar para o claro pelo botão de sol/lua no cabeçalho. A preferência é salva neste navegador, quando o armazenamento está disponível.
- Conversar com um assistente de demonstração que filtra o catálogo por regras; não utiliza LLM ou RAG.

O orçamento e a reserva são mensais e valem para todo o grupo. Os cálculos usam centavos inteiros; o maior valor da faixa é usado para a entrada. O saldo de cada mês desconta apenas seus passeios. Alterações no perfil são recusadas se tornarem um mês já planejado mais caro que o limite. Datas passadas e registros incompatíveis são descartados ao restaurar o estado.

## Dados e limitações

`dist/catalogo-demo.json` mantém os campos do catálogo SQL, com `publicado: false`. **Todos os seis locais são inventados**; preços, distâncias, regras de entrada e adequação infantil são cenários de demonstração. A data do registro representa a criação do exemplo, não uma verificação de visitação. Não importar estes dados no catálogo real. As fotos são ilustrativas e não representam os locais fictícios.

- `null` permanece desconhecido: não há conversão de preço desconhecido em gratuidade, nem inferência de acessibilidade, horários ou adequação infantil.
- Ônibus: R$ 5 por pessoa por trecho; carro: 10 km/L, combustível R$ 6,50/L e estacionamento R$ 5; aplicativo: R$ 8 + R$ 2,10/km por trecho. Todos são valores **fictícios**, sem consulta a tarifas ou cotações. Ida e volta estão incluídas. Carro e aplicativo consideram até quatro pessoas por veículo.
- A distância sintética varia com o passeio e a região de partida, sem mapas ou cálculo real de rotas. Alimentação e extras não estão incluídos.
- A agenda valida datas livres e conflitos; não valida horário real de funcionamento.
- Não há autenticação, backend, Supabase conectado, dados em tempo real, mapas, previsão do tempo ou integração de IA nesta entrega. Nada é enviado para uma conta ou banco remoto pela aplicação.
- O estado pertence ao navegador e à origem do site. Outro dispositivo, outro endereço ou uma janela privada terá escolhas independentes. Se o armazenamento for bloqueado, a aplicação continua na sessão e informa a limitação.

## Estrutura

```text
web/
  dist/
    index.html          # Estrutura semântica, navegação e diálogos
    styles.css          # Estilos e responsividade
    theme.js            # Tema escuro/claro e preferência local antes da renderização
    app.mjs             # Interface, filtros e persistência local
    model.mjs           # Regras de agenda e cálculo em centavos
    catalogo-demo.json  # Dados fictícios compatíveis com o catálogo
    assets/             # Fotos, fonte, licença e ícone locais
  tests/model.test.mjs   # Testes das regras de negócio
```

`dist/` contém os próprios arquivos-fonte estáticos servidos; não é necessário gerar ou instalar pacotes para executar. `.openai/hosting.json` preserva a identificação reservada no Sites. O protótipo ainda não foi publicado nesse serviço; o envio para a prévia privada depende de autorização.

## Validação

Com Node.js instalado, na pasta `web/`:

```sh
node --check dist/app.mjs
node --check dist/model.mjs
node --check dist/theme.js
node --test tests/model.test.mjs
```

Os 11 testes cobrem preços desconhecidos, faixas de entrada, transporte para grupos, reserva, teto mensal, datas livres, conflitos e restauração do estado. Os fluxos no Chrome passaram nas larguras 1512, 1280, 1024, 768, 390 e 375 px, sem rolagem horizontal. Foram exercitados filtros, estado vazio, favoritos, restauração após recarregar, inclusão e remoção, conflitos, mudança de preferências, download do roteiro, separação entre meses, sugestões e assistente. O uso com `localStorage` bloqueado também foi verificado.

A auditoria automática com axe-core não apontou violações WCAG A/AA nas telas inicial (desktop e celular) e nos diálogos de preferências e informações. Ela não substitui uma avaliação completa com leitores de tela.

## Recursos visuais

Logotipo fornecido pela equipe em `dist/assets/bsbora-logo-original.jpg`, preservado sem alterações. A interface enquadra a imagem com CSS: assinatura completa no menu de desktop, símbolo na barra lateral compacta e nome da marca no cabeçalho do celular. A paleta utiliza azul e verde-água da marca; tons mais escuros garantem contraste em botões e textos, com laranja como detalhe secundário.

Capa: [Ponte JK, por Eric Gaba / Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Brasilia_JK_bridge_pano_20101015.jpg), licenciada sob [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/), com enquadramento e sobreposição de cor em CSS. Crédito e licença também aparecem na capa. O arquivo da fotografia é redistribuído sem alteração, sob sua licença original.

Fotos ilustrativas dos cartões: [Unsplash](https://unsplash.com), arquivos via `images.unsplash.com` (identificadores `photo-1441974231531-c6227db76b6e`, `photo-1561214115-f2f134cc4912`, `photo-1470252649378-9c29740c9fa8`, `photo-1414235077428-338989a2e8c0`, `photo-1418065460487-3e41a6c84dc5` e `photo-1489599849927-2ee91cede3ba`). Fotos armazenadas localmente para não depender de servidores de imagem durante o uso. Créditos em `dist/assets/PHOTO-CREDITS.txt`.

Fonte [Plus Jakarta Sans](https://github.com/google/fonts/tree/main/ofl/plusjakartasans), sob SIL Open Font License; licença em `dist/assets/FONT-LICENSE.txt`. Ícones SVG desenhados no próprio código.

## Próxima integração

Conectar o catálogo a registros reais na API/Supabase, implementar login e sincronização por usuário e trocar as simulações de transporte e justificativas por serviços reais. Manter no backend as validações de datas e orçamento; as regras no navegador atendem apenas a este protótipo.
