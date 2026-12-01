# Evidência — Interface e Transporte (Semana 6)

**Responsável:** Larissa (Arquiteta de Software)

## 1. Teste do Fluxo com Cartaz (Ponta a Ponta)
*   **Cenário:** Cartaz real do "Teatro Sesc Garagem", origem "Taguatinga", 2 participantes, orçamento de R$ 50,00.
*   **Interface:** O botão de anexo funcionou, enviou a imagem via multipart/form-data e exibiu a prévia.
*   **Resultado do OCR:** O sistema leu o cartaz, cruzou com o catálogo (R$ 20,00/pessoa) e acionou o Transporte.
*   **Transporte:** Calculou a estimativa de ida e volta (R$ 24,00) e sinalizou corretamente como "Estimativa" na tela.
*   **Financeiro e Validação:** O total (R$ 64,00) ultrapassou o orçamento (R$ 50,00). A interface bloqueou a aprovação e mostrou o valor faltante (R$ 14,00), conforme as regras de negócio.
*   **Evidência Visual:** *(Anexar aqui o print da tela de resultado)*

## 2. Tratamento de Erros (Origem Ausente)
*   **Cenário:** Envio do cartaz sem preencher o campo "De onde vocês saem?".
*   **Resultado:** O sistema não travou. Exibiu os custos do ingresso (R$ 60,00) e uma pendência clara pedindo para informar a origem para estimar o transporte.
*   **Evidência Visual:** *(Anexar aqui o print da tela com o aviso de origem ausente)*

## 3. Geolocalização
*   Implementado e testado o botão "Usar minha localização" no Perfil e no Planejamento. Preenche a região corretamente com fallback para preenchimento manual.
