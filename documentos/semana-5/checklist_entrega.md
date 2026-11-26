# Checklist de entrega da Semana 5

**Revisão de 26/11/2026.** Os PRs #44 a #54 foram integrados à `main`. A branch `feat/semana5-financeiro-validacao` foi sincronizada com o estado da `main` no merge do #54 (`a87b5b6`).

## PRs revisados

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
- [ ] Reexecutar a suíte completa do backend após a correção da tarifa de ônibus. A execução anterior teve 958 testes aprovados e 3 falhas de integração da tarifa.

## O que Alexandre pode adiantar

- [x] **P0 · Corrigir a cobrança duplicada do ônibus.** O commit `1b62594` corrige a cobrança para R$ 12 por pessoa pela ida e volta em dia útil. Passaram os 20 [testes de integração do transporte](../../backend/tests/test_transport_integration.py).
- [x] **P0 · Integrar e testar o contrato entre Planejador e interface.** O formulário usa `POST /api/agents/planner/planejar` em JSON com `imagem_cartaz_base64` quando há anexo. Os [testes web](../../web/tests/financial-planner.test.mjs) cobrem R$ 50, R$ 35 e preço cortado nos formatos de resposta JSON e multipart e verificam que só propostas aprovadas entram em **Meu mês**.
- [ ] **P0 · Validar o fluxo completo com Isabela no navegador.** Executar os cenários do roteiro de aceite com a API e o OCR reais e conferir a conciliação, o orçamento informado na pergunta e o tempo de chegada.
- [ ] **P1 · Preparar as evidências financeiras do fluxo escolhido.** Registrar, para cada execução, imagem, pergunta, campos extraídos, fontes, configuração de transporte e resposta. Reaproveitar o script e o relatório existentes. Incluir consulta só com texto, evento ausente e divergência, que têm cobertura fora dos quatro cenários do script. Escolher uma origem e uma data de demonstração em que a tarifa de ônibus se aplique e o tempo de ida permita chegar até 18h50.

## Integração com Interface, Transporte e Planejador

- [x] Geolocalização implementada no Perfil, no Planejador e no chat. A validação no navegador fica no roteiro abaixo.
- [x] O backend identifica o transporte como estimativa e já existe renderização genérica de custos estimados na interface.
- [x] Conectar o seletor e a remoção ao formulário **Planejar com custos**. A seleção atual é enviada em `session.plan(body, { cartaz })`. Trocar ou remover o cartaz invalida a consulta anterior, e o envio após a remoção omite a imagem.
- [x] Permitir origem vazia enquanto houver cartaz. Ao remover a imagem, a origem volta a ser obrigatória.
- [x] Contar apenas propostas com status `aprovado` no total de opções aprovadas.
- [ ] Conferir no navegador o saldo após o ingresso e o pedido do ponto de partida quando a origem estiver vazia, além dos erros de arquivo inválido, avisos de leitura incompleta, fontes de preço e horário, divergências e indicação do transporte estimado.

## Roteiro de aceite no navegador

Meta do [planejamento](planejamento.md) para 27/11 às 18h, horário de Brasília. Registrar a resposta de cada execução com a API real.

- [ ] Cartaz completo, uma pessoa, R$ 50 e saída após as 18h → sessão das 19h, total estimado de R$ 42 e sobra de R$ 8.
- [ ] Mesmo cenário com R$ 35 → sessão das 19h, faltam R$ 7 e a opção fica indisponível para inclusão em **Meu mês**.
- [ ] Preço cortado e indisponível no catálogo → pede o valor ou uma imagem mais legível, com total em aberto.
- [ ] Sem origem → apresenta saldo parcial de R$ 20 após o ingresso e pede o ponto de partida. Verificar também o preenchimento por geolocalização.
- [ ] Evento ausente ou divergente → identifica o planejamento preliminar ou mostra os valores e horários com suas fontes e pede confirmação.
- [ ] Consulta só com texto e consulta após remover o cartaz → seguem o fluxo padrão com envio JSON.
