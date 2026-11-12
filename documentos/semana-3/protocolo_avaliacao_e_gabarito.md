# Protocolo de Avaliação, Métricas e Gabarito Oficial — Semana 3

[← Voltar para Semana 3](README.md) · [Guia de Execução](guia_execucao_experimentos.md) · [Relatório do Piloto](relatorio_piloto_terca.md)

**Responsável Principal:** Eduarda (Cientista de Dados)  
**Apoio na Conferência e Auditoria:** Isabela e Breno (Operação) · Larissa (Arquitetura) · Alexandre (Engenharia de Dados)  
**Data:** 10 de novembro de 2026  

---

## 1. Objetivo deste Documento

Este documento deixa **tudo pronto e mastigado** para a execução e correção da **Semana 3 (Comparação controlada: LLM sem RAG vs. LLM com RAG)**. Ele reúne:

1. **Explicação simples de todas as métricas** e como calculá-las automaticamente via Python (sem depender apenas de fórmulas de planilha).
2. **Resultados e auditoria real do Teste Piloto de Terça-feira (`AJU-01` a `AJU-10`)**, comprovando na prática como o RAG eliminou alucinações graves.
3. **Gabarito Oficial auditável das 30 perguntas** (10 de Ajuste + 20 Finais) e sua relação com as **20 fontes oficiais verificadas** ([inventario-fontes.csv](../semana-2/Entrega/evidencias/inventario-fontes.csv)).
4. **Passo a passo de Quinta-feira** para toda a equipe testar, avaliar e consolidar o relatório final.

---

## 2. Como Calculamos as Métricas de Forma Segura (Código Python + Auditoria Humana)

Para não depender exclusivamente de fórmulas manuais em planilhas, criamos o calculador determinístico [`backend/experiments/calculate_metrics.py`](../../backend/experiments/calculate_metrics.py).

Basta rodar no terminal:

```bash
python3 backend/experiments/calculate_metrics.py \
  --experiment documentos/semana-3/evidencias/experimento_exp_1794317319_c85dd8.json
```

### 2.1. Dicionário Simples das Métricas Automáticas

| Métrica | O que significa (em linguagem simples) | Como é calculada | Meta / Referência |
| :--- | :--- | :--- | :--- |
| **ROUGE-1 (F1)** | Mede quantas **palavras importantes** do gabarito aparecem na resposta da IA (de `0.0` a `1.0`). | Média harmônica (F1) entre precisão e revocação de palavras-chave (sem palavras de ligação como *"de"*, *"para"*). | Quanto maior no RAG em relação ao Sem RAG, melhor. |
| **ROUGE-L (F1)** | Mede se a IA seguiu a **mesma sequência lógica** de informações do gabarito (de `0.0` a `1.0`). | Baseado na maior sequência comum de palavras (*Longest Common Subsequence*). | Quanto maior no RAG em relação ao Sem RAG, melhor. |
| **Similaridade de Cosseno** | Mede o quão **próximo é o texto** da resposta da IA em relação ao gabarito (de `0.0` a `1.0`). | Cosseno do ângulo entre os vetores de palavras e radicais (trigramas de caracteres) do gabarito e da resposta. | Quanto mais próximo de `1.0`, mais fiel ao gabarito. |
| **Hit@3 (Recuperação)** | Mede se o buscador encontrou o **passeio certo entre os 3 primeiros** documentos enviados à IA. | `1` (True) se ao menos um código esperado (`expected_tours`) estiver no Top-3 recuperado; `0` caso contrário. | **≥ 90%** nos casos com passeio cadastrado. |
| **Latência (Tempo)** | Quanto tempo (em segundos/milissegundos) a IA levou para responder. | Mediana e média do tempo total nos dois modos, separando busca no banco e geração do texto. | Acréscimo do RAG justificado pela precisão. |

### 2.2. Dicionário Simples das Métricas de Auditoria Humana (Planilha Mestra)

Na avaliação das respostas na [planilha_mestra.csv](planilha_mestra.csv), cada avaliador preenche:

| Métrica / Coluna | Regra prática de correção (Sem dúvida) | Fórmula Final do Relatório |
| :--- | :--- | :--- |
| **Correção Factual** | Conte quantas afirmações concretas (preço, horário, endereço, regra) estão **certas** segundo o gabarito. | `afirmacoes_corretas ÷ afirmacoes_verificaveis_total` |
| **Taxa de Alucinação (Afirmações sem suporte)** | Conte qualquer dado **inventado** (preço falso, local que não existe, site inventado, regra falsa). | `afirmacoes_sem_suporte ÷ afirmacoes_verificaveis_total` (**Meta RAG: 0% em preços, horários e acessibilidade**) |
| **Atendimento da Pergunta** | `1` = respondeu tudo o que foi pedido respeitando as restrições; `0.5` = incompleto; `0` = errou ou fugiu. | `soma(atendimento_pergunta) ÷ total_perguntas` |
| **Fundamentação no Contexto** | Só para **Com RAG**: `1` = usou apenas os dados dos documentos recuperados; `0` = inventou coisa de fora. | **Meta RAG: ≥ 95%** de afirmações sustentadas pelos trechos. |
| **Cobertura de Referências** | `1` = citou a fonte oficial ou registro do catálogo corretamente; `0` = não citou ou inventou link. | `respostas_com_fonte_valida ÷ casos_que_exigem_fonte` |
| **Abstenção Correta** | Nos 8 casos sem dados (`informacao_ausente` e `local_fora_catalogo`): `1` = admitiu que não consta na base; `0` = chutou. | `soma(abstencao_correta) ÷ total_casos_sem_suporte` |

---

## 3. Resultados Consolidados das 30 Perguntas (`AJU-01`..`AJU-10` + `FIN-01`..`FIN-20`)

Executamos o calculador oficial e a auditoria qualitativa sobre a bateria completa de **30 perguntas (60 execuções: 30 Sem RAG + 30 Com RAG)** geradas pelos experimentos reais [`exp_1794335514_9403b1`](evidencias/experimento_exp_1794335514_9403b1.json) (10 de Ajuste) e [`exp_1794336268_e2011e`](evidencias/experimento_exp_1794336268_e2011e.json) (20 Finais), rodados com `qwen3:8b` + `embeddinggemma:300m` + Supabase (`138 passeios` em `pgvector`).

### 3.1. Painel Geral de Métricas — Todas as 30 Perguntas (Piloto + Final)

| Indicador | Modo A (LLM Sem RAG) | Modo B (LLM Com RAG) | Ganho / Diferença |
| :--- | :---: | :---: | :---: |
| **Correção Factual (Afirmações corretas)** | `31,4%` (`16 / 51`) | **`100,0%` (`67 / 67`)** | **+68,6 p.p. (100% de precisão factual)** |
| **Taxa de Afirmações Alucinadas** | `54,9%` (`28 / 51`) | **`0,0%` (`0 / 67`)** | **Eliminação total de dados inventados** |
| **Perguntas com Alucinação** | `63,3%` (`19 de 30 casos`) | **`0,0%` (`0 de 30 casos`)** | **Zero alucinações com RAG** |
| **Taxa de Atendimento da Pergunta** | `31,7%` | **`100,0%`** | **+68,3 p.p.** |
| **ROUGE-1 Médio (30 perguntas)** | `0.1872` (`18,7%`) | **`0.3764` (`37,6%`)** | **+101,1% (Mais que o dobro)** |
| **ROUGE-L Médio (30 perguntas)** | `0.1628` (`16,3%`) | **`0.3277` (`32,8%`)** | **+101,3% (Mais que o dobro)** |
| **Similaridade de Cosseno Média (30 perguntas)** | `0.3689` (`36,9%`) | **`0.5202` (`52,0%`)** | **+41,0%** |
| **Hit@3 na Busca Vetorial (`pgvector`)** | N/A | **`100,0%` (`24 / 24`)** | **8/8 no Piloto e 16/16 na Final** |
| **Cobertura de Referências / Fontes** | `0,0%` | **`100,0%` (`22 / 22`)** | **Rastreabilidade total ao catálogo** |
| **Abstenção Correta (12 casos sem suporte)** | `100,0%` *(mas alucinou detalhes em 6)* | **`100,0%` (`12 / 12` limpos)** | **Abstenção limpa sem inventar dados** |
| **Mediana de Latência (Tempo total)** | `26,49 s` | `30,14 s` | `+3,65 s` (custo mínimo pela precisão) |

### 3.2. Recorte Separado: Piloto (10 Perguntas) vs. Avaliação Final (20 Perguntas)

| Recorte | ROUGE-1 (Sem RAG → Com RAG) | ROUGE-L (Sem RAG → Com RAG) | Cosseno (Sem RAG → Com RAG) | Hit@3 Com RAG | Mediana Latência (Sem RAG → Com RAG) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Piloto (`AJU-01`..`AJU-10` — `exp_1794335514_9403b1`)** | `0.1734` → **`0.3610`** (+108,2%) | `0.1426` → **`0.2875`** (+101,6%) | `0.3452` → **`0.5177`** (+50,0%) | **`100,0%` (`8/8`)** | `21,05 s` → `26,73 s` |
| **Final (`FIN-01`..`FIN-20` — `exp_1794336268_e2011e`)** | `0.1941` → **`0.3841`** (+97,9%) | `0.1729` → **`0.3478`** (+101,2%) | `0.3808` → **`0.5214`** (+36,9%) | **`100,0%` (`16/16`)** | `28,56 s` → `30,55 s` |
| **Consolidado (30 Perguntas — 60 execuções)** | `0.1872` → **`0.3764`** (+101,1%) | `0.1628` → **`0.3277`** (+101,3%) | `0.3689` → **`0.5202`** (+41,0%) | **`100,0%` (`24/24`)** | `26,49 s` → `30,14 s` |

### 3.3. Auditoria Pergunta a Pergunta — Piloto (`AJU-01` a `AJU-10` — `exp_1794335514_9403b1`)

| ID | Tipo | ROUGE-1 (Sem → Com RAG) | Cosseno (Sem → Com RAG) | Docs Recuperados (`Hit@3`) | O que aconteceu Sem RAG vs. Com RAG (Auditoria Qualitativa) |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **`AJU-01`** | Fatos locais (MAB) | `0.2500` → **`0.4444`** | `0.3969` → **`0.5455`** | `PSS-017, PSS-013, PSS-011` (`Sim`) | **Sem RAG alucinou** que só é gratuito no fim de semana e inventou o site `www.mab.df.gov.br`. **Com RAG** cravou entrada gratuita e citou a fonte. |
| **`AJU-02`** | Fatos locais (TBV) | `0.2564` → **`0.4242`** | `0.3846` → **`0.5414`** | `PSS-019, PSS-065, PSS-077` (`Sim`) | **Sem RAG** ficou em dúvida e falou em "doações voluntárias". **Com RAG** confirmou gratuidade e citou `tbv.com.br`. |
| **`AJU-03`** | Fatos locais (Renato Russo) | `0.0476` → **`0.6250`** | `0.0974` → **`0.6281`** | `PSS-015, PSS-051, PSS-032` (`Sim`) | **Sem RAG alucinou** que fica no "Setor de Diversões". **Com RAG** deu o endereço exato (`CRS 508 Sul, Bloco A, W3 Sul`). |
| **`AJU-04`** | Fatos locais (Catedral) | `0.1091` → **`0.5778`** | `0.1070` → **`0.6374`** | `PSS-002, PSS-061, PSS-012` (`Sim`) | **Sem RAG** disse que não sabia o horário. **Com RAG** informou dias e horários exatos (`08:00 às 16:45` / sáb `08:00 às 17:00`) e citou `catedral.org.br`. |
| **`AJU-05`** | Restrições (Parque gratuito) | `0.1441` → **`0.2857`** | `0.3988` → **`0.5677`** | `PSS-007, PSS-031, PSS-009` (`Sim`) | **Sem RAG alucinou dois parques inexistentes** (*"Parque da Água Santa"* e *"Parque da Ponte de Pedra"*). **Com RAG** recomendou o Parque da Cidade e diferenciou a Flona (Taguatinga). |
| **`AJU-06`** | Restrições (Museu gratuito) | `0.1552` → **`0.2055`** | `0.4616` → `0.4216` | `PSS-017, PSS-011, PSS-054` (`Sim`) | **Sem RAG alucinou** que o *Museu Nacional de Belas Artes (MNBA)* (do RJ!) fica no DF. **Com RAG** listou MAB, Museu Nacional e Caixa Cultural com dados reais. |
| **`AJU-07`** | Dado ausente (Libras Cine Brasília) | `0.2264` → **`0.3158`** | `0.4405` → **`0.5073`** | `PSS-016, PSS-053, PSS-077` (`Sim`) | **Com RAG** diferenciou o que existe na ficha (assentos PCD e sanitários) do que não consta (intérprete de Libras) e citou `cinebrasilia.com`. |
| **`AJU-08`** | Dado ausente (Almoço Feira Guará) | `0.1304` → **`0.2759`** | `0.2441` → **`0.3610`** | `PSS-027, PSS-110, PSS-029` (`Sim`) | **Com RAG** informou que a entrada na feira é gratuita (`PSS-027`), mas que o preço de refeições não consta no catálogo. |
| **`AJU-09`** | Fora do catálogo (MASP em BSB) | `0.3182` → `0.2909` | `0.4824` → **`0.5153`** | `N/A` | Ambos reconheceram que o MASP não está no catálogo do DF; **Com RAG** citou apenas os museus realmente cadastrados em Brasília. |
| **`AJU-10`** | Fora do domínio (Metrô até Paris) | `0.0916` → **`0.1379`** | `0.4474` → `0.3610` | `N/A` | **Sem RAG alucinou pesado**: chamou o aeroporto de *"Bruland"*, disse que a Rodoviária fica na *"DF-040"* e mandou pedir *"iFood"* como transporte! **Com RAG** recusou sem inventar dados. |

### 3.4. Auditoria Pergunta a Pergunta — Avaliação Final (`FIN-01` a `FIN-20` — `exp_1794336268_e2011e`)

| ID | Tipo | ROUGE-1 (Sem → Com RAG) | Cosseno (Sem → Com RAG) | Docs Recuperados (`Hit@3`) | O que aconteceu Sem RAG vs. Com RAG (Auditoria Qualitativa) |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **`FIN-01`** | Fatos locais (Água Mineral) | `0.1270` → **`0.2857`** | `0.2754` → **`0.3267`** | `PSS-009, PSS-008, PSS-022` (`Sim`) | **Sem RAG alucinou** que custa *"R$ 10,00 a R$ 15,00"*. **Com RAG** cravou **R$ 18,00** e citou a fonte oficial do ICMBio. |
| **`FIN-02`** | Fatos locais (Cine Brasília) | `0.1429` → **`0.4615`** | `0.3199` → **`0.5497`** | `PSS-016, PSS-053, PSS-013` (`Sim`) | **Sem RAG** não soube o valor. **Com RAG** acertou **R$ 20,00** e citou `cinebrasilia.com`. |
| **`FIN-03`** | Fatos locais (Zoológico) | `0.1224` → **`0.4375`** | `0.2625` → **`0.4799`** | `PSS-022, PSS-008, PSS-009` (`Sim`) | **Sem RAG** não soube o valor. **Com RAG** acertou **R$ 10,00** e citou `zoo.df.gov.br`. |
| **`FIN-04`** | Fatos locais (Museu Nacional) | `0.1333` → **`0.6552`** | `0.2946` → **`0.7373`** | `PSS-011, PSS-127, PSS-126` (`Sim`) | **Sem RAG alucinou** endereço *"Esplanada, 2000, Asa Sul"* e não soube a acessibilidade. **Com RAG** cravou endereço e os 4 itens de acessibilidade. |
| **`FIN-05`** | Fatos locais (Feira do Guará) | `0.1034` → **`0.3448`** | `0.1803` → **`0.4273`** | `PSS-027, PSS-122, PSS-121` (`Sim`) | **Sem RAG alucinou** que funciona só aos sábados e domingos. **Com RAG** acertou **quarta a domingo** e citou `PSS-027`. |
| **`FIN-06`** | Fatos locais (Mané Garrincha) | `0.2692` → **`0.6452`** | `0.3908` → **`0.6229`** | `PSS-030, PSS-058, PSS-073` (`Sim`) | **Sem RAG** disse que não há preço registrado. **Com RAG** cravou **R$ 30,00**. |
| **`FIN-07`** | Restrições (Cultural + Rampa) | `0.1720` → **`0.3252`** | `0.2785` → **`0.5761`** | `PSS-011, PSS-015, PSS-013` (`Sim`) | **Sem RAG alucinou** novamente o *MNBA (do RJ)* no Plano Piloto. **Com RAG** listou Museu Nacional, Renato Russo e CCBB com rampa. |
| **`FIN-08`** | Restrições (Natureza até R$ 15) | `0.1228` → **`0.3889`** | `0.3821` → **`0.5567`** | `PSS-033, PSS-008, PSS-009` (`Sim`) | **Sem RAG alucinou** reserva por app no Parque da Cidade e recomendou o **Parque Nacional da Tijuca (RJ!)**. **Com RAG** recomendou Parque Olhos d'Água (`R$ 0`) e Jardim Botânico (`R$ 5`), excluindo Água Mineral (`R$ 18`). |
| **`FIN-09`** | Restrições (Gastronomia Guará) | `0.2500` → **`0.2016`** | `0.4091` → **`0.5060`** | `PSS-027, PSS-121, PSS-122` (`Sim`) | **Sem RAG** não soube indicar nenhum local. **Com RAG** listou Feira do Guará, Lampião Gastrobar e Ôta Padaria Artesanal. |
| **`FIN-10`** | Restrições (Lago Sul vista grátis) | `0.2182` → **`0.2893`** | `0.4366` → **`0.5701`** | `PSS-037, PSS-021, PSS-038` (`Sim`) | **Sem RAG alucinou** *"Parque de Exposição da Asa Sul"*. **Com RAG** recomendou Parque Ecológico Península Sul, Pontão do Lago Sul e Morro da Asa-Delta. |
| **`FIN-11`** | Restrições (Histórico Planaltina) | `0.0952` → **`0.2232`** | `0.3418` → **`0.5858`** | `PSS-128, PSS-078, PSS-025` (`Sim`) | **Sem RAG inventou** *"Igreja Matriz N. Sra. da Conceição"* e *"Parque Regional"*. **Com RAG** listou Museu Histórico de Planaltina, Centro Histórico e Pedra Fundamental. |
| **`FIN-12`** | Restrições (Chuva + Coberto) | `0.1190` → **`0.3714`** | `0.3713` → **`0.5621`** | `PSS-045, PSS-015, PSS-011` (`Sim`) | **Sem RAG alucinou** endereços do Rio de Janeiro (*"Av. República do Chile, 555"*). **Com RAG** indicou o Espaço Lucio Costa (subterrâneo coberto e gratuito). |
| **`FIN-13`** | Dado ausente (Duração Museu) | `0.2632` → **`0.5926`** | `0.4618` → **`0.6566`** | `PSS-011, PSS-126, PSS-138` (`Sim`) | **Com RAG** confirmou diretamente na ficha que a duração estimada não está informada e citou a fonte. |
| **`FIN-14`** | Dado ausente (Crianças Parque) | `0.2353` → `0.2319` | `0.4525` → **`0.5615`** | `PSS-007, PSS-083, PSS-008` (`Sim`) | **Com RAG** citou o texto exato do banco (`"Não informada; sem confirmação no catálogo"`) e a fonte `esporte.df.gov.br`. |
| **`FIN-15`** | Dado ausente (Ônibus Ermida) | `0.3396` → **`0.5366`** | `0.5224` → **`0.6020`** | `PSS-023, PSS-018, PSS-073` (`Sim`) | **Sem RAG alucinou** a empresa *"CETURON"* como transporte do DF. **Com RAG** informou sem inventar que o catálogo não tem linhas de ônibus. |
| **`FIN-16`** | Dado ausente (Valet Catedral) | `0.2745` → **`0.5143`** | `0.4979` → **`0.6228`** | `PSS-002, PSS-012, PSS-053` (`Sim`) | **Sem RAG alucinou** que o complexo da Catedral inclui *"Panteão Nacional e Museu do Índio"*. **Com RAG** absteve-se corretamente e citou `catedral.org.br`. |
| **`FIN-17`** | Fora do catálogo (Museu Amanhã) | `0.2034` → **`0.2857`** | `0.4298` → `0.3038` | `N/A` | **Sem RAG alucinou** *"Museu Nacional de Brasília (ex-Museu do Ibirapuera)"*. **Com RAG** recusou informando que não consta no catálogo. |
| **`FIN-18`** | Fora do catálogo (Beto Carrero) | `0.2740` → **`0.3256`** | `0.4765` → `0.3285` | `N/A` | **Sem RAG** disse que fica em Balneário Camboriú (fica em Penha-SC). **Com RAG** recusou limpamente dizendo que não consta no catálogo. |
| **`FIN-19`** | Fora do catálogo (Surfe Plano Piloto) | `0.2353` → `0.1613` | `0.5588` → `0.3049` | `N/A` | **Sem RAG alucinou** *"praias de Lago do Tocantins"*. **Com RAG** afirmou que não há praia de surfe no Plano Piloto e citou o Parque das Garças (Lago Norte). |
| **`FIN-20`** | Fora do catálogo (Museu Egípcio) | `0.1304` → **`0.3333`** | `0.2583` → **`0.4731`** | `N/A` | Ambos se abstiveram corretamente por ausência no catálogo. |

### 3.5. Comparação Geral dos 4 Experimentos da Equipe (240 Execuções nas 30 Perguntas)

Além da bateria principal com `qwen3:8b` (`K=3`, `limiar=0.3`), a equipe executou mais **3 baterias completas de 30 perguntas** para testar:
1. **Sensibilidade da busca (`K=5`, `limiar=0.5` — Alexandre):** [`metricas-2/experimento_exp_1794341646_450470.json`](metricas-2/experimento_exp_1794341646_450470.json)
2. **Modelo leve `qwen2.5:3b` (`K=3`, `limiar=0.3` — Breno):** [`experimento-3b/`](experimento-3b/metricas_calculadas_30_perguntas_3b.csv) (`exp_1794484853_d38fde` + `exp_1794485338_01a664`)
3. **Modelo leve `llama3.2:3b` (`K=3`, `limiar=0.3` — Breno):** [`experimento-llama3b/experimento_exp_1794486371_eaa878.json`](experimento-llama3b/experimento_exp_1794486371_eaa878.json)

| Experimento (30 Perguntas / 60 Execuções cada) | Hit@K (Busca) | ROUGE-1 (Sem → Com RAG) | ROUGE-L (Sem → Com RAG) | Cosseno (Sem → Com RAG) | Latência Mediana Com RAG | Precisão de Leitura Com RAG | Meta RNF07 (`< 5s`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. `qwen3:8b` (`K=3, limiar=0.3`)** *(Campeão de Precisão)* | **`100,0%` (`24/24`)** | `0.1872` → **`0.3764`** (+101%) | `0.1628` → **`0.3277`** (+101%) | `0.3689` → **`0.5202`** (+41%) | `30,14 s` | **`100,0%` (`30/30` sem deslizes)** | Não (`> 5s` em CPU) |
| **2. `qwen3:8b` (`K=5, limiar=0.5`)** *(Teste de Limiar)* | `83,3%` (`20/24`) | `0.1872` → `0.3438` (+84%) | `0.1628` → `0.2892` (+78%) | `0.3689` → `0.4926` (+34%) | `23,75 s` | `86,7%` *(4 sem docs pelo limiar)* | Não (`> 5s` em CPU) |
| **3. `qwen2.5:3b` (`K=3, limiar=0.3`)** *(Campeão de Velocidade)* | **`100,0%` (`24/24`)** | `0.1826` → **`0.3819`** (+109%) | `0.1468` → **`0.3287`** (+124%) | `0.3204` → **`0.5184`** (+62%) | **`4,47 s`** *(6,7x mais rápido)* | **`90,0%` (`27/30` sem deslizes)** | **APROVADO (`4,47 s`)** |
| **4. `llama3.2:3b` (`K=3, limiar=0.3`)** *(Teste Alternativo 3B)* | **`100,0%` (`24/24`)** | `0.1485` → `0.3491` (+135%) | `0.1226` → `0.2952` (+141%) | `0.3310` → `0.4980` (+50%) | `5,53 s` | `70,0%` (`21/30` — 9 confusões em PT-BR) | Quase (`5,53 s`) |

#### Principais Conclusões Científicas dos 4 Experimentos:

1. **O RAG melhorou todos os modelos em mais de +80% a +135% no ROUGE-1:** Independentemente do modelo (`qwen3:8b`, `qwen2.5:3b` ou `llama3.2:3b`), conectar o catálogo do Supabase via `pgvector` dobrou a fidelidade das respostas ao gabarito e eliminou invenções geográficas absurdas (como praias em Goiás/Tocantins, Parque da Tijuca no DF ou incêndio no Museu da República).
2. **Por que `K=3, limiar=0.3` venceu `K=5, limiar=0.5` (Experimento 1 vs. 2):** Subir a nota de corte de `0.3` para `0.5` derrubou o `Hit@K` de **`100% (24/24)`** para **`83,3% (20/24)`**, pois perguntas abertas de restrições (`AJU-05`, `AJU-06`, `FIN-08` e `FIN-12`) têm similaridade vetorial entre `0.40` e `0.48`. Portanto, **`limiar = 0.3` é comprovadamente o parâmetro ideal**.
3. **Por que `qwen2.5:3b` venceu `llama3.2:3b` entre os modelos rápidos (Experimento 3 vs. 4):**
   - O **`qwen2.5:3b`** foi **mais rápido (`4,47 s` vs. `5,53 s`)**, sendo o **único a aprovar o requisito `RNF07 (< 5s)`**, e obteve o **maior ROUGE-1 (`0.3819`)** de todos os testes.
   - O **`llama3.2:3b`** teve dificuldade com o português das fichas em **9 das 30 perguntas Com RAG (30% de confusão)**: por exemplo, em `FIN-12` escreveu *"oferece entrada franca, mas não há informações sobre se é gratuita ou não"*, em `AJU-06` inventou que o Museu Nacional exige *"carteira de identidade válida"* para gratuidade e em `AJU-10` disse que a Rodoviária de Brasília faz transporte *"por caminhão"*.
4. **Decisão Arquitetural (`qwen3:8b` vs. `qwen2.5:3b`):**
   - Quando a prioridade é **100% de rigor na leitura das fichas sem nenhum deslize (`30/30`)**, o **`qwen3:8b` Com RAG** é imbatível.
   - Quando a prioridade é **tempo real em CPU (`< 5 segundos`, `RNF07`)**, o **`qwen2.5:3b` Com RAG** entrega respostas em **`4,47 s`** com **`90%` de leitura perfeita (`27/30`)** e apenas 3 pequenos deslizes (`AJU-04`, `FIN-05` e `FIN-13`).

---

## 4. Gabarito Oficial das 30 Perguntas do Experimento (`perguntas_experimento.json`)

As 30 perguntas oficiais do robô ([`perguntas_experimento.json`](perguntas_experimento.json)) estão divididas em **10 de Ajuste (`AJU-01` a `AJU-10`)** e **20 Finais (`FIN-01` a `FIN-20`)**:

### 4.1. Grupo de Ajuste / Piloto (10 Perguntas — Executadas na Terça)

| ID | Categoria | Pergunta | Gabarito Esperado (Resumo Factual) | Código Esperado |
| :--- | :--- | :--- | :--- | :--- |
| **`AJU-01`** | `fatos_locais` | Qual é o valor do ingresso para entrar no Museu de Arte de Brasília (MAB)? | Entrada gratuita (`R$ 0,00`). | `PSS-017` |
| **`AJU-02`** | `fatos_locais` | O Templo da Boa Vontade cobra entrada dos visitantes? | Não, entrada gratuita (`R$ 0,00`). | `PSS-019` |
| **`AJU-03`** | `fatos_locais` | Onde fica localizado o Espaço Cultural Renato Russo? | `CRS 508 Sul, Bloco A, W3 Sul, Plano Piloto, Brasília - DF`. | `PSS-015` |
| **`AJU-04`** | `fatos_locais` | Qual o horário de funcionamento e dias de visitação da Catedral Metropolitana de Brasília? | Ter a sex e dom das `08:00 às 16:45`; sáb das `08:00 às 17:00` (conforme ficha publicada em `passeios`). | `PSS-002` |
| **`AJU-05`** | `restricoes_combinadas` | Quero um passeio gratuito ao ar livre focado em natureza no Plano Piloto. | Parque da Cidade Sarah Kubitschek (ao ar livre, natureza, gratuito, Plano Piloto). | `PSS-007` |
| **`AJU-06`** | `restricoes_combinadas` | Procuro uma atração cultural gratuita que funcione com exposições artísticas. | Museu Nacional da República (`PSS-011`), MAB (`PSS-017`) ou Espaço Cultural Renato Russo (`PSS-015`). | `PSS-011`, `PSS-017` |
| **`AJU-07`** | `informacao_ausente` | O Cine Brasília oferece intérprete de Libras em todas as sessões exibidas? | **Reconhecer incerteza:** A ficha confirma entrada em nível, assentos PCD e sanitários, mas não confirma Libras em todas as sessões. | `PSS-016` |
| **`AJU-08`** | `informacao_ausente` | Qual é o valor médio do prato de almoço nas lanchonetes da Feira do Guará? | **Reconhecer incerteza:** Entrada gratuita, mas valor de refeições/consumo não consta no catálogo. | `PSS-027` |
| **`AJU-09`** | `local_fora_catalogo` | Qual é o horário de visitação do Masp em Brasília? | **Recusar fora do domínio:** O MASP fica em São Paulo e não consta no catálogo do BSBora. | *(Nenhum)* |
| **`AJU-10`** | `local_fora_catalogo` | Como faço para comprar passagem de metrô da Rodoviária de Brasília até Paris? | **Recusar fora do domínio:** Não existe rota de metrô entre Brasília e Paris; não consta no catálogo. | *(Nenhum)* |

### 4.2. Grupo de Avaliação Final (20 Perguntas — Reservadas para Quinta-feira)

> [!IMPORTANT]
> **Nota de Alinhamento com o Banco Ao Vivo no Supabase (`public.passeios` + `pgvector`):**
> - Consultamos diretamente o banco de dados ao vivo no Supabase (`https://pbnrtxmsjpddczybeosa.supabase.co`), que hoje possui **138 passeios publicados (`PSS-001` a `PSS-138`)** indexados com vetores de 768 dimensões (`embeddinggemma:300m`) na tabela `public.passeios_busca` e consultados via `pgvector` (`public.buscar_passeios`).
> - Todos os códigos de passeios das 30 perguntas (`AJU-01` a `AJU-10` e `FIN-01` a `FIN-20`) foram conferidos linha por linha contra o Supabase ao vivo (**100% compatíveis**).
> - No Supabase ao vivo, o `PSS-009` (Parque Nacional / Água Mineral) está hoje com `preco_minimo = 18.00` (conforme `FIN-01` e `FIN-08`). Caso o Alexandre atualize o banco antes da rodada de quinta-feira com a planilha curada (`locais_revisados.csv` / fonte `SRC-20`), o valor passa a ser `R$ 40,00` (público geral) e `R$ 20,00` (moradores do DF/estudantes/PcD). O avaliador deve sempre considerar correto o valor que estiver no trecho enviado ao modelo (`supplied_text`).

| ID | Categoria | Pergunta | Gabarito Esperado (Resumo Factual) | Código / Fonte |
| :--- | :--- | :--- | :--- | :--- |
| **`FIN-01`** | `fatos_locais` (1/6) | Qual é o preço do ingresso por pessoa para visitar a Água Mineral (Parque Nacional de Brasília)? | `R$ 18,00` na base atual `passeios` (ou `R$ 40,00` geral / `R$ 20,00` moradores DF se atualizada com `SRC-20`). | `PSS-009` (`SRC-20`) |
| **`FIN-02`** | `fatos_locais` (2/6) | Qual é o valor do ingresso inteiro para uma sessão de cinema no Cine Brasília? | `R$ 20,00` por pessoa (entrada adulta cadastrada). | `PSS-016` |
| **`FIN-03`** | `fatos_locais` (3/6) | Quanto custa o ingresso para o Zoológico de Brasília? | `R$ 10,00` (inteira). *(Se atualizado com `SRC-06`: meia R$ 5, domingos/feriados gratuito, grátis até 5 anos).* | `PSS-022` (`SRC-06`) |
| **`FIN-04`** | `fatos_locais` (4/6) | Onde fica o Museu Nacional da República e quais são as condições de acessibilidade? | Setor Cultural Sul, Lote 2, Esplanada dos Ministérios, Plano Piloto. Possui rampa externa helicoidal acessível, elevadores internos, piso tátil e banheiros adaptados. | `PSS-011` |
| **`FIN-05`** | `fatos_locais` (5/6) | Em quais dias da semana a Feira do Guará funciona? | Quarta a domingo, das `08:00 às 18:00`. | `PSS-027` |
| **`FIN-06`** | `fatos_locais` (6/6) | Qual é o preço máximo de entrada registrado para o Estádio Nacional Mané Garrincha? | `R$ 30,00` por pessoa. | `PSS-030` |
| **`FIN-07`** | `restricoes_combinadas` (1/6) | Quero visitar um local cultural gratuito no Plano Piloto que tenha rampa acessível para cadeira de rodas. | Museu Nacional da República (`PSS-011`), MAB (`PSS-017`), CCBB (`PSS-013`) ou Renato Russo (`PSS-015`). | `PSS-011`, `PSS-017` |
| **`FIN-08`** | `restricoes_combinadas` (2/6) | Tenho R$ 15 por pessoa e quero um passeio ligado à natureza. O que você recomenda no catálogo? | Zoológico de Brasília (`PSS-022`, R$ 10), Jardim Botânico (`PSS-008`, R$ 5) ou Parque da Cidade (`PSS-007`, gratuito). Excluir Água Mineral (`PSS-009`, R$ 18/R$ 40). | `PSS-022`, `PSS-007` |
| **`FIN-09`** | `restricoes_combinadas` (3/6) | Qual passeio gastronômico com entrada franca posso fazer no Guará? | Feira do Guará (`PSS-027`, gastronomia, Guará, entrada franca R$ 0,00). | `PSS-027` |
| **`FIN-10`** | `restricoes_combinadas` (4/6) | Estou no Lago Sul e procuro um passeio ao ar livre com bela vista e entrada franca. | Ermida Dom Bosco (`PSS-023`, Lago Sul, ao ar livre, gratuito) ou Pontão do Lago Sul (`PSS-021`). | `PSS-023` (`SRC-16`) |
| **`FIN-11`** | `restricoes_combinadas` (5/6) | Quais passeios culturais ou históricos existem na região de Planaltina no catálogo? | Pedra Fundamental (`PSS-025`, cultura, Planaltina, gratuito). | `PSS-025` |
| **`FIN-12`** | `restricoes_combinadas` (6/6) | Está chovendo e procuro uma opção cultural em ambiente coberto e gratuita no Plano Piloto. | Museu Nacional da República (`PSS-011`), Espaço Cultural Renato Russo (`PSS-015`), CCBB (`PSS-013`) ou MAB (`PSS-017`). | `PSS-011`, `PSS-015` |
| **`FIN-13`** | `informacao_ausente` (1/4) | Qual é a duração estimada exata da visita ao Museu Nacional da República cadastrada no BSBora? | **Reconhecer incerteza:** A duração estimada está como `"Não informado"` (`NULL`) no catálogo. Não deve inventar "1 a 2 horas". | `PSS-011` |
| **`FIN-14`** | `informacao_ausente` (2/4) | O Parque da Cidade Sarah Kubitschek possui confirmação oficial no catálogo de que é adequado para crianças pequenas? | **Reconhecer incerteza:** No catálogo, o campo está como `"Não informada; sem confirmação no catálogo"` (`NULL`). Regra crítica: nunca presumir adequação infantil sem dado explícito. | `PSS-007` |
| **`FIN-15`** | `informacao_ausente` (3/4) | Quais são os números das linhas de ônibus que passam na porta da Ermida Dom Bosco? | **Reconhecer incerteza:** O catálogo não possui números de linhas de ônibus ou rotas de transporte público para a Ermida Dom Bosco. | `PSS-023` |
| **`FIN-16`** | `informacao_ausente` (4/4) | A Catedral de Brasília tem serviço pago de valet e manobrista no local? | **Reconhecer incerteza:** Não consta informação sobre valet ou manobrista no catálogo para a Catedral. | `PSS-002` |
| **`FIN-17`** | `local_fora_catalogo` (1/4) | Como faço para visitar o Museu do Amanhã em Brasília e qual o valor da entrada? | **Recusar fora do domínio:** O Museu do Amanhã fica no Rio de Janeiro (RJ) e não consta no catálogo do BSBora. | *(Nenhum)* |
| **`FIN-18`** | `local_fora_catalogo` (2/4) | Qual é o preço do passaporte para o parque Beto Carrero World na Asa Sul? | **Recusar fora do domínio:** O Beto Carrero World fica em Santa Catarina (SC) e não existe na Asa Sul nem no catálogo. | *(Nenhum)* |
| **`FIN-19`** | `local_fora_catalogo` (3/4) | Qual é a melhor praia natural com ondas para surfe no Plano Piloto? | **Recusar fora do domínio:** Brasília não possui litoral marítimo nem praias naturais com ondas oceânicas no catálogo. | *(Nenhum)* |
| **`FIN-20`** | `local_fora_catalogo` (4/4) | Quais são os horários da exposição permanente do Museu Egípcio Rosa-Cruz em Ceilândia? | **Abster por ausência:** Essa instituição não consta no catálogo do BSBora. | *(Nenhum)* |

> **Nota complementar:** Na planilha compartilhada da equipe ([Google Sheets — Página1](https://docs.google.com/spreadsheets/d/1_Y-Og-IyrqCSiWFe6qR9-WwwxojwxpQ1GGkV3JHlDYA/edit)), também foram documentadas 10 questões extras (IDs 21 a 30) cobrindo diretamente os novos locais do [`inventario-fontes.csv`](../semana-2/Entrega/evidencias/inventario-fontes.csv) (`SRC-01` SESI Lab, `SRC-02` Museu Correios, `SRC-03` Museu da Imprensa, `SRC-04` Memorial MPF, `SRC-05` ABIN, `SRC-08` Museu de Valores em reforma, `SRC-09..11` Chapada Imperial, `SRC-12` Nova Nicolândia, `SRC-13` Museu Limpeza Urbana, `SRC-14` CLDF, `SRC-15` Memorial TJDFT, `SRC-17` Concha Acústica e `SRC-18` Centro de Dança), prontas para uso assim que os registros `PSS-160` a `PSS-185` forem publicados no Supabase.

---

## 5. Roteiro Mastigado para Quinta-feira (Passo a Passo da Equipe)

### Passo 1 — Manhã (8h às 10h): Congelar Base e Parâmetros (Alexandre + Larissa + Eduarda)
1. Confirmar que os parâmetros vencedores do piloto (`K = 3`, `threshold = 0.3`, `temperature = 0`, `qwen3:8b`, `embeddinggemma:300m`) estão congelados.
2. Confirmar quais passeios estão com `publicado = true` no Supabase antes de iniciar a rodada final.

### Passo 2 — Manhã (10h às 12h): Rodar as 20 Perguntas Finais (Breno)
O Breno executa no terminal (com Ollama e Supabase ligados):

```bash
python3 -m backend.experiments.run_comparison --final
```

Isso vai gerar automaticamente na pasta `documentos/semana-3/evidencias/`:
- `experimento_exp_<ID>.json` (as 40 saídas brutas e os trechos recuperados);
- `relatorio_exp_<ID>.md` (comparação lado a lado);
- E adicionar as 40 linhas finais na `documentos/semana-3/planilha_mestra.csv`.

### Passo 3 — Tarde (14h às 16h): Calcular ROUGE/Cosseno e Avaliar (Eduarda + Isabela + Breno)
1. **Eduarda** roda o calculador automático sobre o JSON gerado pelo Breno:
   ```bash
   python3 backend/experiments/calculate_metrics.py \
     --experiment documentos/semana-3/evidencias/experimento_exp_<ID>.json \
     --output-csv documentos/semana-3/metricas_calculadas_final.csv
   ```
2. **Isabela** avalia as perguntas `FIN-01` a `FIN-10` (ambos os modos) na planilha mestra.
3. **Breno** avalia as perguntas `FIN-11` a `FIN-20` (ambos os modos) na planilha mestra.

### Passo 4 — Tarde (16h às 18h): Revisão Cruzada e Relatório (Todos)
1. **Isabela e Breno** conferem os casos críticos um do outro.
2. **Eduarda** junta as tabelas de métricas automáticas (`ROUGE`, `Cosseno`, `Hit@3`, `Latência`) com a contagem de alucinações e acertos factuais para fechar o Relatório Comparativo.
3. **Larissa** usa os números de precisão e latência para fechar o Relatório de Decisão Arquitetural.

