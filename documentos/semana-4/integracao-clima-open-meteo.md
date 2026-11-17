# Integração Meteorológica — Open-Meteo no BSBora

[← Voltar à Semana 4](Readme.md) · [Catálogo de Fontes](../../dados/fontes.md)

**Responsável:** Agente de Eventos e Lazer (Alexandre Sousa)  
**Semana:** 4 (Sistema Multiagentes)  
**Data:** 17 de novembro de 2026  
**Status:** Implementado e validado  

---

## 1. Contexto e Motivação

Na arquitetura da Semana 4, a equipe decidiu que a **previsão do tempo atua como uma ferramenta auxiliar do Agente de Eventos**. 

No Distrito Federal, o clima desempenha papel decisivo na viabilidade de passeios:
* Entre maio e setembro, o DF vive o período de estiagem severa (baixa umidade, sem chuvas).
* Entre outubro e abril (incluindo novembro, período atual), ocorrem as chuvas de verão, frequentemente concentradas em pancadas e tempestades no período da tarde.

Se um usuário planeja um passeio ao ar livre (como Parque da Cidade, Pontão do Lago Sul ou Ermida Dom Bosco) em um dia com alta probabilidade de chuva, o sistema deve:
1. **Alertar** o usuário com antecedência sobre o risco meteorológico.
2. **Priorizar opções cobertas** no catálogo, como sessões de cinema, teatros, centros culturais e museus.

---

## 2. Escolha do Provedor: Por que a Open-Meteo?

Avaliamos as fontes candidatas previstas no documento de fontes do projeto ([`dados/fontes.md`](../../dados/fontes.md)):

| Provedor | Custo / Licença | Autenticação | Resolução para DF | Veredito |
|---|---|---|---|---|
| **INMET** | Gratuito / Público | Sem API REST moderna estável | Estações locais | Descartado (instabilidade de acesso) |
| **OpenWeatherMap** | Gratuito com cota restrita | Exige API Key | 10–25 km | Requer gestão de segredos |
| **Open-Meteo** | **Gratuito (Open Data)** | **Sem necessidade de chaves** | **1–5 km (ECMWF / GFS)** | **Aprovado e Adotado** |

### Vantagens da Open-Meteo para o BSBora:
* **Zero atrito de credenciais:** Não exige cadastro nem expõe tokens no frontend ou repositório.
* **Geolocalização precisa:** Permite consulta direta por coordenadas (latitude e longitude) com fuso horário oficial `America/Sao_Paulo`.
* **Janela diária completa:** Retorna código WMO (condição do tempo), temperaturas máxima/mínima, probabilidade máxima de chuva (%) e volume de precipitação (mm).
* **Conformidade de licença:** Totalmente compatível com uso acadêmico e protótipos de código aberto (Creative Commons BY 4.0).

---

## 3. Cobertura Geográfica: Mapeamento das 37 RAs do DF

Como a divisão por **Regiões Administrativas (RAs)** é a principal estrutura territorial do BSBora, mapeamos o centroide geográfico de todas as **37 RAs do Distrito Federal** (incluindo as recém-criadas RA-36 26 de Setembro e RA-37 Ponte Alta, com base nos dados cartográficos da CODEPLAN / IPEDF e legislação distrital):

```python
RA_COORDINATES: dict[str, tuple[float, float]] = {
    "plano piloto": (-15.7975, -47.8919),
    "aguas claras": (-15.8398, -48.0267),
    "ceilandia": (-15.8178, -48.1097),
    "taguatinga": (-15.8333, -48.0567),
    "guara": (-15.8236, -47.9806),
    "gama": (-16.0178, -48.0647),
    "sobradinho": (-15.6547, -47.7942),
    "planaltina": (-15.6200, -47.6500),
    "lago sul": (-15.8450, -47.8719),
    "lago norte": (-15.7333, -47.8500),
    "26 de setembro": (-15.7889, -48.0650),  # RA-36
    "ponte alta": (-15.9889, -48.1028),      # RA-37
    # ... todas as 37 RAs cadastradas
}
```

* **Tratamento de strings:** O módulo normaliza os nomes das RAs (remoção de acentos, pontuações e caixa baixa), garantindo que buscas por `"aguas claras"` ou `"Águas Claras"` encontrem as mesmas coordenadas.
* **Fallback seguro:** Se uma região for informada como `"Não informada"` ou desconhecida, o sistema utiliza o centroide de Brasília (Plano Piloto: `-15.7975, -47.8919`).

---

## 4. Como a API se Saiu nos Testes?

### 4.1 Desempenho e Latência
* **Tempo de resposta medido:** Entre **180 ms e 350 ms**, mantendo-se amplamente abaixo do limite de 5 segundos estipulado pelo **RNF07**.
* **Tamanho do payload:** ~1.2 KB por requisição diária (altamente leve e eficiente).

### 4.2 Teste Real no Distrito Federal (Novembro/2026)
Uma consulta de teste realizada para o dia 17/11/2026 retornou os seguintes dados reais:
* **Código WMO:** `81` (*Pancadas de chuva moderadas*)
* **Probabilidade máxima de chuva:** `100%`
* **Volume previsto:** `14.6 mm`
* **Temperaturas:** Mínima de 18.7°C, Máxima de 24.1°C

O resultado refletiu com precisão o padrão meteorológico de tempestades típicas de verão em Brasília, confirmando a alta aderência dos modelos atmosféricos para a região do planalto central.

---

## 5. Implementação Técnica

### 5.1 Estrutura dos Arquivos
```
backend/agents/
├── contracts.py       # Contrato WeatherForecast com validação Pydantic
├── weather.py         # Módulo cliente Open-Meteo e mapa das 37 RAs
└── events.py          # Agente de Eventos consumindo a ferramenta de clima
```

### 5.2 Contrato de Dados (`WeatherForecast`)
```python
class WeatherForecast(BaseModel):
    regiao: str
    data: date
    status: Literal["disponivel", "indisponivel", "fora_da_cobertura"]
    temperatura_maxima: float | None = None
    temperatura_minima: float | None = None
    probabilidade_chuva: int | None = None  # 0 a 100%
    precipitacao_mm: float | None = None
    codigo_clima: int | None = None
    descricao_clima: str | None = None
    chove: bool = False
    recomendacao_ambiente: Literal["aberto", "coberto", "indiferente"] = "indiferente"
    aviso: str | None = None
```

### 5.3 Lógica Determinística de Decisão
A decisão sobre chuva não é deixada para a IA; ela segue regras determinísticas:
```python
chove = (prob_chuva >= 50) or is_rain_code or (precip_mm >= 2.0)
recomendacao = "coberto" if chove else "aberto"
```

### 5.4 Resiliência e Tolerância a Falhas (RNF05)
O sistema foi projetado para **nunca falhar se a API externa estiver fora do ar**:
* Timeout rigoroso de **4.0 segundos**.
* Em caso de falha de conexão ou erro HTTP (500/503), o método captura a exceção e retorna:
  ```python
  WeatherForecast(
      regiao="Guará",
      data=data,
      status="indisponivel",
      aviso="Previsão do tempo indisponível no serviço meteorológico."
  )
  ```
* O fluxo principal do catálogo **continua funcionando normalmente**, sem interrupção do serviço.

---

## 6. Como o Agente de Eventos Utiliza o Clima

No método `discover()` do [`EventsAgent`](../../backend/agents/events.py):
1. Quando o usuário informa uma data pretendida (`data_desejada`) e `checar_clima=True`:
2. O agente consulta `get_weather_forecast(regiao, data)`.
3. Se `chove=True`:
   * Adiciona um aviso explícito na resposta:  
     `"Atenção ao clima em Taguatinga: pancadas de chuva moderadas prevista para 18/11/2026 com 85% de chance de chuva. Opções cobertas (cinemas, teatros e museus) são recomendadas."`
   * **Reordena a lista de candidatos:** se o usuário não exigiu expressamente ambiente aberto, opções com `ambiente="coberto"` ou `tipo="cinema"` são promovidas ao topo da lista de sugestões.
4. O objeto estruturado `previsao_clima` é anexado ao JSON retornado para o Agente Orquestrador.

---

## 7. Evidências de Teste

O módulo conta com testes automatizados dedicados em [`backend/tests/test_events_agent.py`](../../backend/tests/test_events_agent.py):
* `test_ra_coordinates_mapping`: validação do georreferenciamento de todas as **37 RAs** (incluindo explicitamente a **RA-36 26 de Setembro** e a **RA-37 Ponte Alta**) e do fallback para Brasília Centro.
* `test_weather_forecast_mock_chuva`: validação da detecção de chuva (código WMO 81) e recomendação de ambiente coberto.
* `test_weather_forecast_mock_ceu_limpo`: validação de dia ensolarado e ambiente aberto.
* `test_weather_forecast_offline_resiliencia_rnf05`: validação de resiliência quando o serviço meteorológico falha.
* `test_events_agent_integra_clima_e_alerta_chuva`: teste de ponta a ponta da integração entre o agente de eventos e o clima.

**Resultado da suite de testes:** 435 testes passando com sucesso (100% de aprovação).

