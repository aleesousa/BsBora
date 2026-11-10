# Semana 3 — Comparação LLM sem RAG × LLM com RAG

[← README do projeto](../../README.md)

**Dias de trabalho:** terça-feira, 10/11/2026; quinta-feira, 12/11/2026; sexta-feira, 13/11/2026.

**Objetivo:** comparar as respostas do mesmo modelo com e sem recuperação de informações, verificando acertos, afirmações sem suporte, referências e comportamento diante da falta de dados. A entrega deve mostrar os resultados observados e as evidências que sustentam a conclusão, inclusive quando o RAG falhar.

**Horários em cada dia:** manhã, das **8h às 12h**; tarde, das **14h às 18h**. Intervalo das 12h às 14h. São **8 horas por dia e 24 horas por integrante** nos três dias.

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
| Tarde | 14h–16h | **Estruturação da Avaliação:** A Arquiteta definirá o Contrato de Evidências (JSON) e entregará a Planilha Mestra de Avaliação. A Ciência de Dados (Eduarda) anotará o gabarito das perguntas. O MLOps (Breno) preparará o script para capturar os logs dos dois modos. | Planilha de avaliação pronta, gabarito preenchido e script de execução preparado. |
| Tarde | 16h–18h | **Piloto e Alinhamento:** Executar o teste piloto com as perguntas de ajuste para validar se as correções da manhã surtiram efeito. Registrar problemas remanescentes. | Piloto dos modos sem/com RAG registrado e lista de ajustes finais. |

*Nota da Arquitetura: O cronograma original foi ajustado para incluir o período de Hotfix. Não é possível avaliar a qualidade de um sistema com falhas conhecidas de recuperação e regras de negócio.*
As atividades podem avançar em paralelo entre os integrantes conforme a distribuição sugerida abaixo. Ao fim da manhã, conferir a base e as fontes; ao fim da tarde, conferir o gabarito e o piloto. Se a curadoria não couber no dia, registrar a pendência e seu impacto. Uma avaliação com recorte menor pode ser apresentada como exploratória, sem declarar concluído o requisito de fontes da Semana 2.

**Condições para encerrar terça:** perguntas de ajuste separadas das finais; gabarito amarrado às fontes; piloto registra a entrada e a saída de ambos os modos; ausência de dados não é convertida em resposta inventada.

## Quinta-feira — Executar e avaliar a comparação

**Resultado esperado do dia:** resultados completos dos dois modos, revisados contra as mesmas evidências.

| Turno | Horário | Atividade | Entrega verificável |
| --- | --- | --- | --- |
| Manhã | 8h–10h | Resolver pendências do piloto. Usar apenas as 10 perguntas de ajuste para escolher quantidade de documentos e limiar. Completar a rastreabilidade, conferir a cobertura do índice e congelar base e parâmetros antes dos casos finais. | Configuração congelada, base identificada e captura dos trechos efetivamente enviados ao modelo. |
| Manhã | 10h–12h | Rodar as 20 perguntas finais nos dois modos, com histórico limpo e configuração fixa. Alternar a ordem dos modos entre os casos e conferir a integridade dos registros. | 40 registros de resultado, incluindo respostas, abstenções e eventuais erros de infraestrutura. |
| Tarde | 14h–16h | Revisar as respostas sem identificar o modo ao avaliador, quando viável. Conferir afirmações, referências, omissões e restrições contra o gabarito. | Planilha de avaliação por pergunta e evidências conferidas. |
| Tarde | 16h–18h | Fazer a segunda revisão de todos os erros críticos e casos ambíguos. Calcular métricas, separar falhas de recuperação, geração, dados e infraestrutura e selecionar exemplos para o relatório. | Tabela comparativa, lista de falhas e exemplos reais. |

As 40 saídas constituem uma rodada exploratória, sem comprovar estabilidade entre execuções. Se houver capacidade, repetir o conjunto completo em ambos os modos e relatar a variação; não repetir apenas os casos ruins até obter uma resposta melhor.

**Condições para encerrar quinta:** todos os casos têm um resultado registrado; evidências do RAG correspondem à própria execução; métricas mostram contagens e denominadores; falhas permanecem visíveis.

## Sexta-feira — Consolidar evidências e entregar

**Resultado esperado do dia:** relatório comparativo e demonstração reproduzível, acompanhados dos arquivos que permitem conferir as conclusões.

| Turno | Horário | Atividade | Entrega verificável |
| --- | --- | --- | --- |
| Manhã | 8h–10h | Resolver divergências de avaliação e revisar cálculos e denominadores. Fechar os casos representativos de acerto, falha e falta de evidência. | Planilha final e exemplos com pergunta, duas respostas e fontes. |
| Manhã | 10h–12h | Escrever e revisar o relatório: método, resultados, exemplos, limitações e próximos ajustes. | Relatório com conclusões proporcionais aos dados medidos. |
| Tarde | 14h–16h | Preparar uma demonstração de 5–8 minutos com 3–5 casos reais. Mostrar a cadeia entre afirmação, trecho recuperado e fonte, incluindo uma abstenção correta e uma falha observada, se houver. | Roteiro, capturas e/ou vídeo com os resultados salvos. |
| Tarde | 16h–17h | Conferir o pacote e validar que outro integrante consegue reproduzir um caso a partir das instruções. | Arquivos acessíveis e instruções de reprodução verificadas. |
| Tarde | 17h–18h | Ensaiar a apresentação, ajustar a clareza das conclusões e finalizar a entrega. | Pacote final revisado e apresentação pronta. |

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

| Integrante | Papel na Entrega | Responsabilidade Principal |
| :--- | :--- | :--- |
| **Larissa (Arquiteta de Software)** | Definição de Contratos e Análise de Trade-off | Definir o formato do JSON de evidências (como o sistema deve devolver a fonte). Estruturar a Planilha Mestra de Avaliação. Analisar os resultados finais (cruzando métricas de precisão e latência) e redigir o Relatório de Decisão Arquitetural justificando os resultados. |
| **Alexandre (Eng. de Dados)** | Curadoria e Correção de Base | Corrigir as falhas mapeadas nos testes exploratórios no Supabase e no Backend. Garantir que os dados de acessibilidade e transporte estejam íntegros para a avaliação. |
| **Breno (MLOps)** | Infraestrutura e Execução | Configurar o ambiente para os dois modos de execução (com e sem RAG). Executar os scripts de teste. Capturar os logs de latência (tempo de resposta) e os erros de infraestrutura. |
| **Eduarda (Ciência de Dados)** | Avaliação Quantitativa | Preencher a Planilha Mestra. Calcular as métricas acordadas (ROUGE, Cosseno, Taxa de Alucinação) e tabular os resultados brutos. |
| **Isabela (MLOps)** | Auditoria de Qualidade | Realizar a revisão cega das respostas (sem saber qual modo gerou). Verificar se as fontes citadas existem e se sustentam as afirmações (Gabarito vs. Resposta). |

## Pacote de entrega

Criar os artefatos abaixo conforme forem produzidos, mantendo os arquivos brutos separados da avaliação:

- **Base e fontes:** versão do recorte, inventário, trechos e relação entre campos e documentos-fonte; referenciar os artefatos da Semana 2 quando já estiverem versionados.
- **Perguntas e gabarito:** identificador, grupo de ajuste/final, pergunta, contexto, expectativa, evidências e motivo de eventual abstenção.
- **Configuração:** modelos, parâmetros, revisão do código, base e instruções de execução.
- **Resultados brutos:** requisição/prompt, resposta original, status, evidências do contexto, identificadores, pontuações e tempos de cada modo por caso.
- **Avaliação:** classificação por afirmação e caso, referências conferidas, métricas e divergências resolvidas.
- **Relatório e demonstração:** comparação, exemplos lado a lado, limitações e conclusão sobre quando o RAG ajudou, falhou ou não trouxe ganho observável.

**A semana estará concluída quando a equipe conseguir apresentar a mesma pergunta nos dois modos, mostrar as diferenças e justificar a avaliação com fontes e resultados inspecionáveis.**
