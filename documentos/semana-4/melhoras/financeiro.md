# Melhoras do Agente Financeiro e de sua integração

[← Plano de quinta-feira](README.md)

**Responsável:** Alexandre, com Isabela na montagem da proposta. **Execução:** quinta-feira, 19/11/2026.

Arquivos principais: [financial.py](../../../backend/agents/financial.py), [contracts.py](../../../backend/agents/contracts.py), [montagem da proposta](../../../backend/agents/planner/orchestrator.py) e [contratos de integração](../../../backend/agents/planner/CONTRATOS.md).

**Atualização de 19/11/2026:** F-01 a F-05 implementados. O backend foi verificado
por testes e a área **Planejar com custos** (`#financeiro`) do site foi exercitada
no Chrome com serviços simulados, nas duas fases, em desktop e celular. Essa área
exibe custos, pendências e estimativas e só permite selecionar aprovados. O chat
geral e a agenda mensal mantêm seus fluxos próprios; o checklist global de I-02
não foi marcado como concluído. Resultados, cenários e limites estão em
[Validação do Financeiro](validacao-financeiro.md).

## O que deve ser preservado

A avaliação não identificou erro na aritmética do Financeiro nos cenários testados. Manter centavos inteiros, incidência individual/coletiva, ausência de coerção monetária, dados desconhecidos como `null`, precedência de `dados_insuficientes` e nova avaliação após alterar uma proposta. Não reescrever essa lógica para contornar erros de entrada do Planejador.

## Tarefas e critérios de aceite

- [x] **F-01 — P0 — Definir o preço aplicável antes da aprovação.** O Planejador enviava `preco_minimo_centavos` como custo final. Foi reproduzida aprovação de uma faixa de R$ 10 a R$ 100 com orçamento de R$ 20. Agora recebe tarifa confirmada para o perfil ou usa o máximo cadastrado como limite conservador; mínimo isolado permanece desconhecido. Regras e natureza do valor acompanham o custo. **Aceite verificado:** não há aprovação baseada apenas no menor preço possível nem desconto presumido por idade, promoção ou meia-entrada.

- [x] **F-02 — P0 — Incluir todos os gastos previstos.** A proposta inclui entrada, transporte e os gastos adicionais declarados. Alimentação prevista sem valor vira pendência; almoço não cobre jantar. O roteiro padrão não inclui refeição, e uma refeição acrescentada pela LLM fora da composição é recusada. Trechos explícitos têm precedência sobre o valor legado e não são duplicados. **Aceite verificado:** almoço com custo desconhecido impede aprovação; refeições gratuitas exigem zero explícito; incidências individuais/coletivas e ida/volta são contabilizadas uma única vez.

- [x] **F-03 — P0 — Tornar a decisão financeira obrigatória no fluxo.** O Planejador filtra os aprovados antes da LLM e valida seus códigos após a resposta. Reprovação dispara revisão limitada com exclusões e custos novos, sem alterar teto ou participantes. Dados insuficientes ficam disponíveis para consulta nas avaliações, com indicação dos campos faltantes. **Aceite verificado na API e na área financeira do site:** somente `aprovado` permite selecionar; nenhuma vaga é completada com opção inviável; o detalhamento sem aprovação atual retorna HTTP 409.

- [x] **F-04 — P1 — Reavaliar alterações e o plano B.** Cada avaliação contém execução, código, tentativa e versão SHA-256 da proposta. O detalhamento consulta novamente Transporte e Financeiro para a opção e as alternativas cobertas. **Aceite verificado:** alteração de custo gera nova versão e avaliação; substituição não reutiliza total; plano B caro ou incompleto não é recomendado; orçamento e participantes originais são mantidos durante a revisão.

- [x] **F-05 — P2 — Explicar composição e incerteza do custo.** Exibir os itens, incidências, valores confirmados, estimativas identificadas e pendências junto do status. Correlacionar a avaliação ao planejamento sem quebrar o contrato HTTP existente. **Aceite verificado:** custos discriminados na API e no site, subtotal conhecido identificado como parcial, exemplos completos/incompletos atualizados, seleção e detalhamento usando o `session_id`.

  **Entregue no backend:** composição completa nas sugestões, avaliações e roteiros;
  tipo do valor, fonte e observações por item; avisos de subtotal parcial;
  correlação sem alterar os campos obrigatórios do endpoint financeiro; exemplos
  completos/incompletos atualizados e serialização HTTP verificada.
  **Entregue no site:** área `#financeiro` acessível pelo chat e pelo orçamento,
  com estados de espera, cancelamento, nova tentativa e sessão expirada;
  somente aprovados selecionáveis, pendências e custos visíveis, resposta antiga
  descartada após alterar o formulário. Validada em Chrome com serviços simulados.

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
