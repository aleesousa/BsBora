# Coletor de Dados do Cine Drive-in de Brasília

[← Voltar ao README da Semana 4](Readme.md) · [README do Coletor](../../dados/scraper/README.md) · [Agente de Eventos](../../backend/agents/events.py)

---

## 1. Visão Geral e Contexto Cultural

O **Cine Drive-in de Brasília** foi inaugurado em 1973 e situa-se na Área Especial do Autódromo Internacional Nelson Piquet (SRPN, Asa Norte / Plano Piloto). Trata-se do **único cinema drive-in em funcionamento contínuo em toda a América Latina**, com capacidade para 400 veículos e tela de 312 m², sendo tombado como patrimônio cultural imaterial do Distrito Federal (Lei Distrital nº 5.926/2017).

### O Desafio de Engenharia de Dados
O coletor legado do BSBora consultava unicamente o backend-for-frontend da **Ingresso.com**, que lista apenas os multiplexes comerciais de shoppings de Brasília (Cinemark, Kinoplex, etc.). O Cine Drive-in, por ter gestão e bilheteria próprias, ficava de fora do catálogo. Para incluí-lo sem recorrer a suposições artificiais ou dados desatualizados, foi realizada a engenharia reversa do próprio portal oficial do cinema.

---

## 2. Engenharia Reversa do Portal Oficial (`cinedrivein.com`)

1. **Arquitetura da Aplicação:** O site [cinedrivein.com](http://cinedrivein.com) é uma Single Page Application desenvolvida no framework **Next.js**.
2. **Descoberta do Backend:** Analisando os scripts compilados do frontend (`/_next/static/chunks/app/page-*.js`), identificou-se que a aplicação consome a API do **Google Firebase Firestore** no projeto `cinedrivein-admin`.
3. **Endpoint REST Oficial:**
   ```http
   GET https://firestore.googleapis.com/v1/projects/cinedrivein-admin/databases/(default)/documents/siteConfig/main?key=AIzaSyBh9-bcEohoUIOj01Mu9DB56waMtonYCNE
   ```
4. **Documento de Configuração (`siteConfig/main`):** Retorna diretamente em JSON os campos atualizados pela gerência do cinema:
   * `prices`: lista de faixas de preço por dia da semana (inteira e meia-entrada);
   * `session1`, `session2`, `session3`, `session4`: metadados de cada filme (título, gêneros, duração, classificação indicativa, idioma, avisos e sinopse);
   * `showtime`: horários e dias específicos de projeção no formato de texto.

---

## 3. Regras de Negócio e Parsing

### 3.1. Tabela Oficial de Ingressos
Diferente dos cinemas comerciais de shopping, o Cine Drive-in adota preços unificados com desconto tradicional no início da semana:
* **Segunda e Terça-feira:** Meia **R$ 22,00** | Inteira **R$ 44,00**
* **Quarta a Domingo:** Meia **R$ 24,00** | Inteira **R$ 48,00**

*(O campo `preco_meia_estimado` do BSBora corresponde a exatamente 50% da inteira, alinhado à Lei da Meia-Entrada).*

### 3.2. Filmes em Cartaz e Parsing de Grade
O cinema publica expressões textuais como `"Dias 12, 16, 17 e 18 as 19h | Dias 13, 14 e 15 as 20h20"`. A rotina `_parse_drivein_schedules()` decompõe essas cláusulas com Expressões Regulares (Regex) e associa os horários aos dias específicos do mês correspondentes.

Filmes em cartaz identificados:
* **O Gatola da Cartola (Dublado)** — Animação / Família, 114 min, Classificação 6 anos, sessão infantil/família às **18:25**.
* **100 Dias (Nacional — Amyr Klink / Dir. Carlos Saldanha)** — Biopic / Drama, 116 min, Classificação 12 anos, sessões às **19:00** (dias úteis) e **20:20** (fins de semana).
* **Os Farofeiros 3 (Nacional — Dir. Roberto Santucci)** — Comédia, 102 min, Classificação 12 anos, sessões às **21:00** (dias úteis) e **22:20** (fins de semana).

### 3.3. Áudio e Bilheteria
* **Transmissão FM:** Todo registro contém no `tipo_sessao` a identificação `Som FM 88.7 MHz` (áudio sintonizado no rádio do carro).
* **Ingressos Online:** O cinema direciona vendas online para a plataforma parceira **Velox Tickets** (`veloxtickets.com/Parceiros/Cine-DriveIn-Brasilia/1225`).

---

## 4. Integração no Sistema Multiagentes

| Componente | Papel da Integração |
|---|---|
| **`dados/scraper/ingresso_cinemas.py`** | Executa a extração no `cinedrivein.com` e consolida em `sessoes_brasilia.json`, `sessoes_brasilia.csv` e na tabela Supabase `sessoes_cinema`. |
| **`backend/agents/events.py`** | Mapeia `"Cine Drive-in"` para a região administrativa `['Plano Piloto']` em `CINEMA_REGIONS`, permitindo descoberta regional pelo Agente de Eventos. |
| **`backend/agents/financial.py`** | Converte valores em centavos (`2200` e `4400` centavos às seg/ter; `2400` e `4800` centavos nos demais dias) para validação orçamentária do roteiro. |
| **`web/dist/cinema.mjs`** | Disponibiliza o mapeamento regional idêntico no front-end web. |

---

## 5. Resiliência e Testes Automatizados (RNF05)

1. **Fallback Offline:** Se o endpoint Firestore estiver temporariamente inacessível, com lentidão ou bloqueado por restrições locais de rede, o coletor aciona o snapshot oficial embutido no código (`_CINE_DRIVEIN_FALLBACK_DATA`), evitando qualquer falha no fluxo ou na execução diária do GitHub Actions.
2. **Testes Unitários:** O teste `test_sessoes_complementares_cine_drive_in()` em `backend/tests/test_cinema.py` valida:
   * Existência dos registros com `cinema_nome == "Cine Drive-in de Brasília"`;
   * Localização contendo `"Autódromo"`;
   * Preços oficiais de inteira (`R$ 44,00` ou `R$ 48,00`) e meia (`R$ 22,00` ou `R$ 24,00`);
   * Presença da informação de áudio `"88.7 MHz"`;
   * Filmes em cartaz condizentes com a programação real da fonte.
