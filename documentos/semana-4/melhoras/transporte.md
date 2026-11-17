# Melhoras do Agente de Transporte

[← Plano de quinta-feira](README.md)

**Responsável:** Larissa. **Execução:** quinta-feira, 19/11/2026.

Arquivos principais: [transport.py](../../../backend/agents/transport.py), [adaptador do Planejador](../../../backend/agents/planner/agents.py), [schemas.py](../../../backend/agents/planner/schemas.py) e [contracts.py](../../../backend/agents/contracts.py).

## Tarefas e critérios de aceite

- [ ] **T-01 — P1 — Formalizar o contrato e os valores monetários.** Hoje o agente recebe argumentos posicionais e devolve um dicionário com reais em `float`. Definir modelos de entrada e saída, centavos inteiros, incidência por grupo/pessoa, método e estado da estimativa. Validar meio, participantes, distância, duração e valores finitos não negativos. **Aceite:** Orquestrador e Financeiro recebem o mesmo significado de custo; não há dupla multiplicação de participantes, coerção de entradas inválidas ou erro disfarçado de custo zero.

- [ ] **T-02 — P1 — Tornar o limite de requisições efetivo.** Um semáforo por `AgentGateway` não controla toda a aplicação, e duas geocodificações são feitas sem intervalo. Implementar controle compartilhado no cliente de geocodificação, com intervalo mínimo entre requisições e cache das coordenadas. **Aceite:** consultas de origem e destino, inclusive de usuários simultâneos, respeitam o limite do provedor; a mesma origem não é geocodificada a cada candidato. No Nominatim público, considerar o máximo de uma requisição por segundo para a aplicação inteira, conforme a [política oficial](https://operations.osmfoundation.org/policies/nominatim/).

- [ ] **T-03 — P1 — Corrigir cancelamento e timeouts.** `asyncio.wait_for` cancela a espera, mas não para a chamada bloqueante em `to_thread`. Foi reproduzido pico de três threads de Transporte com concorrência configurada em um. Preferir cliente assíncrono compartilhado; alinhar timeout por etapa e timeout total. **Aceite:** requisições expiradas não continuam ultrapassando o limite de concorrência, a fila não é confundida com execução e falhas externas não deixam trabalho ilimitado em segundo plano.

- [ ] **T-04 — P1 — Usar o destino correto e identificar aproximações.** Hoje a região administrativa substitui o endereço mesmo quando o passeio tem endereço cadastrado. Priorizar coordenadas confirmadas ou geocodificação do endereço completo, com queda controlada para a região quando necessário. **Aceite:** passeios em pontos distintos da mesma região podem ter rotas distintas; se o centro aproximado da região for usado, isso aparece no resultado e no roteiro. Não registrar endereço residencial completo desnecessariamente nos logs.

- [ ] **T-05 — P0 — Explicitar ida, volta e modalidade.** O agente calcula apenas a ida e o Planejador duplica o custo para a volta; a estimativa usa perfil `driving` inclusive para ônibus. Definir os dois trechos e identificar o que é cálculo de rota e o que é estimativa. **Aceite:** ida e volta são contabilizadas uma única vez, e uma volta estimada igual à ida é identificada. Tempo rodoviário de automóvel não é apresentado como tempo confirmado de ônibus; se não houver fonte de transporte coletivo, devolver estimativa identificada ou tempo desconhecido, sem prometer integração inexistente.

- [ ] **T-06 — P0 — Considerar feriados nas regras de tarifa.** O adaptador só verifica domingo, embora a interface mencione domingo ou feriado. Usar calendário aplicável à data/local e uma fonte de regras tarifárias identificada; não deixar à LLM a decisão de gratuidade. **Aceite:** domingo, dia útil e feriado têm testes distintos; uma data sem confirmação da regra não recebe gratuidade inventada. Manter origem, data da regra e eventuais limitações documentadas.

- [ ] **T-07 — P1 — Tratar respostas HTTP e falhas dos provedores.** Verificar status antes de interpretar JSON, usar HTTPS no endpoint de rotas e tratar 429, 5xx, resposta vazia, JSON inválido e ausência de rota. Configurar repetições limitadas quando cabíveis, respeitando o controle de requisições e o tempo total. **Aceite:** uma falha gera estado estruturado de indisponibilidade, sem traceback na resposta e sem custo fabricado; os endpoints e limites operacionais estão documentados.

## Dependências e ordem interna

1. Alinhar `T-01` e os trechos de `T-05` com Financeiro e Planejador às 8h.
2. Implementar o cliente compartilhado e os limites de `T-02`/`T-03`/`T-07` antes dos testes reais em volume.
3. Integrar os destinos de Eventos em `T-04`, e então as regras de tarifa de `T-06`.
4. Entregar os custos por trecho para `F-02` e os tempos/margens para `O-04`.

## Configuração já realizada

`requests==2.34.2` foi instalado no computador avaliado e a importação do agente foi validada. Quinta-feira é necessário conferir os demais ambientes. Se o agente migrar para `httpx`, atualizar as dependências, os exemplos e o adaptador de forma coerente, sem deixar duas implementações divergentes.

## Regressões obrigatórias

Criar testes próprios para o módulo de Transporte, além dos testes do gateway:

- Duas chamadas de geocodificação e duas requisições simultâneas respeitando intervalo e concorrência.
- Timeout sem continuidade ilimitada de threads e comportamento de fila.
- Endereço exato, coordenadas conhecidas, fallback regional e destino não encontrado.
- Grupo que exige mais de um veículo, ida/volta e ausência de dupla multiplicação.
- Domingo, feriado, dia útil e regra tarifária não confirmada.
- Ônibus sem tempo de transporte coletivo confirmado.
- HTTP 429/500, JSON inválido, rota ausente e valores negativos/não finitos.
