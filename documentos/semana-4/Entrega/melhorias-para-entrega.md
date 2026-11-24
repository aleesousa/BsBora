# Melhorias para a entrega — Semana 4

**Elaborado em:** 19/11/2026.  
**Meta de conclusão solicitada:** amanhã, **20/11/2026**, no horário de Brasília.  
**Situação:** plano de trabalho; as tarefas abertas abaixo ainda precisam ser implementadas e verificadas.

**Atualização de 20/11/2026.** O [pacote de entrega](README.md) registra a
implementação com três agentes LLM no fluxo Planejar com custos. Além de Eventos
e Planejador, o Financeiro orienta as revisões por LLM. A aprovação é calculada em
centavos. O texto abaixo preserva a proposta anterior de dois agentes LLM.

O [fluxo de evolução dos agentes](../evolucao-agentes/README.md) define as
próximas mudanças de Eventos e Financeiro e os ajustes de integração no Planejador.

Este documento atualiza as prioridades após a revisão da implementação e a
discussão sobre agentes, LLMs e ferramentas. O [planejamento anterior](melhoras/README.md)
continua como histórico e detalhamento técnico; suas listas não representam,
necessariamente, o estado atual do código.

O [cronograma da Semana 4](Readme.md) registra entrega em **19/11 às 18h**. A meta
interna de 20/11 solicitada nesta revisão não comprova prorrogação do prazo oficial.

## 1. Objetivo até amanhã

Entregar uma versão demonstrável do BSBora com responsabilidades claras,
colaboração verificável e documentação coerente com o código. A evolução
recomendada é ter **dois papéis baseados em LLM: Eventos e Planejador**, mantendo
Transporte e Financeiro como especialistas determinísticos.

O enunciado fornecido exige pelo menos dois agentes especializados e colaboração,
mas não exige expressamente um modelo diferente ou uma LLM por agente. A evolução
proposta torna explícita a participação de dois agentes LLM na resolução da tarefa.
O mesmo modelo do Ollama pode atender aos dois, com instruções, contextos e
contratos próprios. Não é necessário treinar modelos.

## 2. O que já temos e devemos preservar

- Quatro papéis implementados como módulos Python: Planejador, Eventos, Transporte
  e Financeiro. Atualmente, o uso de LLM está concentrado no Planejador.
- Colaboração coordenada por código: candidatos → transporte → avaliação
  financeira → busca de alternativas quando há reprovação.
- Bloqueio de opções financeiramente reprovadas ou incompletas e reavaliação no
  detalhamento. Esses comportamentos já têm cobertura nos testes selecionados.
- Contratos estruturados, rastreabilidade das avaliações e limites de revisão.
- **142 testes selecionados aprovados** na verificação de 19/11. Esse resultado
  não representa a suíte completa nem comprova integrações externas ao vivo.
- [Pacote de entrega](Entrega/README.md), [diagrama SVG](Entrega/arquitetura.svg)
  e [execução controlada registrada](Entrega/evidencia-fluxo.json).

Na execução registrada, uma proposta de R$ 73,00 foi reprovada para um teto de
R$ 50,00, houve busca de alternativas e o roteiro escolhido ficou em R$ 33,00.
Planejador, Transporte e Financeiro usaram suas implementações reais; Eventos,
ranking RAG, clima, mapas e LLM foram simulados. Essa distinção deve permanecer
visível nas evidências e na apresentação.

## 3. Arquitetura recomendada para a melhoria

| Componente | Papel após o ajuste | Limites |
| --- | --- | --- |
| Eventos — agente LLM de pesquisa e seleção | Interpreta o pedido, consulta candidatos e evidências, decide se precisa de nova busca ou clima e devolve opções justificadas ao Planejador. | Usa somente códigos, fontes e atributos recuperados; não inventa preços, disponibilidade ou acessibilidade. |
| Planejador — agente LLM de planejamento e coordenação | Recebe a análise de Eventos, considera os resultados de Transporte e Financeiro e elabora sugestões e roteiro; uma reprovação gera uma solicitação de revisão a Eventos. | Não altera o orçamento, os participantes ou os resultados financeiros para aprovar uma opção. |
| Transporte — especialista determinístico | Consulta mapas e calcula estimativas de distância, tempo e custo. | Identifica aproximações e dados indisponíveis. |
| Financeiro — especialista determinístico | Calcula em centavos, verifica o teto e produz restrições de revisão. | A decisão numérica é feita por código; a LLM não substitui os cálculos. |
| RAG, clima e mapas — ferramentas | Fornecem evidências e dados para os agentes. | Documentar quem chama cada ferramenta e em qual condição. |

Uma chamada fixa de função pelo Python é uma ferramenta usada pela orquestração.
Só descrever como **tool calling decidido pela LLM** quando o modelo solicitar a
ação, o backend validar e executar a ferramenta e o resultado voltar ao agente.
Adicionar apenas um prompt de apresentação não demonstra esse ciclo de decisão.

## 4. Ajustes prioritários e critérios de aceite

As responsabilidades abaixo são propostas com base na divisão já registrada da
equipe. P0 é o núcleo da evolução proposta; P1 fecha a demonstração e os artefatos.

| ID | Prioridade | Ajuste | Responsável proposto | Critério de aceite |
| --- | --- | --- | --- | --- |
| M-01 | P0 | Implementar o papel LLM de Eventos, reaproveitando a recuperação e os filtros existentes. | Breno | Instruções próprias de pesquisa; recebe o pedido e devolve análise estruturada com candidatos, fontes, restrições e pendências. Duas perguntas com interesses diferentes exercitam a seleção; códigos inexistentes são rejeitados. |
| M-02 | P0 | Integrar a saída de Eventos ao contexto do Planejador e à revisão por orçamento. | Isabela + Breno | Uma execução mostra pedido → análise de Eventos → avaliação financeira → restrições devolvidas a Eventos → nova proposta. O Planejador consome a análise do especialista e não apenas executa duas chamadas independentes de LLM. |
| M-03 | P0 | Definir contratos, ferramentas permitidas e limites das decisões dos agentes. | Isabela + Breno, com apoio de Larissa | Respostas estruturadas e validadas; cada solicitação de ferramenta aceita apenas parâmetros previstos. Limitar a revisão a até duas rodadas extras; encerrar com pendências quando não houver solução. |
| M-04 | P0 | Preservar a autoridade dos cálculos financeiros na nova integração. | Alexandre + Isabela | Somente opções aprovadas são confirmáveis; uma escolha da LLM não libera opções caras ou incompletas. Qualquer alternativa passa por novo transporte e nova avaliação, sem alterar teto ou grupo. |
| M-05 | P0 | Corrigir o tratamento de falhas do clima. | Breno + Isabela | Definir `logger = logging.getLogger(__name__)` em `backend/agents/weather.py`. Simular timeout/erro de rede e conferir retorno de indisponibilidade, sem `NameError` nem previsão inventada. |
| M-06 | P0 | Verificar e corrigir a viabilidade temporal do cenário apresentado. | Isabela + Breno + Larissa | Chegada, início da atividade, duração e retorno são coerentes com o deslocamento e os horários cadastrados. Se houver sessão com hora fixa, o roteiro deve respeitá-la. Validar também o texto gerado pela LLM; ordenar horários não basta. |
| M-07 | P1 | Registrar uma execução com Eventos e Planejador usando Ollama, com catálogo real. | Equipe, integração por Isabela | Evidência identifica modelo, configuração, entrada, saídas dos dois papéis, fontes e decisões. Ambos usam LLM real; cada dependência simulada ou indisponível é identificada. |
| M-08 | P1 | Verificar relevância e restrições no caminho integrado de Eventos. | Breno + Isabela | A mensagem do usuário influencia a recuperação antes do corte de candidatos. Consulta cultural/cinema devolve correspondências ou explica a ausência. Preço desconhecido não vira zero; restrição obrigatória sem confirmação não é declarada atendida. |
| M-09 | P1 | Atualizar README e diagramas para a arquitetura efetivamente entregue. | Larissa + responsáveis pelos módulos | Documentar agentes LLM, especialistas determinísticos, ferramentas, contratos e fluxo de revisão. Modelo configurável; fontes externas só aparecem como integrações ao vivo quando verificadas. |
| M-10 | P1 | Publicar o diagrama no Figma e preparar a submissão no Teams. | Larissa + equipe | Link do Figma acessível ao avaliador; README e evidências anexados; local correto da entrega identificado. Só marcar envio após verificar sua conclusão. |

Para M-03, o primeiro conjunto de ferramentas pode se limitar a buscar candidatos
e consultar clima. A seleção de ferramentas pode usar um contrato de ação
estruturado validado pelo backend. O backend executa a função e devolve o
resultado ao agente; limites e validações continuam fora do controle da LLM.
Usar esse mecanismo apenas onde acrescentar uma decisão demonstrável.

M-06 merece atenção antes da gravação: a evidência controlada atual contém horários
fixos da LLM simulada. Ela não serve como comprovação de planejamento temporal
consistente com o transporte e a duração dos passeios.

## 5. Ordem de execução até 20/11

| Etapa | Trabalho | Resultado necessário para avançar |
| --- | --- | --- |
| 1 — Preparação | Alinhar os contratos de Eventos e Planejador, escolher a pergunta da demonstração e corrigir o erro de clima. | Contratos definidos, tarefa de cada papel clara e falha climática tratada. |
| 2 — Implementação | Implementar Eventos com LLM e integrar sua análise e revisão ao Planejador, mantendo cálculos por código. | Dois papéis LLM participam do mesmo fluxo; retorno de um modifica a ação seguinte do outro. |
| 3 — Validação | Exercitar aprovação, revisão, informação ausente e horários; verificar relevância e executar regressões. | Casos críticos verificados e limitações restantes registradas. |
| 4 — Demonstração | Executar com catálogo e Ollama reais, salvar respostas e gravar uma apresentação curta. | Evidência reproduzível, com fontes e modos de execução identificados. |
| 5 — Fechamento | Atualizar README, diagramas, link Figma e pacote; submeter ao Teams. | Artefatos consistentes com a versão demonstrada e submissão verificada. |

As etapas são dependentes; a divisão por responsáveis permite que correções de
clima, transporte, testes e documentação avancem enquanto Eventos e Planejador
são integrados. Este plano não define novos horários de trabalho da equipe.

## 6. Demonstração que devemos apresentar

Usar uma pergunta relacionada ao contexto do BSBora, por exemplo:

> “Quero um passeio cultural para duas pessoas amanhã, saindo de Taguatinga,
> de carro, com orçamento total de R$ 50 e sem alimentação.”

Usar no pedido estruturado a data correspondente ao momento da gravação e uma
fonte com dados disponíveis nessa data. Não prometer que o catálogo real produzirá
os mesmos preços ou as mesmas alternativas do cenário fictício.

Mostrar a sequência:

1. **Pedido e restrições:** data, origem, grupo, meio de transporte e teto.
2. **Eventos:** consulta às evidências, seleção e justificativa dos candidatos.
3. **Transporte e Financeiro:** estimativas, composição dos custos e decisão.
4. **Revisão:** se houver reprovação, restrições devolvidas a Eventos e nova busca.
5. **Planejador:** consolidação de uma opção aprovada, com fontes e avisos.
6. **Escolha e detalhamento:** reavaliação dos custos e roteiro com horários coerentes.

Preparar separadamente um cenário controlado que garanta reprovação seguida de
alternativa aprovada. Na execução real, a ausência de uma alternativa viável deve
ser explicada; não modificar dados para produzir artificialmente uma aprovação.

Salvar entrada, respostas das duas fases e registros da colaboração, contendo
`session_id`, `execution_id`, tentativas, códigos e versões das propostas. Para
as novas chamadas LLM, identificar o papel e a origem efetiva da resposta. O campo
`fonte=real` de um módulo, isoladamente, não comprova uso de LLM ou dados externos
reais: o registro também deve informar a simulação das dependências.

## 7. Verificação técnica

Reexecutar os testes relevantes após as alterações, na raiz do repositório:

```sh
.venv/bin/python -m pytest backend/tests/test_planner_agent.py backend/tests/test_planner_financial.py backend/tests/test_financial_agent.py backend/tests/test_events_agent.py backend/tests/test_transport_integration.py -q
```

Acrescentar casos que verifiquem os novos comportamentos:

- Eventos recebe a pergunta e retorna somente candidatos fundamentados no catálogo.
- A análise de Eventos é utilizada pelo Planejador e recebe as restrições de revisão.
- Ferramenta ou parâmetro não permitido é recusado; o limite de rodadas é respeitado.
- Uma resposta LLM inválida ou indisponível não produz falsa aprovação.
- Custos desconhecidos continuam desconhecidos; candidatos reprovados não são confirmáveis.
- Horários inválidos ou incompatíveis com a sessão/deslocamento não são entregues como viáveis.
- Falha de rede na previsão retorna indisponibilidade sem erro de logging.

Os testes podem simular LLM e serviços externos para conferir as regras e os
contratos de forma reproduzível. Complementá-los com o registro manual das
chamadas reais dos dois agentes LLM. Após estabilizar a integração, executar
também a suíte do backend (`.venv/bin/python -m pytest backend/tests -q`) e
registrar seu resultado atual, sem reutilizar totais históricos.

No Windows, substituir `.venv/bin/python` por `.venv\Scripts\python.exe`.

## 8. Documentos e pacote final

- [ ] Atualizar o [README principal](../../README.md) e o [README da Semana 4](Readme.md).
- [ ] Atualizar [responsabilidades](responsabilidades_agentes.md) e [README da entrega](Entrega/README.md).
- [ ] Atualizar [fonte Mermaid](Entrega/arquitetura.mmd), [SVG](Entrega/arquitetura.svg) e diagrama no Figma, com a mesma arquitetura.
- [ ] Identificar quais chamadas são decididas pelo modelo e quais são fixadas pelo código.
- [ ] Acrescentar a evidência real sem sobrescrever ou reclassificar os logs controlados como reais.
- [ ] Registrar comandos, modelo usado, data, versão do código e resultados dos testes.
- [ ] Adicionar o link compartilhável do Figma e a demonstração ao material de entrega.
- [ ] Regerar o ZIP após as alterações; o pacote já existente representa a versão anterior.
- [ ] Revisar os anexos e verificar a submissão no Teams.

## 9. Melhorias que podem ficar para depois

- LLM própria para Transporte ou Financeiro; os cálculos atuais devem permanecer determinísticos.
- Modelos diferentes, fine-tuning ou troca de framework de agentes.
- Agente exclusivo de clima ou criação de novos especialistas.
- Login, sessões persistentes, sincronização por usuário e integração com calendários.
- Expansão para novas fontes de eventos, se o catálogo atual atender à demonstração.
- Precisão adicional das rotas e calendário completo de tarifas/feriados, com as
  aproximações atuais documentadas no cenário apresentado.

## 10. Checklist de conclusão

- [ ] Eventos e Planejador têm instruções, entradas e saídas próprias, com uso de LLM demonstrado.
- [ ] Há colaboração observável: o resultado de um agente orienta o trabalho seguinte do outro.
- [ ] A revisão mantém teto e participantes e reavalia a nova proposta.
- [ ] Custos, fontes e restrições não são inventados para completar a resposta.
- [ ] A falha conhecida de clima foi corrigida e verificada.
- [ ] O roteiro da demonstração respeita os horários e deslocamentos informados.
- [ ] Os testes foram executados na versão final e seus resultados registrados.
- [ ] Os serviços simulados, as falhas e as limitações estão identificados.
- [ ] README, Figma, evidências e ZIP correspondem à mesma versão.
- [ ] A submissão no Teams foi concluída e verificada.

Somente marcar uma tarefa como concluída depois de registrar a implementação e
sua verificação. A criação deste plano não implementa os ajustes descritos.
