# Entrega - Semana 3: comparação LLM × RAG

Relatório de 7 páginas, consolidado em 13/11/2026, seguindo a apresentação da Semana 2.
A primeira página é a capa e a segunda é o sumário; as cinco restantes reúnem o conteúdo.
Inclui seis baterias completas, doze execuções únicas e a escolha de E6 como base
para continuar o MVP, com limites de qualidade e desempenho explícitos.

| Arquivo | Conteúdo |
| --- | --- |
| [Relatório em PDF](BsBora_Semana_3.pdf) | Documento final com sumário navegável, comparações, metodologia, exemplos, arquitetura e referências. |
| [Versão textual](entregavel-semana-3.md) | Conteúdo do relatório para revisão e manutenção. |
| [Métricas consolidadas](evidencias/metricas_consolidadas.csv) | Agregados por bateria e modo, incluindo P95 e proporção até 5 s. |
| [Métricas por pergunta](evidencias/metricas_por_pergunta.csv) | Os 180 pares reais das seis baterias: respostas, gabarito, métricas, tempo e status. |
| [Resumo recalculado](evidencias/resumo_recalculado.json) | Método, denominadores, recortes e configuração das execuções. |
| [Inventário das execuções](evidencias/inventario_execucoes.csv) | Doze IDs únicos, caminhos e hashes dos JSONs originais. |
| [Gerador do relatório](fontes/gerar_relatorio_semana3.py) | Recalcula e publica sem novas chamadas ao modelo ou ao banco. |

As evidências e os relatórios históricos da pasta superior foram preservados.
O PDF da pasta de entrega e a cópia em `output/pdf/` têm conteúdo idêntico.

Para reproduzir, na raiz do projeto, com `reportlab` e `pymupdf` instalados:

```powershell
.\.venv\Scripts\python.exe documentos/semana-3/Entrega/fontes/gerar_relatorio_semana3.py
```

O gerador utiliza o banner institucional extraído do PDF modelo e preservado em
`fontes/capa_institucional.jpeg`. Usa Arial quando disponível e fontes padrão
como alternativa. Requer os JSONs originais e o gabarito congelado da Semana 3.
