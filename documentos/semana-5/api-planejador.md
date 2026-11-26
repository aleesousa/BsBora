# Frente API e Planejador

[Semana 5](README.md) · [Plano de implementação](planejamento.md)

Esta frente recebe a pergunta e a imagem do cartaz na API, aciona a leitura, combina os campos lidos com a disponibilidade escrita na pergunta e com o retorno dos agentes (Transporte e Financeiro), e verifica a seleção da sessão das 19h e a consulta apenas com texto.

Branch: `feat/planejador-cartaz`.

## Situação

| Passo | Entrega | Situação |
| --- | --- | --- |
| 1 | Rota que recebe pergunta e imagem, com leitura simulada | Pronto |
| 2 | Disponibilidade e orçamento lidos da pergunta | Pronto |
| 3 | Seleção da sessão e combinação com Transporte e Financeiro | Pronto |
| 4 | Testes dos critérios de aceite | Pronto (com transporte de demonstração) |
| 5 | Integração com OCR real e Eventos; teste no navegador; evidências | Quinta e sexta |

## Rota do formulário Planejar com custos

O formulário envia `POST /api/agents/planner/planejar` com `Content-Type: application/json`. Com anexo, o corpo inclui `imagem_cartaz_base64`. O RapidOCR lê a imagem e a resposta traz `extracao_cartaz` e `conciliacao_cartaz` para informar o que foi lido e comparado com o catálogo.

O planejamento com cartaz usa o menor valor entre o orçamento do formulário e o da pergunta. Quando a pergunta informa a hora de saída, a sessão deve permitir chegada estimada pelo menos 10 minutos antes do início. Sem origem, o formulário permite consultar o saldo após o ingresso e pede o ponto de partida. Só uma opção aprovada pelo Financeiro e revalidada em `/detalhar` pode entrar em **Meu mês**.

## Rota multipart de demonstração

`POST /api/agents/planner/planejar-com-cartaz`, em `multipart/form-data`:

- `pedido`: o mesmo JSON de `/planejar`, como texto.
- `cartaz`: imagem opcional (PNG, JPEG ou WebP, até 5 MB).

Sem cartaz, a resposta é a mesma de `/planejar`. Com cartaz, o Planejador:

1. lê na pergunta o horário de saída ("só posso sair depois das 18h") e o orçamento ("tenho R$ 50"). Vale o menor valor entre o saldo enviado pela tela e o valor escrito na pergunta;
2. usa a data do cartaz quando legível; se divergir da data do pedido, gera pendência;
3. usa o preço do cartaz; preço cortado ou ambíguo gera pendência e o total não é apresentado;
4. chama Transporte para custo e tempo de ida. Sem origem, Transporte não é chamado e a resposta pede a origem;
5. escolhe a primeira sessão em que a chegada fica pelo menos 10 minutos antes do início;
6. chama Financeiro e monta o campo `analise_cartaz`: sessão escolhida, motivo de cada sessão, ingresso, transporte, total, saldo (negativo = falta), origem de cada dado, pendências e uma frase de resumo.

Nenhum texto do cartaz é enviado a uma LLM: o fluxo com cartaz é determinístico.

Erros do arquivo: 415 (formato), 413 (tamanho) e 422 (vazio ou pedido inválido), com a mensagem em `detail`.

## Arquivos principais

| Arquivo | Conteúdo |
| --- | --- |
| `backend/agents/planner/leitura_cartaz.py` | Contrato `LeituraCartaz`, validação da imagem, leitura simulada e modelo `AnaliseCartaz` |
| `backend/agents/planner/planejamento_cartaz.py` | Combinação do cartaz com a pergunta, Transporte e Financeiro; seleção da sessão |
| `backend/agents/planner/agents.py` | `extrair_disponibilidade`, `orcamento_da_mensagem`, `orcamento_efetivo` |
| `backend/agents/planner/router.py` | Rota `/planejar-com-cartaz` |
| `backend/agents/planner/schemas.py` | `PedidoComCartaz` (origem opcional) e campos `cartaz` e `analise_cartaz` da resposta |
| `web/dist/financial-planner.mjs` | `session.plan(corpo, { cartaz })` envia JSON com os bytes Base64 em `imagem_cartaz_base64` |
| `backend/tests/test_planner_cartaz.py` | Testes da rota e dos critérios de aceite |

## Como testar

```sh
.venv/bin/pip install -r backend/requirements.txt
.venv/bin/python -m pytest backend/tests/test_planner_cartaz.py -q
.venv/bin/python -m pytest backend/tests -q
node --test web/tests/*.test.mjs
```

Os critérios de aceite são verificados com um transporte de demonstração fixo (ônibus, ida e volta de R$ 12, 40 minutos de ida):

| Pergunta | Resultado |
| --- | --- |
| "Só posso sair depois das 18h e tenho R$ 50…" (nas duas ordens de frase) | Sessão das 19h, total R$ 42, sobram R$ 8 |
| A mesma com R$ 35 | Sessão das 19h, faltam R$ 7 |
| Cartaz com preço cortado | Pede o valor ou uma imagem mais legível antes do total |

Em 24/11, as duas falhas de `backend/tests/test_luma_meetup_scraper.py` já existiam antes desta frente.

## Próximos passos

**Quinta (26/11)**

- Trocar a leitura simulada pela função da frente de Leitura de cartazes: registrar em `app.state.leitor_cartaz` uma função `(conteudo: bytes, mime: str) -> LeituraCartaz`.
- Encaixar a conferência no catálogo da frente de Eventos em `preco_do_cartaz` (`planejamento_cartaz.py`): evento encontrado, ausente ou com divergência, mostrando os dois valores com a fonte quando divergirem.
- Testar no navegador com R$ 50, R$ 35 e uma consulta só com texto.

**Sexta (27/11)**

- Registrar, para cada execução: imagem enviada, pergunta, campos lidos, configuração do transporte e resposta.
- Reunir as evidências das outras frentes nesta pasta.

## Dependências das outras frentes

| Frente | O que esta frente precisa |
| --- | --- |
| Leitura de cartazes | Função que devolva `LeituraCartaz`, com campo ilegível como `null` e status `desconhecido` |
| Eventos e catálogo | Retorno com situação (encontrado, ausente, divergente), preço, sessões e fonte do catálogo |
| Interface (Larissa) | Campo de imagem com remoção; `validPlan` aceitar `revisao_necessaria` e `dados_insuficientes` quando houver `analise_cartaz`; exibir `resumo`, `pendencias`, `sessoes_avaliadas` e transporte como estimativa |
| Transporte (Larissa) | Origem e configuração fixas que deem R$ 12 de ida e volta (o ônibus hoje dá R$ 11); confirmar que `tempo_estimado_min` é só a ida |

## Observações

- O extrator de valores do chat (`_preco_maximo` em `backend/intent.py`) lê "sair 18h" como R$ 18 e descarta os centavos de "R$ 35,50". O Planejador usa um extrator próprio e não foi afetado; o do chat não foi alterado.
- No detalhamento de um plano com cartaz, o plano B de chuva (comportamento anterior) pode sugerir um local com horário de manhã para um evento à noite.
