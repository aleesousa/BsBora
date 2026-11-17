# Melhoras da ferramenta de clima / Open-Meteo

[← Plano de quinta-feira](README.md)

**Responsáveis:** Eventos e Planejador, com apoio do responsável pela integração meteorológica. **Execução:** quinta-feira, 19/11/2026.

Arquivos principais: [weather.py](../../../backend/agents/weather.py), [WeatherForecast](../../../backend/agents/contracts.py), [events.py](../../../backend/agents/events.py) e [adaptador do Planejador](../../../backend/agents/planner/agents.py).

O clima continua uma **ferramenta auxiliar**, não um quinto agente. A Open-Meteo respondeu na avaliação e não foi identificada falta de chave para o endpoint público usado pelo protótipo acadêmico.

## Tarefas e critérios de aceite

- [ ] **C-01 — P1 — Corrigir o tratamento de exceções.** `logger` é utilizado sem inicialização; timeout de rede vira `NameError`. Inicializar o logger e tratar falhas de conexão, timeout, HTTP e JSON inválido, preservando o aviso de indisponibilidade. **Aceite:** uma exceção retorna `status=indisponivel`; o endpoint de Eventos não quebra e o Planejador continua com aviso, sem inventar previsão.

- [ ] **C-02 — P0 — Não recomendar céu aberto com dados ausentes.** Foi reproduzida uma resposta com todos os valores meteorológicos nulos marcada como disponível, com recomendação `aberto`. Validar a presença e consistência dos indicadores necessários, os limites das probabilidades, valores finitos e o tamanho das séries. **Aceite:** dados insuficientes resultam em estado de indisponibilidade/aviso e recomendação `indiferente`; uma série curta ou incompleta não provoca erro de indexação nem confirmação de bom tempo.

- [ ] **C-03 — P0 — Consultar o destino do passeio.** Hoje o Planejador envia a origem do usuário. Consultar a região ou as coordenadas do candidato, após a descoberta; agrupar destinos iguais para evitar consultas repetidas. Definir um único dono da consulta no fluxo integrado, preservando o uso isolado de Eventos. **Aceite:** uma origem em Taguatinga e um passeio no Gama usam a localização do Gama para avaliar o passeio; locais distintos mantêm a previsão correspondente. Plano B em outro destino deve ter contexto climático coerente.

- [ ] **C-04 — P1 — Corrigir nomes e identificadores de regiões.** O casamento por substring pode confundir `RA Sobradinho II` com Sobradinho, e identificadores romanos precisam de correspondência exata. Normalizar espaços, hífens, aliases e códigos sem permitir colisões por prefixo; conferir a proveniência das coordenadas. **Aceite:** Sobradinho e Sobradinho II, Riacho Fundo e Riacho Fundo II, RA-36/RA-37 e seus aliases são distintos. Região desconhecida não é apresentada como se tivesse localização confirmada; qualquer fallback para Brasília é identificado no aviso.

- [ ] **C-05 — P1 — Tratar a janela de previsão explicitamente.** A chamada atual recebe sete dias porque não define `forecast_days`. Solicitar a janela necessária dentro da cobertura suportada e distinguir passado, fora da cobertura e falha do serviço. **Aceite:** uma data atendível além dos sete primeiros dias não é recusada só por omissão do parâmetro; fora da cobertura, o passeio permanece consultável com aviso. A API documenta até 16 dias; verificar a [documentação oficial](https://open-meteo.com/en/docs) durante a implementação.

- [ ] **C-06 — P2 — Melhorar avisos, rastreabilidade e cache.** O aviso usa `prob_chuva or 0`, podendo informar 0% quando a probabilidade é desconhecida. Descrever apenas os indicadores disponíveis, identificar data/local consultados e reutilizar resultados por destino/data por um período explícito. **Aceite:** chuva pelo código WMO com probabilidade ausente não é descrita como 0%; não há repetição desnecessária por candidato nem uso de previsão expirada sem indicação.

## Dependências e ordem interna

1. Corrigir `C-01`/`C-02` e testar a indisponibilidade sem esperar Eventos ou Transporte.
2. Alinhar o vínculo de destino em `C-03` no início do dia; concluir a integração após Eventos preservar a localização.
3. Corrigir a resolução de regiões em `C-04` antes dos testes de previsão por destino.
4. Finalizar cobertura e avisos (`C-05`/`C-06`), e verificar ordenação e plano B com o Planejador.

## Regressões obrigatórias

Expandir os testes de clima em [test_events_agent.py](../../../backend/tests/test_events_agent.py), separando-os em arquivo próprio se facilitar a manutenção:

- Timeout, conexão recusada, HTTP 429/500, JSON inválido e séries de tamanhos diferentes.
- Todos os indicadores nulos, probabilidade desconhecida e valores não finitos.
- Chuva confirmada pelo código WMO sem percentual disponível.
- Origem diferente do destino e vários candidatos na mesma região.
- RAs com nomes semelhantes, nomes desconhecidos e códigos romanos.
- Data dentro da cobertura ampliada, fora da cobertura e passada.
- Falha da API sem quebra de Eventos e sem aprovação automática de passeio ao ar livre.

## Documentação a atualizar

O documento [integração meteorológica](../integracao-clima-open-meteo.md) afirma resiliência completa e contém contagem antiga de testes. Na quinta-feira, atualizar essas afirmações com as correções efetivamente verificadas, a janela utilizada e os resultados medidos no ambiente da entrega.
