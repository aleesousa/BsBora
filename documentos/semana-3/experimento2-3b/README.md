# experimento2-3b — Qwen2.5:3b após o PR #20

Avaliação real das 30 perguntas em dois modos: sem RAG e com RAG, usando a
política `validated` (`local-campos-v2`). Configuração: K=3, similaridade mínima
0,3, temperatura 0, contexto 16384 e limite de 1024 tokens gerados.

O código avaliado é o merge do [PR #20](https://github.com/aleesousa/BsBora/pull/20),
commit `f2a877933bd1c6b1b894cb35d4ee21aef82d6b81`. O catálogo usado é `passeios`,
com Supabase real e Ollama local, sem simulação. A seleção usa a pergunta e os
metadados recuperados; o gabarito é usado apenas para avaliação.

Rodada `exp_1794493372_18c66b`, em 12/11/2026: **60/60 sucessos técnicos**,
nenhuma resposta vazia e **Hit@3 de 24/24**. O backend montou 12 das 30 respostas
com RAG. ROUGE-1 final: **0,3743**; cosseno textual final: **0,5193**; mediana de
latência com RAG: **3,66 s**. Houve correções nas consultas objetivas e erros
remanescentes nas recomendações, detalhados na análise qualitativa.

## Resultados e evidências

- [Análise das métricas e comparação com a rodada anterior](comparacao_metricas.md)
- [Conferência qualitativa exploratória](analise_qualitativa.md)
- [Métricas por pergunta, incluindo rascunho e resposta final](metricas.csv)
- [Resumo geral, por grupo e por tipo de pergunta](resumo_metricas.json)
- [Comparação por pergunta com a rodada anterior de Qwen2.5:3b](comparacao_por_pergunta.csv)
- [Comparação em JSON](comparacao_resumo.json)
- [Planilha para avaliação humana das 60 respostas finais](avaliacao.csv)
- [Guia para avaliação humana](guia_avaliacao.md)
- [Perguntas e gabarito congelados](perguntas_experimento.json)
- [Configuração, versões, digests, hashes e verificação de integridade](configuracao_execucao.json)
- [Catálogo publicado no início da execução](catalogo_antes.json)
- [Verificação inicial da recuperação e cobertura do índice](preflight_recuperacao.json)
- [Log completo da execução](execucao.log)
- [Resultados anteriores preservados e métricas recalculadas](referencia_anterior/)
- [Inventário SHA-256](arquivos_sha256.csv)
- [Conferência de integridade e consistência das evidências](verificacao_integridade.json)

Os arquivos `experimento_*.json` e `relatorio_*.md` nesta pasta contêm as
respostas integrais, prompts, documentos recuperados, tratamento aplicado pelo
servidor e comparação lado a lado.

Esta pasta reúne a comparação, os resultados e as evidências da rodada, seguindo
a organização de `metricas-2`, sem scripts Python locais. O cálculo das métricas
usou o gabarito congelado, inclusive na referência histórica.

## Interpretação

As métricas principais avaliam a resposta final do sistema. Nas consultas
cobertas, o backend monta essa resposta a partir dos campos do catálogo. As
métricas de `raw_response_text` são mostradas separadamente para avaliar o texto
original gerado pelo modelo com o contexto selecionado.

ROUGE e cosseno medem semelhança textual, sem comprovar veracidade. A análise
qualitativa é uma conferência feita pelo assistente, sem revisão humana
independente; as notas humanas em `avaliacao.csv` permanecem em branco. As
perguntas já foram utilizadas anteriormente, portanto esta comparação é
exploratória. As evidências históricas são preservadas sem alterações.

Validação técnica antes da rodada: 110 testes passaram nos módulos
`test_grounding.py`, `test_run_comparison.py` e `test_place_references.py`.
