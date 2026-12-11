# Contrato e Exemplos de Saída — Leitura de Cartazes (OCR)

[← Semana 5](README.md) · [Planejamento](planejamento.md)

**Responsável pela frente:** Eduarda (Duda) — Ciência de Dados  
**Modelo Pydantic no código:** `PosterExtraction` em [`backend/agents/contracts.py`](../../backend/agents/contracts.py)

Este documento define o contrato compartilhado da **Frente 1 (Leitura de cartazes)** para que as frentes de **Eventos e catálogo**, **Interface e Transporte**, **Financeiro** e **API e Planejador** possam trabalhar em paralelo.

---

## 1. Imagens de Teste Oficiais

As duas imagens de referência da demonstração ficam em [`documentos/semana-5/cartazes/`](cartazes/):

1. **[`cartaz_completo.png`](cartazes/cartaz_completo.png)**: Cartaz completo e legível com o evento *Festival de Teatro e Cinema de Brasília*, no *Cine Brasília (Plano Piloto)*, em `28/11/2026`, com **sessões às `16h` e `19h`** e **ingresso a `R$ 30,00`**.
2. **[`cartaz_preco_cortado.png`](cartazes/cartaz_preco_cortado.png)**: Versão do mesmo cartaz com a faixa inferior do preço (`R$ 30,00`) cortada, mantendo visíveis o nome, a data, o local e as sessões (`16h` e `19h`).

---

## 2. Campos Retornados pelo Leitor (`PosterExtraction`)

| Campo | Tipo | Quando legível | Quando cortado / ilegível |
| --- | --- | --- | --- |
| `status` | `"completa"` \| `"incompleta"` \| `"ilegivel"` \| `"arquivo_invalido"` | `"completa"` (todos os 5 campos essenciais lidos: `nome_evento`, `data_evento`, `local_nome`, `horarios_sessoes` e `preco_ingresso`) | `"incompleta"` (falta qualquer campo essencial, **inclusive a data**), `"ilegivel"` ou `"arquivo_invalido"` (arquivo vazio, corrompido, acima de 10 MB ou acima de 8.000 px por lado / 25 megapixels) |
| `nome_evento` | `str \| null` | `"Festival de Teatro e Cinema de Brasília"` | `null` (listado em `campos_ausentes`) |
| `data_evento` | `YYYY-MM-DD \| null` | `"2026-11-28"` | `null` |
| `local_nome` | `str \| null` | `"Cine Brasília"` | `null` |
| `endereco` | `str \| null` | `"EQS 106/107, Asa Sul, Brasília - DF"` | `null` |
| `regiao_administrativa` | `str \| null` | `"Plano Piloto"` (normalizada pelas 35 RAs do DF) | `null` |
| `horarios_sessoes` | `list[str]` (`"HH:MM"`) | `["16:00", "19:00"]` | `[]` |
| `preco_ingresso_reais` | `Decimal \| null` | `"30.00"` | `null` (**nunca** vira `"0.00"`) |
| `preco_ingresso_centavos` | `int \| null` | `3000` | `null` (**nunca** vira `0`) |
| `gratuito` | `bool \| null` | `false` (pago) ou `true` (entrada franca) | `null` |
| `campos_legiveis` | `list[str]` | Lista dos campos extraídos com sucesso | Lista apenas dos campos que estavam visíveis |
| `campos_ausentes` | `list[str]` | `[]` | Ex.: `["preco_ingresso"]` |
| `avisos` | `list[str]` | `[]` | Mensagem explicando o campo faltante e pedindo confirmação ou nova imagem |
| `fonte` | `"cartaz_ocr"` | `"cartaz_ocr"` | `"cartaz_ocr"` |

---

## 3. Quais Dados Seguem para Cada Frente

| Frente Destino | Campos que consome de `PosterExtraction` | Regra de negócio |
| --- | --- | --- |
| **Eventos e catálogo** | `nome_evento`, `local_nome`, `data_evento`, `horarios_sessoes`, `preco_ingresso_centavos` | Cruza com o catálogo do BSBora. Se o catálogo tiver horário ou preço diferente do cartaz, devolve os dois valores com suas fontes (`cartaz_ocr` vs. `catalogo`) para confirmação. Se o preço estiver cortado no cartaz (`null`), tenta complementar pelo catálogo ou mantém pendente. |
| **Interface e Transporte** | `local_nome`, `endereco`, `regiao_administrativa`, `status`, `avisos` | Usa `endereco` / `local_nome` / `regiao_administrativa` como destino para calcular o deslocamento de ida e volta a partir da `origem` informada na pergunta. Exibe `avisos` quando a imagem for inválida ou incompleta. |
| **Financeiro** | `preco_ingresso_centavos`, `gratuito`, `fonte` | Monta o item de custo da categoria `"entradas"` com `valor_centavos = preco_ingresso_centavos` (ex.: `3000`) e `fonte = "cartaz_ocr"`. Se `preco_ingresso_centavos` for `null`, o custo entra com `valor_centavos = null` e o Financeiro retorna `status = "dados_insuficientes"` (impedindo aprovação com preço falso). |
| **API e Planejador** | Todos os campos de `PosterExtraction` | Filtra `horarios_sessoes` pela janela de disponibilidade da pergunta (ex.: *"sair depois das 18h"* seleciona `"19:00"` e descarta `"16:00"`), verifica o tempo de deslocamento do Transporte e apresenta o total (`R$ 42,00`), o saldo (`+R$ 8,00` para orçamento de `R$ 50,00` ou `-R$ 7,00` para `R$ 35,00`) ou o pedido de confirmação do preço cortado. |

---

## 4. Atalhos de Integração Prontos no Código (`PosterExtraction`)

Para facilitar o trabalho das demais frentes, o objeto `extracao = read_poster(...)` já traz métodos prontos de conversão direta:

- **Para Eventos e Catálogo (Breno):**
  - `extracao.to_dados_cartaz()` devolve o dicionário exatamente com as chaves de `DadosCartaz` (`nome_evento`, `data`, `local`, `sessoes`, `preco_ingresso`, `preco_cortado`, `texto_bruto_ocr`).
  - Também possui os *aliases* diretos: `extracao.data`, `extracao.local`, `extracao.sessoes`, `extracao.preco_ingresso` e `extracao.preco_cortado`.
- **Para API e Planejador (Isabela):**
  - `selecionar_sessoes_compativeis(extracao, mensagem_usuario=..., tempo_deslocamento_min=...)` extrai automaticamente restrições como *"só posso sair depois das 18h"* e filtra `["16:00", "19:00"]` → `["19:00"]`.
- **Para Financeiro (Alexandre):**
  - `extracao.to_financial_cost()` devolve um `FinancialCost(categoria="entradas", valor_centavos=..., incidencia="por_pessoa")` pronto para `FinancialAgent().evaluate(...)`.
- **Para Transporte (Larissa):**
  - `extracao.destino_transporte()` devolve o destino normalizado (`regiao_administrativa`, `endereco` ou `local_nome`), ou `""` quando o local estiver ausente no cartaz.

---

## 5. Exemplos JSON Prontos para Testes e Mocks

- **Cartaz completo (`16h`, `19h`, `R$ 30,00`):** [`exemplos/saida_cartaz_completo.json`](exemplos/saida_cartaz_completo.json)
- **Cartaz com preço cortado (`16h`, `19h`, preço `null`):** [`exemplos/saida_cartaz_preco_cortado.json`](exemplos/saida_cartaz_preco_cortado.json)

