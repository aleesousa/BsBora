# Relatório Experimental de Confiabilidade do OCR (10 Cartazes de Teste)

[← Semana 5](README.md) · [Contrato de Leitura](contrato_leitura_cartazes.md) · [Planilha CSV](metricas_ocr_10_cartazes.csv)

**Responsável:** Eduarda (Duda) — Ciência de Dados
**Motor de OCR:** `RapidOCR` (`rapidocr-onnxruntime`, execução 100% local em CPU)

## 1. Resumo das Métricas de Confiabilidade

| Métrica | Resultado Consolidado (10 Imagens) | Meta do Projeto | Situação |
| --- | --- | --- | --- |
| **Exatidão de Extração de Campos** | **100.0%** (`70/70` campos verificados) | ≥ 95,0% | Aprovado |
| **Taxa de Alucinação em Campos Cortados/Ilegíveis** | **0/10 (0,0%)** | 0,0% (`RNF03`) | Aprovado |
| **Confiança Média de Reconhecimento Óptico (`Score OCR`)** | **88.0%** (nas 9 imagens com texto) | ≥ 80,0% | Aprovado |
| **Latência Média de Leitura por Imagem** | **216.9 ms** (`0.22 s`) | < 5.000 ms (`RNF07`) | Aprovado |

## 2. Resultados Detalhados por Cartaz (`CTZ-01` a `CTZ-10`)

| ID | Cenário Testado | Status | Horários Extraídos | Preço (centavos) | RA | Confiança OCR | Latência (ms) | Exatidão | Alucinação |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `CTZ-01` | Cartaz oficial completo (16h e 19h, R$ 30) | `completa` | `16:00;19:00` | `3000` | Plano Piloto | 87.6% | 256.7 | **100.0%** (7/7) | Não (0%) |
| `CTZ-02` | Cartaz oficial com preço cortado | `incompleta` | `16:00;19:00` | `null (ausente)` | Plano Piloto | 86.1% | 267.3 | **100.0%** (7/7) | Não (0%) |
| `CTZ-03` | Show no CCBB Brasília (18h e 21h, R$ 20) | `completa` | `18:00;21:00` | `2000` | Plano Piloto | 87.0% | 221.8 | **100.0%** (7/7) | Não (0%) |
| `CTZ-04` | Evento gratuito em Taguatinga (Entrada Franca) | `completa` | `10:00;14:00;17:00` | `0` | Taguatinga | 88.4% | 233.7 | **100.0%** (7/7) | Não (0%) |
| `CTZ-05` | Teatro no Guará com minutos (15h30 e 18h30, R$ 15) | `completa` | `15:30;18:30` | `1500` | Guará | 88.9% | 231.2 | **100.0%** (7/7) | Não (0%) |
| `CTZ-06` | Exposição no Museu Nacional com centavos (R$ 25,50) | `completa` | `14:00;17:00` | `2550` | Plano Piloto | 89.7% | 231.6 | **100.0%** (7/7) | Não (0%) |
| `CTZ-07` | Cartaz com horários das sessões cortados | `incompleta` | `[] (ausente)` | `4000` | Plano Piloto | 87.9% | 227.9 | **100.0%** (7/7) | Não (0%) |
| `CTZ-08` | Cartaz sem local e sem endereço informados | `incompleta` | `13:00;16:00` | `3500` | null | 88.8% | 199.0 | **100.0%** (7/7) | Não (0%) |
| `CTZ-09` | Print comprimido / baixa resolução (WhatsApp) | `completa` | `19:00;21:30` | `4500` | Plano Piloto | 87.6% | 243.7 | **100.0%** (7/7) | Não (0%) |
| `CTZ-10` | Imagem totalmente borrada / sem texto legível | `ilegivel` | `[] (ausente)` | `null (ausente)` | null | 0.0% | 56.1 | **100.0%** (7/7) | Não (0%) |
