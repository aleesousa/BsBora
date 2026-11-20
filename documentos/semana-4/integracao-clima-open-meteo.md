# Arquitetura e Funcionamento do Módulo de Clima (Open-Meteo + INMET DF) — BSBora

[← Voltar à Semana 4](Readme.md) · [Melhorias Implementadas (C-01 a C-06)](melhoras/clima.md) · [Catálogo de Fontes](../../dados/fontes.md)

**Frente:** Inteligência Meteorológica, Rota Climática e Sazonalidade (Semana 4 — Sistema Multiagentes)  
**Data de atualização:** 20 de novembro de 2026  
**Status:** Implementado, revisado (`C-01` a `C-06` + 3 Evoluções Avançadas) e validado com testes automatizados.

---

## 1. Qual é o papel do Clima no BSBora? (Em frases simples)

- O módulo de Clima é o **"olheiro do tempo e do trajeto"** do BSBora.
- O objetivo dele é simples: **garantir que o usuário aproveite o passeio com segurança, sem pegar chuva no local nem tempestade no caminho**.
- Ele funciona como uma **ferramenta especialista** usada pelo **Agente Planejador** e pelo **Agente de Eventos**.
- Se houver previsão de chuva no destino, no turno escolhido ou tempestade na rota:
  1. Ele **avisa o usuário** com clareza (mostrando a condição prevista, o turno, a chance de chuva ou o volume em milímetros).
  2. Ele **coloca os lugares cobertos** (museus, centros culturais, teatros e cinemas) **no topo das sugestões**.
  3. Ele ajuda o Planejador a montar um **Plano B coberto** (`RainPlan`), já com transporte e orçamento validados.

---

## 2. As 3 Grandes Inteligências do Clima no BSBora

### 2.1. Nunca deixa o usuário "no escuro" (Previsão de 16 dias + Climatologia Oficial do INMET para o Mês Inteiro)
- **Até 16 dias à frente:** consulta ao vivo os satélites e modelos atmosféricos da **Open-Meteo** (com **nova tentativa automática / retry** caso a rede oscile).
- **De 17 a 31+ dias à frente (Planejamento do Mês Inteiro) ou Contingência se a API cair:**
  - Nenhum satélite prevê a hora exata de uma chuva para daqui a 25 dias.
  - Por isso, embutimos em [`weather.py`](../../backend/agents/weather.py) a **Normal Climatológica Oficial do INMET de Brasília (Estação 83377, série histórica de 30 anos: 1991–2020)** mês a mês!
  - Se o usuário planejar o fim do mês durante a **estação chuvosa de Brasília (novembro a março, onde chove em ~55% a 68% dos dias)** — ou se a API externa estiver fora do ar nessa época —, o sistema **ativa a proteção preventiva (`chove_preventivo = True`)**.
  - Assim, o Planejador **nunca** recomenda um parque aberto às cegas em plena época de chuva: ele prioriza opções cobertas e orienta revalidar a previsão 7 dias antes.
  - Já na **estação seca do DF (maio a agosto, com menos de 5% a 10% de dias de chuva)**, a referência histórica mantém os passeios ao ar livre liberados com segurança.

### 2.2. Clima da Rota Completa: `Origem → Meio do Caminho → Destino`
- Se o usuário mora em **Taguatinga** e vai passear no **Gama**, não basta olhar só o Gama: pode estar sol no Gama e caindo uma tempestade no meio do caminho!
- A função `get_route_weather_forecast()` avalia **3 pontos do trajeto**:
  1. **Origem (Saída):** onde o usuário mora (ex.: `Taguatinga`).
  2. **Corredor da Rota (RA Intermediária):** a função `find_intermediate_route_ra()` calcula automaticamente pela geometria das coordenadas qual Região Administrativa fica no meio do caminho entre a origem e o destino (ex.: entre `Taguatinga` e `Gama` identifica `Riacho Fundo II / Park Way`; entre `Taguatinga` e `Plano Piloto` identifica `Guará / SIA`; entre `Planaltina` e `Plano Piloto` identifica `Sobradinho`).
  3. **Destino (Local do Passeio):** onde o evento acontece (ex.: `Gama`).
- **Como ele protege o usuário no trajeto:**
  - Se chover no **Destino**: recomenda ambiente `"coberto"`.
  - Se fizer sol no **Destino**, mas chover na **Origem** ou no **Corredor da Rota**: emite um **Alerta de Chuva no Trajeto** (`alerta_trajeto`). Se o usuário for de **moto** ou houver **tempestade forte na rota**, o sistema também ativa `chove_preventivo = True` e recomenda local coberto/seguro.

### 2.3. Previsão por Turno do Dia (`manhã`, `tarde`, `noite`)
- Em Brasília é muito comum fazer **sol de manhã** e chover forte **só no fim da tarde**.
- O módulo consulta também os dados horários (`hourly`) da Open-Meteo e divide o dia em 3 turnos:
  - **Manhã:** `06h às 11h`
  - **Tarde:** `12h às 17h`
  - **Noite:** `18h às 23h`
- Se o usuário pedir um passeio **pela manhã** (ex.: trilha ou parque às 08h) e a chuva for só às 16h, o sistema confirma que **de manhã o tempo está firme** (`chove = False`, `recomendacao_ambiente = "aberto"`) e avisa para programar a volta antes da chuva da tarde!

---

## 3. Diagrama da Arquitetura do Clima

```mermaid
flowchart TD
    U["1. Usuário pede um passeio<br>(Origem, Data, Turno, Transporte)"] --> P["2. Agente Planejador<br>(Orquestrador)"]
    P --> E["3. Agente de Eventos<br>Descobre candidatos e suas RAs de destino"]
    E --> P
    P -->|"4. Avalia Rota Completa por Destino<br>(Origem -> RA do Meio da Rota -> Destino)"| W["5. Módulo de Clima (weather.py)<br>Cache 15 min + Validação Estrita"]
    W -->|"Data <= 16 dias"| OM[("API Open-Meteo<br>Diário + Horário (Turnos)<br>com Retry Automático")]
    W -->|"Data > 16 dias ou Contingência"| IN[("Normal Climatológica INMET DF<br>(Série Histórica 1991-2020)<br>Proteção Preventiva Sazonal")]
    OM --> W
    IN --> W
    W -->|"6. Devolve WeatherForecast Completo<br>(Clima do Destino + Turno + Alerta de Trajeto)"| P
    P -->|"7. Prioriza Cobertos se Chover no Destino/Rota<br>e vincula Clima ao Plano B"| R["8. Roteiro Certeiro e Seguro para o Usuário"]
```

---

## 4. Mapa das 37 Regiões Administrativas do DF e Regras de Qualidade (`C-01` a `C-06`)

- **37 RAs Georreferenciadas (`C-04`):** inclui todas as RAs do DF (como `RA-36 26 de Setembro` e `RA-37 Ponte Alta`).
- **Sem confusão de nomes parecidos (`C-04`):** `resolve_ra()` diferencia perfeitamente `Sobradinho` (`RA-V`) de `Sobradinho II` (`RA-XXVI`), `Riacho Fundo` (`RA-XVII`) de `Riacho Fundo II` (`RA-XXI`), e `RA-XXXVI` de `RA-XXXVII`.
- **Fim do falso "tempo bom" (`C-02`):** nunca recomenda céu `"aberto"` se os dados vierem nulos (`null`), incompletos ou fora dos limites.
- **Avisos honestos sem "0% falso" (`C-06`):** se a chuva vier pelo código meteorológico sem porcentagem disponível, mostra o volume em milímetros (`mm`) e nunca diz `"0% de chance de chuva"`.
- **Cache inteligente de 15 minutos (`C-06`):** agrupa RAs iguais da origem, rota e destino para não repetir chamadas na API.

---

## 5. Onde fica cada parte no código?

| Arquivo | Responsabilidade |
| :--- | :--- |
| [`backend/agents/weather.py`](../../backend/agents/weather.py) | Mapa das 37 RAs (`resolve_ra`), tabela oficial do INMET DF (`INMET_BRASILIA_CLIMATOLOGY`), cálculo da RA intermediária da rota (`find_intermediate_route_ra`), previsão por turno (`_extract_hourly_shifts`), cliente com retry (`get_weather_forecast`) e rota completa (`get_route_weather_forecast`). |
| [`backend/agents/contracts.py`](../../backend/agents/contracts.py) | Contrato `WeatherForecast` com campos de clima diário, turno (`turno_avaliado`, `previsao_turnos`), rota (`regiao_origem`, `regiao_rota_intermediaria`, `chove_no_trajeto`, `alerta_trajeto`) e sazonalidade INMET (`estimativa_sazonal_inmet`, `chove_preventivo`, `estacao_sazonal_df`). |
| [`backend/agents/events.py`](../../backend/agents/events.py) | Ordenação inteligente que considera `chove` e `chove_preventivo` por destino e repassa o turno (`filters.periodo`) ao módulo de clima. |
| [`backend/agents/planner/agents.py`](../../backend/agents/planner/agents.py) | Adaptador `_clima_real` integrado ao `get_route_weather_forecast`, passando origem, destino, meio de transporte e turno do pedido. |
| [`backend/agents/planner/orchestrator.py`](../../backend/agents/planner/orchestrator.py) | Agrupamento por destino (`_atualizar_clima_destinos`) e vínculo climático coerente no roteiro e no Plano B (`RainPlan`). |
| [`backend/tests/test_events_agent.py`](../../backend/tests/test_events_agent.py) | Testes automatizados cobrindo `C-01` a `C-06` e as 3 evoluções (`test_evolucao1_...`, `test_evolucao2_...`, `test_evolucao3_...`). |
