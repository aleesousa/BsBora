# Relatório de Conciliação de Eventos e Catálogo Multimodal (Semana 5)

[← Semana 5](README.md) · [Plano de Implementação](planejamento.md) · [Contrato de Leitura do Cartaz](contrato_leitura_cartazes.md)

**Responsável:** Breno — Eventos e Catálogo / Engenharia de Dados  
**Módulos Centrais:** `backend/events_reconciler.py`, `backend/events_adapter.py`, `backend/agents/events.py` e `backend/agents/planner/orchestrator.py`  
**Endpoint REST:** `POST /api/agents/events/reconcile`

---

## 1. Visão Geral e Responsabilidade da Frente

A frente de **Eventos e Catálogo** tem como missão receber os dados brutos extraídos dos cartazes pela frente de OCR (Eduarda) via contrato `PosterExtraction` / `DadosCartaz`, cruzar semântica e deterministicamente com o catálogo oficial de eventos de Brasília (11 fontes unificadas) e devolver:
1. A **procedência e confirmação de preços e horários** (`origem_preco` e `origem_horario`).
2. O **diagnóstico auditável** tratando com transparência os cenários canônicos: evento confirmado, divergência detectada, evento ausente e preço desconhecido/cortado.
3. O suporte à **seleção de sessão compatível** com as restrições temporais do usuário (ex.: *"só posso sair depois das 18h"* → seleciona a sessão das 19h).

---

## 2. Cenários Canônicos e Evidências de Execução

Todos os cenários descritos abaixo são validados de forma automatizada e contínua nas suítes `backend/tests/test_event_reconciler.py` e `backend/tests/test_planner_multimodal.py`.

```mermaid
flowchart TD
    Extracao[Dados do Cartaz: OCR / Eduarda] --> Reconciler[Motor de Conciliação\nbackend/events_reconciler.py]
    Catalogo[(Catálogo Consolidado DF\n11 Fontes / 178 Eventos)] --> Reconciler
    
    Reconciler --> CheckLocalizado{Localizado no\nCatálogo?}
    
    CheckLocalizado -->|Sim| CheckValores{Preço e Horário\nCompatíveis?}
    CheckLocalizado -->|Não| CheckPrecoAusente{Preço Legível\nno Cartaz?}
    
    CheckValores -->|Sim| C1[Cenário 1: Confirmado\nOrigem: catalogo\nPreço e sessões validados]
    CheckValores -->|Divergência| C2[Cenário 2: Divergência\nOrigem: divergente\nAponta fontes e pede confirmação]
    CheckValores -->|Preço Cortado e sem Catálogo| C4[Cenário 4: Preço Desconhecido\nBloqueia cálculo do total\nPede confirmação do valor]
    
    CheckPrecoAusente -->|Sim| C3[Cenário 3: Ausente no Catálogo\nOrigem: cartaz\nAvaliação preliminar]
    CheckPrecoAusente -->|Não| C4
```

---

### Cenário 1: Evento Localizado e Confirmado no Catálogo
O evento extraído do cartaz coincide com a programação oficial em título, local, data e faixas de preço/horário.

* **Entrada (Cartaz):**
  - Evento: *"Festival de Teatro e Cinema de Brasília"*
  - Local: *"Cine Brasília"*
  - Sessões anunciadas: `["16:00", "19:00"]`
  - Preço anunciado: `R$ 30,00`
* **Catálogo Oficial:** Localizado com `hora_inicio: 19:00` e `preco_minimo: 30.00`.
* **Retorno da Conciliação:**
  - `status`: `"confirmado"`
  - `origem_preco`: `"catalogo"` (R$ 30,00)
  - `origem_horario`: `"catalogo"`
  - `sessoes_disponiveis`: `[16:00, 19:00]`
  - `precisa_confirmacao`: `false`
  - `mensagem_status`: *"Evento confirmado no catálogo oficial do BSBora. Programação, horários e valores validados."*

---

### Cenário 2: Evento com Divergência entre Cartaz e Catálogo
O evento consta no catálogo, porém os horários das sessões ou os preços anunciados divergem do cadastro oficial.

* **Entrada (Cartaz):**
  - Evento: *"Peça Teatral Oficial"*
  - Sessões anunciadas: `["22:00"]`
  - Preço anunciado: `R$ 30,00`
* **Catálogo Oficial:** Registra `hora_inicio: 19:00` e `preco_minimo: 30.00`.
* **Retorno da Conciliação:**
  - `status`: `"divergencia"`
  - `origem_horario`: `"divergente"`
  - `sessoes_disponiveis`: `[19:00, 22:00]` (inclui ambas para transparência)
  - `divergencias`:
    - Campo `horario`: Cartaz anuncia `22:00`, mas catálogo registra `19:00`.
  - `precisa_confirmacao`: `true`
  - `mensagem_status`: *"Evento localizado com divergências: Sessões do cartaz (22:00) não incluem o horário catalogado oficialmente (19:00). Confirme os dados antes da finalização."*

---

### Cenário 3: Evento Ausente do Catálogo Oficial
A atração anunciada é independente ou recente e ainda não consta na malha automatizada de eventos do DF.

* **Entrada (Cartaz):**
  - Evento: *"Sarau Alternativo Inédito de Brasília"*
  - Local: *"Taguatinga"*
  - Sessões anunciadas: `["19:30"]`
  - Preço anunciado: `R$ 25,00`
* **Catálogo Oficial:** Não localizado.
* **Retorno da Conciliação:**
  - `status`: `"ausente"`
  - `origem_preco`: `"cartaz"`
  - `origem_horario`: `"cartaz"`
  - `precisa_confirmacao`: `true`
  - `mensagem_status`: *"Evento não consta no catálogo oficial do BSBora. Avaliação preliminar realizada com base exclusiva nos dados do cartaz. A programação e os valores aguardam confirmação oficial."*

---

### Cenário 4: Preço Cortado no Cartaz e Indisponível no Catálogo
O cartaz apresenta o rodapé cortado ou texto borrado no campo de valor e o catálogo oficial não possui a tarifa cadastrada.

* **Entrada (Cartaz):**
  - Evento: *"Festival de Música Independente"*
  - `preco_ingresso`: `null` (ou `preco_cortado: true`)
* **Catálogo Oficial:** Não localizado (ou cadastrado sem preço).
* **Retorno da Conciliação:**
  - `status`: `"preco_desconhecido"`
  - `preco_estimado`: `null`
  - `precisa_confirmacao`: `true`
  - `campos_para_confirmar`: `["preco"]`
  - `mensagem_status`: *"O evento não foi encontrado no catálogo oficial e o preço do ingresso está cortado ou ilegível no cartaz. Por favor, envie uma imagem mais nítida ou informe o valor do ingresso."*
* **Comportamento no Planejador:** Bloqueia a exibição de custo total definitivo (`sugestoes: []`) e orienta o usuário a confirmar o valor antes de prosseguir.

---

## 3. Integração com o Agente Planejador e Critérios de Aceite

O Planejador consome o resultado da conciliação e combina os custos de ingresso e transporte:

| Pergunta e Condição do Usuário | Dados do Cartaz | Sessão Escolhida | Total Estimado | Saldo do Orçamento | Situação Financeira |
| --- | --- | --- | --- | --- | --- |
| *"Só posso sair depois das 18h e tenho R$ 50"* | Sessões: 16h e 19h; Ingresso: R$ 30; Transporte: R$ 12 | **19:00** | **R$ 42,00** | **Sobram R$ 8,00** | `aprovado` |
| *"Só posso sair depois das 18h e tenho R$ 35"* | Sessões: 16h e 19h; Ingresso: R$ 30; Transporte: R$ 12 | **19:00** | **R$ 42,00** | **Faltam R$ 7,00** | `revisao_necessaria` |
| Preço cortado no cartaz | Preço `null`, indisponível no catálogo | — | — | — | Interrompe cálculo; solicita confirmação do preço |
| Origem do deslocamento ausente | Ingresso: R$ 30; Orçamento: R$ 50 | 19:00 | Subtotal R$ 30 | Saldo pós-ingresso: R$ 20 | `dados_insuficientes`; solicita origem |

---

## 4. Cobertura de Testes Automatizados

A robustez da entrega é garantida por 18 testes automatizados dedicados:

- **`backend/tests/test_event_reconciler.py` (10 testes):**
  - `test_reconciliacao_evento_confirmado_sem_divergencia`
  - `test_reconciliacao_divergencia_horario`
  - `test_reconciliacao_divergencia_preco`
  - `test_reconciliacao_evento_ausente_catalogo`
  - `test_reconciliacao_preco_cortado_ausente_catalogo`
  - `test_reconciliacao_preco_cortado_mas_presente_no_catalogo`
  - `test_selecao_sessao_apos_horario_limite`
  - `test_parsers_horario_e_preco`
  - `test_reconcile_poster_event_integracao_catalogo_real`
  - `test_endpoint_api_reconcile_events`
- **`backend/tests/test_planner_multimodal.py` (8 testes):**
  - Validação dos orçamentos de R$ 50 e R$ 35 com saída após 18h.
  - Validação de preço cortado, origem ausente e eventos ausentes do catálogo.
  - Integração direta com o contrato `PosterExtraction` gerado pelo OCR da Eduarda.
  - Teste de contrato do endpoint REST `POST /api/agents/planner/planejar`.

**Resultado:** 100% de aprovação em todos os testes.
