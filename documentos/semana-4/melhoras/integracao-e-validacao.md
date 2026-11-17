# Integração, configuração e validação da entrega

[← Plano de quinta-feira](README.md)

**Responsáveis:** equipe, com integração coordenada pelo Planejador. **Execução:** quinta-feira, 19/11/2026, até 18h.

## Tarefas de integração

- [ ] **I-01 — P1 — Conferir os ambientes e documentar a configuração.** No computador avaliado, as dependências e as três opções principais do Planejador já foram configuradas. Conferir os demais ambientes, manter um modelo acessível em `backend/.env.example` e alinhar o exemplo específico do Planejador. Confirmar modelo de conversa e embeddings instalados, acesso às fontes habilitadas e ausência de mocks no fluxo apresentado como real. Medir o timeout com o modelo carregado e ainda não carregado; o padrão do gateway é 10s, enquanto operações de embedding podem ter orçamento maior. Não versionar `.env` nem credenciais.

- [ ] **I-02 — P1 — Conectar o site às duas fases.** O frontend usa `/api/chat`; as novas rotas têm contratos diferentes. Implementar o fluxo de sugestões, seleção e detalhamento, mantendo `session_id`, opções, avisos, custos e estados incompletos. Não basta trocar a URL do endpoint. Tratar espera, falha, nova tentativa e cancelamento sem gravar resposta antiga em uma conversa alterada. **Aceite:** pelo navegador, o usuário planeja, escolhe uma opção validada e vê seu roteiro; uma opção incompleta ou reprovada não é confirmada como viável.

- [ ] **I-03 — P1 — Definir a operação das sessões.** Hoje as sessões têm TTL e ficam em memória; reinício e múltiplos workers podem impedir o detalhamento. Para a demonstração de quinta-feira, registrar e verificar explicitamente a execução com um worker e a necessidade de replanejar após reinício/expiração. Se a entrega exigir vários workers ou persistência entre reinícios, implementar armazenamento compartilhado antes de habilitá-los. **Aceite:** o modo de execução é compatível com o armazenamento escolhido e a interface trata sessão expirada. Não apresentar suporte a múltiplos workers enquanto ele não existir.

- [ ] **I-04 — P1 — Corrigir a ferramenta auxiliar de Lojas e seus testes.** Duas falhas da suíte dependem de `dados/busca/vetores.json`, um artefato local ignorado pelo Git, que tinha dez documentos e não continha a Torre de TV na avaliação. Separar fixtures de teste do catálogo operacional e usar uma fonte de catálogo compatível com o backend. Tratar catálogo indisponível como indisponibilidade, sem concluir falsamente que o local não existe. **Aceite:** testes de Lojas passam em checkout limpo sem arquivo privado gerado; dados operacionais não dependem de um índice local antigo. Lojas é ferramenta auxiliar, não um quinto agente principal.

- [ ] **I-05 — P2 — Atualizar contratos, arquitetura e instruções.** Consolidar nomes de ambientes, preços aplicáveis, gastos desconhecidos, trechos, estados de falha, consulta de clima por destino e suporte a Sympla. Corrigir instruções que ainda dizem que as rotas não estão registradas, que clima é uma decisão em aberto ou que a integração com o chat está concluída quando o frontend ainda não usa o Planejador. Revisar links quebrados e a capitalização de `Readme.md` para execução em sistemas sensíveis a maiúsculas. **Aceite:** exemplos reproduzem a implementação e os documentos deixam claro o que está implementado, limitado ou bloqueado.

- [ ] **I-06 — P1 — Executar regressões e uma demonstração real.** Adicionar os casos dos documentos por agente, rodar a suíte completa e validar as duas fases pela API e pelo site. Primeiro usar respostas controladas para falhas, timeout e dados incompletos; depois validar serviços reais com volume limitado. Manter simulações explicitamente identificadas. **Aceite:** todos os cenários da matriz abaixo têm resultado e evidência, sem ocultar falhas com `skip` ou enfraquecer as asserções.

- [ ] **I-07 — P2 — Preparar evidências até 18h.** Registrar commit, configuração sem segredos, comandos, resultados, entradas, decisões dos agentes, custos e revisão de proposta. Atualizar o checklist deste diretório e os documentos da Semana 4. Fazer a demonstração final com os valores realmente retornados; não copiar números históricos como resultados atuais.

## Configuração a verificar na quinta-feira

Na raiz do projeto:

```sh
.venv/bin/python -m pip install -r backend/requirements-dev.txt
.venv/bin/python -m pip check
```

Adicionar ou conferir estas opções no `backend/.env`, preservando as credenciais existentes:

```dotenv
PLANNER_AGENTS_MODE=real
PLANNER_MOCK_AGENTS=
PLANNER_LLM_MODE=ollama
```

As opções `PLANNER_AGENT_TIMEOUT_SECONDS`, `PLANNER_TRANSPORT_CONCURRENCY` e `PLANNER_MAX_CANDIDATES` têm padrões de 10s, 1 e 6, respectivamente. O valor de concorrência 1, sozinho, não corrige o limite de requisições nem o cancelamento; executar `T-02`/`T-03`. Definir o timeout após medir as operações e alinhar os limites internos dos clientes.

Conferir também `CATALOG_SOURCE`, fontes habilitadas do Supabase e os modelos do Ollama. A indexação automática usa uma chave privada quando habilitada; operações apenas de diagnóstico não precisam acionar escritas no banco. A tabela Sympla já existe no ambiente avaliado, mas só deve entrar na configuração do backend depois do adaptador e dos contratos de `E-08`.

## Matriz mínima de validação

| Cenário | Resultado esperado | Itens relacionados |
| --- | --- | --- |
| Opção com todos os custos conhecidos e dentro do teto | Aprovação e roteiro coerente com os dados | F-01 a F-03, O-01 |
| Opção acima do orçamento e alternativa mais barata disponível | Nova busca, novo transporte, nova avaliação e alternativa aprovada | O-02, E-07, F-04 |
| Nenhuma alternativa viável | Encerramento limitado com motivo, sem preencher três opções inválidas | O-01, O-02 |
| Alimentação ou transporte necessário sem valor conhecido | `dados_insuficientes`, sem gratuidade implícita | F-02, O-05 |
| LLM escolhe código válido, mas financeiramente reprovado | Rejeitar a escolha para confirmação | O-01, F-03 |
| Pedido de cinema sem categoria explícita | Sessão relevante com data/hora preservadas | O-03, E-01, E-07 |
| Sessão noturna ou passeio fechado pela manhã | Roteiro respeita início, funcionamento e deslocamento | O-04 |
| Restrição de rampa e cadastro “não possui rampa” | Candidato não satisfaz a restrição | E-04 |
| Crianças sem confirmação de adequação no cadastro | Candidato não é confirmado como adequado | E-04, E-06 |
| Chuva no destino, diferente da origem | Previsão do destino e plano B viável avaliado | C-03, O-06 |
| Open-Meteo indisponível ou sem indicadores | Aviso, recomendação neutra e continuidade da consulta | C-01, C-02 |
| Geocodificação ou rota indisponível | Estado de falha/estimativa explícita; custo desconhecido preservado | T-03, T-07, F-02 |
| Chamadas simultâneas e timeout de Transporte | Limites efetivos, sem excesso de threads ou requisições | T-02, T-03 |
| Domingo, feriado e dia útil | Aplicação da regra tarifária confirmada para cada data | T-06 |
| Fontes isoladas e combinadas, incluindo Sympla | Resultados únicos, publicados e com proveniência | E-02, E-08 |
| Ollama indisponível | Contingência identificada e sem fatos inventados | O-05 |
| Sessão expirada ou servidor reiniciado | Solicitação clara de novo planejamento | O-08, I-03 |
| Lojas em checkout limpo | Testes independentes do arquivo local de vetores | I-04 |

## Comandos de validação

```sh
# Especialistas e Planejador existentes; incluir também os novos arquivos de testes.
.venv/bin/python -m pytest backend/tests/test_planner_agent.py backend/tests/test_events_agent.py backend/tests/test_financial_agent.py -q

# Obrigatório antes da entrega; inclui Lojas e os novos testes de Transporte.
.venv/bin/python -m pytest backend/tests -q
```

Executar ainda os testes do frontend conforme as instruções do projeto depois de `I-02`. Para o teste real de planejamento, não é necessário ativar a indexação automática nem executar o scraper; controlar separadamente as ações que modificam dados.

## Registro de conclusão por item

Ao concluir uma tarefa, marcar seu checkbox e registrar no PR ou na evidência: **ID do item, responsável, commit, comando/cenário executado, resultado e limitações**. Atualizar as contagens de testes após a execução, sem tratar a linha de base de 70 testes como garantia de cobertura completa.
