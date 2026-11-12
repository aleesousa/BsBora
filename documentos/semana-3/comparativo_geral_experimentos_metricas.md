# Comparativo geral de experimentos e métricas — BSBora

[← Semana 3](README.md) · [Protocolo de avaliação](protocolo_avaliacao_e_gabarito.md) · [Guia de execução](guia_execucao_experimentos.md)

**Data da revisão:** 12/11/2026. **Base da análise:** arquivos locais disponíveis no repositório, sem novas chamadas aos modelos ou verificação das páginas externas.

O **Qwen2.5:3b com política `validated` (E6)** apresentou a menor mediana de latência entre as seis baterias completas: **3,66 s**, com **30/30 sucessos técnicos no modo RAG**. É o candidato mais promissor para continuar os ajustes do aplicativo, considerando esses resultados. Ainda há erros de recomendação e **8/30 respostas ultrapassaram 5 s**. O Qwen2.5:3b anterior (E3) teve o maior ROUGE-1 agregado; o Qwen3:8b anterior (E1), o maior cosseno textual agregado. Esses indicadores não estabelecem um vencedor em correção factual.

## 1. Escopo e critérios da comparação

Foram conferidos os relatórios, JSONs de evidências, CSVs de métricas, comparações existentes, configurações e planilhas de avaliação da Semana 3. O conjunto contém **12 execuções distintas**: dez reais e duas simuladas. São **191 pares reais de respostas (382 saídas)** e **20 pares simulados (40 saídas)**. Oito execuções reais formam as seis baterias completas abaixo; as outras duas são um piloto e um teste isolado. As quatro cópias em `referencia_anterior/` são idênticas aos JSONs de origem e não foram contadas novamente. O ZIP de `metricas-2` é um pacote de distribuição e não representa outra execução.

As metas da Semana 1, decisões técnicas e seis demonstrações da Semana 2 foram consideradas como contexto e aparecem separadamente. Elas não usam o mesmo desenho experimental das baterias da Semana 3.

Para comparar as baterias:

- As médias de ROUGE e cosseno foram recalculadas diretamente das respostas dos JSONs, com as funções de [calculate_metrics.py](../../backend/experiments/calculate_metrics.py) e um único [gabarito congelado](experimento2-3b/perguntas_experimento.json). Seu SHA-256 é `f56735013156fb8669e33b3179c484efad7fcf3c4b6a90298cba0354831970ff`. O arquivo principal de perguntas tinha o mesmo conteúdo nesta revisão. O gabarito não foi fornecido aos modelos.
- Cada bateria completa contém as mesmas **30 perguntas**: dez de ajuste e vinte identificadas como finais; por tipo, são dez de fatos locais, oito de restrições combinadas, seis de informação ausente e seis de local fora do catálogo.
- O Hit@K foi recalculado com os códigos esperados desse gabarito. Ele exige **pelo menos um** código esperado entre os K recuperados. Apenas **24/30 perguntas** têm códigos esperados; as outras seis ficam fora desse denominador. Nos experimentos `validated`, a medida é anterior à seleção dos documentos enviados à geração.
- As métricas textuais incluem todas as 30 perguntas, inclusive resposta final vazia, que recebe zero. A latência usa apenas resultados com status `ok`: 30 por modo, exceto o RAG de E5, com 29. A mediana conjunta de rodadas com dez e vinte perguntas foi calculada sobre os tempos individuais, sem fazer média de medianas.
- As rodadas antigas não registram o campo `rag_policy`. Aqui são chamadas de **anteriores à validação**; não se presume equivalência completa com a opção `legacy` do código atual. E5 e E6 registram `validated`, versão `local-campos-v2`, com resposta original e resposta final separadas.

O recálculo uniformiza a avaliação textual, mas não uniformiza hardware, carga, versão do código, aquecimento ou alterações do catálogo. As comparações entre rodadas são exploratórias. O reaproveitamento das perguntas já conhecidas também impede tratá-las como uma nova avaliação independente.

## 2. Baterias completas e evidências de origem

Todas usam `embeddinggemma:300m`, catálogo `passeios`, Ollama local e recuperação no Supabase. Cada linha reúne 30 perguntas em dois modos, totalizando 60 resultados.

| Código | Modelo de resposta | K / limiar | Tratamento do RAG | Data | JSONs de origem |
| --- | --- | --- | --- | --- | --- |
| E1 | `qwen3:8b` | 3 / 0,3 | Anterior à validação | 10/11 | [10 perguntas: 1794335514_9403b1](evidencias/experimento_exp_1794335514_9403b1.json) + [20 perguntas: 1794336268_e2011e](evidencias/experimento_exp_1794336268_e2011e.json) |
| E2 | `qwen3:8b` | 5 / 0,5 | Anterior à validação | 10/11 | [1794341646_450470](metricas-2/experimento_exp_1794341646_450470.json) |
| E3 | `qwen2.5:3b` | 3 / 0,3 | Anterior à validação | 12/11 | [10 perguntas: 1794484853_d38fde](experimento-3b/experimento_exp_1794484853_d38fde.json) + [20 perguntas: 1794485338_01a664](experimento-3b/experimento_exp_1794485338_01a664.json) |
| E4 | `llama3.2:3b` | 3 / 0,3 | Anterior à validação | 12/11 | [1794486371_eaa878](experimento-llama3b/experimento_exp_1794486371_eaa878.json) |
| E5 | `qwen3:8b` | 3 / 0,3 | `validated` | 12/11 | [1794492576_8b228a](experimento-8b-atualizado/experimento_exp_1794492576_8b228a.json) |
| E6 | `qwen2.5:3b` | 3 / 0,3 | `validated` | 12/11 | [1794493372_18c66b](experimento2-3b/experimento_exp_1794493372_18c66b.json) |

### 2.1. Semelhança textual: sem RAG → com RAG

Valores de 0 a 1, com quatro casas decimais. A coluna com RAG avalia a **resposta final do sistema**.

| Experimento | ROUGE-1 | ROUGE-L | Cosseno textual | Hit@K com RAG |
| --- | --- | --- | --- | --- |
| E1 — Qwen 8B anterior | 0,1872 → 0,3764 | 0,1628 → 0,3277 | 0,3689 → **0,5202** | 24/24 — 100% (K=3) |
| E2 — Qwen 8B, K=5 | 0,1872 → 0,3438 | 0,1628 → 0,2892 | 0,3689 → 0,4926 | 20/24 — 83,3% (K=5) |
| E3 — Qwen 3B anterior | 0,1826 → **0,3819** | 0,1468 → **0,3287** | 0,3204 → 0,5184 | 24/24 — 100% (K=3) |
| E4 — Llama 3B anterior | 0,1485 → 0,3491 | 0,1226 → 0,2952 | 0,3310 → 0,4980 | 24/24 — 100% (K=3) |
| E5 — Qwen 8B validado | 0,1872 → 0,3750 | 0,1628 → 0,3262 | 0,3689 → 0,5092 | 24/24 — 100% (K=3) |
| E6 — Qwen 3B validado | 0,1826 → 0,3743 | 0,1468 → 0,3232 | 0,3204 → 0,5193 | 24/24 — 100% (K=3) |

O RAG aumenta a semelhança com o gabarito nas seis baterias. Isso sustenta sua utilidade neste conjunto, sem comprovar eliminação de alucinações. E2 também recupera 20/24 no corte comum Hit@3; portanto, os documentos adicionais não recuperaram os códigos esperados que faltavam nessa rodada. K e limiar mudaram juntos, o que impede atribuir a diferença a apenas um deles.

### 2.2. Tempo e sucesso técnico

Tempos totais em segundos. “Até 5 s” conta respostas RAG com status `ok` e tempo total ≤ 5.000 ms, usando as 30 tentativas como denominador.

| Experimento | Mediana sem RAG | Mediana com RAG | Média com RAG | Sucessos A / B | Respostas RAG até 5 s |
| --- | ---: | ---: | ---: | --- | --- |
| E1 | 26,49 | 30,14 | 36,43 | 30/30 · 30/30 | 0/30 |
| E2 | 27,25 | 23,75 | 32,38 | 30/30 · 30/30 | 0/30 |
| E3 | 2,09 | 4,47 | 5,10 | 30/30 · 30/30 | 21/30 — 70,0% |
| E4 | 3,16 | 5,53 | 5,62 | 30/30 · 30/30 | 11/30 — 36,7% |
| E5 | 27,01 | 24,88 | 32,24 | 30/30 · 29/30 | 0/30 |
| E6 | 2,09 | **3,66** | **4,36** | 30/30 · 30/30 | **22/30 — 73,3%** |

E5 tem uma resposta final vazia em **FIN-09**, com erro **“Resposta incompleta do modelo”**, após **80,31 s**. Ela permanece no denominador das métricas textuais e dos sucessos; seu tempo não entra na média/mediana dos sucessos. As demais baterias completas não têm erros técnicos nem respostas vazias registrados. Sucesso técnico significa que houve uma saída processada, sem atestar correção do conteúdo.

E3 e E6 ficam abaixo de 5 s na mediana, mas nenhuma bateria demonstra atendimento de todas as respostas ao RNF07. Em E6, o recorte de oito perguntas de restrições combinadas tem mediana de **6,26 s**, conforme o [resumo por tipo](experimento2-3b/resumo_metricas.json).

### 2.3. Recorte das vinte perguntas identificadas como finais

Este recorte evita misturar as dez perguntas de ajuste no resultado abaixo, embora as perguntas finais já tenham sido reutilizadas no desenvolvimento.

| Experimento | ROUGE-1 com RAG | Cosseno com RAG | Hit@K | Mediana RAG (s) | Sucessos RAG |
| --- | ---: | ---: | --- | ---: | --- |
| E1 | **0,3841** | 0,5214 | 16/16 | 30,55 | 20/20 |
| E2 | 0,3387 | 0,4894 | 14/16 | 23,94 | 20/20 |
| E3 | 0,3737 | 0,5114 | 16/16 | 4,52 | 20/20 |
| E4 | 0,3698 | 0,5116 | 16/16 | 5,51 | 20/20 |
| E5 | 0,3631 | 0,4907 | 16/16 | 24,90 | 19/20 |
| E6 | 0,3720 | **0,5215** | 16/16 | **3,95** | 20/20 |

O maior ROUGE-1 muda de E3 no agregado para E1 neste recorte. A diferença de cosseno entre E1 e E6 é muito pequena; sem repetições controladas e revisão factual, não sustenta uma superioridade geral.

## 3. Prós e contras de cada experimento

| Experimento | Prós observados | Contras e limites | Uso que os registros sustentam |
| --- | --- | --- | --- |
| **E1 — Qwen3:8b anterior** | Recuperação 24/24; maior cosseno agregado e maior ROUGE-1 nas vinte finais; respostas detalhadas para conferir fatos e fontes. | Mediana de 30,14 s; fontes cadastradas incluem buscas do Google; os relatórios extrapolam ao declarar correção universal. | Referência histórica para comparar qualidade textual e comportamento. |
| **E2 — Qwen3:8b, K=5 / 0,5** | Execução completa sem erro; permite observar o efeito conjunto de uma busca mais ampla e de um corte mais exigente. | Hit cai para 20/24 e as três métricas textuais ficam abaixo de E1; ainda demora 23,75 s na mediana; muda dois parâmetros ao mesmo tempo. | Evidência de que essa combinação não trouxe ganho nos indicadores medidos. |
| **E3 — Qwen2.5:3b anterior** | Maior ROUGE-1 e ROUGE-L agregados; recuperação 24/24; mediana de 4,47 s, bem menor que a de E1. | Há erros apesar do documento correto recuperado: dias da Feira do Guará, duração do Museu Nacional e horários da Catedral. Nove respostas passam de 5 s. | Referência rápida para medir o efeito das mudanças posteriores. |
| **E4 — Llama3.2:3b anterior** | Recuperação 24/24; menor latência que as rodadas Qwen 8B; oferece uma alternativa de geração no mesmo mecanismo de busca. | Menores ROUGE-1 e cosseno que E3 no agregado; mediana acima de 5 s; confunde “entrada franca” com gratuidade e acrescenta condições não cadastradas. | Alternativa exploratória; estes dados não mostram vantagem sobre E3. |
| **E5 — Qwen3:8b validado** | Monta 12 respostas a partir dos campos do catálogo; preserva rascunho e resposta final; recuperação 24/24. | Uma falha em 30 respostas RAG; mediana de 24,88 s; ROUGE-1 e cosseno finais abaixo de E1; mede um sistema com processamento pelo backend. | Verificar o comportamento da validação com o modelo 8B, mantendo a falha visível. |
| **E6 — Qwen2.5:3b validado** | Menor mediana entre as baterias; 30/30 sucessos RAG; recuperação 24/24; 12 respostas montadas pelo backend; artefatos detalhados de configuração e integridade. | Ainda inventa ou omite fatos nas recomendações; oito respostas passam de 5 s; revisão humana pendente; ROUGE-1 ligeiramente menor que E3. | Candidato mais promissor para continuar os ajustes de velocidade e controle de fatos. |

### Efeito da validação: modelo e sistema precisam ser avaliados separadamente

| Rodada | ROUGE-1 original → final | Cosseno original → final | Respostas montadas pelo backend |
| --- | --- | --- | --- |
| E5 — Qwen 8B | 0,3658 → 0,3750 | 0,5145 → 0,5092 | 12/30 |
| E6 — Qwen 3B | 0,3760 → 0,3743 | 0,5249 → 0,5193 | 12/30 |

As médias acima usam as 30 perguntas e os textos preservados em `raw_response_text` e `response_text`. Alterar o texto não significa necessariamente corrigir um erro; uma reformulação correta também pode reduzir ROUGE. Em E6, por exemplo, o rascunho de AJU-01 não reconhece o preço disponível e a resposta final informa gratuidade, enquanto vários preços já estavam corretos no rascunho. A [análise qualitativa existente](experimento2-3b/analise_qualitativa.md) distingue esses casos.

Assim, o resultado de E6 representa **modelo + recuperação + seleção + tratamento factual pelo servidor**. Compará-lo com E3 não isola o efeito do modelo ou de uma única mudança de código.

### Exemplos conferidos nas evidências

| Caso | Observação | Implicação |
| --- | --- | --- |
| E3, FIN-05 | A resposta diz segunda a domingo; o documento recuperado informa quarta a domingo. | Recuperar o documento correto não garante leitura fiel. |
| E3, FIN-13 | A resposta informa duração de uma hora; a ficha marca duração não informada. | A abstenção precisa ser avaliada mesmo quando o Hit@K é positivo. |
| E4, FIN-12 | A resposta reconhece “entrada franca”, mas diz não saber se é gratuita. | Similaridade textual e recuperação não detectam todas as contradições. |
| E5, FIN-09 | Há documentos recuperados, mas a resposta final fica vazia por erro de geração. | Hit@K de 100% pode coexistir com uma falha técnica. |
| E6, AJU-06 | A resposta afirma adequação infantil do Museu Nacional, cujo campo é desconhecido. | A validação atual não cobre toda afirmação feita em recomendações. |
| E6, FIN-12 | A resposta informa funcionamento diário de 9h a 18h; a ficha do Espaço Lucio Costa diferencia os dias. | Os erros de horário persistem fora das respostas montadas por campos. |

São exemplos inspecionados, sem constituir uma nova taxa de correção por afirmação ou uma revisão humana independente.

## 4. Pilotos, simulações e demonstrações anteriores

### 4.1. Outras execuções da Semana 3

As métricas dos dois testes reais abaixo também usam o gabarito comum desta revisão. Eles ficam fora da classificação das baterias completas por terem amostras menores.

| Registro | Escopo e resultado | Prós | Contras |
| --- | --- | --- | --- |
| [Piloto real — 1794317319_c85dd8](evidencias/relatorio_exp_1794317319_c85dd8.md) | Qwen 8B, dez perguntas de ajuste; ROUGE-1 RAG 0,3746; cosseno 0,5600; Hit@3 8/8; mediana RAG 27,22 s; 20/20 sucessos técnicos. | Confirma integração real e preserva prompts, documentos e saídas. | Só cobre ajuste; seu cosseno maior não é comparável diretamente ao agregado de 30 perguntas; não comprova estabilidade ou qualidade final. |
| [Teste isolado — 1794484834_a3556d](evidencias/relatorio_exp_1794484834_a3556d.md) | Qwen 3B, uma pergunta; ROUGE-1 RAG 0,3125; cosseno 0,3343; Hit@3 1/1; tempo RAG 6,52 s. | Verifica o funcionamento inicial do modelo menor. | Uma observação não permite estimar desempenho, qualidade ou variação. |
| [Simulação — 1794315318_a63179](evidencias/relatorio_exp_1794315318_a63179.md) | `mock=true`, dez perguntas; mediana RAG simulada de 0,60 s. | Exercita o fluxo e os formatos de evidência. | Respostas e tempos artificiais; não mede o modelo nem a recuperação real. |
| [Simulação — 1794315630_f1e172](evidencias/relatorio_exp_1794315630_f1e172.md) | Outra execução com `mock=true`, dez perguntas e os mesmos tempos simulados. | Permite conferir novamente a geração dos artefatos. | Não é repetição empírica de qualidade; não deve entrar nas médias reais. |

### 4.2. Demonstrações da Semana 2

Há seis registros de 06/11 com `bsbora-chat:4b`, K=3 e limiar 0,3, configurados com fontes de passeios e sessões de cinema. Todos usam o fluxo do aplicativo com RAG; não há respostas pareadas sem RAG nem o mesmo conjunto de 30 perguntas.

| Registro JSON | Observação registrada | Tempo total |
| --- | --- | ---: |
| [18:34 — endereço da Catedral](../semana-2/Entrega/evidencias/demonstracoes/20261106-183411-2dd223c1/registro.json) | Responde com endereço, usado como exemplo de demonstração documentada. | 107,51 s |
| [18:45 — passeio com filhos](../semana-2/Entrega/evidencias/demonstracoes/20261106-184508-c71f9468/registro.json) | Expõe discussão sobre o campo interno `children`, sem oferecer o passeio solicitado. | 105,24 s |
| [19:03 — museu acessível](../semana-2/Entrega/evidencias/demonstracoes/20261106-190345-2117117e/registro.json) | Erro 504; modelo local demorou a responder. | 139,00 s |
| [19:14 — exposições](../semana-2/Entrega/evidencias/demonstracoes/20261106-191432-a7276a5b/registro.json) | Erro 504; modelo local demorou a responder. | 126,58 s |
| [19:16 — exposições](../semana-2/Entrega/evidencias/demonstracoes/20261106-191606-a50aaa25/registro.json) | Pergunta por preferências, sem apresentar uma atração concreta. | 20,13 s |
| [19:18 — museu acessível](../semana-2/Entrega/evidencias/demonstracoes/20261106-191833-103d8d87/registro.json) | Responde apenas com saudação, sem atender ao pedido. | 26,17 s |

**Pró:** esses registros mostram o fluxo completo, incluindo perfil, erros e rastreabilidade, e são úteis para diagnosticar o aplicativo. **Contra:** quatro respostas retornadas não equivalem a quatro tarefas atendidas; dois casos falharam. As condições e o desenho são diferentes dos da Semana 3, portanto não sustentam uma classificação direta do modelo 4B contra os modelos 3B e 8B.

## 5. O que cada métrica oferece e onde falha

| Métrica | O que mede / pró | Contra / cuidado de interpretação |
| --- | --- | --- |
| **ROUGE-1 F1** | Sobreposição de palavras com o gabarito; simples e reproduzível para acompanhar mudanças. | Pode penalizar paráfrases corretas e premiar respostas que compartilham palavras, mas erram um número ou uma negação. Não mede veracidade. |
| **ROUGE-L F1** | Maior subsequência comum de palavras; ajuda a comparar organização textual. | Não mede diretamente lógica ou completude factual; é sensível à ordem e à redação. |
| **Cosseno textual** | Proximidade entre contagens de palavras e trigramas de caracteres; captura alguma variação de radicais. | Nesta implementação não usa embeddings semânticos nem ponderação IDF, apesar de descrições antigas mencionarem TF-IDF. Não é a similaridade vetorial da recuperação. |
| **Hit@K** | Presença de ao menos um código esperado entre os documentos recuperados; útil para localizar falhas de busca. | Não exige todos os documentos, campos ou restrições; não avalia a resposta. O nome legado `hit_at_3` pode representar Hit@5 nos CSVs de K=5. |
| **Latência: mediana e média** | A mediana descreve o centro dos tempos; a média evidencia o peso de chamadas demoradas. | Nenhuma garante limite por resposta. Carga, aquecimento e falhas precisam de denominadores explícitos. |
| **Sucesso técnico / resposta vazia** | Detecta falhas operacionais e ausência de saída. | Uma saída com status `ok` pode conter fatos incorretos ou não atender ao pedido. |
| **Correção factual / afirmações sem suporte** | Avalia fatos concretos contra as evidências; essencial para preços, horários e acessibilidade. | Exige segmentar afirmações, definir verificabilidade e revisar rótulos. Semelhança textual não substitui essa avaliação. |
| **Atendimento da pergunta** | Verifica se a resposta cumpre restrições e fornece os itens pedidos. | Precisa de uma rubrica comum; respostas vagas podem parecer seguras e continuar inúteis. |
| **Fundamentação e referências** | Confere se o conteúdo veio dos trechos da própria execução e se a referência sustenta a afirmação. | Ter um link ou recuperar uma ficha não comprova uso correto. Fonte cadastrada pode ser uma busca, sem ser fonte primária. |
| **Abstenção correta / indevida** | Separa reconhecer falta de dados de recusar quando havia evidência suficiente. | Precisa avaliar também detalhes inventados após a recusa; dizer “não sei” não torna o restante da resposta correto. |

## 6. Divergências e limites encontrados nos documentos

1. **Gabaritos e resumos de momentos diferentes.** O resumo original de E1 registra 14/16 em Hit na etapa final, enquanto o recálculo com códigos esperados atualizados resulta em 16/16. Os gabaritos completos da referência histórica diferem do atual em oito perguntas; o pacote `metricas-2` já documenta sete mudanças de resposta esperada, e o gabarito congelado mais recente também atualiza AJU-04. Os CSVs recalculados e os resumos históricos não devem ser tratados como se usassem a mesma versão. Os números das tabelas deste documento vêm do recálculo comum.

2. **O CSV chamado “piloto” não representa necessariamente o primeiro piloto.** [metricas_calculadas_piloto.csv](metricas_calculadas_piloto.csv) contém as métricas das dez perguntas de ajuste de E1: ROUGE-1 RAG 0,3610. O [relatório do piloto de terça](relatorio_piloto_terca.md) identifica outra execução, `1794317319_c85dd8`, cujo ROUGE-1 recalculado é 0,3746. O ID, e não apenas o nome do arquivo, identifica a rodada.

3. **“Zero alucinações” e “precisão de leitura” têm alcance limitado.** O [protocolo](protocolo_avaliacao_e_gabarito.md), o [relatório arquitetural](relatorio_arquitetural_semana3.md) e o [relatório de conformidade](relatório_de_conformidade.md) fazem afirmações amplas. A planilha histórica contém 60 linhas avaliadas, com 67/67 afirmações corretas no RAG segundo os rótulos registrados. Isso documenta aquela avaliação, sem validar automaticamente respostas novas ou estabelecer “100% de rigor” do modelo. As taxas de leitura de 90%, 70% e 86,7% apresentadas no protocolo não têm novas rubricas preenchidas nos pacotes correspondentes e não foram adotadas como medidas comparáveis nesta revisão.

4. **Planilha mestra mistura esquemas.** [planilha_mestra.csv](planilha_mestra.csv) tem 242 linhas de dados: as primeiras 60 têm 22 campos, mas 182 linhas posteriores têm 20 campos diante de um cabeçalho de 22. Isso desloca a leitura das colunas finais. As primeiras 60 respostas correspondem às de E1 quando se normalizam espaços e quebras de linha. As planilhas próprias de [E2](metricas-2/avaliacao.csv) e [E6](experimento2-3b/avaliacao.csv) têm esquema consistente, mas suas notas humanas permanecem em branco; valores `NA` não são notas. A planilha histórica foi preservada nesta revisão.

5. **Fonte cadastrada não é necessariamente fonte oficial.** Há respostas com URLs de busca do Google, inclusive nos exemplos do piloto. Elas permitem identificar a referência cadastrada, mas não sustentam sozinhas “100% de fontes oficiais verificadas”. Esta revisão verifica a aderência aos registros preservados, sem atestar os preços e horários atuais no mundo real.

6. **Mediana abaixo de 5 s não é aprovação integral do RNF07.** Os relatórios arquiteturais também chamam de “média” tempos de 21,8 s e 27,2 s que são medianas do piloto; as médias reais desse piloto são 27,25 s e 29,38 s. Além disso, as rodadas rápidas têm respostas acima de 5 s, como mostram as contagens desta revisão.

7. **Parâmetro favorável não é ótimo universal.** O protocolo chama o limiar 0,3 de ideal. Os dados mostram vantagem de K=3/0,3 sobre K=5/0,5 nos indicadores avaliados, mas não isolam o limiar nem testam uma grade suficiente para afirmar uma configuração ótima.

8. **Nem todas as metas do projeto foram medidas.** O [documento de métricas da Semana 1](../semana-1/4-metricas.md) propõe orçamento, dias livres, sustentação por fontes, erro de transporte, satisfação e diversidade. As baterias da Semana 3 avaliam perguntas informativas e recomendações textuais; não demonstram, sozinhas, atendimento dessas metas em roteiros completos. O problema de transporte citado na conformidade também não recebeu uma nova medição pareada nessas seis baterias.

Os documentos originais e as evidências foram mantidos. Este comparativo registra as diferenças de interpretação e de versão.

## 7. Encaminhamento sustentado pelos resultados

**Priorizar E6 como base para a próxima rodada de ajustes**, por combinar menor latência mediana, respostas factuais montadas a partir do catálogo e ausência de falhas técnicas nessa amostra. E3 deve permanecer como referência do mesmo modelo antes da validação; E1 ajuda a acompanhar o comportamento do modelo maior.

Antes de uma decisão final, corrigir os erros de recomendações de E6, preencher sua avaliação humana com a mesma rubrica aplicada aos demais candidatos e medir novas perguntas independentes, incluindo recomendações com várias restrições. A configuração K=3/0,3 é a referência mais favorável entre as duas combinações testadas. Novas medições precisam manter modelo, código, base e máquina identificados, repetir rodadas completas e relatar a proporção de respostas dentro do limite de tempo.

## 8. Documentos e conjuntos consultados

Além dos JSONs e relatórios individuais vinculados acima, os principais documentos de apoio são:

| Documento / conjunto | Contribuição | Limite observado |
| --- | --- | --- |
| [Protocolo, métricas e gabarito](protocolo_avaliacao_e_gabarito.md) | Reúne rubricas, métricas e a comparação inicial de quatro baterias. | Antecede E5/E6 e contém conclusões mais amplas que a evidência permite. |
| [Guia de execução](guia_execucao_experimentos.md) e [contrato de evidências](../ADRs/ADR-002-contrato-de-evidencias.md) | Explicam reprodução, modos, políticas e rastreabilidade. | Descrevem procedimento; não constituem resultados de qualidade. |
| [Métricas de E1, 30 perguntas](metricas_calculadas_30_perguntas.csv), [ajuste](metricas_calculadas_piloto.csv) e [finais](metricas_calculadas_final.csv) | Detalham as pontuações por pergunta. | Não são execuções adicionais; precisam do ID e da versão do gabarito para interpretação. |
| [Pacote E2](metricas-2/README.md), [comparação](metricas-2/comparacao_metricas.md), [CSV](metricas-2/metricas.csv) e [guia de avaliação](metricas-2/guia_avaliacao.md) | Registra ambiente, métricas recalculadas, referências históricas e quatro falhas de Hit. | Avaliação humana pendente; K e limiar mudam juntos. O CSV `metricas_calculadas_30_perguntas_k5_t05.csv` é outra apresentação da mesma rodada. |
| [CSV de E3](experimento-3b/metricas_calculadas_30_perguntas_3b.csv) e [CSV de E4](experimento-llama3b/metricas_calculadas_30_perguntas_llama3b.csv) | Permitem comparar modelos menores com as mesmas perguntas. | Não comprovam factualidade nem repetibilidade entre rodadas. |
| [Relatório de E5](experimento-8b-atualizado/relatorio_exp_1794492576_8b228a.md) | Inclui a política de validação, respostas originais/finais e falha registrada. | Não apresenta uma nova avaliação factual humana preenchida. |
| [Pacote E6](experimento2-3b/README.md), [comparação](experimento2-3b/comparacao_metricas.md), [análise qualitativa](experimento2-3b/analise_qualitativa.md) e [integridade](experimento2-3b/verificacao_integridade.json) | Documenta código, modelos, catálogo, rascunhos, respostas finais e problemas remanescentes. | Conferência qualitativa feita pelo assistente, sem revisão humana independente; perguntas já conhecidas. |
| [Arquitetura](relatorio_arquitetural_semana3.md) e [conformidade](relatório_de_conformidade.md) | Relacionam comportamento a requisitos e registram pendências. | Generalizam a qualidade do piloto e confundem média com mediana em parte do texto. |
| [Decisão da Semana 2](../semana-2/decisao-rag-semantico-local.md), [estratégias](../semana-2/Entrega/estrategias-rag.md), [avaliação da demonstração](../semana-2/Entrega/avaliacao-demonstracao.md) e [ADR de embeddings](../ADRs/ADR-001-escolha-do-modelo-de-embeddings.md) | Explicam a escolha do mecanismo de busca e as demonstrações anteriores. | Decisão arquitetural e demonstração não equivalem a comparação controlada de modelos. Embeddings locais não removem a dependência do Supabase remoto. |
| [Metas da Semana 1](../semana-1/4-metricas.md) e [planejamento da Semana 3](README.md) | Definem objetivos e critérios de avaliação. | Metas e planejamento precisam ser distinguidos dos resultados já executados. |

