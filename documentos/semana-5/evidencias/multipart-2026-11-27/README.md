# Rota multipart com OCR real · 27/11/2026

[Frente API e Planejador](../../api-planejador.md) · [Plano de fechamento](../../plano_fechamento_2026-11-30.md)

O código da rota `POST /api/agents/planner/planejar-com-cartaz` mudou depois do aceite no navegador. Esta evidência registra a revalidação da rota, como pede o plano de fechamento.

- **Commit verificado:** `c6d3699` (branch `feat/planejador-cartaz-ocr-real`).
- **Ambiente:** API principal (`backend/main.py`) no Windows, com o `.env` local. O cartaz foi lido pelo RapidOCR, o catálogo configurado foi consultado e o Transporte real foi usado (Nominatim e OSRM).
- **Pedido:** origem Asa Sul, data 28/11/2026, uma pessoa, ônibus, teto de R$ 100 na tela. O orçamento vale o da pergunta.

| Cartaz | Pergunta | Resultado |
| --- | --- | --- |
| [cartaz_completo.png](../../cartazes/cartaz_completo.png) | "Só posso sair depois das 18h e tenho R$ 50…" | Sessão das 19h, ida de 24 min, ingresso R$ 30 + transporte R$ 12 = R$ 42, sobram R$ 8. Status `aprovado`. |
| [cartaz_completo.png](../../cartazes/cartaz_completo.png) | A mesma, com R$ 35 | Mesma sessão e mesmo total. Faltam R$ 7. Status `revisao_necessaria`. |
| [cartaz_preco_cortado.png](../../cartazes/cartaz_preco_cortado.png) | A mesma, com R$ 50 | Sem total. A resposta pede o valor ou uma imagem mais legível. Status `dados_insuficientes`. |

Nos três casos, `cartaz.leitura.fonte` é `ocr` e a resposta não traz o aviso de leitura simulada. O festival do cartaz não consta no catálogo: a conciliação marcou `ausente` nos dois primeiros casos e `preco_desconhecido` no terceiro. O resultado é o mesmo da rodada no navegador após a correção da associação ao catálogo.

O arquivo [execucoes.json](execucoes.json) traz, para cada execução, o cartaz, o pedido, o status HTTP e a resposta completa da API: campos lidos, conciliação, `analise_cartaz`, transporte e Financeiro.

## Testes no mesmo commit

- `backend/tests/test_planner_cartaz.py`: 52 aprovados.
- Planejador, OCR, conciliação e transporte: 134 aprovados em três rodadas seguidas.
- Suíte completa do backend: 982 aprovados. As 7 falhas são as mesmas já registradas na `main`: exportação CSV no Windows e Cine Drive-in.
- Testes web: 97 aprovados.
