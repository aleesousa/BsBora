# Validação das melhorias do Financeiro — 19/11/2026

[← Tarefas financeiras](financeiro.md)

Escopo: Financeiro determinístico, montagem de propostas e integração com as duas
fases da API do Planejador e apresentação no site. Os testes usam entradas controladas e serviços
simulados, sem chamadas reais a Supabase, Ollama, mapas ou previsão do tempo.
O fluxo no Chrome usa a API local com mocks e identifica a simulação na tela;
não se trata de uma demonstração com provedores externos reais.

Commit de base da primeira etapa: `312532489abd3f5b6775af29c8ba04076e87482d`.
Este registro reúne os resultados da implementação e da preparação do PR.

## Implementação

| Item | Entrega e evidência |
| --- | --- |
| F-01 | Tarifa aplicável exige confirmação do perfil; na ausência, usa máximo cadastrado. Faixa R$ 10–100 com teto de R$ 20 não é aprovada. Mínimo isolado e gratuidade não confirmada permanecem pendentes. |
| F-02 | Alimentação e extras estruturados; detecção auxiliar de gastos no pedido; refeições diferentes conferidas separadamente. Transporte legado já é custo de grupo. Trechos explícitos ou total de ida e volta são contados uma única vez. |
| F-03 | A LLM só recebe aprovados e não consegue escolher código reprovado. Zero, uma ou duas opções viáveis não são completadas com inválidas. Revisão limitada mantém teto e participantes e consulta novo transporte. |
| F-04 | Execução/código/tentativa/versão por proposta. Custos e transporte são recalculados antes do roteiro. Mudança que retire aprovação produz HTTP 409; alternativa de chuva recebe transporte e avaliação próprios. |
| F-05 | Itens, incidências, fontes, natureza dos valores e pendências preservados no JSON e exibidos em `#financeiro`. Subtotal conhecido não vira total definitivo. Contrato HTTP anterior continua aceito; exemplos completos e incompletos documentados. |

A aritmética de `financial.py` foi preservada: centavos inteiros, incidência
individual/coletiva, prioridade de dados insuficientes e nenhuma coerção monetária.
Os novos metadados de custo são opcionais e seguem na discriminação por herança
do contrato, sem modificar o cálculo.

## Comandos e resultados

Antes das alterações:

```sh
.venv/bin/python -m pytest backend/tests -q
```

Resultado inicial: **529 aprovados, 2 falhas**, ambas em Lojas.

Depois da primeira etapa (F-01 a F-05):

```sh
.venv/bin/python -m pytest backend/tests -q
/Users/aluno2/.nvm/versions/node/v24.21.0/bin/node --test web/tests/*.test.mjs
git diff --check
```

- Backend: **581 aprovados, 2 falhas** (mesmas falhas iniciais).
- Frontend: **86 aprovados**, nenhuma falha ou teste ignorado.
- Diferenças: nenhuma inconsistência de whitespace.
- Novos casos de teste: **52 no backend**, incluindo parametrizações, e **13 no frontend**.
- Aviso de dependência: depreciação de `httpx` no TestClient da versão instalada
  de Starlette/FastAPI, sem falha adicional. Nenhuma dependência foi instalada ou alterada.

As duas falhas prévias continuam sendo:

```text
backend/tests/test_stores_agent.py::test_consultar_local_no_catalogo
backend/tests/test_stores_agent.py::test_endpoint_api_stores_check
```

Elas esperam a Torre de TV no índice local de Lojas e recebem `no_catalogo: false`.
São o problema registrado em I-04; não foram ocultadas, ignoradas nem tiveram
asserções enfraquecidas nesta frente. O teste antigo do Planejador que esperava
sugestões sem transporte foi atualizado para exigir zero sugestões confirmáveis,
preservando as avaliações incompletas e os avisos de falha.

Para executar somente as regressões financeiras e do Planejador:

```sh
.venv/bin/python -m pytest backend/tests/test_financial_agent.py backend/tests/test_planner_agent.py backend/tests/test_planner_financial.py -q
```

## Verificação no navegador

Chrome sem interface, perfil temporário, API local em `127.0.0.1:8026`, catálogo
demo e `PLANNER_AGENTS_MODE=mock` / `PLANNER_LLM_MODE=fake`. A configuração demo
foi servida somente pelo servidor de teste, sem alterar a configuração pública
do projeto nem o `.env`. Servidor e navegador de teste foram encerrados ao final.

| Cenário | Resultado observado |
| --- | --- |
| Pedido com almoço e custo ausente | Zero opções selecionáveis, subtotal conhecido e pendência de valor de almoço |
| Mesmo pedido com `Alimentação total: R$ 20,00 por pessoa` | Três opções aprovadas, incidências, valores e estimativas discriminados |
| Seleção de aprovado | Chamada da fase 2 com sessão preservada; roteiro com quatro etapas e custos reavaliados |
| Desktop | 1440 × 1000, composição em três colunas, simulação identificada |
| Celular | 390 × 844, largura do documento 390 px, sem rolagem horizontal |
| Teclado | Tab do pedido para origem, foco visível com contorno de 3 px |
| Temas claro/escuro | Contraste medido dos textos secundários: 5,40:1 / 9,75:1 |
| JavaScript | Nenhuma exceção da aplicação no fluxo verificado |

As regressões unitárias do frontend também cobrem erro 404/409, opções rejeitadas,
custos contraditórios, precisão de centavos, plano B reprovado e respostas antigas
após editar/cancelar, inclusive quando o transporte ignora o cancelamento.

Prévias: [desktop](../../../web/previews/financeiro-desktop.png) e
[celular](../../../web/previews/financeiro-celular.png).

## Limites e dependências abertas

- **Site / I-02:** a área `#financeiro` consome as duas fases e conclui a apresentação
  financeira de F-05. O chat geral continua usando `/api/chat`; a agenda mensal
  mantém seu fluxo próprio, sem inclusão automática desse roteiro. Não foi
  declarada conclusão de todo o trabalho de interface da equipe nem validação com
  provedores externos reais.
- **Eventos:** o contrato aceita tarifa específica confirmada. Enquanto não houver
  adaptação para o perfil, usa-se o máximo cadastrado; descontos não são inferidos.
  O limite conservador depende da qualidade e atualidade do cadastro.
- **Transporte:** o adaptador real usa trechos explícitos e centavos do novo
  contrato. Carro, moto e aplicativo têm total de ida e volta contado uma vez;
  ônibus tem duas tarifas do grupo, com volta estimada igual à ida e aviso sobre
  tempo rodoviário preservado. Reavaliações acrescentam consultas de transporte.
- **Roteiros:** aprovação financeira não certifica funcionamento, horários,
  acessibilidade nem previsão do destino. As correções O-04/O-06, E-04 e C-03
  continuam nas frentes correspondentes. O plano B entregue aqui é validado
  financeiramente; seus horários precisam ser conferidos antes da substituição.
- **Texto livre:** a detecção de refeições/extras é auxiliar e usa um vocabulário
  limitado. Todos os gastos devem ser declarados em `gastos_adicionais` quando
  conhecidos; a interpretação de linguagem natural não comprova completude.
- **Operação:** sessões continuam em memória, com TTL e um processo/worker.
  Não houve alteração de credenciais ou do arquivo privado `backend/.env`.

## Compatibilidade após atualização de Transporte

Revisão contra `6d5ba87b9b67437f8959ab1cb99a417cd82990d4`, em 19/11/2026.
Foram reproduzidos `TypeError` ao passar booleano em vez de data e `KeyError`
no campo antigo `custo_total_brl`. A adaptação passou a enviar data ISO e ler
`custo_total_centavos` / `distancia_ida_km`, preservando centavos inteiros.

Carro, moto e aplicativo entram como `ida_e_volta`, uma única vez. Ônibus
mantém duas tarifas de um trecho para o grupo, com as limitações nas observações.
Um total de carro de 1300 centavos permanece 1300 no Financeiro, inclusive quando
o orçamento é exatamente igual. Múltiplos veículos e passageiros não são
multiplicados novamente pelo consumidor.

Foram adicionadas **20 regressões** em `backend/tests/test_transport_integration.py`,
incluindo as duas fases com módulos reais de Transporte e Financeiro e somente
mapas simulados, domingo, feriado da lista atual, dia útil, custos inválidos,
custo desconhecido e falha do provedor. `transport.py` foi preservado; a correção
foi feita no adaptador e no contrato de observações dos trechos.

Comandos executados:

```sh
.venv/bin/python -m pytest backend/tests -q
/Users/aluno2/.nvm/versions/node/v24.21.0/bin/node --test --test-reporter=dot web/tests/*.test.mjs
git diff --check
```

Resultado desta verificação: **607 aprovados no backend e as mesmas duas falhas
prévias de Lojas**, **86 aprovados no frontend**, sem erro de whitespace. A árvore
também recebeu alterações paralelas em `backend/assistant.py`, seus testes e
`COMO_RODAR.md`; elas foram preservadas e estão incluídas na execução observada
da suíte. Este total não é atribuído apenas aos 20 testes desta correção.

Os limites de timeout, cancelamento das threads, cache e calendário completo de
feriados continuam na frente de Transporte. Não houve consulta real a mapas.

## Verificação do conteúdo selecionado para o PR

Foi exportada uma cópia temporária da árvore selecionada no índice Git, baseada
em `6d5ba87`, contendo os 31 arquivos desta frente. As alterações paralelas em
`COMO_RODAR.md`, `backend/assistant.py` e `backend/tests/test_assistant.py` ficaram
fora do pacote. A cópia não contém `.env` nem artefatos privados ignorados pelo Git.

Executando os mesmos comandos de backend/frontend nessa cópia, o resultado foi
**603 testes aprovados no backend e 86 no frontend, sem falhas ou testes
ignorados**. As duas falhas de Lojas observadas na pasta de trabalho não se
reproduziram nessa condição. O aviso de depreciação do TestClient permanece.
`git diff --cached --check` também passou. Os resultados anteriores acima
descrevem a pasta de trabalho e suas configurações locais, não o pacote isolado.
