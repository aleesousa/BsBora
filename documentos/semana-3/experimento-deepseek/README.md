# Semana 3 com DeepSeek Flash

Em 11/12/2026, o `deepseek-flash` respondeu às mesmas 30 perguntas do E6, com **60/60 chamadas bem-sucedidas**. Com o contexto do catálogo, o ROUGE-1 subiu de **0,2068 para 0,3353** e o cosseno textual de **0,4279 para 0,5273**. A leitura das respostas confirmou ganhos em perguntas objetivas e encontrou uma recomendação contraditória no caso de orçamento. [Relatório por pergunta](exp_1797014394_babd49/relatorio_exp_1797014394_babd49.md)

As pontuações por embeddings e o comparativo com a Semana 7 estão no [relatório de similaridade semântica](../../semana-7/avaliacao%20de%20modelos/deepseek/similaridade-semantica.md).

## Comparação com o Qwen do E6

Médias sobre as 30 perguntas de cada modelo. No modo com RAG, a linha de texto gerado usa a saída original do modelo e a linha de resposta final inclui o tratamento do servidor.

| Modelo | Resposta avaliada | ROUGE-1 F1 | ROUGE-L F1 | Cosseno textual |
| --- | --- | ---: | ---: | ---: |
| Qwen 2.5 3B · E6 | Sem RAG | 0,1826 | 0,1468 | 0,3204 |
| Qwen 2.5 3B · E6 | Com RAG, texto gerado | 0,3760 | 0,3319 | 0,5249 |
| Qwen 2.5 3B · E6 | Com RAG, resposta final | 0,3743 | 0,3232 | 0,5193 |
| DeepSeek Flash | Sem RAG | 0,2068 | 0,1680 | 0,4279 |
| DeepSeek Flash | Com RAG, texto gerado | 0,3104 | 0,2726 | 0,5111 |
| DeepSeek Flash | Com RAG, resposta final | 0,3353 | 0,2898 | 0,5273 |

Nas **20 perguntas finais**, os três indicadores também aumentaram com RAG no DeepSeek. ROUGE-1 foi de 0,2128 para 0,3150, ROUGE-L de 0,1744 para 0,2710 e cosseno de 0,4279 para 0,5093. Nesse recorte, o Qwen ficou à frente nas três métricas da resposta final, com 0,3720, 0,3220 e 0,5215, respectivamente. ROUGE e cosseno medem semelhança com o gabarito. [Registros do Qwen](../experimento2-3b/experimento_exp_1794493372_18c66b.json) · [Registros do DeepSeek](exp_1797014394_babd49/experimento_exp_1797014394_babd49.json)

| DeepSeek Flash | Sem RAG | Com contexto do E6 |
| --- | ---: | ---: |
| Sucesso técnico | 30/30 | 30/30 |
| Mediana da chamada à API | 1,453 s | 1,315 s |
| Respostas montadas com campos do catálogo | — | 12/30 |
| Hit@3 do contexto histórico | — | 24/24 |

O Hit@3 pertence à recuperação do E6. A mediana histórica do Qwen com RAG, de 3,663 s, inclui a recuperação ao vivo. As medianas do DeepSeek cobrem a chamada à API com o contexto já disponível.

## Conferência das respostas

- **Preços e horários.** Nos casos FIN-01 a FIN-03, o DeepSeek sem RAG declarou incerteza sobre os ingressos. Com RAG, a resposta final informou os valores cadastrados de R$ 18, R$ 20 e R$ 10. Em AJU-04, passou de uma resposta sem dias e horários à grade cadastrada da Catedral.
- **Acessibilidade e informação ausente.** Em FIN-04, o texto gerado com RAG informou a rampa, os elevadores, o piso tátil e os banheiros adaptados do Museu Nacional. Nos seis casos de informação ausente, os dois modos evitaram afirmar o dado solicitado. Em FIN-20, o modo com RAG explicitou que o museu pedido estava ausente dos documentos consultados.
- **Restrições de orçamento.** Em FIN-08, a resposta com RAG chamou o Parque Olhos d’Água de única opção até R$ 15, depois informou corretamente que o Jardim Botânico, a R$ 5, também cabia no orçamento. A recuperação histórica entregou o preço dos dois locais ao modelo e a resposta ainda trouxe um link truncado para a Água Mineral.
- **Afirmação sem suporte.** Em AJU-05, o DeepSeek sem RAG sugeriu que a Água Mineral costumava ser gratuita, em desacordo com os R$ 18 do catálogo congelado. Com RAG, indicou o Parque da Cidade como opção dentro dos critérios e identificou Taguatinga ao mencionar a Floresta Nacional como opção fora da região pedida.

A conferência é exploratória. A planilha conserva os campos para avaliação humana independente de afirmações, referências e abstenções. [Planilha de avaliação](exp_1797014394_babd49/avaliacao.csv)

## Método e reprodução

Repeti as 10 perguntas de ajuste e as 20 finais na ordem do E6, com histórico limpo e ordem dos modos alternada por pergunta. A API recebeu os prompts originais em texto, com temperatura 0, limite de 1024 tokens e raciocínio desativado. No modo com RAG, usei os trechos já capturados no E6, com K=3 e limiar 0,3. Reapliquei a política `validated` sobre o catálogo congelado e conferi as 12 substituições determinísticas contra o registro original. Os hashes da referência e do catálogo constam no JSON. [Catálogo congelado](../experimento2-3b/catalogo_antes.json) · [Documentação da API](https://api-docs.deepseek.com/api/create-chat-completion/)

Com `DEEPSEEK_API_KEY` no `backend/.env` ou no ambiente, execute na raiz do projeto:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.experiments.replay_week3_deepseek
```

Cada repetição grava as evidências em uma nova subpasta. [Métricas por pergunta](exp_1797014394_babd49/metricas.csv) · [Resumo em JSON](exp_1797014394_babd49/resumo_metricas.json)
