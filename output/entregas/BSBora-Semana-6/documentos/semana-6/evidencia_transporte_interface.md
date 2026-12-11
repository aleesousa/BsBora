# Evidência — Interface e Transporte (Semana 6)

**Responsável:** Larissa (Arquiteta de Software)

[Relato e anexos de Larissa na issue #71](https://github.com/aleesousa/BsBora/issues/71#issuecomment-7422511344)

## 1. Teste do Fluxo com Cartaz (Ponta a Ponta)
*   **Cenário:** Cartaz real do "Teatro Sesc Garagem", origem "Taguatinga", 2 participantes, orçamento de R$ 50,00.
*   **Interface:** O botão de anexo funcionou, enviou a imagem via multipart/form-data e exibiu a prévia.
*   **Resultado do OCR:** O sistema leu o cartaz, cruzou com o catálogo (R$ 20,00/pessoa) e acionou o Transporte.
*   **Transporte:** Calculou a estimativa de ida e volta (R$ 24,00) e sinalizou corretamente como "Estimativa" na tela.
*   **Financeiro e Validação:** O total (R$ 64,00) ultrapassou o orçamento (R$ 50,00). A interface bloqueou a aprovação e mostrou o valor faltante (R$ 14,00), conforme as regras de negócio.
*   **Horário da sessão:** Larissa conferiu a compatibilidade no cenário do Teatro Sesc Garagem. No registro da #68, com o mesmo cartaz e orçamento de R$ 50,00, a saída às 18h tinha chegada estimada às 18h18 para a sessão das 20h. [Evidência da #68](evidencia_issue_68.md#planejar-com-custos)
*   **Evidência Visual:** [Resultado no navegador](evidencias/issue-68/08-planejador-insuficiente.png)

## 2. Tratamento de Erros (Origem Ausente)
*   **Cenário:** Envio do cartaz sem preencher o campo "De onde vocês saem?".
*   **Resultado:** A interface exibiu o subtotal conhecido de R$ 40,00 para dois ingressos de R$ 20,00. A ida e a volta ficaram pendentes, e a tela pediu a origem para estimar o transporte e calcular o total.
*   **Evidência Visual:** [Interface com origem ausente](evidencias/issue-71/interface-origem-ausente.png)

## 3. Geolocalização
*   Implementado e testado o botão "Usar minha localização" no Perfil e no Planejamento. Preenche a região corretamente com fallback para preenchimento manual.

## 4. Testes do agente no terminal

O campo `tempo_estimado_min` representa o tempo de ida. O teste por carro registrou 18 minutos e R$ 19,11 de custo total. Os testes por ônibus registraram 19 minutos, com gratuidade no feriado e R$ 12,00 no dia útil para uma pessoa. Os três resultados retornaram `is_estimativa: True`. Os casos sem origem ou sem destino retornaram mensagens específicas. [Saída do terminal](evidencias/issue-71/transporte-terminal.png)

O diagrama e a stack já constam no [guia de arquitetura e execução](arquitetura-e-execucao.md), incluído no commit [`bbbb620`](https://github.com/aleesousa/BsBora/commit/bbbb620249c04febf2def27f3415d0407fd83c85).
