# Frente API e Planejador

[Semana 5](README.md) · [Plano de implementação](planejamento.md)

Esta frente recebe a pergunta e a imagem do cartaz na API, aciona a leitura, combina os campos lidos com a disponibilidade escrita na pergunta e com o retorno dos agentes (Transporte e Financeiro), e verifica a seleção da sessão das 19h e a consulta apenas com texto.

Branch: `feat/planejador-cartaz`.

## Situação

| Passo | Entrega | Situação |
| --- | --- | --- |
| 1 | Rota que recebe pergunta e imagem | Pronto |
| 2 | Disponibilidade e orçamento lidos da pergunta | Pronto |
| 3 | Seleção da sessão e combinação com Transporte e Financeiro | Pronto |
| 4 | Testes dos critérios de aceite | Pronto (com transporte de demonstração) |
| 5 | Integração com OCR real e Eventos; teste no navegador; evidências | Pronto (27/11) |

No passo 5, a rota JSON `/planejar`, usada pelo formulário, recebeu o OCR real, a conciliação com o catálogo e o aceite no Chrome em 27/11. A frente de Interface, o Financeiro e Eventos fizeram essa parte. [Relatório de aceite](relatorio_aceite_navegador.md) · [Evidências](evidencias/aceite-2026-11-27-revalidacao/)

Ainda em 27/11, a rota multipart `/planejar-com-cartaz` passou a usar o mesmo OCR e a mesma conciliação:

- `backend/main.py` registra `ler_cartaz_ocr` em `app.state.leitor_cartaz`. A leitura roda fora do event loop.
- `preco_do_cartaz` segue a mesma precedência da rota JSON. O catálogo confirma ou completa o preço e, sem registro, vale o preço do cartaz.
- As duas rotas carregam o catálogo pela mesma função, `Planner._catalogo_conciliacao`.
- A conciliação fica na sessão, então `/detalhar` recusa um plano com divergência (409), como na rota JSON.

## Rota do formulário Planejar com custos

O formulário envia `POST /api/agents/planner/planejar` com `Content-Type: application/json`. Com anexo, o corpo inclui `imagem_cartaz_base64`. O RapidOCR lê a imagem e a resposta traz `extracao_cartaz` e `conciliacao_cartaz` para informar o que foi lido e comparado com o catálogo.

O planejamento com cartaz usa o menor valor entre o orçamento do formulário e o da pergunta. Quando a pergunta informa a hora de saída, a sessão deve permitir chegada estimada pelo menos 10 minutos antes do início. Sem origem, o formulário permite consultar o saldo após o ingresso e pede o ponto de partida. Só uma opção aprovada pelo Financeiro e revalidada em `/detalhar` pode entrar em **Meu mês**.

## Rota multipart de demonstração

`POST /api/agents/planner/planejar-com-cartaz`, em `multipart/form-data`:

- `pedido`: o mesmo JSON de `/planejar`, como texto.
- `cartaz`: imagem opcional (PNG, JPEG ou WebP, até 5 MB).

Sem cartaz, a resposta é a mesma de `/planejar`. Com cartaz, o RapidOCR lê a imagem e o Planejador:

1. lê na pergunta o horário de saída ("só posso sair depois das 18h") e o orçamento ("tenho R$ 50"). Vale o menor valor entre o saldo enviado pela tela e o valor escrito na pergunta;
2. usa a data do cartaz quando legível; se divergir da data do pedido, gera pendência;
3. confere o cartaz no catálogo (`conciliar_evento_cartaz`, da frente de Eventos). Com o evento encontrado, o catálogo confirma ou completa preço e horários. Quando o evento está ausente do catálogo, o plano usa o cartaz e um aviso diz que a avaliação é preliminar. Cada divergência vira pendência com os dois valores;
4. usa o preço conciliado. Se o preço continuar cortado ou ambíguo, gera pendência e o total não é apresentado;
5. chama Transporte para custo e tempo de ida. Sem origem, Transporte não é chamado e a resposta pede a origem;
6. escolhe a primeira sessão em que a chegada fica pelo menos 10 minutos antes do início;
7. chama Financeiro e monta o campo `analise_cartaz`: sessão escolhida, motivo de cada sessão, ingresso, transporte, total, saldo (negativo = falta), origem de cada dado (`cartaz`, `catalogo`, `pedido`, `estimativa` ou `indisponivel`), pendências e uma frase de resumo. A resposta traz também `conciliacao_cartaz`.

Nenhum texto do cartaz é enviado a uma LLM: o fluxo com cartaz é determinístico.

Erros do arquivo: 415 (formato), 413 (tamanho) e 422 (vazio, ilegível no OCR ou pedido inválido), com a mensagem em `detail`.

O servidor só do Planejador (`backend/agents/planner/server.py`) e os testes não registram o OCR e usam `ler_cartaz_simulado`. Nesse caso, a resposta avisa que a leitura é simulada.

## Arquivos principais

| Arquivo | Conteúdo |
| --- | --- |
| `backend/agents/planner/leitura_cartaz.py` | Contrato `LeituraCartaz`, validação da imagem, adaptador do OCR (`ler_cartaz_ocr`), leitura simulada e modelo `AnaliseCartaz` |
| `backend/agents/planner/planejamento_cartaz.py` | Combinação do cartaz com o catálogo, a pergunta, Transporte e Financeiro; seleção da sessão |
| `backend/main.py` | Registro do OCR real em `app.state.leitor_cartaz` |
| `backend/agents/planner/agents.py` | `extrair_disponibilidade`, `orcamento_da_mensagem`, `orcamento_efetivo` |
| `backend/agents/planner/router.py` | Rota `/planejar-com-cartaz` |
| `backend/agents/planner/schemas.py` | `PedidoComCartaz` (origem opcional) e campos `cartaz` e `analise_cartaz` da resposta |
| `web/dist/financial-planner.mjs` | `session.plan(corpo, { cartaz })` envia JSON com os bytes Base64 em `imagem_cartaz_base64` |
| `backend/tests/test_planner_cartaz.py` | Testes da rota e dos critérios de aceite |

## Como testar

Rode os comandos na raiz do repositório.

Mac e Linux:

```sh
.venv/bin/pip install -r backend/requirements.txt
.venv/bin/python -m pytest backend/tests/test_planner_cartaz.py -q
.venv/bin/python -m pytest backend/tests -q
node --test web/tests/*.test.mjs
```

Windows (PowerShell). `PYTHONUTF8=1` evita o `UnicodeDecodeError` na leitura de arquivos:

```powershell
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
$env:PYTHONUTF8='1'; .venv\Scripts\python.exe -m pytest backend\tests\test_planner_cartaz.py -q
$env:PYTHONUTF8='1'; .venv\Scripts\python.exe -m pytest backend\tests -q
node --test (Get-ChildItem web\tests\*.test.mjs).FullName
```

Os critérios de aceite são verificados com um transporte de demonstração fixo (ônibus, ida e volta de R$ 12, 40 minutos de ida). Há duas versões de cada critério: uma com a leitura simulada e outra com o RapidOCR lendo `cartazes/cartaz_completo.png` e `cartazes/cartaz_preco_cortado.png`. Na versão com OCR, a data impressa no cartaz (28/11/2026) é trocada pela data do pedido, para o teste não depender do dia em que roda.

| Pergunta | Resultado |
| --- | --- |
| "Só posso sair depois das 18h e tenho R$ 50…" (nas duas ordens de frase) | Sessão das 19h, total R$ 42, sobram R$ 8 |
| A mesma com R$ 35 | Sessão das 19h, faltam R$ 7 |
| Cartaz com preço cortado | Pede o valor ou uma imagem mais legível antes do total |

A conciliação é testada com um catálogo de teste:

| Situação no catálogo | Resultado |
| --- | --- |
| Evento ausente | Usa o cartaz, avisa que a avaliação é preliminar e o `/detalhar` funciona |
| Evento encontrado e preço cortado no cartaz | O catálogo completa o preço (R$ 30), total de R$ 42 e o `/detalhar` funciona |
| Preço divergente (cartaz R$ 30, catálogo R$ 20) | Pendência com os dois valores e `/detalhar` recusado com 409 |

Em 24/11, as duas falhas de `backend/tests/test_luma_meetup_scraper.py` já existiam antes desta frente.

## Próximos passos

- [x] Trocar a leitura simulada pela leitura real. `ler_cartaz_ocr` foi registrada em `app.state.leitor_cartaz` (27/11).
- [x] Encaixar a conciliação com o catálogo em `preco_do_cartaz`, nos casos de evento encontrado, ausente e divergente (27/11).
- [x] Testar no navegador com R$ 50, R$ 35 e uma consulta só com texto. Feito na rota JSON do formulário em 27/11. [Relatório de aceite](relatorio_aceite_navegador.md)
- [x] Registrar as execuções e reunir as evidências. [Registro das 12 execuções](evidencias/aceite-2026-11-27-revalidacao/execucoes.json)
- [ ] Fazer a revisão conjunta do fluxo validado no navegador, que está pendente no [checklist](checklist_entrega.md).
- [x] Registrar uma evidência da rota multipart com o OCR real, porque o código mudou depois do aceite. O [plano de fechamento](plano_fechamento_2026-11-30.md) pede essa evidência. [Evidência de 27/11 no commit `c6d3699`](evidencias/multipart-2026-11-27/)

## Dependências das outras frentes

| Frente | O que esta frente precisava | Situação |
| --- | --- | --- |
| Leitura de cartazes | Função que devolva `LeituraCartaz`, com campo ilegível como `null` e status `desconhecido` | Atendido. `read_poster` devolve `PosterExtraction` e `leitura_do_ocr` converte para `LeituraCartaz`. |
| Eventos e catálogo | Retorno com situação (encontrado, ausente, divergente), preço, sessões e fonte do catálogo | Atendido por `conciliar_evento_cartaz` (`ResultadoConciliacao`) |
| Interface (Larissa) | Campo de imagem com remoção; exibir `resumo`, `pendencias`, `sessoes_avaliadas` e transporte como estimativa | Atendido. O formulário usa a rota JSON. [Checklist](checklist_entrega.md) |
| Transporte (Larissa) | Ônibus com R$ 12 de ida e volta; `tempo_estimado_min` só da ida | Atendido. A cobrança duplicada foi corrigida em `1b62594`. |

## Observações

- O extrator de valores do chat (`_preco_maximo` em `backend/intent.py`) recebe o texto normalizado, sem `$` nem vírgula. Por isso lê "sair 18h" como R$ 18 e "R$ 35,50" como R$ 35. Conferido em 27/11. O Planejador usa um extrator próprio e não é afetado. O do chat não foi alterado.
- No detalhamento de um plano com cartaz, o plano B de chuva pode sugerir um local com horário de manhã para um evento à noite. Não foi reavaliado em 27/11.
