# 🎬 Coletor de Sessões de Cinema (Ingresso.com & Cine Drive-in Oficial) — BSBora

[← Voltar ao README principal do projeto](../../README.md) · [Catálogo de Dados](../esquema-catalogo.md)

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

- **Eduarda (Ciência de Dados / Curadoria):** Pode abrir o arquivo `sessoes_brasilia.csv` diretamente no Excel ou Google Planilhas. O arquivo foi salvo em `utf-8-sig` para abrir sem problemas de acentuação no português.
- **Alexandre (Engenharia de Dados) / Larissa (Arquitetura):** A estrutura em `sessoes_brasilia.json` ou a tabela Supabase `sessoes_cinema` podem ser consumidas diretamente pelo pipeline ou pelo mecanismo RAG do backend.
- **Breno / Isabela (Operação / MLOps):** O script é idempotente (pode rodar todo dia sem duplicar) e funciona em qualquer sistema operacional sem exigir chaves pagas.

---

## 📋 Dados Coletados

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
