# Checklist — Entrega da Semana 5 (`semana5-financeiro-validacao`)

Branch criada a partir de `main` (após os PRs #44, #45, #46, #47 e #48) para adiantar validações, correções e testes enquanto aguardamos a entrega de **Interface e Transporte (Larissa)**.

---

## 1. O que já pode ser adiantado agora (financeiro)

### 1.1 Corrigir o teste offline do Planejador multimodal
- **Arquivo:** [`backend/tests/test_planner_multimodal.py`](file:///Users/aluno2/Documents/Projetos/BsBora/backend/tests/test_planner_multimodal.py#L326-L358)
- **Problema observado:** `test_api_planner_plan_com_cartaz` tenta geocodificar `"Origem Teste (Semana 5)"` no Nominatim real; sem rede (ou sem correspondência no Nominatim), o transporte falha e `custo_total_centavos` cai para `3000` em vez de `4200`.
- **Ação:** Mockar/stubar o agente de transporte no teste de API (ou garantir fallback determinístico de teste) e validar toda a suíte:
  ```bash
  .venv/bin/python -m pytest backend/tests/test_poster_reader.py backend/tests/test_event_reconciler.py backend/tests/test_planner_multimodal.py -q
  ```

### 1.2 Validar o cenário de "origem ausente" no backend
- **Arquivos:**
  - [`backend/agents/planner/schemas.py`](file:///Users/aluno2/Documents/Projetos/BsBora/backend/agents/planner/schemas.py#L39-L42) (`PlanRequest.origem` já aceita `""`)
  - [`backend/agents/planner/orchestrator.py`](file:///Users/aluno2/Documents/Projetos/BsBora/backend/agents/planner/orchestrator.py)
- **Comportamento esperado ([`documentos/semana-5/README.md`](file:///Users/aluno2/Documents/Projetos/BsBora/documentos/semana-5/README.md#L48)):** Quando a origem do deslocamento estiver ausente, mostrar o saldo parcial após o ingresso (se o valor estiver disponível) e pedir a origem para estimar o custo total.
- **Ação:** Criar/rodar teste unitário no Planejador enviando `origem=""` com `cartaz` / `imagem_cartaz_base64` e verificar que a resposta não quebra e orienta o usuário a informar a origem.

### 1.3 Adiantar testes unitários do contrato no frontend (`validPlan`)
- **Arquivos:**
  - [`web/dist/financial-planner.mjs`](file:///Users/aluno2/Documents/Projetos/BsBora/web/dist/financial-planner.mjs#L44-L57)
  - [`web/tests/financial-planner.test.mjs`](file:///Users/aluno2/Documents/Projetos/BsBora/web/tests/financial-planner.test.mjs)
- **Ação:** Adicionar casos de teste em `web/tests/financial-planner.test.mjs` cobrindo `validPlan` quando `conciliacao_cartaz` ou `extracao_cartaz` estiver presente:
  - Orçamento R$ 50 (`status_financeiro: "aprovado"`)
  - Orçamento R$ 35 (`status_financeiro: "revisao_necessaria"`)
  - Preço cortado (`status_financeiro: "dados_insuficientes"`)

### 1.4 Validar cenários de conciliação e atualizar evidências
- **Arquivos:**
  - [`documentos/semana-5/demonstrar_multimodal.py`](file:///Users/aluno2/Documents/Projetos/BsBora/documentos/semana-5/demonstrar_multimodal.py)
  - [`documentos/semana-5/evidencia_demonstracao_multimodal.json`](file:///Users/aluno2/Documents/Projetos/BsBora/documentos/semana-5/evidencia_demonstracao_multimodal.json)
- **Ação:** Conferir se os cenários de **evento ausente do catálogo** e **divergência de preço/horário entre cartaz e catálogo** estão cobertos e com mensagens claras para a interface.

---

## 2. O que fica pendente aguardando a entrega da Larissa (Interface e Transporte)

- [ ] **Anexo e remoção do cartaz** no formulário **Planejar com custos** ([`web/dist/index.html`](file:///Users/aluno2/Documents/Projetos/BsBora/web/dist/index.html) e [`web/dist/financial-planner-view.mjs`](file:///Users/aluno2/Documents/Projetos/BsBora/web/dist/financial-planner-view.mjs)) enviando `imagem_cartaz_base64` no `session.plan(body)`.
- [ ] **Exibição de erros e avisos** de imagem inválida, leitura incompleta (`status`, `avisos`) e divergências (`origem_preco`, `origem_horario`).
- [ ] **Identificação do transporte como estimativa** na renderização dos resultados (`is_estimativa` / `aviso_interface` de [`backend/agents/transport.py`](file:///Users/aluno2/Documents/Projetos/BsBora/backend/agents/transport.py#L152-L153)).
- [ ] **Flexibilização do campo `origem`** em [`web/dist/index.html`](file:///Users/aluno2/Documents/Projetos/BsBora/web/dist/index.html#L109) (hoje marcado como `required`) para permitir testar o fluxo com origem ausente no navegador.

---

## 3. Roteiro pós-integração (Quinta 26/11 e Sexta 27/11)
- [ ] Mergear/sincronizar a entrega da Larissa nesta branch.
- [ ] Testar no navegador os 4 cenários oficiais:
  1. Cartaz completo + R$ 50 + sair após 18h → sessão 19h, total R$ 42, sobram R$ 8.
  2. Cartaz completo + R$ 35 + sair após 18h → sessão 19h, total R$ 42, faltam R$ 7.
  3. Cartaz com preço cortado → pedido de confirmação/nova imagem antes de fechar o total.
  4. Consulta apenas com texto (sem cartaz) → fluxo padrão preservado.
