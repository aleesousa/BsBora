# Evidência — Issue #78 (Semana 7)

**Data de conferência:** 2026-12-01

## 1. Regra para coordenadas ausentes ou fora da região esperada
- **Catálogo/Consolidado ([`test_scraper_semantic_validation.py`](../../backend/tests/test_scraper_semantic_validation.py)):**
  - Quando um evento não possui coordenadas verificáveis na fonte (caso de `SMP-3667944`), a ausência deve ser explícita (`latitude: None` e `longitude: None`), sem inventar coordenadas.
  - Sempre que houver coordenada preenchida (`latitude` ou `longitude` não nulas), ambas devem ser numéricas e estar estritamente dentro da caixa delimitadora do DF (`LAT_MIN..LAT_MAX`, `LON_MIN..LON_MAX`).
- **Roteamento/Transporte ([`transport.py`](../../backend/agents/transport.py)):**
  - `buscar_rota_api` exige coordenadas válidas via `obter_coordenadas(origem)` e `obter_coordenadas(destino)`. Quando a referência está ausente ou não geocodificável, o sistema interrompe o cálculo com erro explícito e **não estima rota nem tarifa sem referência suficiente**.

## 2. Correção da consulta comercial com índice local parcial
- **Correção ([`stores.py`](../../backend/agents/stores.py)):** `carregar_catalogo_passeios` passou a complementar os registros de `dados/busca/vetores.json` com os itens faltantes de `dados/catalogo/locais-fixos/catalogo_locais_fixos.csv`, garantindo que um índice parcial (ex.: 10 registros) não oculte `PSS-001` (Feira da Torre de TV).
- **Regressão ([`test_stores_agent.py`](../../backend/tests/test_stores_agent.py)):** `test_indice_parcial_complementa_com_csv_funcao_e_api` valida a busca pela função `consultar_lojas_comercio` e pelo endpoint `POST /api/agents/stores/check` (`13 passed`).

## 3. Conferência da amostra da banca no catálogo Supabase
| Tabela | Código | Item | Região | Vigência / Horário | Preço / Gratuidade | Fonte | Verificado em | Resultado |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `passeios` | `PSS-001` | Torre de TV de Brasília | Plano Piloto | Terça a domingo, 09:00 às 18:45 | `R$ 0,00` (gratuito confirmado) | `https://www.turismo.df.gov.br/torre-de-tv/` | 2026-11-03 | Aprovado |
| `passeios` | `PSS-002` | Catedral Metropolitana de Brasília | Plano Piloto | Terça a sexta e dom, 08:00–16:45; sáb, 08:00–17:00 | `R$ 0,00` (gratuito confirmado) | `https://catedral.org.br/` | 2026-11-03 | Aprovado |
| `eventos_brasilia` | `EVT-CUL-teatro-sesc-garagem-913-sul` | Espetáculos Contemporâneos e Música no Teatro Sesc Garagem (913 Sul) | Plano Piloto | 2026-12-01 a 2026-12-28 (`01/12/2026 às 20:00`) | `R$ 20,00` (`gratuito=False`) | `https://www.df.gov.br/` | 2026-12-01 | Aprovado |
| `eventos_brasilia` | `EVT-CCB-vik-muniz-a-olho-nu` | Exposição Vik Muniz — A Olho Nu | Plano Piloto | 2026-10-27 a 2027-01-31 (`27/10/2026 às 09:00`) | `R$ 0,00` (`gratuito=True`) | `https://ccbb.com.br/brasilia/programacao/vik-muniz-a-olho-nu/` | 2026-12-01 | Aprovado (gratuito) |
| `eventos_brasilia` | `EVT-SMP-3454816` | O Que Fazer Domingo em Brasília? Samba, Sinuca, Totó e Petiscos no Villa Copacabana Bar | Cruzeiro | 2026-06-06 a 2026-12-20 (`06/06/2026 às 10:00`) | `None` (`gratuito=False`, preço desconhecido) | `https://www.sympla.com.br/evento/o-que-fazer-domingo-em-brasilia-samba-sinuca-toto-e-petiscos-no-villa-copacabana-bar/3454816` | 2026-12-01 | Aprovado (preço desconhecido distinto de gratuito) |
| `sessoes_cinema` | `CIN-126ff516-e904-4c0d-be8d-b2e0c1c643b0` | Entrando Numa Grande Fria — Cine Araújo Lago Sul | Não informada | `01/12/2026 às 17:00` | `R$ 165,89` (inteira com taxa) | `https://www.ingresso.com/cinemas` | 2026-11-30 | Aprovado |

