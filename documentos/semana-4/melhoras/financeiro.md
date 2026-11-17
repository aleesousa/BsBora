# Melhoras do Agente Financeiro e de sua integração

[← Plano de quinta-feira](README.md)

**Responsável:** Alexandre, com Isabela na montagem da proposta. **Execução:** quinta-feira, 19/11/2026.

Arquivos principais: [financial.py](../../../backend/agents/financial.py), [contracts.py](../../../backend/agents/contracts.py), [montagem da proposta](../../../backend/agents/planner/orchestrator.py) e [contratos de integração](../../../backend/agents/planner/CONTRATOS.md).

## O que deve ser preservado

A avaliação não identificou erro na aritmética do Financeiro nos cenários testados. Manter centavos inteiros, incidência individual/coletiva, ausência de coerção monetária, dados desconhecidos como `null`, precedência de `dados_insuficientes` e nova avaliação após alterar uma proposta. Não reescrever essa lógica para contornar erros de entrada do Planejador.

## Tarefas e critérios de aceite

- [ ] **F-01 — P0 — Definir o preço aplicável antes da aprovação.** O Planejador envia `preco_minimo_centavos` como custo final. Foi reproduzida aprovação de uma faixa de R$ 10 a R$ 100 com orçamento de R$ 20. Alinhar com Eventos como resolver tarifa, categoria do participante e condições. Usar um limite conservador confirmado quando não houver tarifa específica; se o custo necessário não puder ser confirmado, mantê-lo desconhecido. **Aceite:** não há aprovação baseada apenas no menor preço possível nem desconto presumido por idade, promoção ou meia-entrada.

- [ ] **F-02 — P0 — Incluir todos os gastos previstos.** A proposta atual contém entrada e dois trechos de transporte, mas o roteiro pode incluir almoço sem qualquer item de alimentação. Informar alimentação, transporte, entradas e extras efetivamente previstos, com incidência clara. Ausência de gasto só vale zero quando confirmada; um gasto previsto sem valor deve constar como desconhecido. **Aceite:** almoço incluído com custo desconhecido impede aprovação completa; orçamento de grupo usa participantes uma única vez; ida/volta não são duplicadas por dois módulos.

- [ ] **F-03 — P0 — Tornar a decisão financeira obrigatória no fluxo.** O Financeiro já produz restrições, mas o Planejador pode ignorá-las. Definir a interpretação dos três estados no contrato de integração e impedir que a LLM ou a interface tratem propostas incompletas ou reprovadas como aprovadas. **Aceite:** `aprovado` permite confirmar a opção; `revisao_necessaria` dispara a revisão limitada; `dados_insuficientes` solicita os dados necessários. Uma consulta informativa pode continuar, mas sem confirmação de viabilidade.

- [ ] **F-04 — P1 — Reavaliar alterações e o plano B.** Vincular cada resposta à versão da proposta/código do candidato. Alteração de preço, participantes, meio, trechos, alimentação ou passeio exige novo cálculo. **Aceite:** substituir uma opção não reutiliza o total da anterior, e o plano B de chuva recebe sua própria avaliação com custos de transporte correspondentes. Manter orçamento e participantes originais durante a revisão, salvo nova instrução explícita do usuário.

- [ ] **F-05 — P2 — Explicar composição e incerteza do custo.** Exibir os itens, incidências, valores confirmados, estimativas identificadas e pendências junto do status. Correlacionar a avaliação ao planejamento sem quebrar o contrato HTTP existente. **Aceite:** o usuário entende o que entrou no total, e `total_conhecido_centavos` não é exibido como total definitivo quando falta algum item. Atualizar exemplos de proposta completa e incompleta na documentação.

## Dependências e ordem interna

1. Definir `F-01`/`F-02` no alinhamento inicial com Eventos, Transporte e Planejador.
2. Escrever os testes de proposta completa/incompleta usando o Financeiro atual, enquanto os especialistas entregam os dados.
3. Integrar a montagem da proposta e os estados em `F-03` junto de `O-01`/`O-02`.
4. Verificar revisões e plano B em `F-04`; concluir a explicação e os contratos em `F-05`.

## Regressões obrigatórias

Expandir [test_financial_agent.py](../../../backend/tests/test_financial_agent.py) e os testes de integração do Planejador:

- Faixa de preço com máximo acima do teto e tarifa específica não confirmada.
- Transporte conhecido com alimentação desconhecida; proposta realmente sem alimentação.
- Incidência individual/coletiva, vários veículos, dois trechos e orçamento exatamente igual ao total.
- Proposta rejeitada, substituição mais barata e reavaliação sem mudar o teto.
- Mudança de custo depois da primeira avaliação e plano B mais caro que a opção original.
- Status e totais parciais preservados na resposta do site.
