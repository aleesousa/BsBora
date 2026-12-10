# BsBora — Relatório preliminar

**Residência em Inteligência Artificial · Challenge 2 · Semana 7**

> **Versão preliminar 0.1 · 10 de dezembro de 2026 · Em revisão pela equipe**

O BsBora reúne informações de lazer no Distrito Federal e ajuda a transformar uma consulta em um passeio compatível com o tempo e o dinheiro disponíveis. A rodada local comprovou a consulta com fonte pela API, o planejamento com cartaz e a inclusão de um passeio em **Meu mês**. Na Azure, após a recuperação do serviço de embeddings, as 21 consultas da bateria ampliada retornaram HTTP 200 em até 5 s. A jornada completa na revisão da banca, a avaliação com participantes e o ensaio da apresentação seguem em aberto. [Issue #82](https://github.com/aleesousa/BsBora/issues/82) · [Matriz da #79](evidencia_issue_79.md) · [Coleta ampliada na Azure](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencias/issue-131/coleta_bateria_ampliada_azure_49a1417.json)

A descrição do produto considera a `main` local em `6b432cbb09a6606e94efb3633154eb0a076bfc6c`, após o PR #145. A rodada de regressão documentada usa `decdfcd`, a verificação automatizada desta minuta usa o checkout `c3d5e45655f5280d8cb860e0658c83f1a545b6e1` do PR #147 e a revisão `49a1417` da demo Azure foi inferida do build registrado no ACR. O PR #134 de MLOps foi integrado posteriormente em `60a5f65`. A equipe ainda precisa fixar o SHA da banca e repetir a jornada nesse ambiente. [PR #145](https://github.com/aleesousa/BsBora/pull/145) · [PR #147](https://github.com/aleesousa/BsBora/pull/147) · [PR #134](https://github.com/aleesousa/BsBora/pull/134)

## 1. Problema e proposta

Moradores do DF precisam combinar informações espalhadas sobre o que fazer, o preço, o horário e o deslocamento para aproveitar seus dias livres. O piloto atende pessoas que planejam lazer sozinhas, em casal, com amigos ou com crianças, incluindo quem parte de diferentes regiões administrativas e tem um teto de gastos. O impacto esperado é reduzir esse trabalho de pesquisa e tornar previsível a decisão de sair. As metas da Seção 4 operacionalizam esse impacto. [Problema e público](../semana-1/1-problema.md) · [Metas do projeto](../semana-1/4-metricas.md)

A aplicação web reúne catálogo e filtros em **Explorar**, consultas com fontes em **Chat**, planejamento por texto ou cartaz em **Planejar com custos** e agenda e saldo em **Meu mês**. A recuperação semântica aproxima expressões equivalentes da descrição do catálogo. O OCR extrai pistas de título, data, sessão e preço de uma imagem. O LLM sintetiza evidências e apoia a seleção e a explicação de opções. Regras verificam códigos e campos do catálogo, conciliam sessão e turno, calculam valores em centavos, aplicam a reserva e bloqueiam gastos acima do saldo. Preço ou rota sem confirmação deixam o custo em aberto. [Escopo e execução](../../README.md) · [Contrato do cartaz](../semana-5/contrato_leitura_cartazes.md) · [Planejador e agentes](../../backend/agents/planner/README.md)

## 2. Arquitetura da demonstração

O catálogo guarda passeios, sessões de cinema e eventos com informações de origem e vigência conforme a fonte. O RAG combina recuperação semântica e busca textual conforme a coleção, com filtros de data, região e preço quando disponíveis. A busca textual atende nomes e termos exatos. A combinação amplia a recuperação por intenção e aproveita atributos estruturados para horários e preços. Em eventos, a aplicação pode sinalizar contingência textual quando a busca híbrida falha. A versão do modelo de embeddings precisa coincidir com o perfil do índice. [Arquitetura e execução](../semana-6/arquitetura-e-execucao.md) · [ADR de embeddings](../ADRs/ADR-001-escolha-do-modelo-de-embeddings.md) · [Recuperação no backend](../../backend/retrieval.py)

```text
EM LOTE
Fontes de eventos, cinema, OSM e passeios
  → coleta, saneamento, publicação e expiração
  → catálogo no Supabase (PostgreSQL)
  → documentos de busca → Ollama / embeddinggemma:300m
  → índice vetorial pgvector

ONLINE
Navegador • Explorar / Chat / Planejar com custos / Meu mês
  ↕ HTTP  • FastAPI
  ├─ Chat → RAG → catálogo e índice no Supabase
  │           ↳ embedding da consulta (Ollama, 768 dimensões)
  │        → DeepSeek ou Ollama → validação → resposta e fontes
  └─ Planejador → texto ou cartaz → RapidOCR se houver imagem
       → conciliação no catálogo e descoberta de candidatos
       → Eventos / Clima / Transporte / Financeiro
       → LLM apoia a seleção e a explicação de opções
       → regras de custos e agenda → detalhe → Meu mês
          Clima consulta Open-Meteo
          Transporte usa Nominatim e OSRM
```

Na rodada local da #79, os agentes reais usaram `qwen2.5:3b` e embeddings locais. A coleta de chat publicada usou `deepseek-flash` com um serviço Ollama separado para embeddings. Na revisão de referência, o Planejador também pode usar o provedor configurado para as tarefas com LLM. O fluxo do cartaz concilia o texto extraído com registros publicados e usa a coordenada do local quando confirmada. O Financeiro consome os custos calculados e o Planejador reavalia a opção ao detalhar. A validação da interface decide se o item entra no mês. [Arquitetura durante a #79](evidencia_issue_79.md#1-ambiente) · [Código do provedor do Planejador](https://github.com/aleesousa/BsBora/blob/6b432cb/backend/agents/planner/llm.py) · [Coordenadas no cartaz](evidencia_issue_99.md)

## 3. Jornada da banca e recuperação

**Ambiente registrado.** Em 08/12, a #79 executou a API local `decdfcd` no macOS 26.6 com Python 3.14.6, Supabase, Ollama e agentes reais. A rodada incluiu capturas no Chrome. O caso de consulta com fonte A1 passou pela API. A mesma consulta na interface com perfil sem data livre futura retornou HTTP 502 no caso A1w. Após o PR #145, o Chat foi limitado a consultas e o planejamento passou ao fluxo dedicado. A jornada precisa ser repetida pela interface na revisão que for à banca. [Matriz e limitações](evidencia_issue_79.md) · [Mudança de fluxo no PR #145](https://github.com/aleesousa/BsBora/pull/145)

| Etapa proposta para o ensaio | Resultado registrado | Evidência local |
| --- | --- | --- |
| Consultar teatro ou música de sábado e abrir a fonte | A API retornou Teatro Nacional Claudio Santoro, com fonte e data de verificação, em 20,1 s. O ensaio deve confirmar uma consulta informativa pelo site. | [A1 · resposta](evidencias/issue-79/respostas/A1_chat_recomendacao.json) |
| Anexar o cartaz do Teatro Sesc Garagem de 12/12, com Taguatinga, uma pessoa, ônibus e teto de R$ 80 | Sessão das 20h confirmada. Ingresso de R$ 20 + transporte estimado de R$ 12 = R$ 32. Restam R$ 48 no pedido. No detalhamento, saída 19h31 e chegada 19h50. | [A3 · plano](evidencias/issue-79/respostas/A3_planejar_cartaz.json) · [A4 · detalhe](evidencias/issue-79/respostas/A4_detalhar_aprovado.json) |
| Incluir a opção aprovada e recarregar **Meu mês** | Com orçamento mensal de R$ 300 e reserva de R$ 50, o saldo ficou em R$ 218. Passeio, total e sessão persistiram após recarga no mesmo navegador. | [A5 · agenda](evidencias/issue-79/navegador/04-meu-mes-sessao-e-saldo.jpg) · [A6 · recarga](evidencias/issue-79/navegador/05-meu-mes-apos-recarregar.jpg) |
| Repetir com teto de R$ 25 | Total de R$ 32, faltam R$ 7 e o plano fica em `revisao_necessaria`. É o bloqueio proposto para mostrar ao vivo. | [B1 · orçamento insuficiente](evidencias/issue-79/respostas/B1_orcamento_insuficiente.json) |
| Mostrar a contingência gravada de rotas indisponíveis | A resposta parcial indicou saldo de R$ 60 apenas sobre o ingresso, com transporte em aberto. A nova tentativa restabeleceu o total de R$ 32. | [C3 · falha](evidencias/issue-79/respostas/C3_rotas_indisponiveis_cartaz.json) · [C3 · nova tentativa](evidencias/issue-79/respostas/C3_nova_tentativa_cartaz.json) |

A demo HTTPS foi publicada na Azure e o chat e a recuperação foram revalidados em 10/12 no ambiente da #131. O ensaio de cartaz, custos e **Meu mês** acima foi local. Na janela da banca, vale confirmar a data futura do cartaz, a sessão no catálogo, o SHA e a saúde funcional antes de começar. O roteiro local e as capturas da matriz servem de contingência. [Abrir demo Azure](https://bsbora-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io) · [Guia de operação](guia_operacao_azure.md) · [Issue #83](https://github.com/aleesousa/BsBora/issues/83)

## 4. Avaliação e resultados

| Indicador e meta | Baseline | Resultado na data de corte | Revisão e evidência |
| --- | --- | --- | --- |
| Orçamento respeitado · 100% | 6 regressões de custo em `3c9494f`. O teste de carro esperava 1.300 centavos onde a regra padrão calculava 938. | 6/6 regressões corrigidas no conjunto dirigido. No cenário de 10 km de ida com carro, 938 centavos no padrão e 1.300 no fallback. Teto igual aprova, um centavo a menos bloqueia. A #79 também registrou o bloqueio com saldo mensal zerado. | `e365f8a` · [PR #139](https://github.com/aleesousa/BsBora/pull/139) · [Cálculo manual](../semana-6/evidencia_transporte_interface.md#5-regressões-de-combustível-e-orçamento) |
| Dias livres e horários · 100% | A Semana 6 registrou chegada antes da sessão de teste. | 3/3 verificações dirigidas passaram em A4, B2 e B3. A chegada precedeu a sessão, a saída após 21h excluiu a sessão das 20h e datas divergentes exigiram confirmação. O aviso genérico para turno ocupado ficou registrado para reteste. | `decdfcd` · [Matriz #79](evidencia_issue_79.md#2-matriz) |
| Afirmações sustentadas · ≥ 95% | Ollama com 9/12 respostas 200 inteiramente sustentadas (75,0%). | DeepSeek com 14/14 (100%) pelo mesmo critério por resposta. A métrica de afirmações individuais ainda requer contagem. Links listados em 14/15 consultas contra 12/15 no Ollama. Duas sugestões da #79 tinham links de pesquisa do Google, com qualidade de fonte limitada. | `d48b76c` × `c97346e` · [Avaliação por pergunta](evidencia_avaliacao_chat_rag.md) · [Limitações #79](evidencia_issue_79.md#5-limitações-com-impacto-e-encaminhamento) |
| Latência útil · até 5 s (RNF07) | Ollama local com 1/15 (6,7%) HTTP 200 em até 5 s. Cinema na Semana 6 levou 9,11 s em um caso. | DeepSeek local com 5/15 (33,3%), abaixo da meta para a maioria da amostra. Azure pós-recuperação com 21/21 no chat da bateria ampliada. Planejamento real teve 79,9 s por texto e 10,2 s por cartaz em A2 e A3. | `d48b76c` × `c97346e`, Azure `49a1417` inferido e `decdfcd` · [#81](evidencia_avaliacao_chat_rag.md) · [#79](evidencia_issue_79.md) · [#131](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md) |
| Satisfação · média ≥ 4/5 | Sem série de participantes disponível. | Nota e tamanho amostral por participante pendentes. O PR #147 registra checagem em Chrome com dados simulados no celular e desktop. | `c3d5e45` · [Issue #80](https://github.com/aleesousa/BsBora/issues/80) · [PR #147](https://github.com/aleesousa/BsBora/pull/147) |
| Diversidade · ≥ 3 categorias quando viável | Sem distribuição mensal anotada. | Sem conjunto com mês, opções disponíveis e categorias para calcular aderência à meta. | [Metas da Semana 1](../semana-1/4-metricas.md) |
| Erro de transporte · mediana < 20% com referência | Rota calculada até a região administrativa. | Em 11 cenários a #100 mediu a variação ao usar o ponto real de destino. 372/375 passeios e eventos publicados tinham coordenadas válidas (99,20%). A comparação entre estimativas não oferece tempo ou custo observado em campo para calcular erro. | `b23ff49` · [Medição #100](evidencia_issue_100.md) |

[Requisitos não funcionais](../semana-1/6-requisitos.md#requisitos-não-funcionais) · [Verificação histórica do chat](../semana-6/evidencia_issue_72.md)

**Catálogo e transporte.** A #78 complementou um índice comercial parcial com o CSV versionado para recuperar a Feira da Torre de TV pela função e pela API. A suíte específica registrou 13 testes aprovados na evidência da correção `b434e39`. A evidência identifica fonte, vigência e preço da amostra de banca, distingue gratuidade de preço desconhecido e preserva coordenadas ausentes como dado em aberto. O falso positivo em consulta comercial por padaria ficou em acompanhamento na #146. A #99 passou as coordenadas do evento conciliado ao Transporte. No caso do teatro, o trajeto a partir de Taguatinga mudou de 14,70 km e 18 min para 17,38 km e 19 min. A tarifa de ônibus do cenário continuou em R$ 12. [Evidência #78](evidencia_issue_78.md) · [Evidência #99](evidencia_issue_99.md) · [Issue #146](https://github.com/aleesousa/BsBora/issues/146)

**Tempo do Transporte.** No ensaio da #124 com serviços simulados, a mediana por estimativa em três destinos com origem compartilhada caiu de 1,506 s para 0,991 s. As duas versões completaram 15/15 estimativas, e as chamadas de geocodificação caíram de 15 para 5. Nas condições normais, 20/20 pedidos de cada versão entregaram a primeira avaliação com custo completo até 5 s. Em falha, o prazo manteve o transporte em aberto. A validação ponta a ponta do Planejador com provedores reais na revisão da banca permanece pendente. [Ensaio e resultados #124](evidencia_issue_124.md)

### Chat e RAG · recálculo da #81

A rodada de 08/12 reaplicou as mesmas 15 perguntas nos dois provedores com Supabase, busca híbrida e embeddings Ollama de 768 dimensões. As revisões e os horários registrados diferem. A avaliação da Semana 3 usava outro conjunto centrado em passeios e serve como referência histórica. A comparação com SHA idêntico foi feita na #131, em homologação local. [Protocolo histórico](../semana-3/protocolo_avaliacao_e_gabarito.md) · [Avaliação #81](evidencia_avaliacao_chat_rag.md)

| Métrica | Ollama · qwen2.5:3b · d48b76c | DeepSeek · deepseek-flash · c97346e |
| --- | ---: | ---: |
| HTTP 200 no chat | 12/15 (80,0%) | 14/15 (93,3%) |
| Respostas 200 inteiramente sustentadas, por anotação | 9/12 (75,0%) | 14/14 (100%) |
| Respostas 200 com links, sobre as 15 consultas | 12/15 (80,0%) | 14/15 (93,3%) |
| Abstenção nos casos sem dado confirmado | 4/4 (100%) | 4/4 (100%) |
| Hit@3 por pertinência anotada, com dois casos limítrofes | 11/11 (100%) | 11/11 (100%) |
| Hit@3 estrito na reavaliação de alvos nomeados da #131 | 5/5 (100%) | 5/5 (100%) |
| Mediana e P95 do chat, 15 chamadas por rodada | 9,825 s · 17,219 s | 5,557 s · 6,575 s |
| HTTP 200 em até 5 s | 1/15 (6,7%) | 5/15 (33,3%) |

O P95 por ordem é o maior tempo com 15 chamadas, pela posição `ceil(0,95 × 15) = 15`. O JSON da reexecução Ollama registra **17,219 s** em S3-01. A tabela por pergunta e a nota da evidência Markdown preservam valores da rodada anterior `4d109cc`, cujo máximo era **12,925 s** em S3-03. Para latência, os números acima vêm das linhas dos JSONs. O agregado DeepSeek de 6/15 inclui a falha 502 de EV-02 em 1,948 s. Com a exigência de uma resposta entregue com sucesso, ficam 5/15. [JSON Ollama](evidencia_avaliacao_chat_rag.json) · [JSON DeepSeek](evidencia_avaliacao_chat_rag_deepseek.json) · [Reexecução e histórico](https://github.com/aleesousa/BsBora/commit/0e18044)

O Ollama falhou com JSON inválido em três consultas de passeios e omitiu eventos gratuitos ou sessões recuperadas em EV-01, CN-01 e CN-02. O DeepSeek teve uma falha de JSON inválido em EV-02. O primeiro embedding frio e as consultas vetoriais alongam a espera mesmo quando a geração é remota. O ganho de 43,4% na mediana local da #81 é descritivo. Em homologação na mesma revisão, a #131 encontrou um ganho de 37,3% na mediana. [Gabaritos e análise por pergunta](evidencia_avaliacao_chat_rag.md) · [Comparação em homologação](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md#4-shadow-e-comparativo-de-configurações)

## 5. Produção, automação e custo

O PR #126 empacotou FastAPI, site e RapidOCR em imagem Linux AMD64 com um worker. O Compose mantém o modelo em volume local. Na demo Azure Container Apps, a operação usa uma réplica durante a apresentação para preservar a sessão do Planejador em memória entre plano e detalhe e manter o limitador do Nominatim no mesmo processo. A proposta Vercel + VPS foi documentada como alternativa. A implantação que gerou evidências é Azure. [PR #126](https://github.com/aleesousa/BsBora/pull/126) · [Dockerfile](../../Dockerfile) · [Compose](../../compose.yaml) · [Plano Vercel](planejamento-deploy-vercel.md) · [Operação Azure](guia_operacao_azure.md)

| Etapa | Estado na data de corte |
| --- | --- |
| Coleta em lote | GitHub Actions agenda cinema e Sympla diariamente e locais OSM semanalmente. Os fluxos alimentam o catálogo. Cinema e Sympla registram resumo operacional. |
| Indexação em lote | Extração, geração e sincronização de embeddings ficam na rotina de preparação do catálogo, com verificação de integridade e do perfil vetorial. A demo roda com `AUTO_INDEX_ENABLED=false`. |
| Inferência online | FastAPI recupera dados, chama os modelos e valida resultados sob demanda. Os agentes consultam rotas e clima quando necessário. |
| CI | Em pull requests e pushes para `main`, a suíte Python roda no GitHub Actions. Auditoria de dependências, análise estática e varredura de segredos são informativas. A suíte web foi executada separadamente. |
| Publicação | O workflow manual automatiza build e push para o ACR. O PR #143 adicionou tag pelo SHA curto e imagem de embeddings com o modelo embutido. A troca da imagem da Container App e a checagem pós-publicação seguem o guia operacional. |

[Workflows de coleta e CI](../../.github/workflows) · [Rotina de indexação](../../backend/index_catalog.py) · [Workflow ACR](../../.github/workflows/deploy_acr_image.yml) · [PR #143](https://github.com/aleesousa/BsBora/pull/143)

**Cenário mensal de piloto.** Hipótese em dólares, com 1.000 consultas de chat estimadas em uma chamada cada e 100 planejamentos estimados em três chamadas de geração cada. São 1.300 chamadas, com hipótese de 2.000 tokens de entrada e 400 de saída por chamada. O cenário reserva 40 horas com os dois contêineres ligados, 1 vCPU e 2 GiB somados, um ACR Basic e até 500 MB de banco. Tarifas de referência consultadas em 10/12/2026. Os recursos alocados e o volume são premissas do orçamento, sujeitos a medição. [Azure Container Apps](https://azure.microsoft.com/en-us/pricing/details/container-apps/) · [Tabela de preços DeepSeek](https://api-docs.deepseek.com/quick_start/pricing/) · [Planos Supabase](https://supabase.com/pricing)

| Componente | Cálculo e faixa mensal estimada |
| --- | --- |
| Azure Container Apps | 144.000 vCPU-s e 288.000 GiB-s. Estimativa de US$ 0 de computação e requisições se a franquia mensal da assinatura estiver disponível e as réplicas ficarem em zero fora da janela. |
| Registro de imagens e armazenamento | ACR Basic cerca de US$ 5/mês como referência. Supabase Free US$ 0 até 500 MB de banco. Para banco Pro, US$ 25/mês com 8 GB incluídos no cenário de um projeto. |
| DeepSeek Flash | 2,6 milhões de tokens de entrada sem cache e 0,52 milhão de saída. Com tarifas de US$ 0,15 e US$ 0,60 por milhão fora do pico e o dobro no pico, estimativa de US$ 0,70 a US$ 1,40. |
| Total de referência | Cerca de US$ 5,70 a US$ 6,40/mês com Supabase Free, ou US$ 30,70 a US$ 31,40 com Pro. Tráfego excedente, observabilidade faturada, tributos e horas adicionais são variáveis à parte. |

[Franquia e faturamento Azure](https://learn.microsoft.com/azure/container-apps/billing) · [Estimativa de ACR Basic da Microsoft](https://github.com/microsoft/vscode-azureresourcegroups/blob/main/resources/agents/azure-deploy/prepare/references/pricing-guide-services.md) · [Preços da DeepSeek](https://api-docs.deepseek.com/quick_start/pricing/) · [Preços do Supabase](https://supabase.com/pricing)

**Modelos próprios ou API gerenciada.** Um servidor de referência com 4 vCPU, 8 GiB de RAM e 160 GiB de SSD custa cerca de US$ 48/mês em CPU compartilhada. É um cenário de orçamento para hospedar API, embeddings e um LLM pequeno, com capacidade e latência a aferir sob concorrência. O Ollama próprio elimina cobrança por token, mas exige dimensionamento, atualização de modelos, cache, alertas e recuperação. A API DeepSeek reduz a operação do modelo gerador e teve menor mediana no mesmo SHA em homologação, com dependência de rede, limites e disponibilidade do provedor. Na implantação híbrida, o serviço de embeddings e o índice continuam sob controle da equipe. [Referência de VPS](https://www.digitalocean.com/pricing/droplets) · [Medição da #131](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md)

## 6. Monitoramento, drift e revalidação

O chat registra provedor, status, tempo total, etapas e `request_id`, com uso de tokens quando informado. O Planejador usa `planner_fase`, `planner_agente` e `planner_catalogo`; a coleta gera métricas e alertas operacionais nos resumos do GitHub Actions. No C3 da #79, `388f4785…` identifica a resposta parcial por falha de rota e `3e351d5c…` a nova tentativa. O 503 de chat na #79 tinha identificador no log e faltava no retorno ao cliente. A #131 acrescentou `event_ranking` ao log da versão de MLOps. A agregação usou amostra sintética e a coleta publicada de fallback veio da sondagem, já que a imagem da demo antecedia essa instrumentação. [Logs de C3](evidencias/issue-79/logs/C3_rotas_indisponiveis_cartaz.jsonl) · [Observabilidade do chat](../../backend/README.md#tempo-de-resposta-e-observabilidade) · [Evidência #131](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md)

Na coleta versionada de cinema, em 10/12 às 15h11 BRT, 3.690 sessões foram sincronizadas no Supabase, 290 registros foram despublicados e o artefato registrou zero alertas. O consolidado de eventos de 09/12 às 22h05 BRT registrou 422 eventos e zero sincronizações naquela rodada. Entre os alertas do consolidado, Sympla retornou zero eventos válidos e usou um snapshot offline com quatro dias. [Métricas de cinema](../../dados/scraper/sessoes_brasilia_metricas.json) · [Métricas de eventos](../../dados/scraper/eventos_consolidados_metricas.json)

A política da #131 roda após publicação ou por disparo manual, com pelo menos 15 perguntas e 5 alvos nomeados. A bateria ampliada tem 21 perguntas e 11 alvos. Ela alerta para Hit@3 estrito <90%, erro HTTP >10%, fallback >15%, cobertura de links <85% e latência mediana >7 s ou P95 >10 s, com níveis críticos adicionais. A saída vai para JSON, resumo e artefato no GitHub Actions. O workflow manual entrou na `main` no PR #134. [Política, coleta e runbook](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md) · [Workflow de monitoramento](https://github.com/aleesousa/BsBora/blob/60a5f65/.github/workflows/monitor_mlops.yml)

| Validação em 10/12 | Resultado | Ambiente e evidência |
| --- | --- | --- |
| Drift induzido | Hit@3 estrito de 5/5 para 4/5 e links de 10/10 para 7/10. Regras sinalizaram perda de recuperação e cobertura. | Simulação sobre a referência `c97346e` · [Experimento](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md#31-ensaio-controlado-simulação-sobre-a-referência-da-81) |
| Incidente e recuperação | Durante falha de embeddings, 10/15 erros 503 e Hit@3 de 1/5. Às 15h58 BRT, após restaurar o modelo, 15/15 HTTP 200 em até 5 s e Hit@3 de 5/5. | Azure, `49a1417` inferido · [Revalidação](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencias/issue-131/coleta_revalidacao_azure_49a1417.json) |
| Coleta ampliada pós-recuperação | Às 16h59 BRT, 21/21 respostas 200 até 5 s, links em 17/17 respostas com alvo e Hit@3 de 11/11. Fallback medido 0/21, mediana 3,2 s e P95 3,7 s. | Azure, `49a1417` inferido · [Bateria ampliada](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencias/issue-131/coleta_bateria_ampliada_azure_49a1417.json) |
| Shadow com bateria de teste | Ambos com 15/15 HTTP 200, 5/5 no Hit@3 estrito e links em 11/11 casos com alvo. Mediana de 9,996 s para 6,264 s e P95 de 17,253 s para 8,029 s. A política indicou promover DeepSeek. | Homologação local, mesmo SHA `3cd5632` · [Comparativo](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md#4-shadow-e-comparativo-de-configurações) |

O incidente ocorreu depois do escalonamento a zero, quando a réplica antiga do Ollama perdeu o modelo armazenado no sistema de arquivos. A equipe restaurou o modelo e executou uma coleta nova no ambiente de produção. O PR #143 embute o modelo na imagem e prepara o build. Falta confirmar em evidência da banca qual imagem está ativa e validar a retomada após recriação da réplica. [Recuperação e ação no PR #134](https://github.com/aleesousa/BsBora/pull/134#issuecomment-7599073838) · [PR #143](https://github.com/aleesousa/BsBora/pull/143)

O projeto usa modelos pré-treinados. A resposta à degradação é corrigir ou atualizar o catálogo, reindexar com o digest compatível, restaurar o serviço de embeddings ou trocar o provedor, conforme o sinal. A nova coleta precisa ser posterior ao incidente e cumprir os limiares. O alvo calculado de rollback foi `deepseek-flash` em `c97346e`. O exercício de rollback na Azure depende da imagem rastreável da configuração aprovada e permanece pendente. O shadow usou consultas de teste em homologação. A/B, canário ou shadow com tráfego real ainda não foram demonstrados. [Resposta a incidentes e rollback](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md#5-resposta-à-degradação-e-rollback)

## 7. Reprodução e revisão com a equipe

1. Fixar o SHA e anotar ambiente, navegador, provedor, modelo e digest de embeddings, tabelas e janela de teste. Na raiz do projeto, criar o ambiente Python com as dependências e configurar `backend/.env` pelo exemplo. Para a matriz histórica, usar `CHAT_PROVIDER=ollama`, `PLANNER_AGENTS_MODE=real` e `AUTO_INDEX_ENABLED=false`; com Docker, preparar os modelos conforme o guia. [Como rodar](../../COMO_RODAR.md) · [Ambiente da regressão](evidencia_issue_79.md#1-ambiente)
2. Executar `.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000` e abrir o site na mesma origem. Conferir `GET /api/health`, o embedding de 768 dimensões e uma consulta real ao `POST /api/retrieve` com PSS-002 no top-3. Repetir a jornada da Seção 3. [Operação Azure e sondas](guia_operacao_azure.md#3-como-validar-saúde--teste-funcional-de-embeddings--busca-semântica)
3. Para repetir a #79, subir as quatro instâncias com as condições da matriz e executar `.venv/bin/python documentos/semana-7/evidencias/issue-79/rodar_matriz.py`. Guardar JSON, captura, horário, status, duração e `request_id`. Para a avaliação do chat, usar o coletor da #131 com `--coletar <URL> --revisao <SHA> --saida-coleta <arquivo.json>` no código que contém o PR #134. A geração histórica da #81 foi preservada nas respostas por pergunta. [Script e cenários #79](evidencia_issue_79.md) · [Coletor MLOps](https://github.com/aleesousa/BsBora/blob/60a5f65/backend/experiments/mlops_monitor_drift.py)
4. Rodar `.venv/bin/python -m pytest backend/tests -q` e `node --test web/tests/*.test.mjs`, registrando o provedor e isolando credenciais. Na #79, o backend teve 1 falha dependente do Supabase real em `decdfcd` e `e3c9f4d`, com 1.094 e 1.102 aprovações. O PR #134 isolou esse teste do Supabase. Na checagem desta minuta, em `c3d5e45`, a suíte web passou 107/107 com Node 24.21.0. Com Ollama e sem credenciais de Supabase, passaram 1.164/1.164 testes do backend (Python 3.14.6). Com DeepSeek selecionado e sem credenciais de Supabase, o backend registrou 1.155 aprovações e 9 falhas de testes do Planejador vinculados à configuração de provedor e aos mocks. O PR #139 já registrava as nove falhas nessa configuração. [Suítes da #79](evidencia_issue_79.md#3-suítes-automatizadas) · [Correção do isolamento](https://github.com/aleesousa/BsBora/pull/134#issuecomment-7599073838) · [PR #139](https://github.com/aleesousa/BsBora/pull/139)

### Roteiro proposto · até 15 minutos

| Tempo | Conteúdo | Frente sugerida |
| --- | --- | --- |
| 0–2 min | Problema, público e jornada de quem escolhe um passeio no DF. | Produto |
| 2–5 min | Arquitetura e decisões sobre busca híbrida, OCR e regras financeiras. | Arquitetura e dados |
| 5–10 min | Consulta com fonte, cartaz com custo, **Meu mês** e bloqueio de orçamento. | Interface e Planejador |
| 10–13 min | Evidências com denominador, comparação de provedores e recuperação na Azure. | Avaliação e operação |
| 13–15 min | Limitações e margem para perguntas. | Equipe |

Para a #83, usar os números recalculados da #81 e identificar as diferenças entre a regressão local, a coleta Azure e o SHA do ensaio. Perguntas técnicas podem abordar a comparação de provedores, a espera por embeddings, a distinção entre gratuidade e preço desconhecido e o bloqueio do plano quando faltam custo ou sessão confirmada. Ainda é preciso definir nomes por trecho, cronometrar o ensaio, verificar legibilidade de gráficos e slides e abrir os arquivos e links em outro dispositivo. [Issue #83](https://github.com/aleesousa/BsBora/issues/83)

**Pendências para revisar em 11/12.** Confirmar o SHA e repetir a jornada pela URL ou pela contingência local, incluindo recarga da agenda, erro escolhido e reteste após mudanças de catálogo ou orçamento. Buscar três sessões com participantes da #80 nas tarefas de filtrar um evento, planejar com orçamento e consultar ou remover o passeio em **Meu mês**. Anotar dispositivo, navegador, conclusão, ajuda, tempo e nota de satisfação. Conferir teclado, foco, rótulos, mensagens e origem manual quando a geolocalização for negada. Fechar a sincronização entre roteiro, slides, captura de reserva e relatório com a equipe. [Regressão #79](https://github.com/aleesousa/BsBora/issues/79) · [Usabilidade #80](https://github.com/aleesousa/BsBora/issues/80) · [Critérios da #82](https://github.com/aleesousa/BsBora/issues/82)
