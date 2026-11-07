# Plano de entregas — Base de conhecimento e primeiro RAG

[← Semana 2](../README.md) · [Índice da entrega](README.md)

**Data de referência:** 05/11/2026. **Prioridade:** qualidade da recuperação, fundamentação e rastreabilidade das fontes.

Este plano parte da inspeção do código e da documentação local. Não comprova uma nova execução do Supabase/Ollama nem uma nova validação dos dados. As atividades pendentes abaixo são trabalho a realizar; a criação deste documento não as conclui.

## Requisitos e evidências de conclusão

| Requisito | Situação observada | Evidência necessária para fechar a entrega |
| --- | --- | --- |
| Base de conhecimento curada | Há catálogo, levantamento de fontes e evidências por campo, com níveis diferentes de verificação. | Recorte aprovado, critérios de inclusão, campos revisados, lacunas e versão da base. |
| Mínimo de 20 documentos-fonte | O inventário versionado reúne 20 documentos distintos, consultados em 03/11/2026, com URL, cópia local e hash SHA-256. | [Inventário das fontes](evidencias/inventario-fontes.csv), acompanhado das limitações de cada registro. |
| Descrição do chunking | Um documento de busca por passeio está implementado. | [Estratégia](estrategias-rag.md) e exportação dos documentos do recorte final. |
| Descrição dos embeddings | Há modelo local, dimensão, prefixos, hashes e versões implementados. | Perfil da execução final e resultados da avaliação. |
| Implementação de banco vetorial | Existem migrações, indexador e busca por cosseno com pgvector; há aplicação remota registrada no guia do backend. | Registro da indexação final, cobertura, versões e consulta reproduzível. |
| Consulta submetida ao sistema | CLI e endpoint de recuperação disponíveis. | Requisição ou comando exato, data da execução e parâmetros. |
| Recuperação relevante | Existem verificações de integração pontuais. | Chunks ordenados, pontuações e comparação com os relevantes esperados. |
| Resposta fundamentada | O chat recebe evidências recuperadas; referências gerais ainda precisam ser implementadas. | Resposta cujas afirmações sejam sustentadas pelos trechos recuperados. |
| Evidência das fontes | Metadados preservam URL e data; roteiro e cinema expõem referências específicas. | Ligação verificável entre afirmação, trecho, documento e fonte, inclusive sem roteiro. |
| Diagrama de arquitetura | Consolidado em [arquitetura e pipeline](arquitetura-pipeline.md). | Diagrama coerente com os componentes executados na demonstração. |
| Pipeline de ingestão | Exportação, vetorização e sincronização implementadas a partir do catálogo publicado. | Etapas manuais e automatizadas documentadas e execução final registrada. |

## Base inicial e recorte da entrega

O [levantamento de locais fixos](../../../dados/catalogo/locais-fixos/README.md) contém 185 locais: 137 preservados da origem e 48 novos. Foram pesquisados campos de 20 registros originais; 117 herdados ainda não tiveram nova consulta. O status `parcial` não valida uma linha inteira.

O [catálogo de testes](../../../dados/catalogo/testes/README.md) contém 30 passeios e não constitui uma base validada para produção. Ter URLs e datas preenchidas não substitui a revisão. A exportação local `dados/busca/documentos.json` registra 10 documentos da tabela `passeios`; isso é um retrato de integração, não a comprovação dos 20 documentos-fonte.

Selecionar inicialmente **20–30 passeios** com diversidade de atividades e regiões, conforme a disponibilidade de evidências. Esse tamanho é uma proposta de recorte, enquanto o mínimo de 20 documentos-fonte é requisito da entrega.

Para cada passeio selecionado:

1. Conferir descrição, endereço e condições que serão usadas nas respostas contra o conteúdo consultado.
2. Registrar fontes por campo quando houver mais de uma origem; preservar conflitos e informações ausentes.
3. Revisar preços e horários antes de tratá-los como atuais. Não usar informações históricas como confirmação de condições vigentes.
4. Manter preço desconhecido como desconhecido; não inferir acessibilidade ou adequação infantil.
5. Mapear os campos do levantamento para o esquema do catálogo. Em particular, `preco_minimo_brl` do levantamento representa referência de entrada regular adulta e não pode ser convertido automaticamente em menor preço possível.
6. Publicar somente registros revisados e guardar a versão do recorte utilizado na avaliação.

## Inventário de documentos-fonte

Um documento-fonte é uma página, PDF, arquivo ou outro conteúdo de origem identificável. O registro normalizado é a ficha construída pela equipe; o chunk é a unidade enviada à recuperação. São contagens diferentes: 20 passeios ou 20 chunks não garantem 20 documentos-fonte.

Adotar a contagem conservadora de **pelo menos 20 documentos distintos realmente consultados e utilizados no recorte**. Não contar a mesma página várias vezes por sustentar vários locais, nem variantes de URL e cópias do mesmo conteúdo como documentos adicionais. Um arquivo com muitos registros não deve virar várias fontes apenas por ter sido dividido em chunks.

O inventário versionado está disponível em [evidencias/inventario-fontes.csv](evidencias/inventario-fontes.csv), com os campos:

| Campo proposto | Finalidade |
| --- | --- |
| `source_id` | Identificador estável do documento-fonte. |
| `titulo`, `instituicao`, `tipo` | Identificação e natureza do conteúdo. |
| `url_original`, `url_canonica` | Localização consultada e referência para deduplicação. |
| `consultado_em` | Data da consulta; não equivale à data de atualização da fonte. |
| `arquivo_local`, `sha256` | Cópia utilizada e integridade, quando disponível. |
| `status_captura`, `limitacoes` | Captura integral, trecho ou indisponibilidade; problemas encontrados. |

Criar também uma relação de evidências, por exemplo `evidencias-fontes.csv`, com `source_id`, `codigo_passeio`, `campo`, `trecho_evidencia`, `localizador` e `observacao`. O localizador pode ser seção, página de PDF ou caminho de campo de um arquivo. O vínculo com os chunks pode ser registrado em `vinculos-chunks.csv`, com `document_id`, `source_id` e campos sustentados.

O inventário de documentos-fonte foi produzido e versionado. A relação detalhada por campo e os vínculos com chunks continuam como próximos artefatos. Reaproveitar o [arquivo de evidências existente](../../../dados/catalogo/locais-fixos/evidencias.csv), preservando a distinção entre pesquisa, herança da origem e normalização editorial. Link sem conteúdo consultado não comprova o suporte de uma afirmação.

## Rastreabilidade das respostas

A cadeia desejada é:

**Afirmação → trecho recuperado → `document_id` → campo e documento-fonte → URL, localizador e data de consulta.**

O código já preserva `fonte_url` e `verificado_em` nos metadados dos documentos. O contrato atual do chat, em [contracts.py](../../../backend/contracts.py), inclui fontes nas etapas do roteiro e `cinema_references`, mas não uma coleção geral de citações para respostas informativas sobre lugares fixos.

Próximo incremento proposto:

- Retornar referências gerais com identificador do documento recuperado, trecho de suporte e procedência preenchida pelo servidor.
- Associar as afirmações às referências e verificar que seus identificadores pertencem às evidências da consulta.
- Distinguir documentos recuperados de documentos efetivamente utilizados. A presença no contexto não prova uso nem suporte.
- Conferir o suporte semântico das afirmações na avaliação; validar identificadores por código não basta.
- Informar ausência de evidência quando os dados não permitirem responder, inclusive para um campo ausente em passeio relevante.

Não há implementação desse contrato geral nesta atualização documental. O mapeamento por campo e as cópias das fontes também devem acompanhar a demonstração; exibir uma URL isolada não resolve toda a rastreabilidade.

## Ordem de execução

| Etapa | Ação | Condição para avançar |
| --- | --- | --- |
| 1 | Inventariar fontes e selecionar o recorte. | Pelo menos 20 documentos distintos com conteúdo consultado e vínculo com os passeios escolhidos. |
| 2 | Revisar e normalizar os passeios. | Campos confirmados separados de ausências, conflitos e estimativas. |
| 3 | Publicar e indexar a base final. | Contagem publicada igual à indexada, perfil válido e versão registrada. |
| 4 | Preparar as perguntas e suas evidências esperadas. | Conjunto dividido entre ajuste e avaliação, sem usar os casos finais na calibração. |
| 5 | Completar referências gerais e avaliar a recuperação e as respostas. | Resultados medidos, suporte por afirmação conferido e falhas registradas. |
| 6 | Executar e empacotar a demonstração. | Consulta, recuperação, resposta e fontes acessíveis e reproduzíveis. |

A preparação das perguntas pode começar durante a curadoria, mas os resultados esperados devem ser fechados sobre a versão final da base. A equipe ainda precisa definir responsáveis pelas atividades. Interface, novos agentes e serviços adicionais não são prioridade desta entrega.

## Critério de encerramento

- [ ] Base final identificada e revisada, com limitações documentadas.
- [x] Pelo menos 20 documentos-fonte distintos comprovados em inventário versionado.
- [ ] Vínculo completo entre cada documento-fonte e todo o conteúdo recuperável.
- [ ] Chunking, embeddings e banco vetorial descritos e coerentes com a execução.
- [ ] Conjunto de pelo menos 20 perguntas, parâmetros e resultados registrados.
- [ ] Recuperação e fundamentação avaliadas separadamente.
- [ ] Demonstração com fontes, incluindo caso sem evidência suficiente.
- [ ] Diagramas e pipeline atualizados conforme a execução final.
- [ ] Artefatos finais disponíveis para a equipe, sem depender apenas de arquivos locais ignorados pelo Git.
