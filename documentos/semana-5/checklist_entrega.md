# Checklist de entrega da Semana 5

**Revisão de 27/11/2026 · Aceite técnico concluído.** Os seis critérios do roteiro passaram no Chrome. Foram registradas 12 execuções com a API real e o RapidOCR na cópia local. A suíte completa do backend teve 972 testes aprovados e sete falhas que também ocorrem na `main`. A revisão conjunta com Isabela segue pendente. [Relatório de aceite](relatorio_aceite_navegador.md) · [Respostas da API](evidencias/aceite-2026-11-27-revalidacao/execucoes.json)

## PRs revisados

Em 26/11, os PRs #44 a #54 já estavam integrados à `main`. A branch `feat/semana5-financeiro-validacao` foi sincronizada com a `main` no merge do #54 (`a87b5b6`).

| PR | Entrega incorporada à `main` |
| --- | --- |
| [#44](https://github.com/aleesousa/BsBora/pull/44) | Procedência e telemetria das fontes culturais, deduplicação, filtro e despublicação de vencidos, validação do catálogo em CI e aviso sobre o tempo estimado de ônibus. |
| [#45](https://github.com/aleesousa/BsBora/pull/45) | OCR local, endpoint de leitura, contrato `PosterExtraction`, dez cartazes de teste e avaliação dos resultados. |
| [#46](https://github.com/aleesousa/BsBora/pull/46) | Conversão da leitura do cartaz para Eventos, Planejador, Transporte e Financeiro, com teste dos dois orçamentos e do preço cortado. |
| [#47](https://github.com/aleesousa/BsBora/pull/47) | Conciliação com o catálogo, seleção de sessão e cálculo de custos no Planejador. Na ausência de origem, apresenta o saldo após o ingresso e solicita o ponto de partida. |
| [#48](https://github.com/aleesousa/BsBora/pull/48) | OCR real via `imagem_cartaz_base64` em `POST /planejar`, suporte aos resultados financeiros multimodais do fluxo JSON na interface e script de evidências. |
| [#49](https://github.com/aleesousa/BsBora/pull/49) | Catálogo unificado de eventos, cinemas e passeios, conciliação de data e local, proteção para horário cortado e local ausente e relatório de evidências. |
| [#50](https://github.com/aleesousa/BsBora/pull/50) | Data obrigatória para a leitura ser considerada completa e validação das dimensões da imagem. |
| [#51](https://github.com/aleesousa/BsBora/pull/51) | Rota multipart `POST /planejar-com-cartaz` e suporte ao envio no cliente HTTP. Extrai orçamento e disponibilidade da pergunta e verifica o tempo de chegada com margem de 10 minutos. Usa leitura simulada por padrão e ainda aguarda conciliação com o catálogo. |
| [#52](https://github.com/aleesousa/BsBora/pull/52) | Extração de preços do Sympla e da Bilheteria Digital, filtro e despublicação de sessões antigas, gravação atômica e validação do coletor de cinemas no CI. |
| [#53](https://github.com/aleesousa/BsBora/pull/53) | Guia de arquitetura dos scrapers, catálogo e APIs. |
| [#54](https://github.com/aleesousa/BsBora/pull/54) | Funções compartilhadas dos scrapers em `_common.py`, integração do ecoturismo ao Supabase e despublicação lógica. |

## Validação realizada

- [x] Reexecutar o [script de demonstração](demonstrar_multimodal.py) com OCR real e transporte simulado. Para saída após as 18h, selecionou a sessão das 19h e obteve total de R$ 42 nos dois orçamentos. Sobram R$ 8 com R$ 50 e faltam R$ 7 com R$ 35. Com preço cortado, pediu confirmação ou uma imagem mais legível. Com origem ausente, pediu o ponto de partida. O [JSON versionado](evidencia_demonstracao_multimodal.json) registra os quatro cenários.
- [x] Verificar a origem ausente no backend. Os testes do fluxo JSON com cartaz estruturado e do multipart cobrem a solicitação da origem e o saldo parcial após o ingresso. Com ingresso de R$ 30 e orçamento de R$ 50, restam R$ 20 antes do transporte.
- [x] Conferir a cobertura de evento ausente e divergências de preço, horário, data e local. Há testes no [conciliador](../../backend/tests/test_event_reconciler.py) e evidências no [relatório do #49](https://github.com/aleesousa/BsBora/blob/7179935e2f5fd9e1cfdc3f5471b851a7b63c2222/documentos/semana-5/relatorio_conciliacao_eventos.md).
- [x] Reexecutar os testes na cópia temporária da `main`. Passaram 87 testes de OCR, conciliação e Planejador, 28 testes associados aos scrapers dos PRs #52 e #54 e os 94 testes web. O teste HTTP `test_api_planner_plan_com_cartaz` passou com `agents_mode="mock"`, sem precisar geocodificar a origem de teste.
- [x] Validar a integração do anexo. No Chrome, com resposta simulada da API, passaram a seleção, a troca e a remoção do cartaz, o cancelamento da consulta em andamento e a validação da origem. Passaram também os 95 testes web e 58 testes do Planejador que cobrem as rotas JSON e multipart.
- [x] Executar o roteiro no Chrome com a API e o RapidOCR reais em 27/11. A rodada inicial identificou uma associação incorreta ao catálogo. A revalidação confirmou o orçamento, a margem de chegada, o tratamento de preço ausente e o bloqueio de agendamento em caso de divergência. [Relatório de aceite](relatorio_aceite_navegador.md)
- [x] Verificar os testes após as correções. Passaram os 97 testes web e os 98 testes de backend de conciliação, Planejador multimodal, cartaz e integração do transporte. [Resultados da revalidação](relatorio_aceite_navegador.md#revalidação-após-a-correção)
- [x] Executar e comparar a suíte completa do backend no Windows. O PR #61 teve 972 testes aprovados e sete falhas. A `main` teve 966 aprovados e nove falhas. Passaram os 20 testes de integração do transporte nas duas revisões e os dois casos de preço cortado que falhavam na base passaram no PR. [Comparação da suíte completa](relatorio_aceite_navegador.md#suíte-completa-do-backend)

## O que Alexandre pode adiantar

- [x] **P0 · Corrigir a cobrança duplicada do ônibus.** O commit `1b62594` corrige a cobrança para R$ 12 por pessoa pela ida e volta quando a tarifa se aplica. Passaram os 20 [testes de integração do transporte](../../backend/tests/test_transport_integration.py).
- [x] **P0 · Integrar e testar o contrato entre Planejador e interface.** O formulário usa `POST /api/agents/planner/planejar` em JSON com `imagem_cartaz_base64` quando há anexo. Os [testes web](../../web/tests/financial-planner.test.mjs) cobrem R$ 50, R$ 35 e preço cortado nos formatos de resposta JSON e multipart e verificam que só propostas aprovadas entram em **Meu mês**.
- [ ] **P0 · Revisar com Isabela o fluxo validado no navegador.** O roteiro e as evidências já estão disponíveis para a revisão conjunta. [Relatório de aceite](relatorio_aceite_navegador.md)
- [x] **P1 · Preparar as evidências financeiras do fluxo escolhido.** As 12 execuções registram as perguntas, os cartazes, os campos extraídos, as fontes, o transporte e as respostas da API real. De Asa Sul para o Plano Piloto, a ida foi estimada em 24 minutos e a passagem de ida e volta em R$ 12 para uma pessoa em 28/11. [Registro das execuções](evidencias/aceite-2026-11-27-revalidacao/execucoes.json)

## Integração com Interface, Transporte e Planejador

- [x] Geolocalização implementada no Perfil, no Planejador e no chat. A validação no navegador fica no roteiro abaixo.
- [x] O backend identifica o transporte como estimativa e já existe renderização genérica de custos estimados na interface.
- [x] Conectar o seletor e a remoção ao formulário **Planejar com custos**. A seleção atual é enviada em `session.plan(body, { cartaz })`. Trocar ou remover o cartaz invalida a consulta anterior, e o envio após a remoção omite a imagem.
- [x] Permitir origem vazia enquanto houver cartaz. Ao remover a imagem, a origem volta a ser obrigatória.
- [x] Contar apenas propostas com status `aprovado` no total de opções aprovadas.
- [x] Conferir no navegador o saldo após o ingresso, o pedido de origem, a mensagem para arquivo inválido, a indicação do transporte estimado e os avisos e fontes de preço e horário.

## Roteiro de aceite no navegador

Meta do [planejamento](planejamento.md) para 27/11 às 18h, horário de Brasília. Aceite técnico concluído no Chrome com as respostas da API real registradas. [Relatório de aceite](relatorio_aceite_navegador.md) · [Registro das execuções](evidencias/aceite-2026-11-27-revalidacao/execucoes.json)

- [x] Cartaz completo, uma pessoa, R$ 50 e saída após as 18h → sessão das 19h, total estimado de R$ 42 e sobra de R$ 8. O cenário usou os dados do cartaz após confirmação explícita.
- [x] Mesmo cenário com R$ 35 → sessão das 19h, faltam R$ 7 e a opção fica indisponível para inclusão em **Meu mês**.
- [x] Preço cortado e indisponível no catálogo → o cartaz oficial pediu o valor ou uma imagem legível e deixou o total em aberto.
- [x] Sem origem → apresentou saldo parcial de R$ 20 após o ingresso e pediu o ponto de partida. A geolocalização emulada preencheu **Plano Piloto**.
- [x] Evento ausente ou divergente → sem registro no catálogo, mostra a avaliação preliminar e pede uma escolha explícita. Com divergência, mostra os dados das duas fontes e bloqueia a inclusão em **Meu mês** até uma nova consulta com dados conciliados.
- [x] Consulta só com texto e consulta após remover o cartaz → ambas seguiram pela rota padrão com envio JSON sem a imagem.
