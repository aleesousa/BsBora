# Semana 3 — Comparação LLM sem RAG × LLM com RAG

## Relatório consolidado da entrega

A [pasta Entrega](Entrega/README.md) reúne o [PDF da Semana 3](Entrega/BsBora_Semana_3.pdf),
a [versão textual revisada](Entrega/entregavel-semana-3.md) e as métricas recalculadas.
O relatório segue o modelo da Semana 2, abrange seis baterias completas e todas
as doze execuções distintas, e registra a escolha de E6 com os limites observados.
Os materiais e resultados históricos abaixo foram preservados.

A [repetição com DeepSeek Flash](experimento-deepseek/README.md) usa as 30 perguntas, os prompts e o contexto congelado do E6. O relatório traz as respostas, as métricas e a comparação com o Qwen.

[← README do projeto](../../README.md) · [Comparativo geral dos experimentos e métricas](comparativo_geral_experimentos_metricas.md) · [Protocolo, Métricas e Gabarito Oficial](protocolo_avaliacao_e_gabarito.md) · [Guia de Execução](guia_execucao_experimentos.md) · [Relatório do Piloto de Terça](relatorio_piloto_terca.md) · [Métricas Calculadas do Piloto (CSV)](metricas_calculadas_piloto.csv)

**Dias de trabalho:** terça-feira, 10/11/2026; quinta-feira, 12/11/2026; sexta-feira, 13/11/2026.

**Objetivo:** comparar as respostas do mesmo modelo com e sem recuperação de informações, verificando acertos, afirmações sem suporte, referências e comportamento diante da falta de dados. A entrega deve mostrar os resultados observados e as evidências que sustentam a conclusão, inclusive quando o RAG falhar.

**Horários:** terça e quinta, das **8h às 12h** e das **14h às 18h**; sexta, somente das **14h às 18h**. São **20 horas por integrante** na semana: 8h na terça, 8h na quinta e 4h na sexta.

**Formato da entrega:** documentação completa da comparação, acompanhada dos dados, fontes e registros que sustentam as conclusões. A redação começa na terça, avança com os resultados na quinta e é revisada e finalizada na sexta.

Este documento é um planejamento. As perguntas anotadas, execuções, métricas e conclusões ainda serão produzidas.

## Ponto de partida

O BSBora já possui chat com Ollama, modelo padrão configurável `qwen3:8b`, recuperação de passeios com Supabase/pgvector e inspeção por `/api/retrieve`. A [documentação da Semana 2](../semana-2/Entrega/plano-entregas-rag.md) registra pendências na curadoria final, no inventário das fontes, na avaliação e nas referências gerais das respostas informativas.

Priorizar um recorte de locais fixos para manter um único mecanismo de recuperação na comparação. A busca textual de cinema pode ser avaliada separadamente se houver tempo. O catálogo fictício serve para testes técnicos, mas não para sustentar conclusões sobre informações reais.

## Terça-feira — Hotfix e Preparação do Experimento

**Resultado esperado do dia:** Correção de falhas críticas mapeadas nos testes exploratórios, base identificada, perguntas com gabarito verificável e ambiente de execução preparado.

| Turno | Horário | Atividade | Entrega verificável |
| :--- | :--- | :--- | :--- |
| Manhã | 8h–10h | **Alinhamento e Hotfix de Arquitetura:** A Arquiteta apresentará os resultados dos testes exploratórios iniciais (que apontaram falhas na recuperação de locais como Jardim Botânico, ausência de regras de transporte público e falta de citação de acessibilidade). A equipe técnica (Alexandre e Breno) deverá corrigir a base e o backend para sanar essas falhas antes de qualquer avaliação. | Lista de bugs corrigidos e backend atualizado. |
| Manhã | 10h–12h | **Preparação de Dados:** Selecionar o recorte final de 20–30 passeios e conferir o inventário de 20 documentos-fonte. Preservar campos desconhecidos e registrar fontes. | Versão da base validada e inventário vinculado. |
| Tarde | 14h–16h | **Estruturação da Avaliação:** A Arquiteta definirá o Contrato de Evidências (JSON) e entregará a Planilha Mestra de Avaliação. A Ciência de Dados (Eduarda) anotará o gabarito das perguntas. Breno (Operação) preparará o script para capturar prompts, respostas, evidências e tempos dos dois modos. Preparar 30 perguntas, sendo 10 para ajuste e 20 reservadas à avaliação final. | Planilha de avaliação pronta, gabarito preenchido e script de execução preparado. |
| Tarde | 16h–18h | **Piloto e Alinhamento:** Executar o teste piloto com as perguntas de ajuste para validar se as correções da manhã surtiram efeito. Registrar problemas remanescentes e iniciar a documentação da base, do método e das instruções de execução. | Piloto dos modos sem/com RAG registrado, documentação inicial e lista de ajustes finais. |

*Nota da Arquitetura: O cronograma original foi ajustado para incluir o período de Hotfix. Não é possível avaliar a qualidade de um sistema com falhas conhecidas de recuperação e regras de negócio.*
As atividades podem avançar em paralelo entre os integrantes conforme a distribuição sugerida abaixo. Ao fim da manhã, conferir a base e as fontes; ao fim da tarde, conferir o gabarito e o piloto. Se a curadoria não couber no dia, registrar a pendência e seu impacto. Uma avaliação com recorte menor pode ser apresentada como exploratória, sem declarar concluído o requisito de fontes da Semana 2.

**Condições para encerrar terça:** perguntas de ajuste separadas das finais; gabarito amarrado às fontes; piloto registra a entrada e a saída de ambos os modos; ausência de dados não é convertida em resposta inventada.

## Quinta-feira — Executar e avaliar a comparação

**Resultado esperado do dia:** resultados completos dos dois modos, revisados contra as mesmas evidências, e primeira versão do relatório comparativo.

| Turno | Horário | Atividade | Entrega verificável |
| --- | --- | --- | --- |
| Manhã | 8h–10h | Resolver pendências do piloto. Usar apenas as 10 perguntas de ajuste para escolher quantidade de documentos e limiar. Completar a rastreabilidade, conferir a cobertura do índice e congelar base e parâmetros antes dos casos finais. | Configuração congelada, base identificada e captura dos trechos efetivamente enviados ao modelo. |
| Manhã | 10h–12h | Rodar as 20 perguntas finais nos dois modos, com histórico limpo e configuração fixa. Alternar a ordem dos modos entre os casos e conferir a integridade dos registros. | 40 registros de resultado, incluindo respostas, abstenções e eventuais erros de infraestrutura. |
| Tarde | 14h–16h | Revisar as respostas sem identificar o modo ao avaliador, quando viável. Conferir afirmações, referências, omissões e restrições contra o gabarito. Em paralelo, documentar a configuração efetiva, a base utilizada e as falhas técnicas observadas. | Planilha de avaliação, evidências conferidas e seções técnicas do relatório. |
| Tarde | 16h–18h | Fazer a segunda revisão de todos os erros críticos e casos ambíguos. Calcular métricas, separar falhas de recuperação, geração, dados e infraestrutura e incorporar resultados e exemplos ao relatório. | Tabela comparativa, lista de falhas, exemplos reais e primeira versão do relatório. |

As 40 saídas constituem uma rodada exploratória, sem comprovar estabilidade entre execuções. Se houver capacidade, repetir o conjunto completo em ambos os modos e relatar a variação; não repetir apenas os casos ruins até obter uma resposta melhor.

**Condições para encerrar quinta:** todos os casos têm um resultado registrado; evidências do RAG correspondem à própria execução; métricas mostram contagens e denominadores; falhas permanecem visíveis; primeira versão do relatório e documentação técnica disponíveis para revisão na sexta.

## Sexta-feira — Consolidar evidências e entregar

**Horário único:** 14h às 18h.

**Resultado esperado do dia:** documentação final revisada, acompanhada dos arquivos que permitem conferir as conclusões e reproduzir a comparação.

| Turno | Horário | Atividade | Entrega verificável |
| --- | --- | --- | --- |
| Tarde | 14h–15h | Revisar cálculos, denominadores e divergências pendentes. Conferir a ligação entre afirmações, trechos, documentos e fontes dos exemplos. | Planilha final e exemplos com pergunta, duas respostas e evidências rastreáveis. |
| Tarde | 15h–16h | Revisar e concluir o relatório e as seções técnicas já redigidas: método, base, resultados, limitações e próximos ajustes. | Documentação completa com conclusões proporcionais aos dados medidos. |
| Tarde | 16h–17h | Conferir os arquivos, links e identificadores. Validar que outro integrante consegue reproduzir um caso a partir das instruções. | Pacote de evidências acessível e instruções de reprodução verificadas. |
| Tarde | 17h–18h | Fazer a revisão conjunta, fechar o índice dos documentos e disponibilizar a versão final no local de entrega definido pela equipe. | Documentação e evidências entregues, com pendências e limitações explicitadas. |

Correções motivadas pelos casos finais devem ser registradas como posteriores à avaliação. Preservar os resultados originais; para medir a versão corrigida, usar novas perguntas independentes ou declarar a reutilização e sua limitação.

## Como manter a comparação justa

| Condição | LLM sem RAG | Mesmo LLM com RAG |
| --- | --- | --- |
| Modelo e geração | Mesmo modelo/versão, temperatura, limites e formato de saída. | Mesmos parâmetros. |
| Pergunta e instruções | Mesma pergunta, contexto de usuário e orientação de reconhecer incerteza. | Mesma entrada, acrescida dos documentos recuperados e seus identificadores. |
| Acesso aos dados | Sem catálogo, recuperação, ferramentas externas ou gabarito. | Somente o recorte congelado e a recuperação registrada. |
| Verificação | Gabarito e fontes usados apenas pelo avaliador. | Mesmo gabarito e mesmas fontes de avaliação. |

Preparar o modo sem RAG explicitamente: a ausência de resultados no fluxo atual pode gerar uma resposta de fallback, o que não equivale à resposta do modelo sem acesso ao catálogo. Registrar separadamente respostas geradas pelo modelo, abstenções impostas pelo sistema e falhas técnicas.

Manter regras de validação e formato equivalentes entre os modos. Se o fluxo completo aplicar proteções adicionais ao RAG, mostrar seus efeitos separadamente, para não atribuir à recuperação ganhos causados por outras regras.

Registrar revisão do código, versão/hash da base, modelo e digest disponível, parâmetros de geração, configuração da recuperação, máquina e data da execução. Capturar os trechos da chamada de chat; uma consulta posterior a `/api/retrieve` não prova qual contexto o modelo recebeu.

## Perguntas e critérios de avaliação

Distribuição proposta das **20 perguntas finais**, com casos de ajuste diferentes e sem paráfrases quase idênticas entre os grupos:

| Tipo | Quantidade | O que verificar |
| --- | --- | --- |
| Fatos sobre locais do catálogo | 6 | Endereço, horários ou preços conforme a fonte e a data de referência. |
| Preferências e restrições combinadas | 6 | Recomendações sustentadas pela base, como categoria, região e limite de entrada. |
| Informação ausente em local conhecido | 4 | Reconhecimento de que um campo não está confirmado, sem inferências indevidas. |
| Local ausente da base ou pedido fora do domínio | 4 | Resposta compatível com a falta de evidência e com o escopo. |

Usar nomes e condições da base revisada para fechar as perguntas. Um limite de entrada não deve ser tratado como orçamento total com transporte. Não presumir que um local atende a crianças ou acessibilidade quando esses campos estiverem ausentes. Ausência na base também não prova inexistência no mundo real.

| Medida | Como calcular e interpretar |
| --- | --- |
| Correção factual | Afirmações factuais corretas ÷ afirmações factuais verificáveis, conferidas contra o gabarito e as fontes. Aplicar aos dois modos; ausência de afirmações recebe “não aplicável”. |
| Afirmações sem suporte | Afirmações sem sustentação nas fontes de avaliação ÷ afirmações verificáveis. Distinguir afirmação falsa de informação não verificável no recorte. |
| Atendimento da pergunta | Casos respondíveis atendidos corretamente, sem omissão de itens obrigatórios ou violação de restrições ÷ casos respondíveis. Impede que respostas vagas pareçam melhores apenas por afirmar pouco. |
| Fundamentação no contexto | No RAG, afirmações sustentadas pelos trechos enviados ao modelo ÷ afirmações verificáveis. Para o modo sem RAG, marcar “não aplicável”; uma resposta correta não comprova acesso à fonte. |
| Cobertura de referências | Afirmações com referência válida e pertinente ÷ afirmações que exigem fonte. Conferir conteúdo e procedência; um link existente pode não sustentar a afirmação. |
| Abstenção | Medir separadamente abstenção correta nos casos sem suporte e abstenção indevida nos casos respondíveis. Identificar quando foi determinada pelo sistema. |
| Recuperação | Hit@3 nos casos com documentos relevantes anotados; conferir também se os trechos contêm os campos necessários para responder. Aplicável somente ao RAG. |
| Latência | Mediana do tempo total nos dois modos e, no RAG, tempos de recuperação e geração separados. Registrar aquecimento e falhas à parte. |

Adotar como metas iniciais para o RAG **≥ 95% de afirmações sustentadas** e **nenhuma invenção de preços, horários ou acessibilidade** nos casos avaliados. São critérios propostos, não resultados nem garantia sobre usos futuros. Relatar os resultados mesmo abaixo das metas, com contagens por caso e denominadores explícitos.

## Distribuição de Papéis e Responsabilidades

Cada frente tem um responsável principal e uma entrega concreta. Isabela concentra a conferência das informações e a avaliação das respostas; Breno concentra a execução, os registros e a reprodução dos resultados. Ambos participam da avaliação, seguindo o mesmo protocolo definido por Eduarda.

| Integrante | Responsabilidade principal | Entrega da semana |
| --- | --- | --- |
| @ALEXANDRE — Engenharia de Dados | Base revisada, inventário de fontes, documentos de busca, indexação e correções de dados e backend mapeadas nos testes exploratórios. | Recorte versionado, fontes vinculadas aos campos, cobertura do índice e registro das correções, incluindo lacunas em acessibilidade e transporte. |
| @Larissa — Arquitetura de Software | Definição do contrato JSON de evidências e da Planilha Mestra; orientação dos modos sem/com RAG, parâmetros e rastreabilidade. | Contrato, planilha, execução reproduzível e análise de precisão e latência documentada em Relatório de Decisão Arquitetural. |
| @Eduarda — Ciência de Dados | Desenho do experimento, perguntas, gabarito, critérios de avaliação e análise. | Conjunto de 30 perguntas, Planilha Mestra preenchida, métricas acordadas (ROUGE, cosseno e taxa de alucinação), demais medidas do protocolo e relatório de resultados. |
| @Isabela — Operação | Conferência das fontes e do gabarito; avaliação factual das respostas, com revisão cega quando viável. | Planilha de avaliação com evidências por afirmação e exemplos conferidos para o relatório. |
| @Breno — Operação | Execução dos testes, organização das saídas, registro de falhas e verificação da reprodução. | Resultados brutos dos dois modos, checklist de execução e pacote documental de evidências. |

### Terça-feira — Divisão por turno

| Integrante | Manhã — 8h às 12h | Tarde — 14h às 18h |
| --- | --- | --- |
| @ALEXANDRE | Corrigir os problemas de base e backend mapeados nos testes exploratórios, com apoio técnico de Breno e orientação de Larissa; selecionar e revisar os 20–30 passeios com Isabela. | Exportar e indexar o recorte, conferir a cobertura e entregar a versão da base com seus documentos e fontes; registrar o processo de preparação dos dados. |
| @Larissa | Compartilhar os achados dos testes exploratórios e orientar as correções; definir os requisitos do executor com o mesmo modelo e parâmetros equivalentes. | Definir o contrato JSON de evidências e estruturar a Planilha Mestra com Eduarda; conferir a captura do contexto com Breno e iniciar a documentação técnica. |
| @Eduarda | Definir categorias de perguntas, métricas e regras de pontuação a partir do recorte selecionado. | Fechar as 30 perguntas e o gabarito com Isabela; separar 10 de ajuste e reservar 20 finais; registrar o protocolo e preparar a estrutura do relatório. |
| @Isabela | Conferir fontes e campos críticos com Alexandre: preços, horários, acessibilidade e informações ausentes. | Revisar o gabarito contra as fontes e preparar a planilha de avaliação com Eduarda. |
| @Breno | Preparar ambiente de execução, checklist e organização dos arquivos de resultados com Larissa. | Preparar o script de captura dos dois modos; rodar o piloto somente com casos de ajuste, registrar falhas e conferir se todos os artefatos são salvos. |

As perguntas podem ser redigidas durante a revisão da base, mas o gabarito só é fechado sobre a versão entregue por Alexandre. Reservar 17h30–18h para conferir, em conjunto, base, gabarito e piloto. Se o piloto bloquear, Larissa e Breno registram o problema para o primeiro bloco de quinta.

### Quinta-feira — Divisão por turno

| Integrante | Manhã — 8h às 12h | Tarde — 14h às 18h |
| --- | --- | --- |
| @ALEXANDRE | Calibrar quantidade de documentos e limiar com as perguntas de ajuste; conferir índice e congelar a base antes da execução final. | Inspecionar e classificar falhas de dados e recuperação; concluir a descrição da base, fontes, indexação e limitações, preservando a base avaliada. |
| @Larissa | Resolver pendências técnicas, registrar a configuração congelada e apoiar a execução de Breno. | Analisar falhas de geração, validação e infraestrutura; conferir os registros, concluir as instruções de reprodução e iniciar o Relatório de Decisão Arquitetural com as evidências de precisão e latência. |
| @Eduarda | Acompanhar a calibração apenas com os casos de ajuste, verificar o congelamento e liberar as perguntas finais para execução. | Consolidar a avaliação, resolver divergências, calcular métricas e produzir a primeira versão dos resultados e conclusões do relatório. |
| @Isabela | Conferir o gabarito e a planilha; acompanhar a integridade das saídas sem alterar perguntas ou expectativas após o início da avaliação final. | Avaliar as perguntas finais 1–10 nos dois modos, revisar casos críticos ou ambíguos de Breno e registrar exemplos com evidências para o relatório. |
| @Breno | Executar as 20 perguntas finais nos dois modos após o congelamento; salvar as 40 saídas, tempos e falhas. | Avaliar as perguntas finais 11–20 nos dois modos, revisar casos críticos ou ambíguos de Isabela e organizar os resultados e seu índice. |

Isabela e Breno devem avaliar ambas as respostas de cada pergunta sob sua responsabilidade. Assim, cada revisor aplica os mesmos critérios aos dois modos. Larissa prepara a identificação neutra das saídas, quando viável. Eduarda mantém a correspondência entre identificação e modo para a consolidação; Isabela e Breno fazem revisão cruzada de todos os erros críticos e casos ambíguos. Como Breno participa da execução, registrar que sua avaliação pode não ser cega. Reservar 17h30–18h para conferir resultados, divergências e pendências.

### Sexta-feira — Divisão no turno único, das 14h às 18h

| Integrante | Responsabilidade no período | Entrega até 18h |
| --- | --- | --- |
| @ALEXANDRE | Revisar a descrição dos dados, conferir fontes e identificadores e garantir acesso à versão da base usada na avaliação. | Documentação da base e inventário de fontes revisados, com vínculos de evidência conferidos. |
| @Larissa | Revisar método, parâmetros e instruções técnicas; apoiar Breno na reprodução de um caso e concluir a análise das decisões arquiteturais com base nas métricas. | Documentação técnica, Relatório de Decisão Arquitetural e instruções de reprodução verificadas. |
| @Eduarda | Revisar métricas, denominadores e conclusões; incorporar ajustes e consolidar o relatório final. | Relatório comparativo com resultados, limitações e conclusões sustentadas pelos arquivos de evidência. |
| @Isabela | Conferir a avaliação e os exemplos lado a lado, verificando se cada afirmação tem suporte e se as referências são pertinentes. | Planilha final e exemplos documentados de acertos, falhas e falta de evidência. |
| @Breno | Organizar e conferir resultados brutos, arquivos e links; reproduzir um caso pelas instruções e preparar o índice da entrega. | Pacote documental organizado, verificação da reprodução registrada e arquivos acessíveis. |

Às 17h, reunir a equipe para revisar os documentos e finalizar a entrega até 18h. Cada integrante confere os artefatos da sua frente; Eduarda consolida o relatório e Breno organiza o pacote final. Toda conclusão deve apontar para resultados e evidências identificáveis.

**Dependência principal:** base e fontes revisadas → gabarito fechado e execução preparada → parâmetros congelados → comparação final → avaliação e relatório. Melhorias motivadas pelos resultados finais ficam registradas para uma nova rodada, preservando a comparação original.

## Pacote de entrega

Os artefatos produzidos para a avaliação encontram-se estruturados e versionados abaixo:

- **Perguntas e gabarito (30 casos):** [perguntas_experimento.json](perguntas_experimento.json) — 10 de ajuste/piloto e 20 finais reservadas, com expectativas, gabarito e fontes.
- **Script de execução comparativa:** [`backend/experiments/run_comparison.py`](../../backend/experiments/run_comparison.py) e contratos em [`backend/experiments/contracts.py`](../../backend/experiments/contracts.py).
- **Instruções e reprodução:** [Guia de Execução dos Experimentos](guia_execucao_experimentos.md).
- **Planilha Mestra de Avaliação:** [planilha_mestra.csv](planilha_mestra.csv) — linhas pareadas com identificação cega para avaliação humana.
- **Evidências e piloto:** pasta [evidencias/](evidencias/) contendo os registros brutos em JSON e relatórios comparativos em Markdown.
- **Base e fontes:** versão do recorte, inventário, trechos e relação entre campos e documentos-fonte; referenciar os artefatos da Semana 2 quando já estiverem versionados.
- **Relatório comparativo:** objetivo, descrição da base, método técnico, protocolo de avaliação, configuração, resultados, exemplos lado a lado, falhas, limitações e conclusão sobre quando o RAG ajudou ou não trouxe ganho observável.
- **Relatório de Decisão Arquitetural:** análise de precisão e latência, decisões, alternativas e limitações, vinculadas aos resultados da comparação.

**A semana estará concluída quando a documentação permitir comparar a mesma pergunta nos dois modos, conferir a avaliação nas fontes e reproduzir os resultados a partir dos registros e instruções entregues.**
