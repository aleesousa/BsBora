# Evidência — Issue #72 (Semana 6)

## 1. Reprodução da instalação
- **Revisão do Git:** `b50ce3f` (`main`)
- **Endereço local:** `http://127.0.0.1:8000`
- **Comando de execução:**
  ```sh
  .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --log-level info
  ```
- **Configuração utilizada:**
  - `CATALOG_SOURCE=supabase`
  - `SUPABASE_CATALOG_TABLES=passeios,sessoes_cinema,eventos_brasilia` (alinhado com `web/dist/config.mjs`)
  - `EVENT_RANKING=hybrid`
  - Ollama ativo com `embeddinggemma:300m`

## 2. Conciliação entre cartaz e catálogo (3 casos)
Arquivo completo: [`evidencia_conciliacao_eventos.json`](evidencia_conciliacao_eventos.json)

Fontes consultadas no catálogo: `passeios` (`138` itens) e `eventos_brasilia` (`131` itens), totalizando `269` itens.

| Caso | Cartaz | Status | Evento no catálogo | Divergências |
| --- | --- | --- | --- | --- |
| Encontrado | `cartazes/cartaz_dezembro_completo.png` | `confirmado` | `Espetáculos Contemporâneos e Música no Teatro Sesc Garagem (913 Sul)` (`EVT-CUL-teatro-sesc-garagem-913-sul`) | Nenhuma |
| Ausente | `cartazes/cartaz_dezembro_ausente.png` | `ausente` | `None` | Nenhuma |
| Divergente | `cartazes/cartaz_dezembro_divergente.png` | `divergencia` | `Espetáculos Contemporâneos e Música no Teatro Sesc Garagem (913 Sul)` (`EVT-CUL-teatro-sesc-garagem-913-sul`) | `preco`: cartaz `R$ 80.00` vs catálogo `R$ 20.00` |

## 3. Roteiro no navegador
- Consulta textual no chat (`Quais sessões de cinema estão disponíveis em Brasília?`): retornou `Cine Brasília`, `Cinemark Pier 21` (fonte `Ingresso.com`) e `Cine Drive-In de Brasília` em `9,11 s`.
- Planejamento com cartaz (`cartaz_dezembro_completo.png`): confirmou `Espetáculos Contemporâneos e Música no Teatro Sesc Garagem (913 Sul)` (`R$ 20,00`/pessoa + `R$ 24,00` transporte).
- Falha recuperável (`cartaz_dezembro_preco_cortado.png`): detectou preço ilegível/cortado e solicitou confirmação ou imagem mais nítida (`4,18 s`).
- Gravação de tela da jornada: reunir na pasta da equipe no canal `4_Second Challenge` do Teams.
