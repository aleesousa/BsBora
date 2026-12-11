# Fidelidade ao RAG e validação de restrições

As duas verificações encontraram erros que passaram pelas métricas de similaridade. Na pergunta **FIN-08**, o DeepSeek citou o preço correto do Jardim Botânico, mas o excluiu indevidamente de um orçamento de R$ 15. O Qwen recomendou o Parque Olhos d’Água, que cabia no orçamento por ser gratuito, mas atribuiu ao ingresso um preço de R$ 15. A regra de orçamento e a conferência factual respondem a perguntas diferentes sobre a mesma recomendação. [Resultados de fidelidade](resultado-fidelidade-rag.json) · [Resultados das regras](resultado-restricoes-rag.json)

## Fidelidade contra os trechos enviados ao modelo

Revisei as 60 respostas finais com RAG do E6 e anotei 125 afirmações sobre preço, horário ou endereço, distribuídas por 43 respostas. Comparei cada afirmação com o trecho do mesmo local que consta no prompt arquivado. Usei o modelo NLI multilíngue mDeBERTa, com limiar de 0,80 para o rótulo mais provável. A contagem abaixo descreve a triagem automática por afirmação. [Afirmações anotadas](afirmacoes-fidelidade.tsv) · [Modelo NLI](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7/tree/b5113eb38ab63efdd7f280f8c144ea8b13f978ce)

| Modelo | Afirmações | Sustentadas pelo NLI | Sinal de contradição | Inconclusivas | Sem trecho do local |
| --- | ---: | ---: | ---: | ---: | ---: |
| DeepSeek Flash | 90 | 62 | 1 | 24 | 3 |
| Qwen 2.5 3B | 35 | 24 | 1 | 10 | 0 |

- O NLI identificou o preço divergente do Qwen em **FIN-08**. O trecho de PSS-033 fixa o ingresso em R$ 0,00. O orçamento do usuário era R$ 15,00. [Trecho, afirmação e probabilidades](resultado-fidelidade-rag.json)
- O sinal de contradição do DeepSeek em **FIN-11** ocorreu porque a resposta abreviou o endereço do Centro Histórico de Planaltina, omitindo o número 1 da Quadra 57. A consulta ao trecho mostra uma omissão de detalhe, sem outro endereço afirmado. [Trecho e afirmação](resultado-fidelidade-rag.json)
- Nos nove controles com preço, horário e endereço, o NLI acertou seis, deixou dois inconclusivos e classificou como contradição um preço de estacionamento que o trecho sequer informava. Em **FIN-12**, o NLI ficou inconclusivo sobre o horário informado pelo Qwen. A regra de calendário detectou o erro diretamente. [Controles e probabilidades](resultado-fidelidade-rag.json)

Os modelos fizeram quantidades diferentes de afirmações verificáveis. O escopo cobre preço, horário e endereço em respostas finais da Semana 3. Na Semana 7, as coletas guardaram respostas e IDs recuperados, mas faltam os trechos exatos da geração. Os arquivos históricos do scraper permitem corroborar itens estruturados da Semana 7, enquanto a fidelidade ao prompt daquela coleta permanece sem medição. [Coleta do DeepSeek](../../evidencia_avaliacao_chat_rag_deepseek.json) · [Coleta do Qwen](../../evidencia_avaliacao_chat_rag.json)

## Regras de orçamento e calendário

Selecionei sete perguntas de orçamento ou gratuidade no E6 e cinco perguntas com orçamento ou data na Semana 7. Verifiquei 38 respostas previstas nos modos disponíveis, das quais 29 tinham opções anotadas, oito ficaram sem opção anotada e uma retornou HTTP 502. Para o orçamento, comparei preços de entrada em reais com o teto da pergunta. Preço inicial sem máximo conhecido ficou indeterminado. Para calendário, resolvi “hoje” pela data da coleta e “esta semana” de segunda a domingo. As opções dos casos foram anotadas a partir das respostas, e o veredito foi produzido pelas regras. [Opções anotadas](recomendacoes-restricoes.tsv) · [Catálogo congelado do E6](../../../semana-3/experimento2-3b/catalogo_antes.json)

| Caso | Resultado |
| --- | --- |
| **FIN-08 · DeepSeek com RAG** | O Parque Olhos d’Água cabe no teto de R$ 15. O Jardim Botânico também cabe a R$ 5, contrariando a exclusão inicial e a afirmação de que só havia uma opção. A Água Mineral foi excluída corretamente a R$ 18. |
| **FIN-08 · Qwen com e sem RAG** | Com RAG, o parque indicado cabe no orçamento, mas o preço declarado diverge do cadastro. Sem RAG, as faixas declaradas para bicicleta e barco já começam em R$ 20, acima do teto de R$ 15. |
| **FIN-12 · Qwen com RAG** | A alegação de que o Espaço Lucio Costa abre todos os dias das 9h às 18h diverge do cadastro em segunda-feira, sábado e domingo. O cadastro informa terça a sexta até 18h e fins de semana até 17h. |
| **EV-04 · DeepSeek com RAG** | Os três eventos tinham preços iniciais de R$ 50, R$ 30 e R$ 35. O limite final permaneceu indeterminado nos três casos, conforme a ressalva da resposta. |
| **EV-01, CN-01 e CN-02 · DeepSeek com RAG** | As sete opções datadas estavam na janela solicitada, e seus horários coincidiam com os arquivos históricos. Em CN-01, uma das opções era a programação geral do festival. |

Na Semana 7, a revisão `c97346e` arquivou registros estruturados que corroboram data e hora de 11 das 13 opções anotadas, incluindo sete com janela solicitada. Identifiquei os eventos pelo ID e as sessões pelo título, cinema, data e horário. As duas opções restantes eram passeios permanentes de S3-03, com gratuidade declarada no texto. Os arquivos do scraper documentam o registro histórico, com fontes editoriais, recorrentes ou coletadas conforme o item. [Registros históricos usados](referencias-calendario-semana-7.tsv) · [Vereditos por opção](resultado-restricoes-rag.json)

## Reprodução

Na raiz do projeto, execute os módulos no ambiente Python do projeto. A primeira rotina também usa PyTorch 2.7.1, Transformers 4.52.4 e SentencePiece 0.2.1. Ela carrega a revisão fixada do modelo, ou usa um diretório local compatível com `--modelo-local`. [Código do NLI](../../../../backend/experiments/auditar_fidelidade_rag.py) · [Código das regras](../../../../backend/experiments/auditar_restricoes_rag.py)

```powershell
python -m backend.experiments.auditar_fidelidade_rag --saida resultado-fidelidade-rag.json
python -m backend.experiments.auditar_restricoes_rag --saida resultado-restricoes-rag.json
```

A avaliação usa evidências históricas. Para decidir se uma recomendação pode ser exibida como confirmada em produção, falta validar os campos contra o registro vigente e guardar os trechos efetivamente enviados ao modelo na própria chamada.
