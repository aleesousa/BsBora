# Evidência — Issue #99 (Semana 7)

**Data de conferência:** 2026-12-08

O Planejador passa a repassar ao Transporte as coordenadas do evento conciliado com o catálogo. Antes, a rota ia até a Região Administrativa inteira ("Plano Piloto") e não até o local do evento.

## 1. O que mudou

| Fluxo | Onde | Mudança |
| --- | --- | --- |
| Cartaz enviado como arquivo (`/planejar-com-cartaz`) | [`planejamento_cartaz.py`](../../backend/agents/planner/planejamento_cartaz.py) `candidato_do_cartaz` | O candidato leva `latitude/longitude` do evento conciliado. |
| Cartaz enviado em JSON (`/planejar`) | [`orchestrator.py`](../../backend/agents/planner/orchestrator.py) `_planejar_cartaz` | Mesma regra. |
| Planejamento por texto (`/planejar`) | [`events.py`](../../backend/agents/events.py) `EventsAgent.discover` | Os candidatos de passeios, eventos e cinemas levam as coordenadas do catálogo. |
| Log `planner_agente` do Transporte | [`agents.py`](../../backend/agents/planner/agents.py) | Novo campo `destino_por_coordenadas` (`true`/`false`), sem endereço nem coordenadas. |

Regra do cartaz: as coordenadas só vêm do catálogo quando a conciliação **não** pediu para confirmar o local. Se o local do cartaz diverge do catálogo, ou se o evento não está no catálogo, o Transporte continua procurando o destino pelo texto, como antes.

`destino_por_coordenadas` só é `true` quando o adaptador real do Transporte recebe as coordenadas. Com o Transporte simulado ou substituído em teste, ele é `false`.

Ressalva: o Transporte ([`transport.py`](../../backend/agents/transport.py) `buscar_rota_api`) ignora coordenadas fora do DF e volta a geocodificar o texto. O catálogo já valida as coordenadas na carga (#102, #103).

## 2. Testes

| Teste | O que confere |
| --- | --- |
| `test_planner_cartaz.py::test_evento_conciliado_repassa_as_coordenadas_do_catalogo_ao_transporte` | O evento conciliado chega ao Transporte com as coordenadas do teatro. |
| `test_planner_cartaz.py::test_local_divergente_nao_usa_as_coordenadas_do_catalogo` | Com o local divergente, o candidato fica sem coordenadas. |
| `test_planner_cartaz.py::test_evento_ausente_do_catalogo_procura_o_destino_pelo_texto` | Com o evento fora do catálogo, o destino vem do texto, como antes. |
| `test_planner_multimodal.py::test_planejador_multimodal_cartaz_conciliado_leva_coordenadas_ao_transporte` | O mesmo para o cartaz enviado em JSON. |
| `test_events_agent.py::test_events_agent_repassa_coordenadas_do_catalogo_ao_candidato` | As coordenadas sobrevivem ao `EventsAgent.discover`. |
| `test_transport_integration.py::test_log_do_transporte_diz_se_usou_coordenadas_sem_endereco` (2 casos) | Com coordenadas, o OSRM recebe o ponto do evento e o destino não passa pelo Nominatim. O log traz `destino_por_coordenadas`, sem endereço nem coordenadas. |

Sem a correção, 5 desses 8 testes falham. Os outros 3 cobrem os casos em que nada deve mudar.

Ajustes da revisão do PR #123:

| Teste | O que confere |
| --- | --- |
| `test_planner_multimodal.py::test_planejador_multimodal_coordenadas_bastam_sem_ra_nem_local_no_cartaz` | No cartaz em JSON, as coordenadas do evento conciliado bastam como destino, mesmo sem RA no catálogo e sem local no cartaz. Antes, o Planejador pulava o transporte e pedia um endereço. |
| `test_transport_integration.py::test_log_do_transporte_simulado_nao_indica_coordenadas` | Com o Transporte simulado (`PLANNER_MOCK_AGENTS=transporte`), o log traz `destino_por_coordenadas: false`, porque o mock calcula pela RA. |

Os dois falham sem os ajustes.

Suítes na branch `feat/coordenadas-planejador-transporte`, depois dos ajustes da revisão (`2c39c30`):
- Backend: no CI, todos passam. Localmente, 1104 passam e 1 falha.
  - A falha local é `test_stores_agent.py::test_endpoint_api_stores_check`, que não tem relação com a #99.
  - O teste não isola o Supabase: lê as credenciais do `backend/.env` e, com os locais OSM reais, encontra "Padaria em Samambaia Norte" no catálogo. Sem as credenciais (`SUPABASE_URL=` vazio), ele passa, como no CI.
- Web: 107 passam.

## 3. Cenários 02 e 05 da Semana 6, refeitos

Mesmo pedido da [evidência da #70](../semana-6/evidencias/api-planejador/README.md):
- Pedido: origem Taguatinga, 1 pessoa, R$ 80, "Só posso sair depois das 18h e tenho R$ 80", ônibus.
- Ambiente: API local na porta 8000 com `CATALOG_SOURCE=supabase` e `AUTO_INDEX_ENABLED=false`. Agentes reais.

**Por que o cartaz mudou de data.** Os cartazes originais são de 05/12/2026. Hoje o catálogo traz o Teatro Sesc Garagem de 08/12 a 28/12, então com a data original a conciliação voltava `ausente`. Por isso foram usadas cópias com a data trocada para **12/12/2026**, também um sábado. O resto da imagem é idêntico. As cópias estão em [`evidencias/issue-99/cartazes/`](evidencias/issue-99/cartazes/).

| Cenário | Revisão | Conciliação | Destino | Distância | Tempo | Transporte | Total | `request_id` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 02 antes (Semana 6) | `b283744` | `confirmado` | RA "Plano Piloto" | 14,7 km | 18 min | R$ 12,00 | R$ 32,00 | `f29950c8…` |
| **02 depois** | esta branch | `confirmado` | **coordenadas do teatro** | **17,38 km** | **19 min** | R$ 12,00 | R$ 32,00 (sobram R$ 48) | [`91b40cf9…`](evidencias/issue-99/02_cartaz_aprovado.json) |
| 05 antes (Semana 6) | `b283744` | `preco_desconhecido` | texto lido pelo OCR | — | — | falhou | em aberto | `635e71c7…` |
| **05 depois** | esta branch | `preco_desconhecido` | texto lido pelo OCR | — | — | falhou | em aberto | [`90e33368…`](evidencias/issue-99/05_preco_cortado.json) |

Leitura:
- **02:** a rota agora termina no teatro (913 Sul), e não num ponto genérico do Plano Piloto. Isso acrescentou 2,7 km e 1 min. O custo não muda porque a tarifa de ônibus é fixa. Para carro ou Uber, a distância entra no preço. A medição do efeito no custo é da #100.
- **05:** o resultado é o esperado. O OCR leu o nome e o local com erros ("Temporadadeteatroestand-Up"), então o evento não foi conciliado e não há coordenadas para repassar. O catálogo tem o Teatro dos Bancários com coordenadas, e a falha está na leitura e conciliação do cartaz, não no repasse. Fica registrado como limitação para o relatório.

Recorte do log do cenário 02 ([completo](evidencias/issue-99/logs/02_cartaz_aprovado.jsonl)):

```json
{"event": "planner_agente", "agente": "eventos", "tarefa": "conciliacao", "situacao": "ok", "resultado": "confirmado", "catalogo": "completo", "request_id": "91b40cf9c8da497183bd6d42a8964f06"}
{"event": "planner_agente", "agente": "transporte", "fonte": "real", "situacao": "ok", "duracao_ms": 5612.59, "destino_por_coordenadas": true, "request_id": "91b40cf9c8da497183bd6d42a8964f06"}
{"event": "planner_fase", "situacao": "ok", "duracao_ms": 11492.48, "status_code": 200, "llm": "deterministico", "request_id": "91b40cf9c8da497183bd6d42a8964f06"}
```

No cenário 05 o mesmo registro traz `"destino_por_coordenadas": false` e `"erro_tipo": "RuntimeError"`.

**Privacidade:** os recortes de log foram conferidos contra a origem, o nome do local, o endereço e as coordenadas. Nenhum deles aparece.

## 4. Critérios de aceite

- [x] No cartaz do Teatro Sesc Garagem, o Transporte recebe as coordenadas do teatro (cenário 02 e teste do cartaz).
- [x] Um evento conciliado não depende do texto lido pelo OCR para achar o destino (o destino vai direto ao OSRM, sem passar pelo Nominatim).
- [x] Os logs indicam se a rota usou coordenadas, sem endereço (`destino_por_coordenadas`).
