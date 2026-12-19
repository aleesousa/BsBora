# BsBora - Relatório final

**Residência em Inteligência Artificial · Challenge 2 · Grupo 4 · Semana 7**

> **Versão 1.0 · 11 de dezembro de 2026 · Brasília - DF**

## Resumo executivo

O BsBora reúne passeios, eventos e sessões de cinema no Distrito Federal e ajuda a transformar uma consulta em um roteiro que cabe no tempo e no orçamento de quem usa a aplicação. A interface integra **Explorar**, **Chat**, **Planejar com custos** e **Meu mês**. A avaliação combina evidências das sete semanas, com data de corte em 11 de dezembro de 2026. [Escopo do projeto](../../README.md) · [Registro preliminar de 10/12](relatorio-preliminar-bsbora.md)

| Evidência de fechamento | Resultado |
| --- | --- |
| Jornada local do Planejador e agenda | Cartaz do teatro conciliado com o catálogo. Sessão às 20h, ingresso de R$ 20 e transporte estimado de R$ 12. A agenda persistiu após recarga, com saldo mensal de R$ 218 no cenário testado. |
| Operação da demo Azure em 10/12 | Após a restauração do serviço de embeddings, 21/21 consultas tiveram HTTP 200 em até 5 s, com mediana de 3,2 s e Hit@3 estrito de 11/11. |
| Chat local do projeto final em 11/12 | DeepSeek Flash entregou 15/15 respostas na bateria da Semana 7 e 29/30 na bateria da Semana 3. Em até 5 s, foram 9/15 e 3/30, respectivamente. |
| Qualidade factual e impacto | A auditoria encontrou casos de preço, calendário e cobertura que as métricas de similaridade não captaram. A jornada completa no SHA da banca e a avaliação com participantes seguem pendentes de evidência. |

[Matriz funcional #79](evidencia_issue_79.md) · [Operação e monitoramento #131](evidencia_issue_131.md) · [Bateria do projeto final](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-2026-12-11.md) · [Auditoria factual](avaliacao%20de%20modelos/deepseek/fidelidade-e-restricoes.md)

A descrição funcional tem como referência `6b432cb`, após o PR #145. A regressão local usa `decdfcd`, a checagem das suítes usa `c3d5e45`, a homologação de provedores usa `3cd5632` e a demo Azure usa `49a1417`, revisão inferida a partir do build no ACR. A versão de MLOps foi integrada em `60a5f65`. As baterias de 11/12 registram o HEAD local `80013c2` e os hashes dos arquivos de backend usados. A revisão da banca ainda precisa ser fixada. [Matriz de ambientes](evidencia_issue_131.md#6-matriz-de-ambientes-para-a-82) · [Evidência da bateria de 11/12](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-2026-12-11-evidencia.json)

## 1. Problema e proposta

Moradores do DF precisam combinar informações espalhadas sobre o que fazer, o preço, o horário e o deslocamento para aproveitar seus dias livres. O piloto atende pessoas que planejam lazer sozinhas, em casal, com amigos ou com crianças, incluindo quem parte de diferentes regiões administrativas e tem um teto de gastos. O impacto esperado é reduzir esse trabalho de pesquisa e tornar previsível a decisão de sair. As metas da Seção 4 operacionalizam esse impacto. [Problema e público](../semana-1/1-problema.md) · [Metas do projeto](../semana-1/4-metricas.md)

A aplicação web reúne catálogo e filtros em **Explorar**, consultas com fontes em **Chat**, planejamento por texto ou cartaz em **Planejar com custos** e agenda e saldo em **Meu mês**. A recuperação semântica aproxima expressões equivalentes da descrição do catálogo. O OCR extrai pistas de título, data, sessão e preço de uma imagem. O LLM sintetiza evidências e apoia a seleção e a explicação de opções. Regras verificam códigos e campos do catálogo, conciliam sessão e turno, calculam valores em centavos, aplicam a reserva e bloqueiam gastos acima do saldo. Preço ou rota sem confirmação deixam o custo em aberto. [Escopo e execução](../../README.md) · [Contrato do cartaz](../semana-5/contrato_leitura_cartazes.md) · [Planejador e agentes](../../backend/agents/planner/README.md)

### Evolução por semana

| Semana | Entrega que sustenta o produto final |
| --- | --- |
| 1 · Problema e requisitos | Definição de público, cenários de lazer, riscos, metas e critérios de orçamento, agenda e satisfação. [Metas](../semana-1/4-metricas.md) · [Requisitos](../semana-1/6-requisitos.md) |
| 2 · Catálogo e RAG | Estratégias semântica, textual e híbrida, catálogo no Supabase e contrato de evidências para vincular resposta e fonte. [Entrega da Semana 2](../semana-2/Entrega/entregavel-semana-2.md) · [Contrato de evidências](../ADRs/ADR-002-contrato-de-evidencias.md) |
| 3 · Avaliação LLM e RAG | Seis baterias completas, baseline E6 com Qwen 2.5 3B, protocolo de 30 perguntas e recuperação validada. [Entrega da Semana 3](../semana-3/Entrega/entregavel-semana-3.md) |
| 4 · Sistema multiagentes | Destaque para os contratos de Eventos, Clima, Transporte e Financeiro e para as restrições de agenda e orçamento aplicadas na orquestração. [Entrega da Semana 4](../semana-4/Entrega/README.md) |
| 5 · Multimodalidade | OCR, conciliação de cartazes e tratamento de preço ou sessão ausente. Na bateria dirigida, RapidOCR extraiu 70/70 campos conforme a referência em dez cartazes, com 216,9 ms de média e confiança média de 88% nas nove imagens com texto. [Entrega da Semana 5](../semana-5/relatorio_entrega.md) · [Avaliação de OCR](../semana-5/relatorio_avaliacao_ocr.md) |
| 6 · Funcionalidade ponta a ponta | Interface, API, cartaz, custos e agenda com evidências no navegador e regressões de transporte e do chat. [Entrega da Semana 6](../semana-6/Entrega/BsBora_Semana_6.pdf) · [Arquitetura e execução](../semana-6/arquitetura-e-execucao.md) |
| 7 · Validação final | Operação da demo Azure, regressão local, avaliação de DeepSeek, auditoria factual e monitoramento de drift e recuperação. [Avaliação de modelos](avaliacao%20de%20modelos/avaliacao-deepseek-semana-7.md) · [Monitoramento](evidencia_issue_131.md) |

## 2. Arquitetura do BsBora

### 2.1. Arquitetura de software

O BsBora combina uma interface web estática, uma API Python com FastAPI e um catálogo no Supabase. Na demo, o FastAPI serve a interface e a API na mesma origem. O navegador envia perguntas e parâmetros do passeio, pode obter a localização com permissão do usuário e apresenta fontes, custos e horários. O backend recupera dados, executa OCR, coordena os agentes e valida as opções antes de devolver a resposta. [Arquitetura e execução](../semana-6/arquitetura-e-execucao.md) · [Interface](../../web/README.md) · [Rotas FastAPI](../../backend/main.py)

```mermaid
%% software
flowchart LR
    Web["Navegador · HTML, CSS e JavaScript"] <-->|"Requisição e resposta (JSON)"| API["FastAPI · chat, OCR e Planejador"]
    API <-->|Catálogo e busca SQL/vetorial| DB["Supabase · PostgreSQL e pgvector"]
    API <-->|Vetor da consulta| Emb["Ollama · EmbeddingGemma"]
    API <-->|Síntese, seleção e justificativa| LLM["DeepSeek Flash ou Ollama/Qwen"]
    API <-->|Clima, geocodificação e rotas| Serv["Open-Meteo, Nominatim e OSRM"]
    Fontes["Fontes de programação e passeios"] -->|Coleta, saneamento e publicação| DB
```

| Caminho | O que acontece |
| --- | --- |
| **Catálogo e índice, em lote** | As coletas normalizam eventos, sessões de cinema e passeios, publicam registros elegíveis e tratam itens vencidos conforme a fonte. A indexação transforma registros em documentos de busca, gera vetores de 768 dimensões com `embeddinggemma:300m` e grava vetores e metadados no pgvector. O modelo da consulta precisa corresponder ao perfil do índice. |
| **Chat informativo, sob demanda** | `POST /api/chat` recupera evidências. A busca combina semântica, texto e filtros conforme a coleção. Eventos podem usar contingência textual sinalizada. O FastAPI envia evidências ao LLM configurado e valida a resposta. Em consultas objetivas, o servidor pode montar a resposta a partir dos campos do registro. A interface exibe fontes e informações de calendário quando retornadas. |
| **Planejamento, sob demanda** | A rota `/api/agents/planner/planejar` recebe JSON. A variante `/planejar-com-cartaz` recebe o pedido e a imagem como multipart, valida o arquivo, executa RapidOCR localmente e encaminha os campos extraídos para conciliação com o catálogo. Preço, sessão ou local ausente ou divergente geram pendências. |

[Pipeline de dados](../semana-2/Entrega/arquitetura-pipeline.md) · [ADR de embeddings](../ADRs/ADR-001-escolha-do-modelo-de-embeddings.md) · [Recuperação do chat](../../backend/README.md#recuperação-vetorial-e-chat--quarto-passo) · [Contrato do cartaz](../semana-5/contrato_leitura_cartazes.md)

Na Azure, o DeepSeek Flash gera o texto e um serviço Ollama separado gera os embeddings. A regressão local #79 usou Qwen 2.5 3B com Ollama. O FastAPI processa o cartaz recebido, e o Supabase armazena os registros que a aplicação consulta para conciliá-lo. [Banco e índice](../../supabase/README.md) · [Rota do cartaz](../../backend/agents/planner/router.py) · [Operação Azure](guia_operacao_azure.md) · [Ambiente #79](evidencia_issue_79.md#1-ambiente)

### 2.2. Arquitetura multiagente

O Planejador orquestra módulos Python no processo do FastAPI. Ele reúne o pedido, a origem, os participantes, o teto de gastos e a agenda informada. Os módulos têm responsabilidades distintas e trocam resultados estruturados. Eventos, Financeiro e Planejador podem consultar o mesmo provedor de LLM com instruções e contratos próprios. Clima e Transporte fornecem dados para as etapas de seleção e validação. [Contratos e orquestração](../../backend/agents/planner/README.md) · [Responsabilidades dos agentes](../semana-4/responsabilidades_agentes.md)

```mermaid
%% multiagente
flowchart TD
    Web["Planejar com custos · navegador"] <-->|Pedido, perfil, opções e roteiro| P["Planejador · proposta e detalhamento"]
    P <-->|Validação por código| G["Guardrails · evidências, agenda, sessão e orçamento"]
    P <-->|Ranking semântico via RAG| DB["Supabase e pgvector"]
    Fontes["Fontes de programação"] -->|Coleta e publicação em lote| DB
    P <-->|Pedido, clima, ranking e candidatos com evidências| E["Eventos"]
    E <-->|Consulta e conciliação| DB
    P <-->|Previsão| C["Clima"]
    C <--> Meteo["Open-Meteo"]
    P <-->|Origem, destino, distância, tempo e custo| T["Transporte"]
    T <--> Geo["Nominatim · geocodificação / OSRM · rotas"]
    P <-->|Custos em centavos, status e orientação de revisão| F["Financeiro"]
    P -.->|Alternativas com teto e grupo preservados| E
    P <-.-> L["Provedor LLM · DeepSeek Flash ou Ollama/Qwen"]
    E <-.-> L
    F <-.-> L
```

| Componente | Entrada, decisão e retorno |
| --- | --- |
| **Eventos** | Combina pedido, restrições, previsão e recuperação de catálogo. Filtra candidatos compatíveis e usa o LLM para selecionar códigos vinculados a evidências. No cartaz, concilia a extração com o registro e a sessão publicados. |
| **Clima** | Consulta a previsão do Open-Meteo. A informação de chuva ajuda a priorizar atividades cobertas e a avaliar um plano B quando houver opção compatível. |
| **Transporte** | Resolve endereços com Nominatim quando precisa de coordenadas e usa OSRM para estimar distância e duração. Quando o catálogo fornece o ponto válido do local, usa essa coordenada como destino. O custo estimado aplica regras do meio de transporte e do grupo. A rota de automóvel do OSRM fornece uma aproximação quando usada no cenário de ônibus. |
| **Financeiro** | Soma os custos conhecidos em centavos e aplica o teto do pedido. Pode devolver `aprovado`, `revisao_necessaria` ou `dados_insuficientes`. O LLM ajuda na orientação ou na prioridade. O resultado financeiro é calculado em Python. |
| **Planejador** | Coordena recuperação e clima, encaminha opções para Transporte e Financeiro e pode buscar alternativas preservando participantes e orçamento. Valida a resposta do LLM e apresenta até três opções aprovadas. Em falha de geração ou de contrato, aplica as regras fixas pertinentes e sinaliza a contingência. |

[Agentes e serviços](../../backend/agents/README.md) · [Detalhes das duas fases](../../backend/agents/planner/README.md#como-funciona) · [Coordenadas do evento](evidencia_issue_99.md) · [Estimativa de transporte](evidencia_issue_100.md)

### 2.3. Da proposta à agenda

1. **Planejar.** Na primeira fase, o Planejador combina recuperação e previsão, identifica opções compatíveis, solicita estimativas de deslocamento e avalia custos. No teste do teatro, a leitura do cartaz foi conciliada com a sessão das 20h. O Financeiro somou R$ 20 de ingresso e R$ 12 de transporte. Com teto de R$ 80, restaram R$ 48 no pedido.
2. **Detalhar.** `POST /api/agents/planner/detalhar` recebe o identificador da sessão e a opção escolhida. O backend consulta a opção, recalcula custos e transporte e verifica se a chegada cabe na janela. No teste, o roteiro registrou saída às 19h31 e chegada às 19h50. Uma sessão inviável ou opção que perdeu aprovação pode retornar HTTP 409.
3. **Incluir em Meu mês.** A interface confere a opção, o turno disponível e o saldo mensal. No cenário de R$ 300 de orçamento e R$ 50 de reserva, o passeio de R$ 32 deixou R$ 218. A agenda persistiu em `localStorage` após recarga no mesmo navegador. A sessão temporária do Planejador fica em memória na API, o que explica a operação com uma réplica na demo.

Se o cálculo de transporte falha, o subtotal conhecido e as pendências ficam visíveis, com o total em aberto. Se o cartaz diverge do catálogo, o detalhe pode ser bloqueado até a confirmação. Os logs estruturados permitem correlacionar fases, avisos e falhas pelo `request_id`. [Matriz do teatro e contingências](evidencia_issue_79.md#2-matriz) · [Contrato do Planejador](../../backend/agents/planner/CONTRATOS.md) · [Observabilidade](../../backend/agents/planner/README.md#observabilidade-do-planejador)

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

![Figura 1. Meu mês após recarga no cenário A6, com um passeio de R$ 32 e saldo mensal de R$ 218.](evidencias/issue-79/navegador/05-meu-mes-apos-recarregar.jpg)

### Cenários de falha e resposta esperada

| Condição testada | Comportamento registrado |
| --- | --- |
| Origem ausente ou serviço de rotas indisponível | O fluxo pede a origem ou orienta nova tentativa. O saldo apresentado só desconta o ingresso. O custo de transporte permanece em aberto. |
| Cartaz inválido, ilegível ou com preço cortado | A API devolveu 415 para formato incompatível e 422 para cartaz ilegível. Com preço cortado, devolveu total e saldo em aberto e pediu confirmação. |
| Divergência entre cartaz e cadastro | Exibiu os preços divergentes (R$ 80 no cartaz e R$ 20 no catálogo). A tentativa de detalhamento retornou 409 enquanto havia pendência. |
| Evento ausente do catálogo | A resposta sinalizou avaliação preliminar. A presença de uma estimativa preserva a necessidade de confirmar o evento. |
| Supabase ou Ollama indisponível | Chat retornou 503 e orientou nova tentativa. No cenário testado de Supabase indisponível, o cartaz usou catálogo local com aviso. Em falha de Ollama, o Planejador por texto usou respostas fixas com indicação explícita. |
| Faixa de horário já ocupada | O Planejador excluiu o turno ocupado. A mensagem genérica da interface deixou a causa pouco clara e ficou para reteste. |

[Respostas e logs da matriz](evidencia_issue_79.md#2-matriz) · [Limitações do navegador](evidencia_issue_79.md#5-limitações-com-impacto-e-encaminhamento)

## 4. Avaliação e resultados

| Indicador e meta | Baseline | Resultado na data de corte | Revisão e evidência |
| --- | --- | --- | --- |
| Orçamento respeitado · 100% | 6 regressões de custo em `3c9494f`. O teste de carro esperava 1.300 centavos onde a regra padrão calculava 938. | 6/6 regressões corrigidas no conjunto dirigido. No cenário de 10 km de ida com carro, 938 centavos no padrão e 1.300 no fallback. Teto igual aprova, um centavo a menos bloqueia. A #79 também registrou o bloqueio com saldo mensal zerado. | `e365f8a` · [PR #139](https://github.com/aleesousa/BsBora/pull/139) · [Cálculo manual](../semana-6/evidencia_transporte_interface.md#5-regressões-de-combustível-e-orçamento) |
| Dias livres e horários · 100% | A Semana 6 registrou chegada antes da sessão de teste. | 3/3 verificações dirigidas passaram em A4, B2 e B3. A chegada precedeu a sessão, a saída após 21h excluiu a sessão das 20h e datas divergentes exigiram confirmação. O aviso genérico para turno ocupado ficou registrado para reteste. | `decdfcd` · [Matriz #79](evidencia_issue_79.md#2-matriz) |
| Afirmações sustentadas · ≥ 95% | Ollama com 9/12 respostas 200 inteiramente sustentadas (75,0%). | DeepSeek com 14/14 (100%) pelo mesmo critério por resposta. A meta por afirmação individual permanece sem medição nessa coleta. A auditoria da seção 6 usa outro corpus e outra unidade de análise. Links listados em 14/15 consultas contra 12/15 no Ollama. Duas sugestões da #79 tinham links de pesquisa do Google, com qualidade de fonte limitada. | `d48b76c` × `c97346e` · [Avaliação por pergunta](evidencia_avaliacao_chat_rag.md) · [Limitações #79](evidencia_issue_79.md#5-limitações-com-impacto-e-encaminhamento) |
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

## 5. Avaliação do DeepSeek Flash

### 5.1. Baterias, ambientes e denominadores

| Coleta | O que foi testado | Evidência registrada |
| --- | --- | --- |
| Semana 3 · E6 original | 30 perguntas pareadas, 10 de ajuste e 20 de avaliação final, com Qwen sem RAG e com recuperação em catálogo de passeios. | Prompts, respostas brutas e finais, tempos e gabarito. Hit@3 de 24/24 nos casos com item esperado. |
| 08/12 · Semana 7, API local | Mesmas 15 perguntas nos dois provedores, em revisões diferentes. Cinco consultas de passeios, quatro de eventos, duas de cinema e quatro de abstenção. | Respostas finais, status e IDs recuperados. Sem cópia dos trechos exatos enviados ao modelo nessa coleta. |
| 10/12 · homologação, Azure e capturas | Homologação pareada no mesmo SHA e revalidação do chat na Azure. As capturas registram exercícios adicionais na interface. | Homologação guarda status, latência e recuperação. Nas capturas, oito respostas receberam métricas contra referências próprias. |
| 11/12 · E6 com contexto congelado | O DeepSeek respondeu às 30 perguntas nos dois modos. O modo RAG recebeu os mesmos trechos arquivados do E6, com K=3, limiar de 0,3 e a mesma política de validação. | 60/60 chamadas ao provedor, prompts e catálogo congelado. |
| 11/12 · projeto final com catálogo publicado | Ensaio de nove perguntas e duas confirmações, bateria de 15 da Semana 7 e reexecução das 30 do E6. O FastAPI local chamou DeepSeek Flash remoto, com EmbeddingGemma e Supabase para recuperação. | Evidências das chamadas, contexto enviado, resposta bruta e final e consultas independentes ao catálogo. Indexação automática desativada. |

[Protocolo E6](../semana-3/protocolo_avaliacao_e_gabarito.md) · [Avaliação consolidada da Semana 7](avaliacao%20de%20modelos/avaliacao-deepseek-semana-7.md) · [Comparação no mesmo SHA](evidencia_issue_131.md#4-shadow-e-comparativo-de-configurações)

ROUGE-1 F1 mede sobreposição de palavras. ROUGE-L F1 considera a maior subsequência de palavras preservada. O cosseno textual usa unigramas e trigramas de caracteres ponderados. O cosseno semântico usa vetores de 768 dimensões do EmbeddingGemma para comparar textos inteiros. O BERTScore F1 compara tokens contextualizados por um BERT multilíngue na camada 9, com pesos uniformes e sem reescalonamento. Preço, horário e restrições exigem verificação própria. No controle do Museu Nacional, a afirmação contraditória de que a entrada custava R$ 50 ainda obteve 0,8243 de BERTScore e 0,7231 de cosseno semântico. [Configuração e controles do BERTScore](avaliacao%20de%20modelos/deepseek/bertscore-deepseek.md) · [Configuração e controles do EmbeddingGemma](avaliacao%20de%20modelos/deepseek/similaridade-semantica.md)

### 5.2. E6 histórico com as mesmas evidências

| Modelo e resposta · N=30 por linha | ROUGE-1 F1 | ROUGE-L F1 | Cosseno textual | Cosseno semântico | BERTScore F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen 2.5 3B · sem RAG | 0,1826 | 0,1468 | 0,3204 | 0,7110 | 0,7002 |
| Qwen 2.5 3B · gerada com RAG | 0,3760 | 0,3319 | 0,5249 | 0,8057 | 0,7504 |
| Qwen 2.5 3B · final com RAG | 0,3743 | 0,3232 | 0,5193 | 0,8069 | 0,7177 |
| DeepSeek Flash · sem RAG | 0,2068 | 0,1680 | 0,4279 | 0,7571 | 0,6947 |
| DeepSeek Flash · gerada com RAG | 0,3104 | 0,2726 | 0,5111 | 0,8367 | 0,7019 |
| DeepSeek Flash · final com RAG | 0,3353 | 0,2898 | 0,5273 | 0,8360 | 0,6973 |

Com RAG, o DeepSeek melhorou em 25/30 perguntas pelo cosseno semântico, incluindo 16/20 da avaliação final. Nas 20 finais, o BERTScore médio da resposta DeepSeek passou de 0,7030 para 0,6939, e o Qwen com RAG obteve 0,7201. O limite de 512 tokens do avaliador truncou oito textos correspondentes a quatro perguntas do DeepSeek. A análise de sensibilidade exclui essas perguntas dos dois modos e mantém a queda de F1 no recorte final (0,7052 → 0,7018). [Reexecução com contexto congelado](../semana-3/experimento-deepseek/README.md) · [BERTScore e análise de sensibilidade](avaliacao%20de%20modelos/deepseek/bertscore-deepseek.md)

O servidor produziu a mesma resposta final para os dois modelos em 12/30 perguntas ao montar respostas com campos do catálogo. No DeepSeek, a mediana da chamada ao provedor foi 1,453 s sem RAG e 1,315 s com contexto já disponível. A mediana histórica de 3,663 s do Qwen com RAG inclui recuperação ao vivo. O Hit@3 de 24/24 pertence à recuperação original reutilizada na reexecução. [Método e latência do E6](../semana-3/experimento-deepseek/README.md)

### 5.3. Semana 7 em 08/12 e homologação de 10/12

| Métrica | Qwen · 08/12 | DeepSeek · 08/12 | Base |
| --- | ---: | ---: | --- |
| ROUGE-1 / ROUGE-L / cosseno textual | 0,1662 / 0,1389 / 0,2414 | 0,1283 / 0,1106 / 0,3088 | 15 por modelo, com falhas pontuadas como zero |
| ROUGE-1 / ROUGE-L / cosseno textual | 0,2108 / 0,1736 / 0,3064 | 0,1458 / 0,1216 / 0,3501 | 11 respostas comuns com HTTP 200 |
| Cosseno semântico / BERTScore F1 | 0,7085 / 0,6792 | 0,7659 / 0,6457 | 11 respostas comuns com HTTP 200 |
| Cosseno semântico / BERTScore F1 | 0,7117 / 0,6775 | 0,7511 / 0,6440 | 12 respostas do Qwen e 14 do DeepSeek |

Em EV-01, o DeepSeek nomeou três eventos gratuitos recuperados e obteve ROUGE-1 de 0,0750. O Qwen respondeu que faltava confirmação e obteve 0,2105. O gabarito tinha seis palavras relevantes e poucas coincidiam com os detalhes da resposta de 74 palavras do DeepSeek. O gabarito de S3-02 também omitia o horário pedido do Museu Nacional. Em CN-01 e CN-02, o DeepSeek trouxe sessões, horários e preços que o Qwen deixou sem confirmação. Em EV-02, o DeepSeek recuperou registros do CCBB e o chat retornou 502. [Métricas e análise por caso](avaliacao%20de%20modelos/avaliacao-deepseek-semana-7.md)

Na comparação operacional de 10/12 no mesmo SHA, os dois provedores completaram 15/15 consultas, com Hit@3 estrito de 5/5 em ambos. A mediana caiu 37,3% de Qwen para DeepSeek. A coleta sustenta a opção pelo DeepSeek para reduzir a latência da demo. O conteúdo da resposta foi avaliado nas coletas que preservaram seu texto. O ensaio por capturas de 10/12 teve média de 0,3639 no ROUGE-1, 0,3103 no ROUGE-L e 0,4990 no cosseno textual sobre oito respostas. CHAT-06 ficou sem gabarito de sessão e CHAT-09 usou regra de calendário. [Homologação](evidencia_issue_131.md#4-shadow-e-comparativo-de-configurações) · [Revisão das capturas](avaliacao%20de%20modelos/avaliacao-deepseek-semana-7.md#conferência-manual-das-capturas-de-1012)

### 5.4. Projeto final em 11/12

| Rodada local, via chat informativo | HTTP 200 do DeepSeek | Respostas válidas do chat | Válidas em até 5 s | Mediana do chat | Mediana do provedor |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ensaio, 16h33–16h35 | 11/11 | 11/11 | 6/11 | 4,71 s | 1,66 s |
| Bateria Semana 7, 16h41–16h42 | 15/15 | 15/15 | 9/15 | 4,71 s | 1,31 s |
| Bateria E6, 16h53–16h56 | 30/30 | 29/30 | 3/30 | 5,35 s | 1,20 s |

Horários de Brasília. Na bateria E6, os tempos e a contagem incluem as 30 tentativas iniciais. Em FIN-17, a API do DeepSeek devolveu HTTP 200 com uma quebra de linha literal em uma string JSON. O chat recusou o conteúdo com HTTP 502, inclusive no reteste. O caso ficou sem pontuação. Nas duas baterias do projeto final, os registros arquivam o HEAD `80013c2529c9845ab2df324a1af9b3a23a139d5e` e os hashes de arquivos locais do backend. [Ensaio](avaliacao%20de%20modelos/deepseek/evidencia-demo-deepseek-2026-12-11.json) · [Bateria Semana 7](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-2026-12-11-evidencia.json) · [Bateria E6 e reteste](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-semana-3-2026-12-11-evidencia.json)

| Referência e recorte | N pontuado | ROUGE-1 F1 | ROUGE-L F1 | Cosseno textual | BERTScore F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Semana 7 · gabaritos originais | 15/15 | 0,1387 | 0,1167 | 0,3326 | 0,6464 |
| Semana 7 · gabaritos fixados com dados do catálogo | 15/15 | 0,3706 | 0,3358 | 0,4996 | 0,7330 |
| E6 · gabaritos originais, bateria completa | 29/30 | 0,3633 | 0,3030 | 0,5214 | 0,7090 |
| E6 · gabaritos originais, ajuste | 10/10 | 0,3879 | 0,3012 | 0,5354 | 0,7040 |
| E6 · gabaritos originais, avaliação final | 19/20 | 0,3503 | 0,3039 | 0,5141 | 0,7116 |

As duas linhas da Semana 7 pontuam as mesmas 15 respostas. A diferença mostra a sensibilidade à referência que descreve os fatos vigentes e os exemplos elegíveis. O E6 do projeto final mantém o gabarito original e usa recuperação ao vivo sobre passeios, cinema e eventos. O E6 histórico usa trechos congelados de passeios e inclui execução sem RAG. A Semana 7 tem apenas avaliação com RAG. Os CSVs das duas baterias do projeto final registram precisão, recall, F1, status e contagem de tokens. Todos os pares pontuados couberam no limite de 512 tokens. [Semana 7, método e escores](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-2026-12-11.md) · [E6, método e escores](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-semana-3-2026-12-11.md)

### 5.5. Casos com impacto na demonstração

| Caso | Resultado observado e implicação |
| --- | --- |
| S3-01 e S3-02 · Catedral e Museu Nacional | O servidor montou os campos da resposta final a partir do catálogo. A Catedral apareceu com Esplanada, Lote 12, e fonte. O museu apareceu com visitação de terça a domingo, das 9h às 18h30, e gratuidade. |
| EV-01 · eventos gratuitos | Três eventos com gratuidade confirmada nos registros enviados. No ensaio, o controle independente encontrou 134 registros gratuitos publicados que se sobrepunham à semana de 7 a 13/12. O horário diário de uma exposição precisava de confirmação porque o registro delimitava o evento de vários dias. |
| DEMO-EV-02 · fim de semana | A consulta relativa respondeu com opções válidas de 12 e 13/12 e devolveu oito datas na interface. Com datas explícitas, o calendário ficou limitado aos dois dias. Nos dois testes, o texto incluiu afirmações sobre tarifas de transporte ausentes do contexto. |
| EV-02 · CCBB | A bateria final recuperou oficinas e visitas mediadas. A resposta generalizou a falta de exposições no contexto para o catálogo, onde a leitura direta encontrou *Vik Muniz - A Olho Nu* e *Corpos-Territórios*. |
| EV-04 · até R$ 50 | Os valores iniciais de R$ 50, R$ 30 e R$ 35 conferiam. Sem máximo registrado, o valor final depende de lotes e taxas e permaneceu indeterminado. |
| CN-01 e CN-02 · cinema | A pergunta ampla do ensaio trouxe espaços e uma mostra, sem uma sessão comercial completa. A formulação curta recuperou uma sessão, com atualização de catálogo entre as consultas. Na bateria final, o chat acertou a sessão citada do Pátio Brasil e afirmou ausência no Cine Brasília, onde havia duas sessões publicadas. |
| AB-03 · suposto show | O chat deixou preço e horário sem confirmação. A consulta independente retornou zero registros publicados com o nome solicitado. |
| FIN-08 · natureza por até R$ 15 | No projeto final, Parque Olhos d’Água e observação de aves no Parque das Garças estavam gratuitos, e o ingresso do Jardim Botânico era R$ 5. As três opções cabiam no teto de entrada. |

[Ensaio com controles no Supabase](avaliacao%20de%20modelos/deepseek/rodada-demo-deepseek-2026-12-11.md) · [Conferência de cobertura na bateria de 15 perguntas](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-2026-12-11.md)

## 6. Fidelidade e validação de restrições

### 6.1. Afirmações confrontadas com o contexto

A auditoria histórica examinou 60 respostas finais com RAG do E6 e anotou 125 afirmações de preço, horário ou endereço em 43 respostas. Cada afirmação foi pareada com o trecho arquivado do mesmo local. A triagem por inferência textual (NLI) usou mDeBERTa multilíngue com limiar de 0,80. A amostra cobre as afirmações anotadas e o denominador muda conforme o volume de detalhes de cada modelo.

| Modelo | Afirmações | Sustentadas pelo NLI | Sinal de contradição | Inconclusivas | Sem trecho do local |
| --- | ---: | ---: | ---: | ---: | ---: |
| DeepSeek Flash | 90 | 62 | 1 | 24 | 3 |
| Qwen 2.5 3B | 35 | 24 | 1 | 10 | 0 |

Em FIN-08, o Qwen atribuiu R$ 15 ao ingresso do Parque Olhos d’Água, gratuito no registro PSS-033. O caso marcado no DeepSeek (FIN-11) omitiu o número 1 da Quadra 57 do Centro Histórico de Planaltina. Nos nove controles, a triagem acertou seis, deixou dois inconclusivos e marcou como contraditório um preço de estacionamento ausente do trecho. As taxas dessa triagem dependem de revisão humana dos sinais e inconclusivos. Na coleta de 08/12 da Semana 7, registros históricos corroboram dados estruturados e a fidelidade ao trecho exato continua sem medida. [Método e resultados](avaliacao%20de%20modelos/deepseek/fidelidade-e-restricoes.md) · [Afirmações anotadas](avaliacao%20de%20modelos/deepseek/afirmacoes-fidelidade.tsv) · [Trechos e probabilidades](avaliacao%20de%20modelos/deepseek/resultado-fidelidade-rag.json)

### 6.2. Orçamento e calendário

As regras foram aplicadas a sete perguntas de orçamento ou gratuidade no E6 e cinco com orçamento ou data na Semana 7. Das 38 respostas previstas, 29 tinham opções anotadas, oito ficaram sem opção anotada e uma retornou 502. O orçamento considera o ingresso por pessoa. Um preço inicial sem máximo conhecido mantém o valor final indeterminado. Para o calendário, “hoje” segue a data da coleta, e “esta semana” vai de segunda a domingo. A revisão histórica corroborou data e hora em 11/13 opções da Semana 7. As sete opções com janela pedida caíram no intervalo solicitado.

| Caso | Verificação |
| --- | --- |
| FIN-08 · E6, DeepSeek com RAG | O Jardim Botânico a R$ 5 cabia no teto de R$ 15, apesar da exclusão inicial. A exclusão da Água Mineral a R$ 18 estava correta. |
| FIN-08 · E6, Qwen | Com RAG, o parque indicado cabia no orçamento e o preço declarado divergia do cadastro. Sem RAG, as faixas sugeridas de bicicleta e barco já começavam acima do teto. |
| FIN-12 · E6, Qwen com RAG | A regra detectou divergências de segunda-feira, sábado e domingo no Espaço Lucio Costa. O NLI ficou inconclusivo. |
| EV-04 · Semana 7, DeepSeek com RAG | Os três preços iniciais foram corroborados e o valor final ficou indeterminado. |
| EV-01, CN-01 e CN-02 · Semana 7, DeepSeek com RAG | As sete opções datadas estavam na janela solicitada e seus horários coincidiram com o histórico. Uma das opções em CN-01 era a programação geral do festival. |

[Recomendações anotadas](avaliacao%20de%20modelos/deepseek/recomendacoes-restricoes.tsv) · [Referências de calendário](avaliacao%20de%20modelos/deepseek/referencias-calendario-semana-7.tsv) · [Vereditos por opção](avaliacao%20de%20modelos/deepseek/resultado-restricoes-rag.json)

Os casos priorizam três verificações no chat da demonstração. Comparar preços, horários e endereços críticos com os registros vigentes, explicitar quando a recuperação trouxe apenas parte da programação e usar datas explícitas para validar a tela de calendário. Em cinema e CCBB, a checagem direta do catálogo ajuda a distinguir falta de cobertura da recuperação de uma ausência real de publicação. [Evidência do ensaio](avaliacao%20de%20modelos/deepseek/rodada-demo-deepseek-2026-12-11.md) · [Auditoria de fidelidade](avaliacao%20de%20modelos/deepseek/fidelidade-e-restricoes.md)

## 7. Operação, automação e custo

O PR #126 empacotou FastAPI, site e RapidOCR em imagem Linux AMD64 com um worker. O Compose mantém o modelo em volume local. Na demo Azure Container Apps, a operação usa uma réplica durante a apresentação para preservar a sessão do Planejador em memória entre plano e detalhe e manter o limitador do Nominatim no mesmo processo. A proposta Vercel + VPS foi documentada como alternativa. A implantação que gerou evidências é Azure. [PR #126](https://github.com/aleesousa/BsBora/pull/126) · [Dockerfile](../../Dockerfile) · [Compose](../../compose.yaml) · [Plano Vercel](planejamento-deploy-vercel.md) · [Operação Azure](guia_operacao_azure.md)

| Etapa | Estado na data de corte |
| --- | --- |
| Coleta em lote | GitHub Actions agenda cinema e Sympla diariamente e locais OSM semanalmente. Os fluxos alimentam o catálogo. Cinema e Sympla registram resumo operacional. |
| Indexação em lote | Extração, geração e sincronização de embeddings ficam na rotina de preparação do catálogo, com verificação de integridade e do perfil vetorial. A demo roda com `AUTO_INDEX_ENABLED=false`. |
| Inferência online | FastAPI recupera dados, chama os modelos e valida resultados sob demanda. Os agentes consultam rotas e clima quando necessário. |
| CI | Em pull requests e pushes para `main`, a suíte Python roda no GitHub Actions. Auditoria de dependências, análise estática e varredura de segredos são informativas. A suíte web foi executada separadamente. |
| Publicação | O workflow manual automatiza build e push para o ACR. O PR #143 adicionou tag pelo SHA curto e imagem de embeddings com o modelo embutido. A troca da imagem da Container App e a checagem pós-publicação seguem o guia operacional. |

[Workflows de coleta e CI](../../.github/workflows) · [Rotina de indexação](../../backend/index_catalog.py) · [Workflow ACR](../../.github/workflows/deploy_acr_image.yml) · [PR #143](https://github.com/aleesousa/BsBora/pull/143)

**Cenário mensal de piloto.** Hipótese em dólares, com 1.000 consultas de chat estimadas em uma chamada cada e 100 planejamentos estimados em três chamadas de geração cada. São 1.300 chamadas, com hipótese de 2.000 tokens de entrada e 400 de saída por chamada. O cenário reserva 40 horas com os dois contêineres ligados, 1 vCPU e 2 GiB somados, um ACR Basic e até 500 MB de banco. O cenário conserva as tarifas de referência consultadas pela equipe em 10/12/2026 para o orçamento histórico da demonstração. Os recursos alocados e o volume são premissas do orçamento, sujeitos a medição. [Azure Container Apps](https://azure.microsoft.com/en-us/pricing/details/container-apps/) · [Tabela de preços DeepSeek](https://api-docs.deepseek.com/quick_start/pricing/) · [Planos Supabase](https://supabase.com/pricing)

| Componente | Cálculo e faixa mensal estimada |
| --- | --- |
| Azure Container Apps | 144.000 vCPU-s e 288.000 GiB-s. Estimativa de US$ 0 de computação e requisições se a franquia mensal da assinatura estiver disponível e as réplicas ficarem em zero fora da janela. |
| Registro de imagens e armazenamento | ACR Basic cerca de US$ 5/mês como referência. Supabase Free US$ 0 até 500 MB de banco. Para banco Pro, US$ 25/mês com 8 GB incluídos no cenário de um projeto. |
| DeepSeek Flash | 2,6 milhões de tokens de entrada sem cache e 0,52 milhão de saída. Com tarifas de US$ 0,15 e US$ 0,60 por milhão fora do pico e o dobro no pico, estimativa de US$ 0,70 a US$ 1,40. |
| Total de referência | Cerca de US$ 5,70 a US$ 6,40/mês com Supabase Free, ou US$ 30,70 a US$ 31,40 com Pro. Tráfego excedente, observabilidade faturada, tributos e horas adicionais são variáveis à parte. |

[Franquia e faturamento Azure](https://learn.microsoft.com/azure/container-apps/billing) · [Estimativa de ACR Basic da Microsoft](https://github.com/microsoft/vscode-azureresourcegroups/blob/main/resources/agents/azure-deploy/prepare/references/pricing-guide-services.md) · [Preços da DeepSeek](https://api-docs.deepseek.com/quick_start/pricing/) · [Preços do Supabase](https://supabase.com/pricing)

**Modelos próprios ou API gerenciada.** Um servidor de referência com 4 vCPU, 8 GiB de RAM e 160 GiB de SSD custa cerca de US$ 48/mês em CPU compartilhada. É um cenário de orçamento para hospedar API, embeddings e um LLM pequeno, com capacidade e latência a aferir sob concorrência. O Ollama próprio elimina cobrança por token, mas exige dimensionamento, atualização de modelos, cache, alertas e recuperação. A API DeepSeek reduz a operação do modelo gerador e teve menor mediana no mesmo SHA em homologação, com dependência de rede, limites e disponibilidade do provedor. Na implantação híbrida, o serviço de embeddings e o índice continuam sob controle da equipe. [Referência de VPS](https://www.digitalocean.com/pricing/droplets) · [Medição da #131](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md)

### Segurança, dados e atualização de releases

A imagem reúne site e API na mesma origem. A suíte de PR roda testes do backend, auditoria de dependências, análise estática e varredura de segredos. Os três últimos controles estão em modo informativo no CI. A agenda observada no ensaio usa `localStorage` no mesmo navegador e endereço. A sessão de detalhamento do Planejador fica em memória na réplica. Escalar o Planejador entre réplicas ou oferecer sincronização de agenda exige validar persistência e isolamento das sessões. A métrica `event_ranking` registra o modo de busca sem armazenar o texto consultado nesse campo. [Configuração do CI](../../.github/workflows/ci-pr.yml) · [Jornada e persistência](evidencia_issue_79.md) · [Observabilidade](evidencia_issue_131.md#1-política-de-monitoramento)

O fluxo proposto conecta as suítes web e backend ao build no ACR, publica a imagem com a tag do commit testado e atualiza a Container App com identidade federada. A checagem pós-publicação inclui saúde e testes funcionais, com registro da imagem anterior para reversão. Migrações do Supabase entram em etapa prévia para as versões dependentes. Na data de corte, a evidência operacional cobre o build e push manuais e a atualização guiada da aplicação. [Proposta de automação](proposta-deploy-automatico-azure.md) · [Guia operacional](guia_operacao_azure.md) · [Proposta de segurança e MLOps](proposta-seguranca-mlops.md)

## 8. Monitoramento, drift e revalidação

O chat registra provedor, status, tempo total, etapas e `request_id`, com uso de tokens quando informado. O Planejador usa `planner_fase`, `planner_agente` e `planner_catalogo`; a coleta gera métricas e alertas operacionais nos resumos do GitHub Actions. No C3 da #79, `388f4785…` identifica a resposta parcial por falha de rota e `3e351d5c…` a nova tentativa. O 503 de chat na #79 tinha identificador no log e o corpo da resposta não o exibia. A #131 acrescentou `event_ranking` ao log da versão de MLOps. A agregação usou amostra sintética e a coleta publicada de fallback veio da sondagem, já que a imagem da demo antecedia essa instrumentação. [Logs de C3](evidencias/issue-79/logs/C3_rotas_indisponiveis_cartaz.jsonl) · [Observabilidade do chat](../../backend/README.md#tempo-de-resposta-e-observabilidade) · [Evidência #131](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md)

Em 11/12, às 16h34 BRT, o coletor de cinema registrou 3.536 sessões sincronizadas, 260 registros despublicados, 54 filmes, 12 cinemas e zero alertas. Às 00h50 BRT, o consolidado de eventos registrou 407 eventos de 14 fontes executadas e zero sincronizações naquela rodada. O Sympla usou um snapshot de quatro dias e retornou zero eventos válidos nessa coleta. A contagem do consolidado descreve o artefato da execução. Para confirmar disponibilidade na demo, consulte a publicação vigente no Supabase. [Métricas de cinema](../../dados/scraper/sessoes_brasilia_metricas.json) · [Métricas de eventos](../../dados/scraper/eventos_consolidados_metricas.json)

A política da #131 roda após publicação ou por disparo manual, com pelo menos 15 perguntas e 5 alvos nomeados. A bateria ampliada tem 21 perguntas e 11 alvos. Ela alerta para Hit@3 estrito <90%, erro HTTP >10%, fallback >15%, cobertura de links <85% e latência mediana >7 s ou P95 >10 s, com níveis críticos adicionais. A saída vai para JSON, resumo e artefato no GitHub Actions. O workflow manual entrou na `main` no PR #134. [Política, coleta e runbook](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md) · [Workflow de monitoramento](https://github.com/aleesousa/BsBora/blob/60a5f65/.github/workflows/monitor_mlops.yml)

| Validação em 10/12 | Resultado | Ambiente e evidência |
| --- | --- | --- |
| Drift induzido | Hit@3 estrito de 5/5 para 4/5 e links de 10/10 para 7/10. Regras sinalizaram perda de recuperação e cobertura. | Simulação sobre a referência `c97346e` · [Experimento](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md#31-ensaio-controlado-simulação-sobre-a-referência-da-81) |
| Incidente e recuperação | Durante falha de embeddings, 10/15 erros 503 e Hit@3 de 1/5. Às 15h58 BRT, após restaurar o modelo, 15/15 HTTP 200 em até 5 s e Hit@3 de 5/5. | Azure, `49a1417` inferido · [Revalidação](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencias/issue-131/coleta_revalidacao_azure_49a1417.json) |
| Coleta ampliada pós-recuperação | Às 16h59 BRT, 21/21 respostas 200 até 5 s, links em 17/17 respostas com alvo e Hit@3 de 11/11. Fallback medido 0/21, mediana 3,2 s e P95 3,7 s. | Azure, `49a1417` inferido · [Bateria ampliada](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencias/issue-131/coleta_bateria_ampliada_azure_49a1417.json) |
| Shadow com bateria de teste | Ambos com 15/15 HTTP 200, 5/5 no Hit@3 estrito e links em 11/11 casos com alvo. Mediana de 9,996 s para 6,264 s e P95 de 17,253 s para 8,029 s. A política indicou promover DeepSeek. | Homologação local, mesmo SHA `3cd5632` · [Comparativo](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md#4-shadow-e-comparativo-de-configurações) |

O incidente ocorreu depois do escalonamento a zero, quando a réplica antiga do Ollama perdeu o modelo armazenado no sistema de arquivos. A equipe restaurou o modelo e executou uma coleta nova no ambiente de produção. O PR #143 embute o modelo na imagem e prepara o build. Falta confirmar em evidência da banca qual imagem está ativa e validar a retomada após recriação da réplica. [Recuperação e ação no PR #134](https://github.com/aleesousa/BsBora/pull/134#issuecomment-7599073838) · [PR #143](https://github.com/aleesousa/BsBora/pull/143)

O projeto usa modelos pré-treinados. A resposta à degradação é corrigir ou atualizar o catálogo, reindexar com o digest compatível, restaurar o serviço de embeddings ou trocar o provedor, conforme o sinal. A nova coleta precisa ser posterior ao incidente e cumprir os limiares. O alvo calculado de rollback foi `deepseek-flash` em `c97346e`. O exercício de rollback na Azure depende da imagem rastreável da configuração aprovada e permanece pendente. O shadow usou consultas de teste em homologação. A/B, canário ou shadow com tráfego real ainda não foram demonstrados. [Resposta a incidentes e rollback](https://github.com/aleesousa/BsBora/blob/60a5f65/documentos/semana-7/evidencia_issue_131.md#5-resposta-à-degradação-e-rollback)

## 9. Reprodução e roteiro da banca

1. Fixar o SHA e anotar ambiente, navegador, provedor, modelo e digest de embeddings, tabelas e janela de teste. Na raiz do projeto, criar o ambiente Python com as dependências e configurar `backend/.env` pelo exemplo. Para a matriz histórica, usar `CHAT_PROVIDER=ollama`, `PLANNER_AGENTS_MODE=real` e `AUTO_INDEX_ENABLED=false`; com Docker, preparar os modelos conforme o guia. [Como rodar](../../COMO_RODAR.md) · [Ambiente da regressão](evidencia_issue_79.md#1-ambiente)
2. Executar `.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000` e abrir o site na mesma origem. Conferir `GET /api/health`, o embedding de 768 dimensões e uma consulta real ao `POST /api/retrieve` com PSS-002 no top-3. Repetir a jornada da Seção 3. [Operação Azure e sondas](guia_operacao_azure.md#3-como-validar-saúde--teste-funcional-de-embeddings--busca-semântica)
3. Para repetir a #79, subir as quatro instâncias com as condições da matriz e executar `.venv/bin/python documentos/semana-7/evidencias/issue-79/rodar_matriz.py`. Guardar JSON, captura, horário, status, duração e `request_id`. Para a avaliação do chat, usar o coletor da #131 com `--coletar <URL> --revisao <SHA> --saida-coleta <arquivo.json>` no código que contém o PR #134. A geração histórica da #81 foi preservada nas respostas por pergunta. [Script e cenários #79](evidencia_issue_79.md) · [Coletor MLOps](https://github.com/aleesousa/BsBora/blob/60a5f65/backend/experiments/mlops_monitor_drift.py)
4. Rodar `.venv/bin/python -m pytest backend/tests -q` e `node --test web/tests/*.test.mjs`, registrando o provedor e isolando credenciais. Na #79, o backend teve 1 falha dependente do Supabase real em `decdfcd` e `e3c9f4d`, com 1.094 e 1.102 aprovações. O PR #134 isolou esse teste do Supabase. Na checagem da versão preliminar, em `c3d5e45`, a suíte web passou 107/107 com Node 24.21.0. Com Ollama e sem credenciais de Supabase, passaram 1.164/1.164 testes do backend (Python 3.14.6). Com DeepSeek selecionado e sem credenciais de Supabase, o backend registrou 1.155 aprovações e 9 falhas de testes do Planejador vinculados à configuração de provedor e aos mocks. O PR #139 já registrava as nove falhas nessa configuração. [Suítes da #79](evidencia_issue_79.md#3-suítes-automatizadas) · [Correção do isolamento](https://github.com/aleesousa/BsBora/pull/134#issuecomment-7599073838) · [PR #139](https://github.com/aleesousa/BsBora/pull/139)

### Roteiro proposto · até 15 minutos

| Tempo | Conteúdo | Frente sugerida |
| --- | --- | --- |
| 0–2 min | Problema, público e jornada de quem escolhe um passeio no DF. | Produto |
| 2–5 min | Arquitetura e decisões sobre busca híbrida, OCR e regras financeiras. | Arquitetura e dados |
| 5–10 min | Consulta com fonte, cartaz com custo, **Meu mês** e bloqueio de orçamento. | Interface e Planejador |
| 10–13 min | Evidências com denominador, comparação de provedores e recuperação na Azure. | Avaliação e operação |
| 13–15 min | Limitações e margem para perguntas. | Equipe |

Para a #83, usar os números recalculados da #81 e identificar as diferenças entre a regressão local, a coleta Azure e o SHA do ensaio. Perguntas técnicas podem abordar a comparação de provedores, a espera por embeddings, a distinção entre gratuidade e preço desconhecido e o bloqueio do plano quando faltam custo ou sessão confirmada. Ainda é preciso definir nomes por trecho, cronometrar o ensaio, verificar legibilidade de gráficos e slides e abrir os arquivos e links em outro dispositivo. [Issue #83](https://github.com/aleesousa/BsBora/issues/83)

**Pendências registradas na data de corte.** Confirmar o SHA e repetir a jornada pela URL ou pela contingência local, incluindo recarga da agenda, erro escolhido e reteste após mudanças de catálogo ou orçamento. Buscar três sessões com participantes da #80 nas tarefas de filtrar um evento, planejar com orçamento e consultar ou remover o passeio em **Meu mês**. Anotar dispositivo, navegador, conclusão, ajuda, tempo e nota de satisfação. Conferir teclado, foco, rótulos, mensagens e origem manual quando a geolocalização for negada. Fechar a sincronização entre roteiro, slides, captura de reserva e relatório com a equipe. [Regressão #79](https://github.com/aleesousa/BsBora/issues/79) · [Usabilidade #80](https://github.com/aleesousa/BsBora/issues/80) · [Critérios da #82](https://github.com/aleesousa/BsBora/issues/82)

## 10. Conclusão e critérios de fechamento

O BsBora demonstrou a ligação entre recuperação de catálogo, leitura de cartaz, cálculo de custos e agenda mensal em cenários controlados. O caso do teatro reuniu sessão confirmada, chegada antes do início e atualização de saldo, com bloqueio quando o pedido ficou R$ 7 abaixo do custo. Na comparação pareada de homologação, o DeepSeek reduziu a mediana do chat de 9,996 s para 6,264 s. A bateria ampliada na Azure documentou a recuperação após a falha de embeddings com 21/21 HTTP 200 em até 5 s. Na versão local de 11/12, as baterias voltaram a mostrar latência variável e problemas de cobertura. Os resultados apoiam o uso do DeepSeek na demo e a manutenção de verificações estruturadas para preços, datas, sessões e saldo. [Matriz funcional](evidencia_issue_79.md) · [Homologação e recuperação](evidencia_issue_131.md) · [Ensaio de 11/12](avaliacao%20de%20modelos/deepseek/rodada-demo-deepseek-2026-12-11.md)

| Frente | Evidência disponível no fechamento | O que falta demonstrar |
| --- | --- | --- |
| Aplicação e banca | Fluxos locais do Planejador e de Meu mês, chat e recuperação publicados na Azure, e ensaio informativo pela API local. | Jornada completa no navegador com a revisão exata da banca, cartaz vigente, recarga, bloqueio e nova tentativa. Cronometragem da apresentação e contingência. |
| Qualidade do chat | Métricas textuais e semânticas, inspeção de fatos, respostas de abstenção e alvos recuperados. | Conferência de cobertura de CCBB e cinema, intervalo de fim de semana e afirmações de transporte. Contagem de afirmações sustentadas com o contexto arquivado nas chamadas da revisão candidata. |
| Produção e MLOps | Incidente e recuperação observados. Política de drift, workflow manual e alvo de rollback documentados. | Fixar SHA e imagem ativa, testar recriação da réplica com embeddings embutidos, ensaiar rollback e medir latência e erro sob concorrência representativa. |
| Impacto sobre usuários | Cenários técnicos e inspeção de interface em desktop e celular com dados simulados. | Sessões com participantes, satisfação ≥ 4/5, tempo e sucesso por tarefa, diversidade mensal e comparação de transporte com observação de campo. |

[Critérios da entrega #82](https://github.com/aleesousa/BsBora/issues/82) · [Usabilidade #80](https://github.com/aleesousa/BsBora/issues/80) · [Ensaio #83](https://github.com/aleesousa/BsBora/issues/83)

## Apêndice A. Índice de evidências

| Evidência | Conteúdo para conferência |
| --- | --- |
| [Jornada funcional #79](evidencia_issue_79.md) | Cenários positivos, bloqueios, contingências, respostas individuais, capturas e logs correlacionados por `request_id`. |
| [Catálogo #78](evidencia_issue_78.md) · [Coordenadas #99](evidencia_issue_99.md) · [Transporte #100](evidencia_issue_100.md) · [Latência #124](evidencia_issue_124.md) | Recuperação de feira, coordenadas do destino, cobertura do catálogo, variação em 11 cenários e ensaio de geocodificação. |
| [Semana 3 E6](../semana-3/experimento2-3b/README.md) · [Reexecução com DeepSeek](../semana-3/experimento-deepseek/README.md) | Perguntas e catálogo congelados, prompts, métricas, resposta gerada e final, e execução pareada com e sem contexto. |
| [Semana 7, coleta Qwen](evidencia_avaliacao_chat_rag.json) · [Coleta DeepSeek](evidencia_avaliacao_chat_rag_deepseek.json) · [Anotações](evidencia_avaliacao_chat_rag.md) | Corpo de respostas, HTTP, latência e itens recuperados da coleta #81. |
| [Bateria da Semana 7 em 11/12](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-2026-12-11-evidencia.json) · [CSV](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-2026-12-11-metricas.csv) | 15 respostas, dois gabaritos, escores por pergunta e verificações do catálogo. |
| [Bateria E6 em 11/12](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-semana-3-2026-12-11-evidencia.json) · [CSV](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-semana-3-2026-12-11-metricas.csv) | 30 consultas ao chat, 29 respostas válidas e reteste de FIN-17. |
| [Fidelidade](avaliacao%20de%20modelos/deepseek/resultado-fidelidade-rag.json) · [Restrições](avaliacao%20de%20modelos/deepseek/resultado-restricoes-rag.json) | Afirmações com probabilidades NLI, opções anotadas, fontes históricas e vereditos de orçamento e calendário. |
| [Monitoramento #131](evidencia_issue_131.md) · [Relatório da execução](evidencias/issue-131/execucao_mlops_drift.json) · [Guia Azure](guia_operacao_azure.md) | Limiares, regras, sondas, comparação no mesmo SHA, incidente, revalidação e procedimentos operacionais. |

### Reprodução da auditoria histórica

As rotinas leem os artefatos versionados. Para a fidelidade, use PyTorch 2.7.1, Transformers 4.52.4 e SentencePiece 0.2.1 com a revisão fixada do modelo mDeBERTa. O parâmetro `--modelo-local` aceita uma cópia já disponível. A verificação de restrições usa as anotações, o catálogo congelado e as referências históricas. [Código NLI](../../backend/experiments/auditar_fidelidade_rag.py) · [Código de orçamento e calendário](../../backend/experiments/auditar_restricoes_rag.py)

```powershell
python -m backend.experiments.auditar_fidelidade_rag --saida resultado-fidelidade-rag.json
python -m backend.experiments.auditar_restricoes_rag --saida resultado-restricoes-rag.json
```

## Apêndice B. Métricas por pergunta em 11/12

### Bateria da Semana 7

Cada célula apresenta gabarito original / gabarito com dados do catálogo. A resposta avaliada é a mesma nas duas comparações.

| Caso | ROUGE-1 F1 | ROUGE-L F1 | Cosseno textual | BERTScore F1 |
| --- | ---: | ---: | ---: | ---: |
| S3-01 | 0,1905 / 0,8148 | 0,1905 / 0,8148 | 0,2935 / 0,8200 | 0,6782 / 0,8124 |
| S3-02 | 0,0952 / 0,4889 | 0,0952 / 0,4889 | 0,2807 / 0,5313 | 0,6066 / 0,6962 |
| S3-03 | 0,0488 / 0,2529 | 0,0488 / 0,1839 | 0,1985 / 0,4383 | 0,6422 / 0,7041 |
| S3-04 | 0,1176 / 0,3019 | 0,1176 / 0,2264 | 0,1661 / 0,4775 | 0,6317 / 0,6695 |
| S3-05 | 0,1818 / 0,3750 | 0,1818 / 0,3500 | 0,3766 / 0,5003 | 0,7055 / 0,7562 |
| EV-01 | 0,0698 / 0,5630 | 0,0698 / 0,5333 | 0,4163 / 0,6730 | 0,5932 / 0,7941 |
| EV-02 | 0,0833 / 0,0920 | 0,0833 / 0,0920 | 0,2501 / 0,2321 | 0,6314 / 0,6462 |
| EV-03 | 0,0882 / 0,3846 | 0,0588 / 0,2692 | 0,2051 / 0,3960 | 0,6343 / 0,7495 |
| EV-04 | 0,0825 / 0,3852 | 0,0825 / 0,3704 | 0,3170 / 0,6230 | 0,6081 / 0,7564 |
| CN-01 | 0,1471 / 0,2366 | 0,0882 / 0,1935 | 0,5553 / 0,3965 | 0,6505 / 0,7269 |
| CN-02 | 0,1505 / 0,2261 | 0,1290 / 0,1913 | 0,4103 / 0,3354 | 0,6667 / 0,6844 |
| AB-01 | 0,1778 / 0,3396 | 0,0889 / 0,3019 | 0,4525 / 0,5712 | 0,6496 / 0,7406 |
| AB-02 | 0,1395 / 0,3462 | 0,0930 / 0,3462 | 0,3132 / 0,4706 | 0,6310 / 0,7712 |
| AB-03 | 0,2222 / 0,3607 | 0,1852 / 0,3279 | 0,3134 / 0,4790 | 0,6807 / 0,7476 |
| AB-04 | 0,2857 / 0,3913 | 0,2381 / 0,3478 | 0,4407 / 0,5505 | 0,6865 / 0,7390 |

[CSV da bateria da Semana 7](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-2026-12-11-metricas.csv)

### Bateria E6 com os gabaritos originais

O status é o da API do chat. O caso FIN-17 ficou sem dados de pontuação (s/d) após HTTP 502.

| Caso | HTTP | ROUGE-1 F1 | ROUGE-L F1 | Cosseno textual | BERTScore F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| AJU-01 | 200 | 0,3636 | 0,3030 | 0,5573 | 0,6622 |
| AJU-02 | 200 | 0,3750 | 0,2500 | 0,5526 | 0,6679 |
| AJU-03 | 200 | 0,6897 | 0,6897 | 0,6522 | 0,7424 |
| AJU-04 | 200 | 0,7500 | 0,7500 | 0,7111 | 0,7637 |
| AJU-05 | 200 | 0,2069 | 0,1379 | 0,4527 | 0,6879 |
| AJU-06 | 200 | 0,2804 | 0,1495 | 0,4733 | 0,6753 |
| AJU-07 | 200 | 0,3200 | 0,2000 | 0,4850 | 0,7546 |
| AJU-08 | 200 | 0,3256 | 0,1860 | 0,4806 | 0,7098 |
| AJU-09 | 200 | 0,2759 | 0,1379 | 0,4902 | 0,6849 |
| AJU-10 | 200 | 0,2917 | 0,2083 | 0,4995 | 0,6911 |
| FIN-01 | 200 | 0,1852 | 0,1481 | 0,4004 | 0,6387 |
| FIN-02 | 200 | 0,3462 | 0,1923 | 0,5293 | 0,7017 |
| FIN-03 | 200 | 0,2000 | 0,2000 | 0,2961 | 0,6701 |
| FIN-04 | 200 | 0,7451 | 0,7451 | 0,7422 | 0,7953 |
| FIN-05 | 200 | 0,7619 | 0,7619 | 0,6687 | 0,7245 |
| FIN-06 | 200 | 0,3448 | 0,2414 | 0,5876 | 0,6897 |
| FIN-07 | 200 | 0,3061 | 0,2041 | 0,4397 | 0,7070 |
| FIN-08 | 200 | 0,2628 | 0,2336 | 0,4138 | 0,6882 |
| FIN-09 | 200 | 0,1519 | 0,1266 | 0,5510 | 0,7225 |
| FIN-10 | 200 | 0,3913 | 0,3696 | 0,5858 | 0,7291 |
| FIN-11 | 200 | 0,3250 | 0,2750 | 0,6218 | 0,7333 |
| FIN-12 | 200 | 0,3478 | 0,3043 | 0,5546 | 0,7179 |
| FIN-13 | 200 | 0,6667 | 0,6667 | 0,7037 | 0,7298 |
| FIN-14 | 200 | 0,4000 | 0,2857 | 0,5621 | 0,7161 |
| FIN-15 | 200 | 0,2258 | 0,1935 | 0,3944 | 0,7185 |
| FIN-16 | 200 | 0,3902 | 0,2927 | 0,5329 | 0,7565 |
| FIN-17 | 502 | s/d | s/d | s/d | s/d |
| FIN-18 | 200 | 0,2500 | 0,2045 | 0,4410 | 0,6911 |
| FIN-19 | 200 | 0,2368 | 0,2105 | 0,4544 | 0,7250 |
| FIN-20 | 200 | 0,1190 | 0,1190 | 0,2878 | 0,6653 |

[CSV da bateria E6](avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-semana-3-2026-12-11-metricas.csv)
