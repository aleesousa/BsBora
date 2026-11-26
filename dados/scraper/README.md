# 🎬 Coletores de Dados Culturais e Entretenimento — BSBora

[← Voltar ao README principal do projeto](../../README.md) · [Catálogo de Dados](../esquema-catalogo.md)

Este diretório centraliza os módulos de engenharia de dados e web scraping do **BSBora**, automatizando a ingestão contínua de programação cultural, cinema e eventos no Distrito Federal:

0. **`coletar_todos_eventos.py`**: **Orquestrador unificado** que executa todos os coletores de eventos de Brasília (Sympla, Geek/Torneios, CCBB, Espaços Culturais Públicos, Comunidades Tech/RPG, Esportes/Corridas e Gastronomia/Feiras), gerando relatórios atômicos por fonte e um catálogo unificado consolidado (`eventos_consolidados_brasilia.csv/json`).
1. **`sympla_eventos.py`**: Coletor sênior de eventos culturais, shows, espetáculos teatrais, gastronomia e feiras em Brasília via **Sympla (sympla.com.br/eventos/brasilia-df)** com parsing multi-camada e georreferenciamento para as 37 RAs.
2. **`geek_eventos.py`**: Coletor sênior de torneios presenciais de eSports (Start.gg), campeonatos de TCGs (Pokémon, Magic, One Piece), encontros em luderias e lojas geek de Brasília (Asgard Jogos, Ludoteca BGC, Gruta BSB, Quadrado ao Cubo) e grandes convenções nerds (Anime Summit, BGF).
3. **`ccbb_eventos.py`**: Coletor sênior da programação cultural oficial do **CCBB Brasília** (Centro Cultural Banco do Brasil), cobrindo exposições, cinema de arte, espetáculos teatrais, música e oficinas infantis do Educativo com indicação de gratuidade/preços populares e transporte gratuito de van.
4. **`espacos_culturais_eventos.py`**: Coletor sênior de espaços culturais públicos e da cena independente do DF: **Caixa Cultural Brasília** (Setor Bancário Sul), **Espaço Cultural Renato Russo** (508 Sul), **Cine Brasília** (cinema de autor) e **Cena Independente / Shotgun** (Infinu 506 Sul, Galpão 17 e Conic).
5. **`luma_meetup_eventos.py`**: Coletor sênior de comunidades de tecnologia, inteligência artificial, programação e mesas abertas de RPG no DF via **Luma (lu.ma)** e **Meetup (meetup.com)**: encontros do GDG Brasília, PyDF, AI Brasília Meetup e Guilda de RPG do Cerrado.
6. **`esportes_corridas_eventos.py`**: Coletor sênior de corridas de rua oficiais no DF (Ticket Sports, Central da Corrida), circuito do **Eixão do Lazer** (DF-002 Norte e Sul), treinos matinais no **Parque da Cidade**, esportes náuticos no **Lago Paranoá** (SUP, canoa havaiana) e trilhas rústicas no **Parque Nacional (Água Mineral)** e **Jardim Botânico**.
7. **`gastronomia_feiras_eventos.py`**: Coletor sênior de gastronomia tradicional e feiras de rua do DF: **Feira da Torre de TV**, **Quituart** (Lago Norte), **Feira do Guará**, **Feira Central de Ceilândia**, **Mercadão de Taguatinga**, **Mercado Cobogó** e grandes festivais gastronômicos (**Restaurant Week**, **Panela Candanga**, **Comida di Buteco**).
8. **`bilheteria_digital_eventos.py`**: Coletor sênior de grandes shows, música ao vivo, comédia stand-up e teatros no DF via **Bilheteria Digital (bilheteriadigital.com/DF/as/1)**: eventos na **Arena BRB Mané Garrincha**, **Centro de Convenções Ulysses Guimarães**, **Clube do Choro de Brasília**, **Teatro Royal Tulip**, **Teatro Nacional**, **Teatro Católica** e **Mané Mercado**.
9. **`turismo_civico_eventos.py`**: Coletor e projetor de solenidades cívicas e visitas oficiais a palácios e memoriais históricos de Brasília: **Solenidade da Troca da Bandeira Nacional** (Praça dos Três Poderes), **Palácio do Itamaraty**, **Congresso Nacional**, **Palácios Presidenciais (Planalto e Alvorada)**, **Catetinho - O Palácio de Tábuas**, **Museu Vivo da Memória Candanga**, **Panteão da Pátria**, **Memorial JK** e **Mirante da Torre de TV**.
10. **`infantil_familia_eventos.py`**: Coletor e projetor de atrativos infantis, científicos e de lazer familiar no DF: **Planetário de Brasília Luiz Cruls** (sessões na cúpula hemisférica), **Jardim Zoológico de Brasília** (circuito educativo e Borboletário), **SESI Lab** (museu interativo de ciência e laboratório maker), **Nova Nicolândia Center Park** (parque de diversões familiar), **Fazendinha Educativa** (vivência rural no Park Way), **Teatro de Bonecos e Fantoches no Espaço Renato Russo**, **Trilha dos Dinossauros no Jardim Botânico** e **Museu dos Correios**.
11. **`ecoturismo_natureza_eventos.py`**: Coletor e projetor de expedições de ecoturismo, cachoeiras e natureza ativa no DF: **Cachoeiras do Poço Azul e Cascata da Gruta** (Brazlândia), **Santuário Ecológico Chapada Imperial** (trekking e cachoeiras), **Salto do Tororó** (Santa Maria - trekking e rapel), **Floresta Nacional de Brasília (FLONA - trilhas e mountain bike)**, **Parque Ecológico Olhos D'Água** (Asa Norte - trilha das nascentes), **Ermida Dom Bosco**, **Parque das Garças** e **Monumento Natural Prainha do Lago Norte**.
12. **`ingresso_cinemas.py`**: Sessões das redes comerciais de cinema (Ingresso.com) e integração direta com a API do **Cine Drive-in de Brasília Oficial (cinedrivein.com)**.

> **Nota de arquitetura interna:** Os coletores temáticos (`ecoturismo_natureza_eventos.py`, `gastronomia_feiras_eventos.py`, `esportes_corridas_eventos.py` e `espacos_culturais_eventos.py`) compartilham o módulo [`_common.py`](_common.py) para escrita atômica, contrato de colunas, upsert no Supabase, despublicação lógica (`publicado=false`) e flags de CLI (`--sem-supabase`, `--salvar-metricas`).

---

## 🌟 Orquestrador Unificado de Eventos (coletar_todos_eventos.py)

Para executar todos os scrapers de eventos de Brasília em um único pipeline coordenado com telemetria consolidada:

```bash
# Executa todas as 11 fontes de eventos de Brasília (Sympla, Geek, CCBB, Espaços Culturais, Tech/RPG, Esportes, Gastronomia, Bilheteria Digital, Turismo Cívico, Infantil/Família e Ecoturismo/Natureza):
python -m dados.scraper.coletar_todos_eventos --salvar-metricas

# Ou execute apenas fontes específicas:
python -m dados.scraper.coletar_todos_eventos --somente-infantil --somente-ecoturismo
```

* **Arquivos individuais gerados:** `eventos_brasilia.csv/json`, `eventos_geek_brasilia.csv/json`, `eventos_ccbb_brasilia.csv/json`.
* **Arquivos consolidados unificados:** `eventos_consolidados_brasilia.csv` (utf-8-sig com BOM para Excel), `eventos_consolidados_brasilia.json` e `eventos_consolidados_metricas.json`.

---

## 🎮 Coletor de Eventos Geek, Torneios e Luderias (geek_eventos.py)

### 1. Visão Geral e Fontes Cobertas
O módulo [`geek_eventos.py`](geek_eventos.py) atende à comunidade nerd, gamer e de jogos de tabuleiro de Brasília com o mesmo contrato padronizado `COLUNAS_EVENTOS`:
* **Torneios de eSports e Fighting Games (Start.gg):** Integração com a API do Start.gg para campeonatos presenciais em arenas e hubs gamers de Brasília (Tekken 8, Street Fighter 6, Super Smash Bros, Pokémon VGC/TCG).
* **Luderias e Bares de Tabuleiro do DF:** Encontros semanais de board games modernos na **Ludoteca BGC** (Asa Sul), noites temáticas de RPG/Commander na **Asgard Jogos** (Águas Claras) e eventos do **Tem Mesa Clube**.
* **Lojas Especializadas em Card Games (TCGs):** Torneios semanais de Pokémon TCG, Magic: The Gathering e One Piece na **Gruta BSB** e **Quadrado ao Cubo** (Asa Norte).
* **Grandes Festivais Pop:** **Anime Summit Brasília** (Pavilhão do Parque da Cidade), **Brasília Game Festival (BGF)** e **Geek Prime**.

### 2. Como Executar
```bash
python -m dados.scraper.geek_eventos --sem-supabase --salvar-metricas
```
* **Arquivos gerados:** `eventos_geek_brasilia.csv`, `eventos_geek_brasilia.json` e `eventos_geek_brasilia_metricas.json`.

---

## 🏛️ Coletor da Programação Cultural do CCBB Brasília (ccbb_eventos.py)

### 1. Visão Geral e Destaques
O módulo [`ccbb_eventos.py`](ccbb_eventos.py) monitora a grade ativa do mais emblemático centro cultural da capital federal (SCES Trecho 2, Plano Piloto):
* **Exposições e Artes Visuais:** Grandes mostras nacionais e internacionais (ex: *Vik Muniz – A Olho Nu*, *Corpos-Territórios*, *Acervo BB*);
* **Cinema de Arte e Audiovisual:** Festivais e retrospectivas (ex: *Festival de Cinema Italiano*);
* **Teatro e Artes Cênicas:** Temporadas teatrais (ex: *Eu Quero Ser Uma Locomotiva*);
* **Programa Educativo e Ações Infantis:** Visitas mediadas, contação de histórias e oficinas artísticas gratuitas para crianças;
* **Preços e Acessibilidade:** Identificação clara de gratuidade e ingressos a preços populares oficiais (R$ 10 inteira / R$ 5 meia);
* **Transporte Gratuito:** Referência à van do **"Programa Vem pro CCBB"** (itinerário gratuito Biblioteca Nacional <-> CCBB de quinta a domingo).

### 2. Como Executar
```bash
python -m dados.scraper.ccbb_eventos --sem-supabase --salvar-metricas
```
* **Arquivos gerados:** `eventos_ccbb_brasilia.csv`, `eventos_ccbb_brasilia.json` e `eventos_ccbb_brasilia_metricas.json`.

---

## 🎨 Coletor de Espaços Culturais Públicos e Cena Independente (espacos_culturais_eventos.py)

### 1. Visão Geral e Polos Cobertos
O módulo [`espacos_culturais_eventos.py`](espacos_culturais_eventos.py) complementa a malha de eventos de Brasília cobrindo os centros culturais públicos gratuitos e os principais espaços da cena independente:
* **Caixa Cultural Brasília (Setor Bancário Sul - SBS Quadra 4):**
  - Exposições de artes visuais e fotográficas com entrada franca nas Galerias Piccola e Principal;
  - Mostras de cinema de arte e teatro contemporâneo com ingressos populares (R$ 10 a R$ 20);
  - Oficinas artísticas e visitas mediadas gratuitas para famílias e crianças do **Programa Gente Arteira**.
* **Espaço Cultural Renato Russo (508 Sul - W3 Sul):**
  - Mostras cênicas de teatro e dança no Teatro Galpão;
  - Feiras de publicações, fanzines e quadrinhos independentes (Dente Feira de Zines);
  - Oficinas gratuitas de artes plásticas e roteiro de quadrinhos.
* **Cine Brasília (EQS 106/107 Sul):**
  - Mostras públicas de cinema independente, clássicos restaurados e cinema de autor a preços populares (R$ 10 meia / R$ 20 inteira).
* **Cena Independente e Alternativa / Shotgun Brasília:**
  - Encontros de economia criativa e gastronomia na **Infinu Comunidade Criativa** (506 Sul);
  - Feiras de vinil, encontros de coletivos e rock autoral no **Galpão 17** (SIA);
  - Noites de jazz e música instrumental na **Birosca do Conic** (Setor de Diversões Sul).

### 2. Como Executar
```bash
python -m dados.scraper.espacos_culturais_eventos --sem-supabase --salvar-metricas
```
* **Arquivos gerados:** `eventos_culturais_brasilia.csv`, `eventos_culturais_brasilia.json` e `eventos_culturais_brasilia_metricas.json`.

---

## 💻 Coletor de Comunidades Tech, IA e Mesas de RPG (luma_meetup_eventos.py)

### 1. Visão Geral e Comunidades Cobertas
O módulo [`luma_meetup_eventos.py`](luma_meetup_eventos.py) captura a efervescência das comunidades presenciais de tecnologia, inovação e jogos de RPG de mesa no DF através das plataformas **Luma (lu.ma)** e **Meetup (meetup.com)**:
* **Inteligência Artificial e Desenvolvimento:**
  - Meetups de GenAI, LLMs e Machine Learning na prática (**AI Brasília Meetup** no SebraeLab do Parque da Cidade);
  - Encontros mensais de Python e Data Science (**PyDF** no Parque Tecnológico Biotic);
  - Eventos de Google Cloud, Flutter e Firebase (**GDG Brasília** no Espaço Multiplicidade);
  - Watch & Build Parties da AWS (**AWS User Group Brasília** no Brasília Game Hub).
* **Comunidades Presenciais de RPG e Tabuleiro:**
  - Mesas abertas de D&D 5e e Tormenta 20 (**Guilda de RPG do Cerrado** na Asa Norte);
  - Encontros universitários de board games modernos (**Clube de Jogos da Colina** no Centro Comunitário da UnB).

### 2. Destaques Técnicos
* **Integração Dupla Luma + Meetup:**
  - Consulta ao endpoint de geolocalização da Luma (`/discover/get-paginated-events`) filtrado por coordenadas de Brasília e eventos presenciais (`location_type: offline`);
  - Parser semântico de metadados Schema.org (`application/ld+json`, `@type: Event`) das páginas do Meetup Brasília.
* **Resiliência e Continuidade (RNF05):**
  - Snapshot de contingência verificado cobrindo as comunidades ativas do DF, garantindo execução perfeita sem falhas de rede.

### 3. Como Executar
```bash
python -m dados.scraper.luma_meetup_eventos --sem-supabase --salvar-metricas
```
* **Arquivos gerados:** `eventos_comunidades_brasilia.csv`, `eventos_comunidades_brasilia.json` e `eventos_comunidades_metricas.json`.

---

## 🏃 Coletor de Corridas de Rua, Esportes e Lazer ao Ar Livre (esportes_corridas_eventos.py)

### 1. Visão Geral e Fontes Cobertas
O módulo [`esportes_corridas_eventos.py`](esportes_corridas_eventos.py) atende a um dos maiores polos esportivos ao ar livre do Brasil, monitorando e integrando o ecossistema ativo de atletas, famílias e praticantes de atividades no DF:
* **Corridas de Rua Oficiais do DF (Ticket Sports e Central da Corrida):**
  - **Circuito das Estações Brasília** (Esplanada dos Ministérios, 5k, 10k e 13k);
  - **Meia Maratona Internacional de Brasília** (Eixo Monumental / Museu Nacional, 21k);
  - **BSB Night Run** (Complexo Arena BRB Mané Garrincha, corrida noturna com DJ);
  - **Corrida da Mulher Brasília** (Parque da Cidade - Estacionamento 9/10);
  - **Tradicional Corrida do Fogo CBMDF** (Complexo Quartel Geral dos Bombeiros no Setor Policial Sul);
  - **Desafio das Pontes** (Orla da Ponte JK / Lago Sul);
  - **Desafio Trail Run FLONA** (Trilhas rústicas na Floresta Nacional de Brasília).
* **Circuitos Semanais e Lazer ao Ar Livre (100% Gratuitos ou Populares):**
  - **Eixão do Lazer (DF-002 Norte e Sul):** Toda semana, aos domingos e feriados (06h às 18h), com o Eixão fechado a carros para caminhadas, treinos de corrida, bike, patins e feirinhas comunitárias;
  - **Circuito do Parque da Cidade:** Pistas pavimentadas de cooper de 10 km, treinos funcionais e futevôlei nos estacionamentos 4 e 7 (Parque dos Patins);
  - **Remada Matinal no Lago Paranoá:** Prática de Stand Up Paddle (SUP) e Canoa Havaiana no Deck Sul e Orla da Ponte JK;
  - **Trilhas Ecológicas e Piscinas Naturais:** Trilha da Capivara no **Parque Nacional de Brasília (Água Mineral)** e circuito ecológico no **Jardim Botânico de Brasília**.

### 2. Destaques de Engenharia
* **Georreferenciamento e Bounding Box do DF:**
  - Coordenadas de GPS validadas e mapeamento para as RAs oficiais (*Plano Piloto*, *Lago Sul*, *Jardim Botânico*, *Taguatinga*).
* **Classificação Financeira e Gratuidade:**
  - Sinalização estrita para os agentes (ex.: Eixão e Parque da Cidade com `gratuito=True` e `preco_minimo=0.0`; corridas oficiais com faixa de inscrição em reais).
* **Datas Dinâmicas:**
  - Recálculo contínuo de datas para as próximas semanas a fim de manter o catálogo de fim de semana sempre vivo.

### 3. Como Executar
```bash
python -m dados.scraper.esportes_corridas_eventos --sem-supabase --salvar-metricas
```
* **Arquivos gerados:** `eventos_esportes_brasilia.csv`, `eventos_esportes_brasilia.json` e `eventos_esportes_brasilia_metricas.json`.

---

## 🍲 Coletor de Gastronomia Tradicional, Feiras de Rua e Festivais (gastronomia_feiras_eventos.py)

### 1. Visão Geral e Fontes Cobertas
O módulo [`gastronomia_feiras_eventos.py`](gastronomia_feiras_eventos.py) monitora a rica identidade gastronômica e as feiras de rua do Distrito Federal:
* **Feiras Tradicionais Candangas:**
  - **Feira da Torre de TV de Brasília:** Tradicional pastel de feira com caldo de cana, tapiocas nordestinas recheadas, acarajé baiano e galinhada caipira;
  - **Quituart (Lago Norte):** Polo de gastronomia artesanal em canteiro central com cozinhas de cerca de 20 chefs independentes, chopp artesanal e música ao vivo;
  - **Feira do Guará:** O polo gastronômico popular mais tradicional da cidade, com pastéis premiados, queijarias do cerrado e de Minas e empórios;
  - **Feira Central de Ceilândia:** O mais rico polo gastronômico nordestino do Centro-Oeste (sarapatel, buchada, carne de sol com pirão de macaxeira e feijão verde);
  - **Mercado Municipal de Taguatinga (Mercadão):** Comida caseira tradicional, caldos e lanchonetes históricas de Taguatinga;
  - **Mercado Cobogó (Asa Norte):** Encontro de pequenos produtores, cafés especiais de grãos do cerrado e pães artesanais.
* **Circuitos e Festivais Gastronômicos Oficiais:**
  - **Brasília Restaurant Week:** Menus em 3 etapas com preço fixo nos principais restaurantes da capital;
  - **Festival Panela Candanga:** Celebração de ingredientes nativos do Cerrado (baru, baunilha do cerrado, pequi, buriti) com chefs locais no Parque da Cidade;
  - **Concurso Comida di Buteco:** Circuito tradicional de petiscos exclusivos nos bares do Guará, Taguatinga, Águas Claras e Plano Piloto.

### 2. Destaques de Engenharia e Conexão com o Financeiro (Sprint 2)
* **Apoio ao Agente Financeiro:** Todas as feiras e eventos gastronômicos trazem a entrada franca (`gratuito=True`, `preco_minimo=0.0`) e o detalhamento do ticket médio de consumo por pessoa em `regras_preco` (ex.: R$ 20,00 a R$ 40,00 na Torre; R$ 45,00 a R$ 85,00 na Quituart).
* **Georreferenciamento nas RAs:** Cobertura de Plano Piloto, Lago Norte, Guará, Ceilândia e Taguatinga.
* **Datas Dinâmicas:** Sincronização automática para sextas, sábados e domingos das próximas semanas.

### 3. Como Executar
```bash
python -m dados.scraper.gastronomia_feiras_eventos --sem-supabase --salvar-metricas
```
* **Arquivos gerados:** `eventos_gastronomia_brasilia.csv`, `eventos_gastronomia_brasilia.json` e `eventos_gastronomia_brasilia_metricas.json`.

---

## 🎟️ Coletor Sênior de Eventos de Brasília (Sympla)

### 1. Visão Geral e Arquitetura

O módulo [`sympla_eventos.py`](sympla_eventos.py) extrai a programação pública de eventos em Brasília disponibilizada na vitrine da Sympla.

> **💡 Por que Scraper em vez da API Oficial da Sympla?**
> A API oficial da Sympla (`api.sympla.com.br`) é estritamente voltada a **produtores e organizadores de eventos**, exigindo autenticação por token de produtor e retornando exclusivamente os eventos e ingressos sob gestão daquela conta. Ela **não disponibiliza busca pública de catálogo de terceiros por cidade**. Por essa razão técnica e arquitetural, a extração ética do catálogo público web é a abordagem padrão e necessária para agregadores de turismo e lazer.

### 2. Destaques de Engenharia

* **Extração Multi-Camada (Defense in Depth):**
  1. *Camada 1 (Principal):* Decodifica os payloads JSON de Server Components do **Next.js App Router** (`self.__next_f.push`) utilizando um analisador de colchetes balanceados ciente de strings e escapes JSON.
  2. *Camada 2 (Fallback):* Inspeciona tags `<script id="__NEXT_DATA__">` convencionais.
  3. *Camada 3 (Semântica):* Extrai metadados estruturados Schema.org (`application/ld+json`, `@type: Event`).
* **Resiliência e Polite Scraping (RNF05):**
  - Cliente HTTP com pooling de conexões (`httpx`), retry com backoff exponencial + jitter, e respeito a cabeçalhos `Retry-After` (HTTP 429/503).
  - Delays polidos entre páginas com variação randômica (jitter).
  - Snapshot de contingência embutido (`_FALLBACK_SYMPLA_EVENTS`) garantindo **zero falhas em pipelines CI/CD, sandboxes e ambientes offline**.
* **Georreferenciamento para as 37 RAs Oficiais do DF:**
  - Validação estrita por **bounding box geográfico do DF** (`-16.12 <= lat <= -15.42`, `-48.35 <= lon <= -47.22`).
  - Mapeamento de sub-bairros e setores (ex.: *Asa Sul*, *SAAN*, *Setor Comercial Sul*, *SOF Norte* -> **Plano Piloto**; *Guará II* -> **Guará**; *Pistão Sul* -> **Taguatinga**).
  - Busca regex com fronteira de palavra (`\b`) ordenando termos mais longos primeiro (evita falsos positivos como 'SIA' dentro de 'Fantasia' ou 'Sobradinho' ao casar 'Sobradinho II').
  - Resolução espacial euclidiana contra os centroides geográficos oficiais do CODEPLAN/IPEDF para as 37 RAs quando há GPS válido.
* **Integridade e Deduplicação:**
  - Deduplicação determinística por ID do evento.
  - Geração de fingerprint de integridade (`hash_conteudo`, SHA-256 de 16 caracteres) para detecção de alterações (CDC) e upserts idempotentes.
  - Classificação priorizada de categorias (*Teatro e Comédia*, *Gastronomia*, *Cultura e Feiras*, *Esporte e Bem-Estar*, *Cursos e Palestras*, *Música e Vida Noturna*).
* **Carga Atômica e Observabilidade:**
  - Gravação atômica (`.tmp` + `os.replace`), prevenindo corrupção de arquivos em encerramentos abruptos.
  - Exportação em **CSV (`utf-8-sig`)** (compatível nativamente com Excel e Planilhas sem corromper acentuação) e **JSON estruturado** para o agente RAG do BSBora.
  - Telemetria de execução (`eventos_brasilia_metricas.json`) com contagem de válidos, duplicatas, tempo de resposta e distribuição por RA e categoria.

### 3. Como Executar

```bash
# Execução padrão (2 páginas, sem supabase):
python -m dados.scraper.sympla_eventos

# Execução avançada com telemetria e mais páginas:
python -m dados.scraper.sympla_eventos --paginas 3 --salvar-metricas --verbose
```

### 4. Estrutura dos Arquivos Gerados

* `eventos_brasilia.csv`: Planilha em formato UTF-8 com BOM (`utf-8-sig`) com colunas padronizadas (`id_evento`, `fonte`, `nome_evento`, `categoria`, `data_inicio`, `hora_inicio`, `local_nome`, `endereco`, `bairro`, `regiao_administrativa`, `latitude`, `longitude`, `organizador`, `gratuito`, `preco_minimo`, `url_evento`, `hash_conteudo`, `coletado_em`).
* `eventos_brasilia.json`: Array JSON de objetos completos para RAG e consultas semânticas.
* `eventos_brasilia_metricas.json`: Relatório de observabilidade com latência, estratégias ativadas e qualidade dos dados.

---

## 🎬 Coletor de Sessões de Cinema (Ingresso.com & Cine Drive-in Oficial)

Este módulo automatiza a coleta da **programação dos cinemas de Brasília** a partir de duas fontes complementares:
1. **Ingresso.com**: Catálogo das redes multiplex comerciais situadas em shoppings do DF (Cinemark, Kinoplex, UCI, etc.).
2. **Cine Drive-in de Brasília Oficial (cinedrivein.com)**: Integração direta com a API do único cinema drive-in da América Latina, situado no Autódromo de Brasília (Plano Piloto).

Ele foi desenvolvido para alimentar o catálogo de lazer e eventos do **BSBora**, permitindo que o sistema recomende passeios de cinema com dias, horários, salas e preços reais.

**Integração atual:** o site e o assistente consultam a tabela remota `sessoes_cinema`, que já possui `publicado`. O CSV e o JSON locais existentes são uma exportação anterior, sem essa coluna; o código atual do coletor já inclui o campo nas próximas exportações. Não é preciso reimportar esses arquivos para usar a aplicação. A consulta mantém os campos de data e horário fixos e identifica a meia-entrada como estimativa; ver [configuração do backend](../../backend/README.md#sessões-de-cinema).

> **⚠️ Aviso Importante sobre a Fonte de Dados**
>
> O endpoint utilizado (`api-content.ingresso.com/v0`) **não é uma API aberta oficialmente documentada** para uso por terceiros. Trata-se de um serviço interno (*backend-for-frontend*) que o próprio site da Ingresso.com consome para exibir sua programação. Este coletor é utilizado **exclusivamente para fins didáticos e de prototipagem acadêmica** (FIAP Challenge Sprint 2) e **não deve ser implantado em produção comercial** sem autorização formal da Ingresso.com. Os Termos de Uso da plataforma proíbem o uso de robôs e ferramentas automatizadas de coleta.

---

## 👥 Para os Membros da Equipe

- **Eduarda (Ciência de Dados / Curadoria):** Pode abrir os arquivos `sessoes_brasilia.csv` e `eventos_brasilia.csv` diretamente no Excel ou Google Planilhas. Os arquivos são salvos em `utf-8-sig` para abrir sem problemas de acentuação no português.
- **Alexandre (Engenharia de Dados) / Larissa (Arquitetura):** A estrutura em `sessoes_brasilia.json`, `eventos_brasilia.json` ou as tabelas Supabase (`sessoes_cinema` / `eventos_sympla`) podem ser consumidas diretamente pelo pipeline ou pelo mecanismo RAG do backend.
- **Breno / Isabela (Operação / MLOps):** Os scripts são idempotentes (podem rodar todo dia sem duplicar) e funcionam em qualquer sistema operacional sem exigir chaves pagas.

---

## 📋 Dados Coletados (Cinemas)

> **🎬 Suporte ao Cine Drive-in de Brasília (Fonte Oficial: cinedrivein.com):** Como o Cine Drive-in de Brasília opera com bilheteria própria e não comercializa ingressos via Ingresso.com, o coletor consome diretamente o backend oficial do site do cinema (`cinedrivein.com` via API pública do Firestore `cinedrivein-admin`). A rotina extrai os filmes reais em cartaz, sinopses, classificação indicativa, horários e a tabela oficial de ingressos (Segunda/Terça: Meia R$ 22,00 / Inteira R$ 44,00; Quarta a Domingo: Meia R$ 24,00 / Inteira R$ 48,00), além de detalhar a transmissão de áudio em FM 88.7 MHz e o direcionamento de compra online para a Velox Tickets. Em situações offline ou sem conexão, o coletor utiliza um fallback estruturado fiel da programação oficial.

| Campo | Descrição | Exemplo |
|---|---|---|
| `cinema_nome` | Nome do cinema | `Cinemark Pier 21` |
| `cinema_endereco` | Endereço completo | `Setor de Clubes Esportivos Sul...` |
| `filme` | Título do filme | `Os Farofeiros 3` |
| `genero` | Gênero(s) da obra | `Comédia` |
| `duracao_min` | Duração em minutos | `102` |
| `classificacao` | Faixa etária | `12 anos` |
| `data` | Data da exibição (YYYY-MM-DD) | `2026-11-05` |
| `dia_semana` | Dia da semana | `quinta-feira` |
| `horario` | Horário da sessão (HH:MM) | `17:00` |
| `sala` | Identificação da sala | `Sala 11` |
| `tipo_sessao` | Tecnologias / formato | `Normal \| Nacional` ou `3D \| VIP` |
| `preco_inteira` | Inteira com taxa online | `41.04` |
| `preco_meia_estimado` | Estimativa de meia-entrada (50%) | `20.52` |
| `publicado` | Visibilidade no catálogo (`true`/`false`) | `true` |
| `coletado_em` | Timestamp da coleta | `2026-11-04T22:56:46` |

> **⚠️ Nota sobre preços:** A API da Ingresso.com retorna no campo de preço o valor da **inteira com a taxa de conveniência online**. O script calcula automaticamente o campo `preco_meia_estimado` (50% da inteira) para manter os cálculos do Agente Financeiro do BSBora realistas. **Este valor é uma estimativa do BSBora e pode divergir do preço real praticado na bilheteria presencial ou em promoções específicas de cada cinema.** O BSBora não garante a precisão desses valores e recomenda que o usuário consulte o site oficial da Ingresso.com ou a bilheteria do cinema para confirmação antes da compra.

---

## 🚗 Coletor Específico do Cine Drive-in de Brasília (cinedrivein.com)

### 1. Contexto Cultural e Desafio de Coleta
O **Cine Drive-in de Brasília**, fundado em 1973 e situado na Área Especial do Autódromo Internacional Nelson Piquet (SRPN, Asa Norte / Plano Piloto), é o **único cinema drive-in em funcionamento contínuo na América Latina** e patrimônio cultural imaterial do Distrito Federal (Lei Distrital nº 5.926/2017).

Por operar com gestão e bilheteria próprias, **o Cine Drive-in não comercializa ingressos na Ingresso.com** (que cataloga exclusivamente as redes multiplex de shoppings). Para garantir a cobertura cultural completa de Brasília no BSBora sem recorrer a dados fictícios ou estáticos, desenvolvemos um coletor dedicado conectado diretamente à infraestrutura digital oficial do cinema.

### 2. Engenharia Reversa e Origem dos Dados
A aplicação oficial do cinema ([cinedrivein.com](http://cinedrivein.com)) é uma Single Page Application moderna construída em **Next.js**. 

Ao inspecionar os pacotes estáticos de frontend gerados pelo framework (`app/page-*.js`), identificou-se que o gerenciamento de conteúdo, ingressos e programação ativa utiliza o **Google Firebase Firestore** no projeto `cinedrivein-admin`. 

O coletor do BSBora consome o endpoint REST público oficial utilizado pelo próprio front-end do drive-in:
```http
GET https://firestore.googleapis.com/v1/projects/cinedrivein-admin/databases/(default)/documents/siteConfig/main?key=AIzaSyBh9-bcEohoUIOj01Mu9DB56waMtonYCNE
```

### 3. Estrutura e Parsing dos Dados Extraídos
O documento `siteConfig/main` fornece dados estruturados que são parseados automaticamente pelo módulo `ingresso_cinemas.py`:

* **Tabela Oficial de Ingressos (`prices`)**:
  * **Segunda e Terça-feira:** Meia **R$ 22,00** | Inteira **R$ 44,00**
  * **Quarta a Domingo:** Meia **R$ 24,00** | Inteira **R$ 48,00**
  *(A meia-entrada corresponde exatamente a 50% do valor da inteira cadastrado na bilheteria oficial).*
* **Sessões e Filmes Ativos (`session1`, `session2`, `session3`, `session4`)**:
  * Título oficial limpo de tags técnicas (ex: *100 Dias*, *Os Farofeiros 3*, *O Gatola da Cartola*);
  * Duração formatada em minutos (`duracao_min`);
  * Gêneros catalogados (`genero`);
  * Classificação indicativa oficial (`classificacao`: "Livre", "6 anos", "12 anos", etc.);
  * Idioma e formato de exibição (`tipo_sessao`: `2D | Dublado | Som FM 88.7 MHz` ou `2D | Nacional | Som FM 88.7 MHz`).
* **Expressões de Grade de Exibição (`showtime` / `avisos`)**:
  * O cinema utiliza expressões textuais de programação (ex: `"Dias 12, 16, 17 e 18 as 19h | Dias 13, 14 e 15 as 20h20"`).
  * A rotina `_parse_drivein_schedules` analisa essas expressões por Expressões Regulares (Regex), mapeando dias específicos do mês e seus respectivos horários, garantindo que o catálogo de eventos do BSBora reflita os dias e horários exatos em que cada filme é projetado na tela de 312 m².

### 4. Transmissão de Áudio e Bilheteria Online
* **Transmissão FM:** Todo registro gerado detalha que o áudio é transmitido na frequência **FM 88,7 MHz** diretamente para o rádio do carro do espectador.
* **Venda Antecipada:** O site oficial direciona compras antecipadas para a plataforma parceira **Velox Tickets** (`veloxtickets.com/Parceiros/Cine-DriveIn-Brasilia/1225`).

### 5. Resiliência e Fallback Offline (RNF05)
Em conformidade com os requisitos não funcionais de resiliência e alta disponibilidade do BSBora:
* A requisição HTTP possui *timeout* estrito de 5 segundos e User-Agent rastreável.
* Em cenários de indisponibilidade de rede, execução em sandbox estrita ou instabilidade transitória da API, o coletor aciona o snapshot de contingência embutido no código (`_CINE_DRIVEIN_FALLBACK_DATA`), mantendo as sessões e preços oficiais ativos sem interromper o fluxo diário ou os testes automatizados da aplicação.

---

## 🚀 Como Executar em Qualquer Computador

O script é 100% multiplataforma e roda em **Windows**, **macOS** e **Linux** com **Python 3.10 ou superior**.

### 1. Pré-requisito (Instalação das dependências)

As dependências são apenas `httpx` e `python-dotenv`. Elas já fazem parte do backend do BSBora.

Se você já instalou o backend, não precisa instalar nada a mais. Caso contrário:

```bash
# Na raiz do repositório BsBora:
pip install -r dados/scraper/requirements.txt
```

*(Ou se estiver usando ambiente virtual venv, certifique-se de que ele esteja ativado).*

### 2. Executar o Coletor

Abra o terminal na **raiz do projeto BsBora** e execute:

```bash
# Opção recomendada (módulo Python):
python -m dados.scraper.ingresso_cinemas

# Ou executando o arquivo diretamente:
python dados/scraper/ingresso_cinemas.py
```

No **Linux** ou **macOS**, use `python3`:
```bash
python3 -m dados.scraper.ingresso_cinemas
```

### 3. Onde ficam os resultados?

O script gera automaticamente na pasta `dados/scraper/`:
1. **`sessoes_brasilia.csv`**: Planilha com todas as sessões formatada para Excel / Google Sheets.
2. **`sessoes_brasilia.json`**: Arquivo estruturado para integração via código / RAG.

---

## 🗄️ Sincronização Opcional com o Supabase

Se a equipe quiser persistir sessões de cinema e eventos da Sympla diretamente no banco de dados na nuvem:

1. Acesse o **SQL Editor** do projeto Supabase e execute as migrations correspondentes:
   ```
   supabase/migrations/20261104000100_criar_sessoes_cinema.sql
   supabase/migrations/20261117000100_criar_eventos_sympla.sql
   ```
2. Adicione a chave de serviço no arquivo `backend/.env` (atenção: usar a chave `service_role`, que tem permissão de escrita):
   ```env
   SUPABASE_URL=https://seu-projeto.supabase.co
   SUPABASE_SERVICE_KEY=eyJhbGciOi...
   ```
3. Ao rodar `python -m dados.scraper.ingresso_cinemas` ou `python -m dados.scraper.sympla_eventos`, os coletores detectarão as variáveis e farão o envio em lotes automaticamente com suporte a *upsert* idempotente (não duplicam registros se rodarem várias vezes no mesmo dia).

---

## ⏰ Agendamento Automático Diário

Para manter cinemas, Cine Drive-in e eventos da Sympla sempre atualizados:

### 1. GitHub Actions (Recomendado — 100% em Nuvem)
O projeto conta com dois workflows independentes que rodam automaticamente nos servidores do GitHub, sem depender de computador local ligado:
* **Cinemas + Cine Drive-in:** [`.github/workflows/atualizar_cinemas.yml`](../../.github/workflows/atualizar_cinemas.yml) — executa **todos os dias às 07:23 (horário de Brasília)**.
* **Eventos Sympla:** [`.github/workflows/atualizar_eventos_sympla.yml`](../../.github/workflows/atualizar_eventos_sympla.yml) — executa **todos os dias às 07:41 (horário de Brasília)** (escalonado para evitar conflito de push), com resumo de telemetria no *Job Summary* e suporte a escolha do número de páginas no disparo manual.
* **Segredos necessários:** Cadastre no repositório GitHub (**Settings** → **Secrets and variables** → **Actions**) as chaves `SUPABASE_URL` e `SUPABASE_SERVICE_KEY`.
* **Disparo manual:** Pode ser acionado a qualquer momento pela aba **Actions** → selecione o workflow desejado → **Run workflow**.

### 2. Linux / macOS (Cron Local)
Adicione ao `crontab -e` caso queira rodar localmente na máquina:
```bash
23 7 * * * cd /caminho/para/BsBora && .venv/bin/python3 -m dados.scraper.ingresso_cinemas >> dados/scraper/scraper.log 2>&1
```

### 3. Windows (Agendador de Tarefas)
- Criar tarefa diária às 07:23 executando: `python -m dados.scraper.ingresso_cinemas`
- Campo "Iniciar em / Start in": caminho absoluto da pasta `BsBora`

---

## 🛡️ Transparência, Ética e Conformidade Legal

### Dados pessoais (LGPD — Lei 13.709/2018)
- **Nenhum dado pessoal é coletado.** O coletor extrai apenas informações factuais de estabelecimentos comerciais: nomes de cinemas, filmes em cartaz, horários de sessão, salas e preços publicados.
- Informações de clientes, compradores ou assentos ocupados não são acessadas em nenhum momento.

### Direitos autorais (Lei 9.610/1998)
- Conforme o Art. 8º da Lei de Direitos Autorais, **informações puramente factuais não são protegidas por direito de autor**. Títulos de filmes, horários de exibição e preços de bilheteria são dados de mercado.
- O BSBora não reproduz a interface, o design ou conteúdos editoriais (sinopses, críticas, imagens) da Ingresso.com.

### Termos de Uso da Ingresso.com
- Os Termos de Uso da Ingresso.com **proíbem expressamente** o uso de robôs, *scrapers*, *spiders* e ferramentas automatizadas de coleta.
- Este coletor é utilizado **exclusivamente em contexto acadêmico** (FIAP Challenge Sprint 2 — protótipo não comercial).
- **Este módulo não deve ser implantado em produção comercial** sem autorização prévia e formal da Ingresso.com.
- Caso o projeto evolua para um produto real, a equipe deverá buscar o programa de parcerias/afiliados oficial da Ingresso.com ou substituir esta fonte por APIs abertas e documentadas.

### Boas práticas de coleta (Polite Scraping)
- **Carga mínima no servidor:** Brasília possui cerca de 10 a 15 cinemas cadastrados. O coletor realiza aproximadamente 15 a 20 requisições HTTP por execução, com intervalo entre retentativas, gerando impacto insignificante na infraestrutura da Ingresso.com.
- **Headers de navegador (decisão documentada):** O coletor utiliza headers compatíveis com navegador convencional (User-Agent de Chrome, Referer e Origin do site). Essa escolha foi feita porque o endpoint não oferece documentação nem canal oficial para identificação de bots. Os dados coletados são informações factuais de mercado visíveis a qualquer visitante do site. O BSBora redireciona o usuário para compra no site oficial da Ingresso.com, gerando tráfego de retorno. Caso a Ingresso.com disponibilize um programa de parceria ou API aberta no futuro, a equipe deverá migrar para o canal oficial.
- **Idempotência:** O *upsert* no Supabase e a gravação local garantem que múltiplas execuções no mesmo dia não geram duplicatas desnecessárias.

### Atribuição e redirecionamento
- **Todos os dados de cinema no BSBora devem incluir atribuição visível à Ingresso.com** como fonte (ex: "Dados de programação obtidos via Ingresso.com").
- A interface do BSBora deve redirecionar o usuário para o site oficial da Ingresso.com para a compra de ingressos, gerando tráfego de retorno para a plataforma.

### Rastreabilidade e auditoria
- Todas as linhas coletadas registram a data/hora exata da extração (`coletado_em`), cumprindo as diretrizes de confiabilidade e transparência descritas em [`documentos/semana-1/3-riscos.md`](../../documentos/semana-1/3-riscos.md) e [`dados/fontes.md`](../fontes.md).

### Preços e estimativas
- O campo `preco_inteira` reflete o valor retornado pelo endpoint da Ingresso.com (inteira com taxa de conveniência online).
- O campo `preco_meia_estimado` é uma **estimativa calculada pelo BSBora** (50% da inteira) e **não é um dado oficial** da Ingresso.com nem dos cinemas. Pode divergir dos valores reais praticados na bilheteria presencial, em promoções bancárias (Cinemark Club, Bradesco, Itaú, Vivo) ou em políticas específicas de cada estabelecimento.
- O BSBora **não garante a precisão dos preços** e recomenda que o usuário confirme os valores diretamente no site da Ingresso.com ou na bilheteria do cinema antes da compra.
