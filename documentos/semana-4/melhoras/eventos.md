# Melhoras do Agente de Eventos

[← Plano de quinta-feira](README.md)

**Responsável:** Breno. **Execução:** quinta-feira, 19/11/2026.

Arquivos principais: [events.py](../../../backend/agents/events.py), [contracts.py](../../../backend/agents/contracts.py), [retrieval.py](../../../backend/retrieval.py), [catalog.py](../../../backend/catalog.py), [cinema.py](../../../backend/cinema.py) e [config.py](../../../backend/config.py).

## Tarefas e critérios de aceite

- [ ] **E-01 — P0 — Preservar os dados de cinema.** `Tour.model_validate(match.metadata)` descarta os campos específicos de `CinemaTour`. Usar o parser discriminado existente (`parse_tour`) ou adaptação equivalente que preserve origem, nome do cinema, data e horário. **Aceite:** uma sessão do dia 18 não atende a um pedido do dia 19; o candidato mantém `tipo=cinema`, região, cinema e horário em consultas diretas e semânticas.

- [ ] **E-02 — P1 — Respeitar fontes habilitadas e eliminar duplicações.** O carregamento direto pode consultar `catalog_table` mesmo quando outra tabela prevalece em `catalog_tables`, e pode carregar cinema duas vezes. Percorrer as fontes habilitadas de maneira consistente, deduplicar por identidade com proveniência e tratar paginação e limites explicitamente. **Aceite:** habilitar apenas `passeios_catalogo` não consulta `passeios`; habilitar apenas cinema não duplica sessões; catálogos maiores não são truncados silenciosamente. Falha em uma fonte deve ser identificada e preservar resultados válidos de outras fontes quando possível.

- [ ] **E-03 — P1 — Padronizar o ambiente.** A entrada aceita `aberto`, mas o catálogo usa `ao_ar_livre`; o modo mock mascara a incompatibilidade. Definir um vocabulário canônico nos contratos e mapear os valores legados na entrada. Manter `misto` distinto de uma confirmação de espaço integralmente coberto. **Aceite:** os três passeios ao ar livre da demonstração são encontrados pelo filtro equivalente; ambiente misto não vira plano B coberto sem confirmação.

- [ ] **E-04 — P0 — Exigir confirmação positiva de acessibilidade.** Buscar substring aceita “Não possui rampa de acesso” para o filtro `rampa`. Representar os recursos de forma estruturada, com estados confirmado, ausente e desconhecido, e definir a adaptação segura do texto legado. **Aceite:** negação e ausência de informação nunca satisfazem uma restrição obrigatória; a confirmação vem do cadastro, sem dedução pela LLM. Preservar a regra infantil estrita já existente.

- [ ] **E-05 — P0 — Diferenciar preço compatível de preço desconhecido.** O filtro compara apenas o mínimo, e um preço nulo também passa por teto zero. Definir, com Financeiro, quando existe preço aplicável confirmado e quando o candidato é apenas consultável. Preservar regras, faixa, incidência e centavos sem reduzir valores para caber no teto. **Aceite:** uma faixa de R$ 15 a R$ 50 não é anunciada como garantidamente compatível com teto de R$ 20; preço desconhecido não vira gratuidade. Categorias sem preço confirmado podem ser exibidas com pendência, mas não aprovadas financeiramente.

- [ ] **E-06 — P1 — Aplicar o perfil recebido.** `publico_alvo` é aceito, mas não aplicado. Definir os valores suportados e seus dados de confirmação; implementar o filtro ou responder explicitamente que a restrição não pode ser verificada. Revisar a normalização de categorias e espaços. **Aceite:** um campo recebido não é silenciosamente ignorado; não se infere adequação infantil ou acessibilidade a partir de gênero, categoria ou classificação etária.

- [ ] **E-07 — P1 — Recuperar alternativas após filtros e exclusões.** A busca limitada retorna poucos resultados antes dos filtros; se eles forem descartados, o agente pode informar `no_match` sem tentar outros candidatos existentes. Ampliar ou paginar a recuperação de forma limitada e rastreável. Diferenciar ausência de correspondência de falha do serviço e de catálogo incompleto. **Aceite:** excluir os três primeiros resultados ainda encontra uma quarta opção compatível; uma busca sem correspondência não é substituída silenciosamente por qualquer passeio do catálogo. Integrar o corte final à relevância em `O-03`.

- [ ] **E-08 — P1 — Integrar eventos Sympla.** A tabela existe, mas `Settings`, contratos, carregamento e recuperação não a suportam. Implementar o adaptador antes de habilitar a fonte. Mapear IDs com proveniência, categorias, localização, início/fim, preço, gratuidade confirmada, publicação e fonte. Preservar valores desconhecidos, inclusive adequação infantil e acessibilidade. **Aceite:** um evento publicado aparece na data correta; evento expirado ou não publicado é excluído; não há colisão com códigos de passeios/cinema. `gratuito=false` com preço ausente não vira entrada de valor conhecido. Não basta acrescentar `eventos_sympla` ao `.env`.

- [ ] **E-09 — P2 — Corrigir a resolução aproximada de regiões de cinema.** O casamento por substring pode atribuir uma região a um nome de cinema vazio ou ambíguo. Priorizar nome normalizado exato e endereço confirmado; devolver desconhecido em ambiguidades. **Aceite:** cinema sem nome não herda a região do primeiro item do dicionário, e a região usada para filtro/clima/transporte é rastreável.

## Dependências e ordem interna

1. Alinhar os contratos `E-03`, `E-04`, `E-05` e `E-08` no início do dia.
2. Corrigir `E-01`/`E-02` antes de validar recuperação, datas e integrações.
3. Corrigir filtros e perfil (`E-03` a `E-06`) e então a recuperação de alternativas (`E-07`).
4. Integrar Sympla e regiões (`E-08`/`E-09`) mantendo os mesmos critérios de confirmação.
5. Entregar destinos e horários preservados a Transporte, Clima e Orquestrador. Definir com `C-03` o dono da consulta climática para evitar requisições duplicadas.

## Regressões obrigatórias

Expandir [test_events_agent.py](../../../backend/tests/test_events_agent.py), [test_retrieval.py](../../../backend/tests/test_retrieval.py) e os testes dos adaptadores:

- Busca semântica e direta da mesma sessão, com data/horário/região preservados.
- Fontes isoladas, fontes combinadas, paginação e falha parcial de uma fonte.
- `aberto`/`ao_ar_livre`, ambiente misto, categorias acentuadas e espaços repetidos.
- Acessibilidade negada, confirmada e desconhecida; crianças com confirmação ausente.
- Teto zero, preço nulo, faixa parcialmente acima do teto e gratuidade confirmada.
- Exclusão de todos os primeiros matches com alternativa posterior disponível.
- Eventos Sympla com início/fim, cancelamento de publicação, preço ausente e categorias próprias.
- Cinema com nome ausente ou ambíguo e endereço que confirme outra região.
