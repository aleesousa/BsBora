# metricas-2

Rodada real `exp_1794341646_450470`: 30 perguntas e 60 resultados, com K=5 e limiar=0,5.

Erros técnicos: 0. Respostas vazias: 0. As notas humanas de `avaliacao.csv` aguardam preenchimento.

## Documentos

- [Comparação com a rodada anterior](comparacao_metricas.md)
- [Métricas por pergunta](metricas.csv)
- [Resumo das métricas](resumo_metricas.json)
- [Comparação por pergunta](comparacao_por_pergunta.csv)
- [Planilha para avaliação humana](avaliacao.csv)
- [Guia para o avaliador](guia_avaliacao.md)
- [Evidências integrais](./experimento_exp_1794341646_450470.json)
- [Relatório com as respostas](./relatorio_exp_1794341646_450470.md)
- [Perguntas e gabarito desta execução](perguntas_experimento.json)
- [Configuração e ambiente, sem credenciais](configuracao_execucao.json)
- [Log da execução](execucao.log)
- [Referência anterior e métricas recalculadas](referencia_anterior/)
- [Inventário de arquivos e hashes](arquivos_sha256.csv)

## Reproduzir

Na raiz do projeto, com a `.venv` ativada e o Ollama em execução, use uma pasta de saída nova:

```sh
python -m backend.experiments.run_comparison --all --k 5 --threshold 0.5 --questions-file documentos/semana-3/metricas-2/perguntas_experimento.json --output-dir NOVA_PASTA --csv-file NOVA_PASTA/avaliacao.csv
```

Configure `SUPABASE_CATALOG_TABLES=passeios` apenas no ambiente dessa execução para usar a mesma fonte. A rodada não mudou o `.env`, o catálogo nem o índice.

As métricas desta pasta são automáticas. Use o guia de avaliação para produzir a revisão humana; não reaproveite notas das respostas antigas.
