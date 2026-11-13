# Entrega Semana 3 - Comparação LLM × RAG

BsBora | Grupo 4 | Brasília - DF | 13/11/2026


## 1. Objetivo, metodologia e testes realizados

O BsBora recomenda lazer no Distrito Federal. A Semana 3 comparou **LLM sem RAG e com RAG**, variou a busca e os geradores e testou validação factual para escolher a configuração do MVP. Foram feitas **12 execuções distintas: 10 reais e 2 simuladas**, organizadas em seis baterias completas e quatro rodadas auxiliares.

### Método e amostra

Cada bateria contém **30 perguntas pareadas**: 10 de ajuste e 20 identificadas como finais; por tipo, 10 de fatos locais, 8 de restrições combinadas, 6 de informação ausente e 6 de local fora do catálogo. O modo A recebe instruções e pergunta, sem catálogo; o modo B recebe documentos recuperados. O gabarito é usado apenas na avaliação.

Os registros somam **191 pares reais (382 saídas)** e 20 pares simulados (40 saídas). As seis baterias respondem por 180 pares reais. Quatro cópias em referencia_anterior e o ZIP de E2 não contam como novas execuções. Os IDs abaixo são links para os JSONs completos.

| Teste / modelo | Configuração ou escopo | Execuções de origem |
| --- | --- | --- |
| E1 - qwen3:8b | K=3 / 0,3; anterior à validação | [1794335514_9403b1](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/evidencias/experimento_exp_1794335514_9403b1.json); [1794336268_e2011e](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/evidencias/experimento_exp_1794336268_e2011e.json) |
| E2 - qwen3:8b | K=5 / 0,5; anterior à validação | [1794341646_450470](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/metricas-2/experimento_exp_1794341646_450470.json) |
| E3 - qwen2.5:3b | K=3 / 0,3; anterior à validação | [1794484853_d38fde](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/experimento-3b/experimento_exp_1794484853_d38fde.json); [1794485338_01a664](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/experimento-3b/experimento_exp_1794485338_01a664.json) |
| E4 - llama3.2:3b | K=3 / 0,3; anterior à validação | [1794486371_eaa878](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/experimento-llama3b/experimento_exp_1794486371_eaa878.json) |
| E5 - qwen3:8b | K=3 / 0,3; validated | [1794492576_8b228a](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/experimento-8b-atualizado/experimento_exp_1794492576_8b228a.json) |
| E6 - qwen2.5:3b | K=3 / 0,3; validated | [1794493372_18c66b](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/experimento2-3b/experimento_exp_1794493372_18c66b.json) |
| Piloto real - Qwen 8B | 10 pares; RAG: 27,22 s de mediana | [1794317319_c85dd8](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/evidencias/experimento_exp_1794317319_c85dd8.json) |
| Teste isolado - Qwen 3B | 1 par; RAG: 6,52 s | [1794484834_a3556d](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/evidencias/experimento_exp_1794484834_a3556d.json) |
| Simulação 1 | 10 pares; mock=true; tempo artificial | [1794315318_a63179](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/evidencias/experimento_exp_1794315318_a63179.json) |
| Simulação 2 | 10 pares; mock=true; tempo artificial | [1794315630_f1e172](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/evidencias/experimento_exp_1794315630_f1e172.json) |

**Controles:** histórico limpo por pergunta/modo e alternância A/B e B/A. E6 registra temperatura 0, contexto de 16.384 tokens e limite de 1.024 tokens gerados. Todas as baterias usam embeddinggemma:300m, Ollama local e catálogo passeios no Supabase/pgvector.

**Limites:** as perguntas finais já foram reutilizadas; máquina, carga, rede, aquecimento e versões não foram uniformizados entre todas as rodadas. A comparação é exploratória. Esta revisão lê os arquivos locais, sem novas inferências nem verificação atual das páginas externas.

Fontes: JSONs vinculados acima; comparativo, protocolo e guia [R01-R03], na página 7.


## 2. Comparação quantitativa dos seis experimentos

**A = sem RAG; B = resposta final com RAG.** As métricas foram recalculadas com o mesmo gabarito congelado. ROUGE-1 e ROUGE-L medem sobreposição de palavras/sequências. O cosseno textual usa contagens de palavras e trigramas, sem IDF ou embeddings semânticos. Esses indicadores não comprovam veracidade.

### Qualidade textual e recuperação: A → B

| Teste | ROUGE-1 | ROUGE-L | Cosseno textual | Hit@K B |
| --- | --- | --- | --- | --- |
| E1 | 0,1872 → 0,3764 | 0,1628 → 0,3277 | 0,3689 → 0,5202 | 24/24 |
| E2 | 0,1872 → 0,3438 | 0,1628 → 0,2892 | 0,3689 → 0,4926 | 20/24 |
| E3 | 0,1826 → 0,3819 | 0,1468 → 0,3287 | 0,3204 → 0,5184 | 24/24 |
| E4 | 0,1485 → 0,3491 | 0,1226 → 0,2952 | 0,3310 → 0,4980 | 24/24 |
| E5 | 0,1872 → 0,3750 | 0,1628 → 0,3262 | 0,3689 → 0,5092 | 24/24 |
| E6 | 0,1826 → 0,3743 | 0,1468 → 0,3232 | 0,3204 → 0,5193 | 24/24 |

O RAG melhora os três indicadores nas seis baterias. E3 tem o maior ROUGE-1/ROUGE-L agregado; E1, o maior cosseno. Hit@K exige ao menos um código esperado: só 24/30 perguntas entram no denominador. E2 também tem 20/24 no corte comum Hit@3; o resultado não garante todos os documentos ou fatos necessários.

### Tempo total, prazo e sucesso técnico

| Teste | Mediana A | Mediana B | Média B | P95 B | B ≤ 5 s | Sucesso B |
| --- | --- | --- | --- | --- | --- | --- |
| E1 | 26,49 | 30,14 | 36,43 | 78,37 | 0/30 | 30/30 |
| E2 | 27,25 | 23,75 | 32,38 | 85,44 | 0/30 | 30/30 |
| E3 | 2,09 | 4,47 | 5,10 | 9,18 | 21/30 | 30/30 |
| E4 | 3,16 | 5,53 | 5,62 | 8,99 | 11/30 | 30/30 |
| E5 | 27,01 | 24,88 | 32,24 | 72,57 | 0/30 | 29/30 |
| E6 | 2,09 | 3,66 | 4,36 | 8,80 | 22/30 | 30/30 |

Tempos em segundos. A latência usa somente status ok: 30 por modo, exceto B de E5, com 29. O P95 usa interpolação linear na posição (n-1) × 0,95 dos tempos ordenados. “Até 5 s” usa todas as 30 tentativas. Todos os modos A têm 30/30 sucessos. Erros/saídas vazias recebem zero nas métricas textuais.

> E6 é a mais rápida: mediana de 3,66 s e média de 4,36 s; 22/30 respostas (73,3%) em até 5 s. Ainda há P95 de 8,80 s e máximo de 12,01 s. Em E5, FIN-09 termina com resposta incompleta e saída final vazia após 80,31 s; esse erro não entra na latência dos sucessos.

**Recorte das 20 finais:** E1 lidera ROUGE-1 (0,3841); E6 tem cosseno 0,5215, praticamente igual ao 0,5214 de E1, e mediana de 3,95 s. O maior ROUGE-1 muda em relação ao agregado, reforçando que não há um vencedor factual demonstrado só por essas métricas.

Fontes: seis baterias da página 3; gabarito [R04] e calculador [R05]. Agregados e 180 pares nos arquivos de evidências desta entrega.


## 3. O que mudou nos testes e por que mudou

| Experimento | Resultado e interpretação | Implicação para o produto |
| --- | --- | --- |
| E1 - Qwen 8B; K=3 / 0,3 | RAG eleva ROUGE-1 de 0,1872 a 0,3764 e recupera 24/24. Fornecer fichas reduz a dependência do conhecimento interno. | Referência textual útil, mas 30,14 s de mediana inviabilizam o prazo do chat. |
| E2 - Qwen 8B; K=5 / 0,5 | Hit cai a 20/24; faltam códigos esperados em AJU-05, AJU-06, FIN-08 e FIN-12. Um corte mais exigente pode excluir fichas pertinentes a perguntas amplas. | K e limiar mudam juntos: não se isola a causa. K=3 / 0,3 é a combinação mais favorável entre as duas testadas, sem prova de ótimo universal. |
| E3 - Qwen 3B; anterior | Menor gerador mantém alto resultado textual e chega a 4,47 s de mediana. Mesmo com Hit 24/24, erra horários da Catedral, dias da Feira do Guará e duração do Museu Nacional. | Melhor base leve anterior à validação; recuperar a ficha correta não garante leitura fiel. |
| E4 - Llama 3B; anterior | Hit 24/24, mas ROUGE-1 0,3491 e mediana 5,53 s. Em FIN-12, reconhece “entrada franca”, mas não confirma gratuidade. | Não mostra vantagem sobre E3 no agregado. Os fatos ainda dependem da interpretação do gerador. |
| E5 - Qwen 8B; validated | Seleciona locais e monta 12/30 respostas por campos, mas mantém 24,88 s de mediana e falha em FIN-09. | Validação não elimina o custo nem a possibilidade de falha da chamada ao modelo maior. |
| E6 - Qwen 3B; validated | Monta 12/30 saídas por campos, completa 30/30 e reduz a mediana para 3,66 s. ROUGE-1 cai de 0,3819 (E3) a 0,3743; cosseno vai de 0,5184 a 0,5193. | Melhor equilíbrio observado para continuar o MVP; o resultado é do sistema completo, com recuperação, seleção e backend. |

### Exemplos que explicam o efeito da validação

**AJU-01, entrada no MAB:** em E6, o rascunho diz que o preço não consta, embora a ficha registre R$ 0 e entrada gratuita. A resposta final por campos informa gratuidade: há correção observável na mesma execução. **FIN-05, Feira do Guará:** E3 dizia segunda a domingo; em E6, rascunho e final já dizem quarta a domingo. Essa melhora não pode ser atribuída só à montagem final.

**FIN-13, duração do Museu Nacional:** E3 inventa uma hora; em E6, rascunho e final reconhecem o campo desconhecido. Reformular uma resposta já correta também pode reduzir ROUGE, sem piorar a factualidade.

> Com e sem LLM: as doze saídas montadas por campos ainda passam pela chamada à LLM antes da substituição. Não houve bateria completa de recuperação + campos sem geração. A política selected existe no código, mas não tem bateria isolada preservada. São possibilidades para a próxima rodada, não resultados já medidos.

Fontes: JSONs de todas as baterias; análise qualitativa E6 [R06]; executor e regras factuais [R05/R07].


## 4. Escolha para o MVP e limites de qualidade

> Escolha: E6 como base para continuar o MVP.qwen2.5:3b + embeddinggemma:300m (768 dimensões) + K=3 / limiar 0,3 + política validated (local-campos-v2). Motivos: menor mediana/média, 30/30 sucessos, Hit@3 de 24/24 e tratamento por campos nas consultas cobertas.

### O agregado esconde o gargalo das recomendações

| Tipo em E6 | N | Mediana B | P95 B | Até 5 s |
| --- | --- | --- | --- | --- |
| Fatos locais | 10 | 3,20 s | 3,66 s | 10/10 |
| Restrições combinadas | 8 | 6,26 s | 10,96 s | 1/8 |
| Informação ausente | 6 | 2,66 s | 3,01 s | 6/6 |
| Fora do catálogo | 6 | 4,52 s | 4,97 s | 5/6 |

Sete das oito recomendações com restrições passam de 5 s; a outra violação é AJU-10, com 5,03 s. Em E6, as medianas de recuperação e chamada ao modelo são 0,59 s e 3,11 s; nas restrições, 0,61 s e 5,48 s. As medianas dos componentes não precisam somar a do total. A mediana global abaixo de 5 s não aprova integralmente o RNF07.

### Erros ainda presentes nas respostas finais de E6

| Caso | Problema observado e evidência |
| --- | --- |
| AJU-06 | Afirma adequação infantil do Museu Nacional; PSS-011 tem esse campo desconhecido. |
| AJU-09 / 10 | Expande MASP incorretamente e não corrige bem a premissa; sugere aplicativo de viagens para metrô Brasília-Paris. |
| FIN-08 | Confunde o orçamento de R$ 15 com a entrada do Parque Olhos d’Água, gratuita no cadastro. |
| FIN-11 / 12 | Omite Pedra Fundamental já recuperada; altera os horários do Espaço Lucio Costa em recomendação livre. |

**Avaliação humana:** os rótulos históricos de E1 registram 16/51 afirmações corretas sem RAG e 67/67 com RAG; 19/30 e 0/30 perguntas com afirmações sem suporte. Isso não valida as novas rodadas. E2/E6 têm notas humanas pendentes; a conferência acima é exploratória. A planilha mestra mistura 60 linhas com 22 campos e 182 com 20; IDs cegos não comprovam cegamento, pois os CSVs expõem o modo.

### Condições para homologar o produto

Corrigir fatos sem suporte nas recomendações e revisar fontes; concluir avaliação humana comum entre candidatos; medir perguntas inéditas e rodadas repetidas com máquina, carga e versões identificadas. Testar a resposta por campos antes da geração e variar K/limiar separadamente. Acompanhar precisão por afirmação, atendimento de todas as restrições, abstenção, P95 e proporção até 5 s.

Fontes: pacote E6, análise qualitativa [R06], configuração [R08] e planilhas históricas. Os preços/horários citados são os registros preservados, sem nova verificação externa.


## 5. Conclusão, reprodução e links do projeto

O mínimo de quatro testes foi superado: **seis baterias completas**, mais piloto, teste isolado e duas simulações identificadas. O RAG melhora a aderência textual nas seis baterias; E6 oferece o melhor equilíbrio observado para o MVP. A escolha é acompanhada de pendências de qualidade e desempenho, sem afirmar “zero alucinações” ou homologação plena.

### Rastreabilidade e reprodução

E6 registra commit **f2a8779 / PR #20**, macOS 26.6 arm64, Python 3.14.6 e Ollama 0.32.5. O catálogo manteve 138 registros publicados e indexados, com hash igual antes/depois. O gabarito usa SHA-256 normalizado em LF; o resumo recalculado inclui também o hash binário da cópia CRLF do Windows.

Para uma nova execução: ativar a .venv, iniciar Ollama, configurar qwen2.5:3b e o catálogo passeios conforme o guia, e usar uma pasta de saída inédita. O exemplo abaixo não foi executado para esta revisão.

> python -m backend.experiments.run_comparison  --all --k 3 --threshold 0.3 --rag-policy validated  --questions-file documentos/semana-3/experimento2-3b/perguntas_experimento.json  --output-dir documentos/semana-3/nova-rodada  --csv-file documentos/semana-3/nova-rodada/avaliacao.csv

### Referências clicáveis

| Ref. | Documento / conjunto | Localização |
| --- | --- | --- |
| R00 | [Repositório oficial](https://github.com/aleesousa/BsBora) | github.com/aleesousa/BsBora |
| R01 | [Comparativo geral de experimentos](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/comparativo_geral_experimentos_metricas.md) | documentos/ |
| R02 | [Protocolo e critérios de avaliação](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/protocolo_avaliacao_e_gabarito.md) | documentos/ |
| R03 | [Guia de execução dos experimentos](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/guia_execucao_experimentos.md) | documentos/ |
| R04 | [Perguntas e gabarito congelados](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/experimento2-3b/perguntas_experimento.json) | documentos/ |
| R05 | [Executor e código das métricas](https://github.com/aleesousa/BsBora/tree/main/backend/experiments) | backend/ |
| R06 | [Conferência qualitativa de E6](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/experimento2-3b/analise_qualitativa.md) | documentos/ |
| R07 | [Regras de seleção e montagem factual](https://github.com/aleesousa/BsBora/blob/main/backend/grounding.py) | backend/ |
| R08 | [Configuração, versões e hashes de E6](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/experimento2-3b/configuracao_execucao.json) | documentos/ |
| R09 | [Código histórico avaliado em E6](https://github.com/aleesousa/BsBora/tree/f2a877933bd1c6b1b894cb35d4ee21aef82d6b81) | commit f2a8779 |
| R10 | [Entrega e demonstrações da Semana 2](https://github.com/aleesousa/BsBora/tree/main/documentos/semana-2/Entrega) | documentos/ |

**Evidências complementares:** evidencias/metricas_por_pergunta.csv contém os 180 pares das seis baterias; metricas_consolidadas.csv, resumo_recalculado.json e inventario_execucoes.csv preservam agregados, recortes, denominadores e hashes. Os doze JSONs originais estão vinculados na página 3.

O gerador fontes/gerar_relatorio_semana3.py republica o PDF e a versão textual sem chamar modelos ou banco. Os links foram montados a partir do remoto origin e dos caminhos locais; sua disponibilidade externa não foi revalidada. A apresentação mantém a capa institucional e a estrutura da Semana 2.


## Endereços completos das referências

- [R00 - Repositório oficial](https://github.com/aleesousa/BsBora)
- [R01 - Comparativo geral de experimentos](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/comparativo_geral_experimentos_metricas.md)
- [R02 - Protocolo e critérios de avaliação](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/protocolo_avaliacao_e_gabarito.md)
- [R03 - Guia de execução dos experimentos](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/guia_execucao_experimentos.md)
- [R04 - Perguntas e gabarito congelados](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/experimento2-3b/perguntas_experimento.json)
- [R05 - Executor e código das métricas](https://github.com/aleesousa/BsBora/tree/main/backend/experiments)
- [R06 - Conferência qualitativa de E6](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/experimento2-3b/analise_qualitativa.md)
- [R07 - Regras de seleção e montagem factual](https://github.com/aleesousa/BsBora/blob/main/backend/grounding.py)
- [R08 - Configuração, versões e hashes de E6](https://github.com/aleesousa/BsBora/blob/main/documentos/semana-3/experimento2-3b/configuracao_execucao.json)
- [R09 - Código histórico avaliado em E6](https://github.com/aleesousa/BsBora/tree/f2a877933bd1c6b1b894cb35d4ee21aef82d6b81)
- [R10 - Entrega e demonstrações da Semana 2](https://github.com/aleesousa/BsBora/tree/main/documentos/semana-2/Entrega)
