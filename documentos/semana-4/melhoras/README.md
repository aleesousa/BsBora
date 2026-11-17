# Melhoras dos agentes — quinta-feira, 19/11/2026

[← Semana 4](../Readme.md)

**Execução prevista:** quinta-feira, **19/11/2026**, das **8h às 12h** e das **14h às 18h**, no horário de Brasília. A entrega da Semana 4 encerra às **18h**.

Este diretório reúne as correções identificadas na avaliação dos quatro agentes e da ferramenta de clima. Os itens abaixo são trabalho planejado para quinta-feira; a criação destes documentos não significa que as correções de código já foram implementadas.

## Documentos e responsáveis

Os responsáveis pelos quatro agentes seguem o documento de [responsabilidades da Semana 4](../responsabilidades_agentes.md). Clima permanece uma ferramenta auxiliar, sem criar um quinto agente.

| Frente | Responsável | Plano de trabalho |
| --- | --- | --- |
| Planejador / Orquestrador | Isabela | [Orquestrador](orquestrador.md) |
| Eventos e recuperação de candidatos | Breno | [Eventos](eventos.md) |
| Transporte | Larissa | [Transporte](transporte.md) |
| Financeiro | Alexandre | [Financeiro](financeiro.md) |
| API de clima | Eventos + Planejador, com apoio da integração meteorológica | [Clima / Open-Meteo](clima.md) |
| Site, configuração, Lojas, testes e evidências | Equipe; integração coordenada pelo Planejador | [Integração e validação](integracao-e-validacao.md) |

## Situação de partida

- Os quatro agentes existem, e as rotas `/api/agents/planner/planejar` e `/api/agents/planner/detalhar` já estão registradas na API principal.
- No computador avaliado, `requests==2.34.2` já foi instalado e as opções `PLANNER_AGENTS_MODE=real`, `PLANNER_MOCK_AGENTS=` e `PLANNER_LLM_MODE=ollama` já foram adicionadas ao `backend/.env`. Não repetir essa tarefa como se estivesse pendente; verificar a configuração nos demais computadores.
- Após esse ajuste local, os **70 testes específicos** de Planejador, Eventos, Financeiro e clima passaram. Isso não cobre os defeitos reproduzidos na avaliação.
- Na última execução da suíte completa, anterior ao ajuste local, houve **510 testes aprovados e duas falhas em Lojas**. Executar novamente a suíte completa na quinta-feira e registrar o novo resultado.
- Supabase, Ollama, Open-Meteo, Nominatim e OSRM responderam às consultas realizadas na avaliação. Essa evidência é histórica e deve ser renovada no dia da entrega.
- A tabela `eventos_sympla` já estava disponível com 103 eventos publicados no momento da avaliação; falta integrá-la aos agentes. A contagem pode mudar.

## Prioridades

| Prioridade | Significado | Regra de execução na quinta-feira |
| --- | --- | --- |
| P0 | Pode aprovar custo incorreto, confirmar restrição não atendida ou entregar roteiro inviável | Corrigir primeiro; bloqueia a demonstração do fluxo como validado |
| P1 | Recuperação, disponibilidade, integração ou configuração incompleta | Concluir antes dos testes finais e da demonstração |
| P2 | Consistência de contratos, rastreabilidade e documentação | Executar na quinta-feira após estabilizar os caminhos P0/P1 |

Todos os itens deste diretório estão previstos para **19/11**. As prioridades organizam a execução dentro do dia; não são um adiamento automático. Se um item ficar bloqueado, registrar a causa, o responsável e o impacto na entrega, sem marcá-lo como concluído.

## Ordem de execução e dependências

1. **Alinhar contratos e revisar o ambiente.** Definir os valores de ambiente, a semântica de preços, os estados de dados desconhecidos, os trechos de transporte e o vínculo do clima ao destino. Referências: `I-01`, `E-03`, `T-01`, `F-01`, `C-03`.
2. **Corrigir os especialistas em paralelo.** Eventos preserva fontes, sessões e filtros; Transporte corrige contrato, limites e estimativas; Financeiro prepara os casos de custos completos/incompletos; Clima corrige erros e ausência de dados. As correções de cliente e os testes unitários podem avançar sem esperar os demais agentes.
3. **Integrar os dados corrigidos.** A recuperação de Eventos/RAG precisa entregar candidatos relevantes antes do corte final. Com os destinos conhecidos, consultar clima por destino e calcular transporte; então montar a proposta completa e chamar o Financeiro.
4. **Aplicar a decisão financeira no Orquestrador.** Só depois de receber custos consistentes, selecionar opções aprovadas e executar a revisão limitada das propostas reprovadas. O Financeiro pode ser testado isoladamente antes, mas a aprovação do fluxo integrado depende de Eventos e Transporte.
5. **Validar o roteiro e o plano B.** A montagem final depende de horários, duração, deslocamentos e orçamento corrigidos. A alternativa de chuva também precisa passar pelas mesmas restrições e avaliações.
6. **Conectar o site e estabilizar a operação.** A interface depende dos contratos das duas fases. Trabalhar em paralelo com simulações explícitas é possível, mas a validação de ponta a ponta deve usar os agentes reais.
7. **Executar regressões, demonstrar e registrar evidências.** Atualizar os documentos e os resultados somente depois de verificar o comportamento entregue.

Fluxo esperado após as correções:

```mermaid
flowchart TD
    A[Pedido e perfil validados] --> B[Eventos e RAG: candidatos relevantes]
    B --> C[Clima por destino]
    B --> D[Transporte: ida e volta]
    C --> E[Proposta de custos completos]
    D --> E
    E --> F[Financeiro]
    F --> G{Aprovado?}
    G -->|Sim| H[Seleção e roteiro validados]
    G -->|Não, com limite de tentativas| B
    G -->|Dados insuficientes ou sem alternativa| I[Explicar pendências ao usuário]
    H --> J[Site e evidências]
```

Falha no clima não deve bloquear a consulta nem inventar bom tempo. Falta de custo necessário impede aprovação financeira. Esgotado o limite de revisão, a resposta deve explicar a impossibilidade, sem repetir indefinidamente a busca.

## Cronograma de quinta-feira

| Horário | Trabalho | Critério de passagem |
| --- | --- | --- |
| 8h–8h30 | Contratos, responsáveis, ambiente e reprodução dos defeitos | Entradas/saídas acordadas; configuração real identificada; casos P0 reproduzidos |
| 8h30–10h30 | Correções dos especialistas em paralelo; bloqueios financeiros no Planejador | Casos unitários P0 corrigidos; contratos compatíveis |
| 10h30–12h | Primeira integração: candidatos, destino, transporte, custos e revisão | Caso aprovado e caso reprovado com alternativa funcionando |
| 14h–15h30 | Roteiros, plano B, site, sessões, Sympla e Lojas | Fluxo das duas fases acessível no site; falhas tratadas sem dados inventados |
| 15h30–16h30 | Regressões e ajustes das frentes P2 | Suíte completa aprovada; configuração e documentos coerentes |
| 16h30–17h30 | Demonstração real e cenários de indisponibilidade | Evidências de agentes reais, revisão por orçamento e recuperação de falhas |
| 17h30–18h | Revisão dos critérios, documentação e pacote de entrega | Checklist preenchido, resultados registrados e entrega pronta até 18h |

O cronograma distribui trabalho em paralelo; não representa oito horas sequenciais para cada responsável. Adotar os critérios de aceite dos documentos por frente para encerrar cada item.

## Critério de conclusão

- [ ] Todos os itens previstos foram executados e verificados, ou têm bloqueio explicitamente registrado.
- [ ] Nenhum item P0 está aberto em um fluxo apresentado como aprovado.
- [ ] A suíte completa está aprovada, sem ocultar as falhas conhecidas de Lojas.
- [ ] O site usa as duas fases do Planejador e preserva estados de custo desconhecido.
- [ ] Há evidência de revisão por orçamento, sessão com horário fixo e clima indisponível.
- [ ] Configuração, decisões de operação e limitações estão documentadas sem credenciais.
- [ ] O pacote final registra o commit, os comandos, os resultados e a data da demonstração.
