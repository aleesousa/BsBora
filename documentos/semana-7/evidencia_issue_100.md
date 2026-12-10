# Evidência — Issue #100 (Semana 7): Efeito das Coordenadas no Custo e no Tempo de Deslocamento

Medição executada em **10/12/2026** sobre a `main` atualizada (SHA `b23ff49`, contendo os PRs `#123` e `#125`), comparando o cálculo de transporte **Antes** (usando apenas o texto da Região Administrativa, como na Semana 6 / `#70`) versus **Depois** (usando `coord_destino=(latitude, longitude)` reais do local).

---

## 1. Cobertura de Coordenadas no Catálogo Real (Supabase)

| Tabela (`publicado = true`) | Registros publicados | Com coordenadas válidas no DF | Dependem apenas de texto | % por coordenadas |
| --- | ---: | ---: | ---: | ---: |
| `passeios` | `138` | `137` | `1` | **99,28%** |
| `eventos_brasilia` | `237` | `235` | `2` | **99,16%** |
| **Total (`passeios` + `eventos_brasilia`)** | **`375`** | **`372`** | **`3`** | **99,20%** |

> **Nota sobre `sessoes_cinema`:** a tabela `sessoes_cinema` no Supabase armazena `cinema_nome` e `cinema_endereco` (sem colunas `latitude`/`longitude`), e o adaptador `backend/cinema.py` resolve as coordenadas dos cinemas do DF em memória ao carregar as sessões.

### 1.1. Registros que ainda dependem do texto da RA (`3 / 375` — `0,80%`)

Todos os demais **`372` registros (`99,20%`)** possuem coordenadas válidas no DF (incluindo os `11` casos medidos na tabela da Seção 2). Os únicos `3` registros sem coordenadas (`latitude = null, longitude = null`) são:

| Tabela | Código / ID | Nome | RA | Motivo |
| --- | --- | --- | --- | --- |
| `passeios` | `PSS-020` | `Eixão do Lazer` | `Plano Piloto` | Atração linear ao longo da via |
| `eventos_brasilia` | `GEEK-cln-13-feirao-de-boardgames` | `13º Feirão de Boardgames` | `Plano Piloto` | Coletado do Calendário Nerd apenas com `BRASÍLIA/DF` |
| `eventos_brasilia` | `GEEK-cln-candango-geek-natal-fantastico` | `Candango Geek - Natal Fantástico` | `Plano Piloto` | Coletado do Calendário Nerd apenas com `BRASÍLIA/DF` |

---

## 2. Comparação Antes (Texto da RA) vs. Depois (Coordenadas Reais)

Parâmetros fixos em todas as medições:
- **Origem:** `Taguatinga`
- **Data:** `2026-12-12` (sábado)
- **Participantes:** `2`
- **Meios medidos:** `carro` (combustível ida e volta) e `uber` (ida e volta) — *no ônibus em Brasília a tarifa é fixa por pessoa, mas o tempo de trajeto continua variando conforme a distância real*.

| Código | Local | RA | Dist. Antes → Depois (km) | Δ Dist. | Tempo Antes → Depois (min) | Δ Tempo | Δ Custo Carro (ida/volta) | Δ Custo Uber (ida/volta) |
| --- | --- | --- | :---: | ---: | :---: | ---: | ---: | ---: |
| `PSS-001` | Torre de TV de Brasília | Plano Piloto | `14,70 → 21,38` | `+6,68 km` | `18 → 24` | `+6 min` | **`+R$ 8,68`** | **`+R$ 28,00`** |
| `PSS-002` | Catedral Metropolitana de Brasília | Plano Piloto | `14,70 → 21,90` | `+7,20 km` | `18 → 25` | `+7 min` | **`+R$ 9,36`** | **`+R$ 30,00`** |
| `PSS-007` | Parque da Cidade Sarah Kubitschek | Plano Piloto | `14,70 → 19,47` | `+4,77 km` | `18 → 23` | `+5 min` | **`+R$ 6,20`** | **`+R$ 20,00`** |
| `PSS-008` | Jardim Botânico de Brasília | Jardim Botânico | `38,12 → 34,62` | `-3,50 km` | `45 → 43` | `-2 min` | **`-R$ 4,55`** | **`-R$ 14,00`** |
| `PSS-011` | Museu Nacional da República | Plano Piloto | `14,70 → 21,64` | `+6,94 km` | `18 → 25` | `+7 min` | **`+R$ 9,02`** | **`+R$ 28,00`** |
| `PSS-016` | Cine Brasília | Plano Piloto | `14,70 → 19,51` | `+4,81 km` | `18 → 22` | `+4 min` | **`+R$ 6,25`** | **`+R$ 20,00`** |
| `CUL-teatro-sesc-garagem-913-sul` | Teatro Sesc Garagem (913 Sul) *(demo)* | Plano Piloto | `14,70 → 17,38` | `+2,68 km` | `18 → 19` | `+1 min` | **`+R$ 3,48`** | **`+R$ 12,00`** |
| `CCB-educativo-ccbb-infantil` | Rolê Cultural Educativo CCBB | Plano Piloto | `14,70 → 24,82` | `+10,12 km` | `18 → 29` | `+11 min` | **`+R$ 13,16`** | **`+R$ 42,00`** |
| `CCB-vik-muniz-a-olho-nu` | Exposição Vik Muniz — A Olho Nu (CCBB) | Plano Piloto | `14,70 → 24,82` | `+10,12 km` | `18 → 29` | `+11 min` | **`+R$ 13,16`** | **`+R$ 42,00`** |
| `BAR-refugio-cozinha-bar-samambaia` | Refúgio Cozinha e Bar | Samambaia | `8,91 → 8,77` | `-0,14 km` | `12 → 12` | `0 min` | **`-R$ 0,18`** | **`R$ 0,00`** |
| `esportes_trilha_jardim_botanico` | Caminhada Ecológica Jardim Botânico | Jardim Botânico | `38,12 → 33,45` | `-4,67 km` | `45 → 40` | `-5 min` | **`-R$ 6,08`** | **`-R$ 18,00`** |

---

## 3. Principais Conclusões

1. **Eliminação do viés do centroide da RA:** antes da mudança, todos os destinos no Plano Piloto recebiam exatamente a mesma distância genérica (`14,70 km`, `18 min` saindo de Taguatinga). Com as coordenadas reais, o sistema passou a diferenciar locais próximos à entrada do Plano (Teatro Sesc Garagem: `17,38 km`) de destinos mais distantes como o CCBB Brasília (`24,82 km`).
2. **Impacto financeiro real:** no caso do **CCBB Brasília**, o modelo antigo subestimava o deslocamento em **`10,12 km` por trecho**, gerando uma diferença de **`+R$ 13,16` no carro** e **`+R$ 42,00` no Uber** (ida e volta). Já no **Jardim Botânico**, o centroide da RA superestimava a rota em até `4,67 km` (`-R$ 18,00` no Uber).
3. **Alta cobertura prática:** **`99,20%` (`372/375`)** dos registros publicados em `passeios` e `eventos_brasilia` já chegam ao Agente de Transporte com coordenadas válidas no DF; apenas **`0,80%` (`3/375`)** ainda recorrem ao fallback por texto da RA.

## 4. Artefato Bruto

- [`evidencias/issue-100/medicao_coordenadas_transporte.json`](evidencias/issue-100/medicao_coordenadas_transporte.json)

