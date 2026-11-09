# Entrega Semana 2 — Base de Conhecimento e Primeiro RAG

[← Semana 2](../README.md) · [Índice da Entrega](README.md) · [Decisão Técnica](../decisao-rag-semantico-local.md)

**INSTITUTO ELDORADO**  
**Residência em Inteligência Artificial (RES-IA)**  
*TIC em Trilhas · Instituto Eldorado · UnB · LabLivre · Mentes em Modo IA em Ação*  

**Projeto:** BsBora  
**Grupo:** Grupo 4 (Brasília - DF, 2026)  
**Data de referência:** 05/11/2026 (conferido com o repositório em 07/11/2026)  
**Foco:** Qualidade da recuperação de informação, fundamentação das respostas e rastreabilidade das fontes.

---

## Sumário

- [1. Base de conhecimento curada](#1-base-de-conhecimento-curada)
- [2. Mínimo de 20 documentos-fonte](#2-mínimo-de-20-documentos-fonte)
- [3. Descrição da estratégia de chunking](#3-descrição-da-estratégia-de-chunking)
- [4. Descrição da estratégia de embeddings](#4-descrição-da-estratégia-de-embeddings)
- [5. Implementação de um banco vetorial](#5-implementação-de-um-banco-vetorial)
- [6. Demonstração (Consulta, Recuperação, Resposta e Evidências)](#6-demonstração-consulta-recuperação-resposta-e-evidências)
- [7. Documentação (Diagrama de arquitetura e Pipeline de ingestão de dados)](#7-documentação-diagrama-de-arquitetura-e-pipeline-de-ingestão-de-dados)
  - [7.1. Arquitetura de Consulta (Fluxo do Usuário)](#71-arquitetura-de-consulta-fluxo-do-usuário)
  - [7.2. Justificativas das Decisões Arquiteturais (O "Porquê")](#72-justificativas-das-decisões-arquiteturais-o-porquê)
  - [7.3. Pipeline de Ingestão de Dados](#73-pipeline-de-ingestão-de-dados)
  - [7.4. Tratamento de Falhas e Consistência (Robustez)](#74-tratamento-de-falhas-e-consistência-robustez)
- [8. Relatório de conformidade da Semana 2](#8-relatório-de-conformidade-da-semana-2)
  - [Matriz de conformidade](#matriz-de-conformidade)
  - [Conferência do tópico 2 com o repositório](#conferência-do-tópico-2-com-o-repositório)
  - [Ajustes feitos neste documento após a conferência](#ajustes-feitos-neste-documento-após-a-conferência)
  - [Pendências](#pendências)
  - [Critério usado](#critério-usado)

---

## 1. Base de conhecimento curada

| 185 | 11 | 200 | 20–30 |
| :---: | :---: | :---: | :---: |
| **Locais Fixos**<br><sub>137 preservados + 48 novos</sub> | **Cinemas**<br><sub>3.847 sessões (Ingresso.com)</sub> | **Passeios no Catálogo de Testes**<br><sub>100 locais fixos + 100 sessões</sub> | **Passeios no Recorte**<br><sub>desta entrega</sub> |

O levantamento inicial reúne 185 locais fixos, sendo 137 preservados da base de origem e 48 novos. Também foi coletada, por meio do endpoint de catálogo do Ingresso.com (não é uma API aberta documentada oficialmente; uso didático), a programação de 11 cinemas de Brasília, totalizando 3.847 sessões. O catálogo atual de testes contém 200 passeios — 100 locais fixos e 100 sessões de cinema — e ainda não constitui uma base validada para uso em produção.

Para esta entrega, foi definido um recorte inicial de 20 a 30 passeios, com diversidade de atividades e regiões. Na curadoria de cada passeio selecionado, a equipe está aplicando as seguintes regras:

- Conferir a descrição, o endereço e as condições de visita com base nas fontes consultadas.
- Registrar as fontes de cada campo, sinalizando informações conflitantes ou ausentes.
- Manter preços desconhecidos sem estimativas e não inferir acessibilidade ou adequação ao público infantil.
- Mapear os campos do levantamento para o esquema do catálogo. Por exemplo, `preco_minimo_brl` representa o valor de referência da entrada regular para adultos, e não o menor preço possível.
- Publicar somente registros revisados.

---

## 2. Mínimo de 20 documentos-fonte

Foram identificados 20 documentos distintos com consulta registrada em 03/11/2026 e cópia local no repositório. A contagem não repete a mesma página por local atendido. Cada item possui URL, arquivo local e hash SHA-256 no [inventario-fontes.csv](evidencias/inventario-fontes.csv).

> [!NOTE]
> O registro de consulta comprova o uso da fonte, mas não significa que todos os campos do passeio foram validados. Informações herdadas e não revalidadas permanecem fora desta contagem.

> [!IMPORTANT]
> - **Fontes candidatas:** o arquivo [dados/fontes.md](../../../dados/fontes.md) contém sugestões para trabalho futuro e declara que elas ainda não foram verificadas. Essas sugestões não são contabilizadas entre os 20 documentos abaixo.
> - **Overture Maps Places:** a planilha `bsbora_datasets.xlsx` contém a aba `overture_places`, usada como apoio para nomes, categorias, coordenadas e endereços. O dataset é registrado separadamente e não é contado como 20 documentos distintos.

Os títulos dos documentos na tabela abaixo são links clicáveis para as páginas originais consultadas:

| ID | Documento | Instituição | Evidência no repositório |
| :--- | :--- | :--- | :--- |
| **SRC-01** | [Visite o SESI Lab](https://sesilab.com.br/pt/visite) | SESI Lab | `complemento_01.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-02** | [Museu Correios](https://www.correios.com.br/educacao-e-cultura/museu-correios) | Correios | `complemento_02.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-03** | [Museu da Imprensa](https://www.gov.br/imprensanacional/pt-br/servicos/museu-da-imprensa) | Imprensa Nacional | `complemento_03.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-04** | [Visita ao Memorial do MPF](https://memorial.mpf.mp.br/nacional/visita) | Ministério Público Federal | `complemento_06.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-05** | [Contatos e visitas ao Museu da Inteligência](https://www.gov.br/abin/pt-br/canais_atendimento/perguntas-frequentes/contatos-e-visitas) | Agência Brasileira de Inteligência | `complemento_07.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-06** | [Pagamento de ingressos no Zoológico](https://zoo.df.gov.br/w/o-pagamento-de-ingressos-no-zoologico-e-somente-em-dinheiro) | Fundação Jardim Zoológico de Brasília | `complemento_08.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-07** | [Visitação à Floresta Nacional de Brasília](https://www.gov.br/icmbio/pt-br/assuntos/biodiversidade/unidade-de-conservacao/unidades-de-biomas/cerrado/lista-de-ucs/flona-de-brasilia/informacoes-sobre-visitacao-floresta-nacional-de-brasilia) | ICMBio | `complemento_09.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-08** | [Museu de Valores](https://www.bcb.gov.br/acessoinformacao/museu/1000) | Banco Central do Brasil | `complemento_10.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-09** | [Chapada Imperial - passar o dia](https://chapadaimperial.com.br/passar-o-dia/) | Chapada Imperial | `complemento_11.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-10** | [Chapada Imperial - página principal](https://chapadaimperial.com.br/) | Chapada Imperial | `complemento_12.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-11** | [Chapada Imperial - dúvidas](https://chapadaimperial.com.br/duvidas/) | Chapada Imperial | `complemento_13.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-12** | [Nova Nicolândia](https://novanicolandia.com.br/) | Nova Nicolândia | `complemento_14.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-13** | [Museu da Limpeza Urbana](https://agendamentos.slu.df.gov.br/museu) | Serviço de Limpeza Urbana do Distrito Federal | `complemento_15.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-14** | [Visite a CLDF](https://www.cl.df.gov.br/visite-a-cldf) | Câmara Legislativa do Distrito Federal | `complemento_16.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-15** | [Visitação ao Memorial do TJDFT](https://www.tjdft.jus.br/institucional/gestao-do-conhecimento/centro-de-memoria-digital/visitacao) | Tribunal de Justiça do Distrito Federal e dos Territórios | `complemento_17.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-16** | [Parques sob gestão do IBRAM](https://www.ibram.df.gov.br/parques-sob-gestao-do-ibram) | Instituto Brasília Ambiental | `complemento_19.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-17** | [Concha Acústica](https://www.cultura.df.gov.br/concha-acustica/) | Secretaria de Cultura e Economia Criativa do Distrito Federal | `complemento_20.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-18** | [Centro de Dança](https://www.cultura.df.gov.br/centro-de-danca/) | Secretaria de Cultura e Economia Criativa do Distrito Federal | `complemento_21.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-19** | [Horários e ingressos do Jardim Botânico](https://www.jardimbotanico.df.gov.br/visitacao/horarios-e-ingressos/) | Jardim Botânico de Brasília | `complemento_22.html`; consulta: 03/11/2026; SHA-256 no CSV |
| **SRC-20** | [Visitação ao Parque Nacional de Brasília](https://www.gov.br/icmbio/pt-br/assuntos/unidade-de-conservacao/unidades-de-biomas/cerrado/lista-de-ucs/parna-de-brasilia/informacoes-sobre-visitacao-2013-parna-de-brasilia/informacoes-sobre-visitacao-2013-parna-de-brasilia) | ICMBio | `complemento_23.html`; consulta: 03/11/2026; SHA-256 no CSV |

O [inventário CSV](evidencias/inventario-fontes.csv) é a evidência detalhada. Ele inclui os 20 documentos contabilizados e uma linha separada para o Overture Maps Places, marcado como dataset de apoio e fora da contagem mínima.

> [!NOTE]
> **Estado no repositório (conferido em 07/11/2026):** os 20 arquivos `complemento_*.html` estão na branch `main`, em `dados/catalogo/locais-fixos/fontes/`. O `inventario-fontes.csv` foi mesclado na `main` pelo PR #14. As 20 linhas do CSV coincidem com a tabela acima. Os 20 hashes SHA-256 foram conferidos: 4 arquivos conferem direto e 16 conferem após trocar a quebra de linha de LF para CRLF (o CSV foi gerado em Windows).

---

## 3. Descrição da estratégia de chunking

A unidade de recuperação implementada é um documento completo por passeio publicado (versão `passeio-documento-v1`).

| Critério | Detalhes da estratégia |
| :--- | :--- |
| **Funcionamento** | Uma ficha de passeio vira um documento/chunk. O texto é montado a partir do catálogo normalizado. |
| **Conteúdo** | Nome, descrição, categoria, região, endereço, ambiente, adequação infantil, acessibilidade, horários, preços, regras de preço e duração. |
| **Justificativa** | A escolha mantém juntas condições que precisam ser interpretadas em conjunto (como preço e regras de gratuidade), permitindo recuperar o passeio inteiro sem separar qualificações importantes. |
| **Identidade** | `supabase:<tabela>:<codigo>`, garantindo estabilidade e integridade via hash SHA-256. |

---

## 4. Descrição da estratégia de embeddings

A geração de vetores é feita localmente via Ollama, com o seguinte perfil:

| Parâmetro | Configuração adotada |
| :--- | :--- |
| **Endpoint** | `/api/embed` |
| **Modelo** | `embeddinggemma:300m` |
| **Dimensão** | 768 componentes |
| **Entrada do documento** | `title: <titulo> \| text: <conteudo>` |
| **Entrada da consulta** | `task: search result \| query: <pergunta>` |
| **Versão das entradas** | `embeddinggemma-retrieval-v1` |

O indexador verifica o digest do modelo antes e depois da geração para evitar misturar versões. O modelo de resposta (geração de texto) é separado e configurado para o `qwen3:8b`.

---

## 5. Implementação de um banco vetorial

O banco é o PostgreSQL no Supabase com a extensão `pgvector`. A tabela `public.passeios_busca` armazena documento, metadados, hashes, perfil do modelo, vetor `vector(768)` e data de indexação.

| Operação | Implementação no Supabase / pgvector |
| :--- | :--- |
| **Escrita** | Função `sincronizar_passeios_busca`, restrita ao servidor, com validação da coleção contra o catálogo e transação. |
| **Recuperação** | Função `buscar_passeios`, acessível com a credencial pública. |
| **Similaridade** | `1 - distância de cosseno`, com ordenação decrescente. |
| **Quantidade e Limiar** | O padrão do código é de até 3 documentos por consulta e limiar de similaridade de 0,3. |
| **Validade** | Somente documentos de passeios publicados e com metadados atuais são retornados. |

---

## 6. Demonstração (Consulta, Recuperação, Resposta e Evidências)

### Consulta submetida ao sistema

> **"Quero ver exposições de arte. Onde posso ir?"**

### Metadados da execução registrada

| Campo | Valor registrado |
| :--- | :--- |
| **Execução registrada** | 06/11/2026, 19:16 (fuso -03:00) |
| **Evidência no repositório** | [evidencias/demonstracoes/20261106-191606-a50aaa25/](evidencias/demonstracoes/20261106-191606-a50aaa25/) (`registro.json`, `relatorio.html` e `relatorio.pdf`) |
| **Modelo de embeddings** | `embeddinggemma:300m` |
| **Modelo de geração (arquitetura)** | `qwen3:8b`, configurado no pipeline do backend |
| **Modelo registrado nesta execução** | `bsbora-chat:4b` (conforme o `registro.json`) |
| **Catálogos consultados** | `passeios` e `sessoes_cinema` |

---

### Documentos recuperados

> **Configuração da busca:** Método: `hybrid` · Status: `ok` · Limite: `3` · Limiar: `0.3`

#### RESULTADO 1 · Similaridade: 0.4688
**MAB Museu de Arte de Brasília** (`supabase:passeios:PSS-017`)

| Atributo | Valor cadastrado |
| :--- | :--- |
| **Nome** | MAB Museu de Arte de Brasília |
| **Descrição** | Museu de arte com exposições. |
| **Categoria** | cultura |
| **Região administrativa** | Não confirmada |
| **Endereço** | SHTN, Trecho 1, Polo de Arte e Gastronomia, Plano Piloto, Brasília - DF |
| **Ambiente** | Coberto |
| **Adequação para crianças** | Não informada; sem confirmação no catálogo. |
| **Acessibilidade** | Rampa de acesso, elevador panorâmico, piso tátil e banheiros acessíveis. |
| **Horários cadastrados** | Qua a seg, 10:00 às 19:00 (fechado às terças) |
| **Preço mínimo de entrada por pessoa** | R$ 0,00 |
| **Preço máximo de entrada por pessoa** | R$ 0,00 |
| **Regras de preço** | Entrada gratuita conforme o dataset de origem. Consumo, transporte e outros gastos não estão incluídos. |
| **Duração estimada** | Não informado. |
| **Fonte do registro** | [Busca MAB Museu de Arte de Brasília](https://www.google.com/search?q=MAB+Museu+de+Arte+de+Bras%C3%ADlia) |
| **Data cadastrada de verificação** | 2026-11-03 |

---

#### RESULTADO 2 · Similaridade: 0.4459
**Museu Nacional da República** (`supabase:passeios:PSS-011`)

| Atributo | Valor cadastrado |
| :--- | :--- |
| **Nome** | Museu Nacional da República |
| **Descrição** | Museu com exposições de arte no Conjunto Cultural da República. |
| **Categoria** | cultura |
| **Região administrativa** | Plano Piloto |
| **Endereço** | Setor Cultural Sul, Lote 2, Esplanada dos Ministérios, Plano Piloto, Brasília - DF |
| **Ambiente** | Coberto |
| **Adequação para crianças** | Não informada; sem confirmação no catálogo. |
| **Acessibilidade** | Rampa externa helicoidal acessível, elevadores internos, piso tátil e banheiros adaptados. |
| **Horários cadastrados** | Ter a dom, 09:00 às 18:30 |
| **Preço mínimo de entrada por pessoa** | R$ 0,00 |
| **Preço máximo de entrada por pessoa** | R$ 0,00 |
| **Regras de preço** | Entrada gratuita conforme o dataset de origem. Consumo, transporte e outros gastos não estão incluídos. |
| **Duração estimada** | Não informado. |
| **Fonte do registro** | [Busca Museu Nacional da República](https://www.google.com/search?q=Museu+Nacional+da+Rep%C3%BAblica) |
| **Data cadastrada de verificação** | 2026-11-03 |

---

#### RESULTADO 3 · Similaridade: 0.4098
**Espaço Cultural Renato Russo** (`supabase:passeios:PSS-015`)

| Atributo | Valor cadastrado |
| :--- | :--- |
| **Nome** | Espaço Cultural Renato Russo |
| **Descrição** | Espaço cultural da 508 Sul com shows, peças e exposições. |
| **Categoria** | cultura |
| **Região administrativa** | Plano Piloto |
| **Endereço** | CRS 508 Sul, Bloco A, W3 Sul, Plano Piloto, Brasília - DF |
| **Ambiente** | Coberto |
| **Adequação para crianças** | Não informada; sem confirmação no catálogo. |
| **Acessibilidade** | Rampas de acesso, elevador interno, banheiros adaptados e salas em nível plano. |
| **Horários cadastrados** | Ter a dom, 10:00 às 20:00 |
| **Preço mínimo de entrada por pessoa** | R$ 0,00 |
| **Preço máximo de entrada por pessoa** | R$ 0,00 |
| **Regras de preço** | Entrada gratuita conforme o dataset de origem. Consumo, transporte e outros gastos não estão incluídos. |
| **Duração estimada** | Não informado. |
| **Fonte do registro** | [Busca Espaço Cultural Renato Russo](https://www.google.com/search?q=Espa%C3%A7o+Cultural+Renato+Russo) |
| **Data cadastrada de verificação** | 2026-11-03 |

---

### Resposta do sistema

> "Olá! Para ver exposições de arte em DF, temos alguns locais interessantes. Você está interessado em um passeio específico ou quer uma sugestão de roteiro? Se houver crianças, preciso saber se é adequado para crianças para incluir etapas."

### Fontes do conteúdo fornecido à resposta

| Código e Local | Fonte original | Documento interno |
| :--- | :--- | :--- |
| **PSS-017 · MAB Museu de Arte de Brasília** | [Busca MAB Museu de Arte de Brasília](https://www.google.com/search?q=MAB+Museu+de+Arte+de+Bras%C3%ADlia) | `supabase:passeios:PSS-017` |
| **PSS-011 · Museu Nacional da República** | [Busca Museu Nacional da República](https://www.google.com/search?q=Museu+Nacional+da+Rep%C3%BAblica) | `supabase:passeios:PSS-011` |
| **PSS-015 · Espaço Cultural Renato Russo** | [Busca Espaço Cultural Renato Russo](https://www.google.com/search?q=Espa%C3%A7o+Cultural+Renato+Russo) | `supabase:passeios:PSS-015` |

> [!NOTE]
> **Nota da equipe:** as fontes de localização usam buscas do Google por enquanto. A integração com a API do Google Maps, para as questões de localidade, ainda será feita.

---

## 7. Documentação (Diagrama de arquitetura e Pipeline de ingestão de dados)

### 7.1. Arquitetura de Consulta (Fluxo do Usuário)

O fluxo de uma pergunta no chat funciona em 6 etapas:

1. **O usuário envia a mensagem** pelo Frontend.
2. **O Backend (FastAPI)** recebe a requisição e aciona o serviço de embeddings.
3. **O Ollama (local)** transforma a pergunta em um vetor numérico.
4. **O Backend consulta o Supabase (pgvector)** para encontrar os passeios mais similares.
5. **As evidências encontradas** voltam para o Backend, que monta o contexto e envia para o Qwen (LLM local).
6. **O Qwen gera a resposta humanizada** com base apenas nas evidências, e o Backend devolve para o usuário junto com as fontes.

```mermaid
flowchart TD
    subgraph Frontend["Frontend (HTML/JS)"]
        F1["Tela de Perfil (7 perguntas)"]
        F2["Filtros e Recomendações"]
        F3["Aba de Chat (RAG)"]
    end

    subgraph Backend["Backend (FastAPI)"]
        B1["Regras de Negócio (Orçamento)"]
        B2["Integração com LLM"]
        B3["Segurança (LGPD)"]
        B4["Tratamento de Exceções / Fallback"]
    end

    subgraph Banco["Banco (Supabase)"]
        S1["Banco Vetorial (pgvector)"]
        S2["Busca por Similaridade (RAG)"]
    end

    subgraph IA["IA e APIs Externas"]
        E1["Geração de Embeddings (Ollama)"]
        E2["Modelo LLM (Qwen)"]
        E3["Mapas, Rotas e Clima (Futuro)"]
    end

    Frontend <-->|"JSON (Requisição e Resposta)"| Backend
    Backend <-->|"Salvar e Consultar (SQL)"| Banco
    Backend <-->|"Prompt / Embeddings e Resposta"| IA
```

---

### 7.2. Justificativas das Decisões Arquiteturais (O "Porquê")

Para garantir viabilidade, segurança e cumprimento das regras do projeto, as seguintes decisões foram tomadas:

- **Processamento de IA Local (Ollama):** Optou-se pelo uso dos modelos `embeddinggemma` (vetorização) e `qwen3:8b` (geração) rodando localmente. Isso garante zero custo de API, privacidade dos dados e independência de serviços de terceiros.
- **Banco de Dados no Supabase (pgvector):** O Supabase une o banco relacional (onde ficam os passeios) com o banco vetorial (onde ficam os embeddings), permitindo que a busca por similaridade seja feita diretamente no banco via SQL (`buscar_passeios`), o que é extremamente rápido e seguro.
- **Separação de Modelos:** O modelo que "busca" (embeddings) é diferente do modelo que "escreve" (geração). Isso permite trocar a IA que escreve sem precisar refazer o banco de vetores.
- **Proteção contra Desatualização:** A arquitetura prevê que, se um passeio for alterado ou despublicado no catálogo, um trigger no banco invalida o vetor antigo. O indexador automático reconstrói esse vetor em até 30 segundos, garantindo que a IA nunca recomende um local fechado.

---

### 7.3. Pipeline de Ingestão de Dados

O pipeline é o processo de "alimentar" o cérebro da IA. Ele acontece em 4 etapas principais:

```mermaid
flowchart LR
    E1["1. Curadoria (Humano)<br>Pesquisa fontes oficiais,<br>confirma preços e registra URLs"] --> E2["2. Normalização e Publicação<br>Revisão dos dados e inserção<br>no Supabase (publicado=true)"]
    E2 --> E3["3. Indexação (Automático)<br>Chunking do passeio e envio<br>ao Ollama para gerar vetor"]
    E3 --> E4["4. Sincronização<br>Gravação em passeios_busca<br>com hash de integridade SHA-256"]
```

1. **Curadoria (Humano):** A equipe de dados pesquisa fontes oficiais, confirma preços e registra as evidências (URL e data).
2. **Normalização e Publicação:** Os dados são revisados e inseridos no catálogo do Supabase com o status `publicado=true`.
3. **Indexação (Automático):** O sistema lê os passeios publicados, monta um texto único para cada um (Chunking) e envia para o Ollama gerar os vetores.
4. **Sincronização:** Os vetores gerados são salvos na tabela `passeios_busca` com um código de integridade (SHA-256). O sistema verifica se a quantidade de vetores salvos é igual à quantidade de passeios publicados.

---

### 7.4. Tratamento de Falhas e Consistência (Robustez)

A arquitetura foi pensada para não quebrar facilmente:

- Se o banco vetorial estiver incompleto ou fora do ar, a API do BSBora bloqueia a resposta e informa a indisponibilidade, em vez de inventar uma resposta (evitando alucinação por falta de contexto).
- Se um passeio mudar de preço, a arquitetura garante que o vetor seja atualizado para que a IA não recomende com o preço antigo.

---

## 8. Relatório de conformidade da Semana 2

**Base de Conhecimento e Primeiro RAG | Grupo 4 | 07/11/2026 | Conferido com o repositório aleesousa/BsBora**

> [!NOTE]
> **Conclusão:** seis dos sete requisitos estão comprovados no repositório (código, migrações SQL, inventário de fontes e execução registrada). Um está parcial: a base curada, porque a curadoria final dos 20 a 30 passeios ainda não foi concluída.

### Matriz de conformidade

| Requisito | Evidência conferida no repositório | O que ainda falta | Classificação |
| :--- | :--- | :--- | :---: |
| **1. Base curada** | `dados/catalogo/locais-fixos/README.md` confirma 185 locais: 137 preservados e 48 novos. | Concluir a curadoria e registrar os 20 a 30 passeios revisados. O README da Semana 2 também lista isso como pendente. | **PARCIAL** |
| **2. 20 documentos-fonte** | Os 20 arquivos `complemento_*.html` e o `inventario-fontes.csv` (PR #14, mesclado) estão na main. As 20 fontes coincidem com a tabela do documento e os 20 hashes SHA-256 foram conferidos. | Nada pendente. | **COMPROVADO** |
| **3. Chunking** | `backend/search_documents.py`: um documento por passeio, versão `passeio-documento-v1`, hash SHA-256 e identidade `supabase:<tabela>:<codigo>`. | Nada pendente. | **COMPROVADO** |
| **4. Embeddings** | `backend/embeddings.py`, `embedding_profile.py` e `config.py`: `/api/embed`, `embeddinggemma:300m`, 768 dimensões, entradas e versão. O digest do modelo é conferido antes e depois (`index_catalog.py`). | Nada pendente. | **COMPROVADO** |
| **5. Banco vetorial** | Migrações `20261105000100` (tabela `passeios_busca` com `vector(768)`, função de sincronização e gatilho de invalidação) e `20261105000200` (`buscar_passeios`, por cosseno). | Nada pendente. O `supabase/README.md` registra a validação de 05/11/2026. | **COMPROVADO** |
| **6. Demonstração RAG** | Execução `20261106-191606-a50aaa25` (`registro.json`, HTML e PDF): consulta, 3 documentos, resposta e fontes. Bate com o documento. | Recomendado: a resposta não cita os nomes dos locais, e as fontes do catálogo são buscas do Google. | **COMPROVADO** |
| **7. Arquitetura e pipeline** | Código de indexação automática (intervalo padrão de 30 s), gatilho no banco e erro 503 quando o índice está incompleto (`retrieval.py` e testes). Documentação em `Entrega/arquitetura-pipeline.md`. | Nada pendente. | **COMPROVADO** |

---

### Conferência do tópico 2 com o repositório

- **Contagem confirmada:** 20 linhas de SRC-01 a SRC-20 no CSV do PR #14, com títulos, instituições, links e arquivos iguais aos da tabela do documento.
- **Arquivos HTML:** os 20 arquivos `complemento_*.html` citados existem em `dados/catalogo/locais-fixos/fontes/` na branch main.
- **PR #14:** aberto por `dudsstar16`, com 4 commits, e mesclado na main.
- **Hashes SHA-256:** os 20 foram conferidos contra os arquivos da main. Quatro conferem direto. Dezesseis conferem após converter LF para CRLF, pois o CSV foi gerado em Windows; o conteúdo é o mesmo.
- **Overture Maps Places:** está no CSV como dataset de apoio (`DATA-OVT-01`), fora da contagem de 20, o que está correto.

---

### Ajustes feitos neste documento após a conferência

- **Texto da consulta da demonstração:** corrigido para o texto exato do `registro.json` (com acentos e pontuação).
- **Seção 1:** o coletor do Ingresso.com passou a ser descrito como endpoint de catálogo, não como API pública, porque o README do coletor informa que não é uma API aberta documentada e que o uso é didático.
- **Seção 6:** incluído o bloco de execução registrada, com data, pasta de evidências e modelos usados.
- **Seção 2:** incluído o estado do repositório (HTMLs e CSV na main, hashes conferidos).

---

### Pendências

- **Fontes de localização:** a equipe informou que a integração com a API do Google Maps ainda será feita. Até lá, as fontes do catálogo continuam sendo buscas do Google.

---

### Critério usado

- **COMPROVADO:** Comprovado significa que a evidência está visível nos anexos.
- **DESCRITO:** Descrito significa que o documento explica a solução, mas não traz uma evidência de execução.
- **PARCIAL:** Parcial significa que parte da evidência está visível e parte depende de arquivos externos não anexados.

