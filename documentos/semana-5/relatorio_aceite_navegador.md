# Aceite no navegador · Semana 5

**27/11/2026, horário de Brasília · Aceite técnico concluído na cópia local.**

Os seis critérios do checklist passaram no Chrome. A revalidação das 16h42 a 16h44 reuniu 12 cenários e registrou as perguntas, os cartazes, os campos extraídos, as fontes, as respostas HTTP e o estado de **Meu mês**. [Execuções com a API real](evidencias/aceite-2026-11-27-revalidacao/execucoes.json)

O Chrome 158 enviou o formulário **Planejar com custos** à FastAPI local em modo real, pela rota JSON `POST /api/agents/planner/planejar`. Os cartazes passaram pelo RapidOCR e pelo catálogo unificado configurado com passeios e cinema do Supabase e eventos do snapshot local. O transporte consultou Nominatim e OSRM e avaliou a tarifa de ônibus. O valor de ida e volta para uma pessoa em 28/11 foi de R$ 12. O tempo de ida é uma estimativa baseada em rotas de carro, com destino aproximado por região administrativa quando disponível.

Os cenários usaram 28/11/2026, uma pessoa e teto de R$ 100 na tela. Nos pedidos com cartaz, o orçamento na pergunta foi de R$ 50 ou R$ 35. A origem principal foi Asa Sul. Cada cenário começou com **Meu mês** vazio, em uma sessão de navegador isolada do perfil pessoal. O preenchimento por geolocalização foi exercitado com coordenadas emuladas do Plano Piloto.

## Resultados da rodada inicial na `main` (`9cc8dc4`)

| Cenário | Resultado no navegador |
| --- | --- |
| Cartaz completo · R$ 50 | O OCR leu Cine Brasília, sessões de 16h e 19h e ingresso de R$ 30. A API selecionou 19h, calculou R$ 42 e saldo de R$ 8 e estimou chegada às 18h33 saindo às 18h. A conciliação associou o festival fictício ao Teatro Oi Brasília. O trajeto de 33 minutos foi calculado de Asa Sul para Paranoá. O detalhamento programou saída às 18h17, chegada às 18h50 e incluiu o evento incorreto em Meu mês. |
| Cartaz completo · R$ 35 | A API aplicou os R$ 35 da pergunta, selecionou 19h e informou que faltavam R$ 7 dos R$ 42. O navegador mostrou zero aprovações, sem ação de escolha, e Meu mês permaneceu vazio. A associação incorreta se repetiu. |
| Cartaz oficial com preço cortado | O RapidOCR deixou o preço em branco e pediu uma imagem mais legível ou o valor. A conciliação associou o cartaz ao mesmo registro e usou o R$ 0 do catálogo. A API aprovou um total de R$ 12 e a interface adicionou a opção a Meu mês, apesar do aviso de preço incompleto. |
| Origem vazia e geolocalização | O resultado exibiu saldo parcial de R$ 20 após o ingresso de R$ 30 e pediu a origem, com transporte e total pendentes. O botão de localização preencheu **Plano Piloto**. |
| Evento ausente · cartaz de controle | A API retornou `ausente` e apresentou preço e horário com origem no cartaz. A interface adicionou a única opção aprovada a Meu mês. O aviso de avaliação preliminar ficou disponível em **Avisos deste planejamento**, recolhido após o detalhamento. |
| Evento ausente · preço cortado | O segundo cartaz de controle retornou `preco_desconhecido`. O navegador pediu o valor ou uma imagem legível, com total em aberto e sem opção de inclusão. |
| Saída mais tarde · controle da margem | A sessão de 19h foi recusada com saída às 18h30 e estimativa de chegada às 18h54. A chegada ficaria a seis minutos do início, abaixo dos dez minutos exigidos. |
| Consulta só com texto e após remover o cartaz | Ambas usaram a rota padrão em JSON, sem o campo de imagem, e retornaram três opções com HTTP 200. A remoção ocultou a prévia e tornou a origem obrigatória. O fluxo de texto usou Ollama e a seleção de candidatos de Eventos recorreu à regra fixa, conforme o aviso da API. |
| Arquivo inválido | A API marcou a extração como `arquivo_invalido`. O navegador pediu um PNG, JPG ou WebP válido, sem opções de passeio. |
| Evento cadastrado · cartaz de controle | O evento do London Music Bar foi confirmado com ingresso de R$ 20 e sessão às 19h. A interface indicou o catálogo como fonte de preço e horário. |
| Divergência de preço e horário · cartaz de controle | O cartaz do London Music Bar indicava R$ 30 e 20h. O catálogo registrava R$ 20 e 19h. A interface exibiu os dois pares de dados e o aviso de confirmação. Mesmo com a pendência, salvou a sessão das 19h e o total de R$ 42 em Meu mês. |

## Bloqueios da rodada inicial

- O conciliador identificou **Festival de Teatro e Cinema de Brasília**, no **Cine Brasília**, como **Teatro Oi Brasília** pelo registro `EVT-OSM-node-2524257445`. A semelhança de título foi de 0,50, acima do limiar de 0,45, mesmo com locais incompatíveis. A associação trocou o destino usado no cálculo da chegada e recuperou R$ 0 para a versão sem preço. [Regra de associação](../../backend/events_reconciler.py) · [Registro do catálogo usado pela API](https://www.openstreetmap.org/node/2524257445)
- A resposta trazia `precisa_confirmacao: true`. A aprovação financeira disparou `/detalhar` com sucesso e adicionou a opção a **Meu mês** sem confirmação explícita. No controle do London Music Bar, a tela ainda classificou o ingresso de R$ 30 como confirmado e exibiu a divergência de preço no mesmo roteiro.

A suíte web passou com **95 testes**. A rodada de conciliação, Planejador multimodal, cartaz e transporte teve **92 aprovados e 2 falhas**. Tanto `test_planejador_multimodal_todos_10_cartazes_duda` quanto a variante de preço cortado em `test_api_planner_plan_com_cartaz` reproduzem a sugestão indevida para `cartaz_preco_cortado.png`. [Testes do Planejador multimodal](../../backend/tests/test_planner_multimodal.py)

## Evidências da rodada inicial

O JSON registra os 12 cenários, as perguntas, as imagens ou os respectivos caminhos, as respostas HTTP completas, o texto exibido e o estado da agenda. Os cartazes de controle estão na mesma pasta. [Execuções do navegador em JSON](evidencias/aceite-2026-11-27/execucoes.json)

- [Evento incorreto em Meu mês](evidencias/aceite-2026-11-27/01_cartaz_r50_meu_mes.png)
- [Preço cortado com total calculado](evidencias/aceite-2026-11-27/03_preco_cortado.png)
- [Chegada às 18h54 recusada](evidencias/aceite-2026-11-27/07_chegada_tardia.png)
- [Roteiro gerado com preço e horário divergentes](evidencias/aceite-2026-11-27/12_evento_divergente.png)

## Revalidação após a correção

A conciliação passou a exigir confirmação do local para títulos aproximados. Uma palavra em comum no título já não identifica um evento. Preço e horário ausentes só são recuperados quando o local corresponde e a data do cartaz é compatível com o catálogo, se informada. Correspondências por título ainda exibem diferenças de data, local, preço e horário.

| Cenário | Resultado com FastAPI, RapidOCR e transporte reais |
| --- | --- |
| Cartaz completo · R$ 50 | O festival do Cine Brasília foi identificado pelo nome lido no cartaz e ficou como ausente do catálogo. O Planejador estimou 24 minutos de Asa Sul para o Plano Piloto e selecionou a sessão das 19h. O total foi R$ 42 e sobraram R$ 8. Após o clique em **Usar dados do cartaz e adicionar a Meu mês**, o roteiro indicou saída às 18h26 e chegada às 18h50. |
| Cartaz completo · R$ 35 | A mesma sessão custou R$ 42, faltaram R$ 7 e Meu mês ficou vazio. |
| Preço cortado | A conciliação retornou `preco_desconhecido`. O total ficou em aberto, com pedido do valor ou de uma imagem mais legível. |
| Sem origem | O navegador mostrou saldo parcial de R$ 20 e pediu a origem. A geolocalização emulada preencheu **Plano Piloto**. |
| Evento ausente · controle | O navegador abriu o aviso de avaliação preliminar, atribuiu o preço e o horário ao cartaz e exibiu a ação explícita de inclusão. **Meu mês** permaneceu vazio. |
| Evento ausente · preço cortado | O cartaz de controle também retornou `preco_desconhecido` e pediu o valor ou uma imagem legível. |
| Saída às 18h30 | A sessão das 19h foi recusada com chegada estimada às 18h54. |
| Consulta só com texto | O formulário enviou JSON sem imagem pela rota padrão. A API retornou HTTP 200 e três opções com Ollama. |
| Consulta após remover o cartaz | O formulário ocultou a prévia, voltou a exigir origem e enviou JSON sem imagem pela mesma rota. A API retornou HTTP 200 e três opções com Ollama. |
| Arquivo inválido | O OCR retornou `arquivo_invalido` e a interface orientou o envio de um PNG, JPG ou WebP válido. |
| Evento confirmado · controle | A API confirmou R$ 20 e 19h para o London Music Bar. |
| Evento divergente · controle | A interface mostrou R$ 30 e 20h do cartaz e R$ 20 e 19h do catálogo, exibiu o ingresso como estimativa e impediu o agendamento. A chamada direta a `/detalhar` retornou HTTP 409. |

Nas duas consultas de texto, o agente de Eventos recorreu à seleção por regra fixa após rejeitar a seleção produzida pelo modelo. O Planejador completou o fluxo com Ollama.

Passaram os 97 testes web e os 98 testes de backend de conciliação, Planejador multimodal, cartaz e integração do transporte.

- [R$ 50 antes da confirmação](evidencias/aceite-2026-11-27-revalidacao/01_cartaz_r50.png) e [evento em Meu mês após o clique](evidencias/aceite-2026-11-27-revalidacao/01_cartaz_r50_meu_mes.png)
- [R$ 35 com orçamento insuficiente](evidencias/aceite-2026-11-27-revalidacao/02_cartaz_r35.png)
- [Preço cortado com total em aberto](evidencias/aceite-2026-11-27-revalidacao/03_preco_cortado.png)
- [Saldo parcial sem origem](evidencias/aceite-2026-11-27-revalidacao/04_origem_vazia.png)
- [Evento ausente com aviso preliminar](evidencias/aceite-2026-11-27-revalidacao/05_evento_ausente.png)
- [Preço e horário divergentes](evidencias/aceite-2026-11-27-revalidacao/12_evento_divergente.png)

## Suíte completa do backend

Em 27/11, o Pytest executou todos os testes em Windows com Python 3.12 e seis processos paralelos. A comparação usou a revisão `d2afa9f` do PR #61 e sua base `27a73f8` na `main`. [PR #61](https://github.com/aleesousa/BsBora/pull/61)

| Revisão | Total | Aprovados | Falhas |
| --- | ---: | ---: | ---: |
| `main` (`27a73f8`) | 975 | 966 | 9 |
| PR #61 (`d2afa9f`) | 979 | 972 | 7 |

Os quatro novos casos de conciliação passaram. Os dois testes de preço cortado que falhavam na `main` também passaram no PR. Os 20 testes de integração do transporte passaram nas duas revisões.

- **Seis falhas de exportação CSV.** No Windows, a gravação atômica acrescenta um segundo `\r` às quebras de linha que o `csv.DictWriter` já produziu. Isso gera linhas vazias nas exportações de Bilheteria Digital, ecoturismo, esportes, gastronomia, infantil e turismo cívico. As seis falhas foram reproduzidas na base do PR. [Gravação atômica compartilhada](../../dados/scraper/_common.py)
- **Uma falha do Cine Drive-in.** O teste exige pelo menos um título contendo «100 Dias», «Farofeiros» ou «Gatola». A consulta feita durante a revisão devolveu sessões de «Enfeitiçadas» e «Jogos Vorazes». A mesma asserção falhou nas duas revisões. [Teste de sessões complementares](../../backend/tests/test_cinema.py)

## Reprodução

Com o catálogo Supabase e o Ollama configurados, inicie a FastAPI pela raiz do repositório. [Configuração do projeto no Windows](../../COMO_RODAR_WINDOWS.md)

```powershell
$env:PLANNER_AGENTS_MODE = 'real'
$env:PLANNER_LLM_MODE = 'ollama'
$env:PLANNER_MOCK_AGENTS = ' '
$env:PLANNER_AGENT_TIMEOUT_SECONDS = '30'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8767
```

Abra `http://127.0.0.1:8767/#financeiro` em um perfil de teste. As perguntas, as origens e os anexos aparecem em cada cenário do JSON. Para repetir os cenários depois de 28/11/2026, atualize a data dos cartazes e do formulário. Para comparar com o mesmo resultado, preserve a tarifa de ida e volta de R$ 12 e uma origem que permita chegar até 18h50. Os controles de confirmação e divergência dependem dos dados de preço, data e horário no snapshot de eventos. [Entradas e respostas dos cenários](evidencias/aceite-2026-11-27-revalidacao/execucoes.json)
