# Evidência — Issue #79 (Semana 7)

Regressão ponta a ponta e recuperação de falhas.

**Primeira rodada:** 2026-12-08 · **Rodada final:** até 2026-12-10 (pendente)

## 1. Ambiente

| Item | Valor |
| --- | --- |
| Revisão | `decdfcd`, branch `feat/coordenadas-planejador-transporte` (PR #123, issue #99), antes do merge com o `main` |
| Sistema | macOS 26.6, Python 3.14.6 |
| Comando | `env AUTO_INDEX_ENABLED=false .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port <porta> --log-level info` |
| Catálogo | `CATALOG_SOURCE=supabase`, tabelas `passeios`, `sessoes_cinema` e `eventos_brasilia` |
| Agentes | reais. O LLM é o Ollama local com `qwen2.5:3b` e embeddings `embeddinggemma:300m` |
| Dados de teste | origem Taguatinga, 1 pessoa, R$ 80, 12/12/2026 (sábado) |

Para simular cada falha foi usada uma cópia da API, sem alterar o `backend/.env`:

| Porta | Situação | Como |
| --- | --- | --- |
| 8000 | Normal | — |
| 8001 | Supabase indisponível | `SUPABASE_URL=https://127.0.0.1:9` |
| 8002 | Ollama indisponível | `OLLAMA_URL=http://127.0.0.1:9` |
| 8003 | Serviço de rotas indisponível | `HTTP_PROXY`/`HTTPS_PROXY=http://127.0.0.1:9`. Só o Transporte (Nominatim/OSRM, via `requests`) usa proxy; os clientes `httpx` usam `trust_env=False` |

**Cartazes com data futura.** Os cartazes da Semana 6 são de 05/12/2026, data que já saiu do catálogo. Foram feitas cópias com a data trocada para 12/12/2026; o resto da imagem é idêntico. Elas estão em [`evidencias/issue-79/cartazes/`](evidencias/issue-79/cartazes/).

**Como reproduzir.** Com as quatro APIs no ar, rode `.venv/bin/python documentos/semana-7/evidencias/issue-79/rodar_matriz.py`. O script grava cada resposta em [`respostas/`](evidencias/issue-79/respostas/), com pedido, status, `X-Request-ID` e tempo. O recorte de log de cada cenário, filtrado pelo `request_id`, está em [`logs/`](evidencias/issue-79/logs/).

## 2. Matriz

Siglas: R = resposta (`respostas/<id>.json`), L = log (`logs/<id>.jsonl`). Os cenários com "w" e A5, A6 e C4 foram feitos no Chrome, na API da porta 8000, com capturas em [`navegador/`](evidencias/issue-79/navegador/). O navegador já tinha um perfil de teste salvo (origem Gama, 2 pessoas, R$ 30 de orçamento mensal). Depois do teste, os dados do navegador foram restaurados.

### 2.1 Jornada principal

| Cenário | Entrada | Esperado | Obtido | HTTP · tempo | `request_id` | Evidência |
| --- | --- | --- | --- | --- | --- | --- |
| A1 Recomendação no chat com fonte | `/api/chat`: "teatro ou música para sábado à noite, com a fonte" | Sugestão do catálogo com fonte | Teatro Nacional Claudio Santoro, gratuito, com `fonte_url` (cultura.df.gov.br) e `verificado_em` | 200 · 20,1 s | `fe2acc05…` | [R](evidencias/issue-79/respostas/A1_chat_recomendacao.json) · [L](evidencias/issue-79/logs/A1_chat_recomendacao.jsonl) |
| A2 Planejamento por texto | `/planejar`: "programa cultural à noite no sábado…" | 3 opções com custo e fonte | CCBB, Caixa Cultural e Biblioteca Nacional: entrada gratuita + R$ 12 de ônibus, todas `aprovado` | 200 · 79,9 s | `fc7b63c3…` | [R](evidencias/issue-79/respostas/A2_planejar_texto.json) · [L](evidencias/issue-79/logs/A2_planejar_texto.jsonl) |
| A2b Detalhar opção do texto | `/detalhar` opção 1 de A2 | Roteiro com etapas e custos | CCBB com etapas, custos e plano B de chuva | 200 · 9,7 s | `e0390243…` | [R](evidencias/issue-79/respostas/A2b_detalhar_texto.json) · [L](evidencias/issue-79/logs/A2b_detalhar_texto.jsonl) |
| A3 Planejamento com cartaz | `cartaz_12dez_completo.png` | Evento `confirmado`; sessão das 20h; total e saldo | `confirmado`, 20h: R$ 20 + R$ 12 = R$ 32, sobram R$ 48. Rota até o teatro: 17,38 km, 19 min | 200 · 10,2 s | `d00d8179…` | [R](evidencias/issue-79/respostas/A3_planejar_cartaz.json) · [L](evidencias/issue-79/logs/A3_planejar_cartaz.jsonl) |
| A4 Detalhar opção do cartaz | `/detalhar` opção 1 de A3 | Etapas até a sessão; custos confirmados | Saída 19h31, chegada 19h50, sessão 20h. Ingresso `confirmado` | 200 · 20,7 s | `a9570633…` | [R](evidencias/issue-79/respostas/A4_detalhar_aprovado.json) · [L](evidencias/issue-79/logs/A4_detalhar_aprovado.jsonl) |
| A1w Chat no site | Interface web, mesma pergunta do A1. O perfil salvo no navegador não tem data livre futura no mês | Sugestão com fonte | **Falhou duas vezes**: "O modelo sugeriu um roteiro incompatível com o catálogo ou a agenda". Reproduzido pela API: sem `free_dates` → 502; com 12/12 livre → 200 (ver limitação 8) | 502 · 26,2 s e 12,7 s | `48439e24…`, `b999ca26…` | [captura](evidencias/issue-79/navegador/01a-chat-502-roteiro-incompativel.jpg) |
| A3w Plano com cartaz no site, saldo do mês zerado | Taguatinga, 12/12, 1 pessoa, R$ 80, cartaz completo. Perfil com R$ 30 de orçamento mensal e R$ 30 de reserva | Não incluir em Meu mês acima do saldo | Bloqueado: "O custo aprovado ultrapassa o saldo disponível em Meu mês. Confira o orçamento do mês." Meu mês continua vazio | 200 · 10,9 s (plano) | `713f850f…` | [captura](evidencias/issue-79/navegador/02a-cartaz-bloqueado-saldo-do-mes.jpg) |
| A5 Incluir em Meu mês e conferir sessão e saldo | Depois de ajustar o orçamento mensal para R$ 300 e a reserva para R$ 50 em Minhas preferências, "Buscar novamente" | A opção aprovada entra em Meu mês com sessão e saldo | Entrou sozinha, por ser a única opção aprovada: sáb. 12/12, noite, sessão 20h, R$ 32. Saída 19h31, chegada 19h50. Saldo do mês R$ 300 − R$ 32 − R$ 50 = R$ 218 | 200 · 9,9 s | `803c2886…` (plano), `e5ec5a2b…` (detalhamento) | [aprovado](evidencias/issue-79/navegador/02b-buscar-novamente-aprovado.jpg) · [custos](evidencias/issue-79/navegador/03-roteiro-custos.jpg) · [Meu mês](evidencias/issue-79/navegador/04-meu-mes-sessao-e-saldo.jpg) |
| A6 Persistência após recarregar | F5 em Meu mês | O plano continua em Meu mês | Continua: 1 passeio, R$ 32, 12/12 marcado como rolê, saldo R$ 218. Fica no `localStorage` do mesmo navegador e endereço | — | — | [captura](evidencias/issue-79/navegador/05-meu-mes-apos-recarregar.jpg) |

### 2.2 Casos de borda

| Cenário | Entrada | Esperado | Obtido | HTTP · tempo | `request_id` | Evidência |
| --- | --- | --- | --- | --- | --- | --- |
| B1 Orçamento insuficiente | Cartaz completo, R$ 25 | Mostrar quanto falta; não aprovar | Total R$ 32, saldo −R$ 7, `revisao_necessaria` | 200 · 10,4 s | `3bfc3dc6…` | [R](evidencias/issue-79/respostas/B1_orcamento_insuficiente.json) · [L](evidencias/issue-79/logs/B1_orcamento_insuficiente.jsonl) |
| B2 Horário conflitante | "Só posso sair depois das 21h"; sessão às 20h | Nenhuma sessão escolhida; nada para a agenda | 0 sugestões; "Começa antes de você poder sair (21h)" | 200 · 11,4 s | `1407707b…` | [R](evidencias/issue-79/respostas/B2_horario_conflitante.json) · [L](evidencias/issue-79/logs/B2_horario_conflitante.jsonl) |
| B3 Dia conflitante | Pedido para 13/12; cartaz de 12/12 | Pendência pedindo para confirmar a data | "O cartaz indica 12/12/2026, mas o pedido foi para 13/12/2026…" | 200 · 11,8 s | `ab58ceec…` | [R](evidencias/issue-79/respostas/B3_dia_conflitante.json) · [L](evidencias/issue-79/logs/B3_dia_conflitante.jsonl) |
| B4 Origem ausente | `origem=""` | Saldo só com o ingresso; pedir a origem | "restam R$ 60,00… Informe a origem"; transporte em aberto; `dados_insuficientes` | 200 · 5,9 s | `539ca023…` | [R](evidencias/issue-79/respostas/B4_origem_ausente.json) · [L](evidencias/issue-79/logs/B4_origem_ausente.jsonl) |
| B5 Cartaz inválido | Bytes de PDF enviados como PNG | 415 com mensagem e `request_id` | "Formato não suportado…" + `request_id` | 415 · 0,0 s | `f0c341dc…` | [R](evidencias/issue-79/respostas/B5_cartaz_invalido.json) · [L](evidencias/issue-79/logs/B5_cartaz_invalido.jsonl) |
| B6 Cartaz ilegível | PNG em branco | 422 pedindo imagem mais nítida | "Não foi possível ler nenhum texto legível…" | 422 · 0,1 s | `289d2ce2…` | [R](evidencias/issue-79/respostas/B6_cartaz_ilegivel.json) · [L](evidencias/issue-79/logs/B6_cartaz_ilegivel.jsonl) |
| B7 Divergência com o catálogo | `cartaz_12dez_divergente.png` (R$ 80 contra R$ 20) | `divergencia`, com as duas fontes | `divergencia` em `preco`: "cartaz (R$ 80.00) difere do catálogo (R$ 20.00)" | 200 · 11,0 s | `8f2c3e81…` | [R](evidencias/issue-79/respostas/B7_divergente_catalogo.json) · [L](evidencias/issue-79/logs/B7_divergente_catalogo.jsonl) |
| B7b Opção inviável fora da agenda | `/detalhar` da divergência | Detalhamento recusado | 409 "A conciliação do cartaz ainda tem pendências…" | 409 · 0,0 s | `4a4948c7…` | [R](evidencias/issue-79/respostas/B7b_detalhar_divergente.json) · [L](evidencias/issue-79/logs/B7b_detalhar_divergente.jsonl) |
| B8 Evento ausente do catálogo | `cartaz_12dez_ausente.png` | Avaliação preliminar, com aviso | `ausente`; aviso de avaliação preliminar; total R$ 57 | 200 · 12,2 s | `5e14bf9e…` | [R](evidencias/issue-79/respostas/B8_ausente_catalogo.json) · [L](evidencias/issue-79/logs/B8_ausente_catalogo.jsonl) |
| B9 Custo desconhecido em aberto | `cartaz_12dez_preco_cortado.png` | Total em aberto; pedir o valor | `preco_desconhecido`; total e saldo `null`; "Informe o valor ou envie uma imagem mais legível" | 200 · 6,8 s | `e1241868…` | [R](evidencias/issue-79/respostas/B9_preco_cortado.json) · [L](evidencias/issue-79/logs/B9_preco_cortado.jsonl) |

### 2.3 Recuperação de falhas

| Cenário | Entrada | Esperado | Obtido | HTTP · tempo | `request_id` | Evidência |
| --- | --- | --- | --- | --- | --- | --- |
| C1 Supabase indisponível, cartaz | Porta 8001, cartaz completo | Dados alternativos indicados; plano segue | `planner_catalogo` `parcial` (arquivo local depois da falha). Aviso: "Parte do catálogo não respondeu…". Resultado igual ao A3 | 200 · 5,6 s | `a62731f2…` | [R](evidencias/issue-79/respostas/C1_supabase_indisponivel_cartaz.json) · [L](evidencias/issue-79/logs/C1_supabase_indisponivel_cartaz.jsonl) |
| C1 Supabase indisponível, chat | Porta 8001, mesma pergunta do A1 | Mensagem clara e nova tentativa | 503 "Não foi possível consultar a busca do catálogo. Tente novamente mais tarde." **Sem `request_id` no corpo** | 503 · 0,1 s | só no log: `30a9b1d2…` | [R](evidencias/issue-79/respostas/C1_supabase_indisponivel_chat.json) · [L](evidencias/issue-79/logs/C1_supabase_indisponivel_chat.jsonl) |
| C1 Nova tentativa, chat | Porta 8000, mesmo pedido | Sucesso | Mesma recomendação do A1 | 200 · 6,4 s | `054d02fd…` | [R](evidencias/issue-79/respostas/C1_nova_tentativa_chat.json) · [L](evidencias/issue-79/logs/C1_nova_tentativa_chat.jsonl) |
| C2 Ollama indisponível, plano por texto | Porta 8002, mesmo pedido do A2 | Respostas fixas, com aviso | `llm` fixo; RAG `falhou`; "O Ollama não respondeu; o Planejador usou respostas fixas (modo fake)." | 200 · 13,5 s | `e421c7f0…` | [R](evidencias/issue-79/respostas/C2_ollama_indisponivel_texto.json) · [L](evidencias/issue-79/logs/C2_ollama_indisponivel_texto.jsonl) |
| C2 Ollama indisponível, chat | Porta 8002 | Mensagem clara | 503 "Não foi possível preparar a busca no modelo local. Tente novamente." **Sem `request_id` no corpo** | 503 · 0,0 s | só no log: `ad7f792a…` | [R](evidencias/issue-79/respostas/C2_ollama_indisponivel_chat.json) · [L](evidencias/issue-79/logs/C2_ollama_indisponivel_chat.jsonl) |
| C3 Rotas indisponíveis | Porta 8003, cartaz completo | Saldo só com o ingresso; pedir nova tentativa | Transporte `falhou`. "considerando só o ingresso (R$ 20,00), restam R$ 60,00… Não consegui estimar o transporte agora. Tente de novo em instantes." | 200 · 11,9 s | `388f4785…` | [R](evidencias/issue-79/respostas/C3_rotas_indisponiveis_cartaz.json) · [L](evidencias/issue-79/logs/C3_rotas_indisponiveis_cartaz.jsonl) |
| C3 Nova tentativa | Porta 8000, mesmo pedido | Sucesso | Igual ao A3: R$ 32, sobram R$ 48 | 200 · 9,9 s | `3e351d5c…` | [R](evidencias/issue-79/respostas/C3_nova_tentativa_cartaz.json) · [L](evidencias/issue-79/logs/C3_nova_tentativa_cartaz.jsonl) |
| C4 API fora do ar, no site | API da porta 8000 parada com o site aberto; plano por texto | Mensagem clara na tela | "O planejamento não respondeu. Confira sua conexão e tente novamente." e o botão "Buscar novamente". O pedido não chega à API, então não há `request_id` | sem resposta | — | [captura](evidencias/issue-79/navegador/06-api-fora-mensagem.jpg) |
| C4 "Buscar novamente" com a API de volta | O mesmo formulário, um clique no botão | O botão refaz o pedido | Refez e respondeu 200 em 7,9 s. Resultado: 0 opções, "Nenhum passeio ou evento atendeu a todos os filtros" (ver limitação 9) | 200 · 7,9 s | `8c03e9db…` | [resposta](evidencias/issue-79/navegador/07-buscar-novamente-api-de-volta.jpg) · [avisos](evidencias/issue-79/navegador/08-avisos-nenhuma-opcao.jpg) |

Cada falha e sua nova tentativa estão ligadas pelo `request_id`. O registro `planner_fase` de cada uma traz `status_code` e `duracao_ms`, e o `chat_response` traz `status_code` e `total_elapsed_ms`.

## 3. Suítes automatizadas

| Suíte | Revisão | Resultado |
| --- | --- | --- |
| Backend (`pytest backend/tests -q`) | `decdfcd` | 1094 passam, 1 falha |
| Backend, depois do merge com o `main` | `e3c9f4d` | 1102 passam, 1 falha |
| Web (`node --test tests/*.test.mjs`) | `decdfcd` | 107 passam |

Nas duas revisões a falha é a mesma: `test_stores_agent.py::test_endpoint_api_stores_check`, onde `no_catalogo` vem `True` para "Padaria em Samambaia Norte". Não é regressão de código. O teste não isola o Supabase: lê as credenciais do `backend/.env` e, com os locais OSM reais, encontra esse termo no catálogo. Sem as credenciais (`SUPABASE_URL=` vazio), ele passa, e no CI, que não tem essas credenciais, a suíte do backend fica verde.

## 4. Privacidade

Os recortes de log foram conferidos contra a origem, os nomes de local, a pergunta, as coordenadas e as chaves do Supabase. Nenhum desses dados aparece. As respostas usam só dados de teste.

## 5. Limitações com impacto e encaminhamento

| # | Limitação | Impacto | Encaminhamento |
| --- | --- | --- | --- |
| 1 | Erros do chat (503) não devolvem o `request_id` no corpo nem no cabeçalho; ele só aparece no log `chat_response` | Quem usa o site não tem como citar o erro, e a correlação depende do horário | Relatório (#82) e melhoria futura: devolver `X-Request-ID` também no `/api/chat` |
| 2 | `test_endpoint_api_stores_check` depende do Supabase real quando há `backend/.env` | A suíte do backend fica vermelha em máquinas configuradas, embora passe no CI | Isolar o teste do Supabase (frente da consulta comercial, #78) |
| 3 | O aviso de clima do planejamento por texto cita a região "Não confirmada" (A2, C2) | Mensagem confusa para quem lê | Relatório (#82) |
| 4 | A Biblioteca Nacional e o Espaço Cultural Renato Russo aparecem com uma busca do Google como fonte | Fonte fraca na recomendação | Medição de qualidade das fontes (#81) |
| 5 | O cartaz com preço cortado não é conciliado porque o OCR lê o nome errado ("Temporadadeteatroestand-Up"), então o Transporte também falha | Custo total em aberto mesmo com o evento no catálogo | Relatório (#82). Ver também a #99 |
| 6 | O planejamento por texto leva cerca de 80 s com `qwen2.5:3b` (com cartaz, cerca de 10 s) | Espera longa na demonstração | Medição de latência (#81) e ensaio da banca (#83) |
| 7 | O nome do evento lido do cartaz sai cortado ("…no Teatro Sesc (") porque o título não cabe na imagem | Só visual | Usar o nome do catálogo quando o evento é `confirmado` |
| 8 | No chat do site, quando o perfil não tem nenhuma data livre futura no mês (a única salva era 28/11), o modelo inventa uma data, a validação (`validate_itinerary` em `backend/assistant.py`) recusa e a pessoa recebe "O modelo sugeriu um roteiro incompatível…" (502). Pela API, a mesma pergunta com 12/12 livre responde 200 | A jornada principal falha no site sem explicar o motivo | **Correção proposta** na branch `fix/chat-sem-dias-livres`: sem dia livre, o chat mostra os locais consultados com fonte e pede para marcar um dia livre em Meu mês. Teste novo `test_sem_dia_livre_mostra_locais_e_pede_para_marcar_em_vez_de_502`. Com o Ollama real, a mesma pergunta passou de 502 para 200, com 3 locais e o aviso |
| 9 | O plano por texto no site (Gama, 2 pessoas, R$ 218, "à noite" no sábado) volta sem opções, com o aviso genérico "Nenhum passeio ou evento atendeu a todos os filtros" | **Causa confirmada pela API:** a noite de 12/12 já estava ocupada em Meu mês pelo teatro incluído em A5 (`periodos_ocupados: ["noite"]`). Com a noite livre, ou sem "à noite" no pedido, voltam 3 opções. O comportamento está certo, mas o aviso não diz que o turno está ocupado | Melhoria de mensagem para o relatório (#82): citar o turno ocupado no aviso |

## 6. Pendente para a rodada final (até 10/12)

- Repetir A1w no navegador depois do merge da correção da limitação 8, com o perfil sem dia livre e com um dia livre marcado.
- Repetir A3, A4, B1, B9 e C3 depois do merge da #99 e das correções da #77 e da #96, registrando a nova revisão.
