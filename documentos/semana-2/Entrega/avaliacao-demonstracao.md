# Avaliação e demonstração do primeiro RAG

[← Semana 2](../README.md) · [Índice da entrega](README.md) · [Plano de entregas](plano-entregas-rag.md)

**Referência:** 05/11/2026. Este documento define o protocolo a executar; não apresenta resultados novos.

## Ponto de partida

O [guia do backend](../../../backend/README.md) registra verificações de integração com 10 passeios: consultas sobre Catedral e Parque da Cidade recuperaram os registros correspondentes, e uma pergunta sobre receita de bolo retornou `no_match`. O relatório local `dados/busca/verificacao_recuperacao.json` tem três casos de recuperação e duas interações de chat.

Esse relatório comprova um fluxo pontual registrado, não a qualidade sistemática da recuperação. Ele é ignorado pelo Git, assim como as exportações e os vetores de `dados/busca`; a entrega não deve depender apenas da existência desses arquivos em uma máquina. Não houve nova execução nesta atualização documental.

## Conjunto de perguntas

Preparar **pelo menos 20 perguntas** com respostas e documentos relevantes definidos pela equipe antes da avaliação final. Esse número é uma proposta de protocolo da equipe, separada do requisito de 20 documentos-fonte.

Distribuição inicial sugerida:

| Tipo | Quantidade | O que verificar |
| --- | --- | --- |
| Nome exato e pergunta factual | 4 | Recuperação do passeio correto e do campo solicitado. |
| Paráfrases e intenção | 4 | Recuperação sem depender de repetição literal de termos. |
| Restrições combinadas | 4 | Região, ambiente e preço, somente quando sustentados pela base. |
| Continuação e mudança de assunto | 3 | Resolução de referência e abandono de contexto que ficou irrelevante. |
| Campo ausente | 2 | Passeio relevante não autoriza inventar a informação pedida. |
| Fora do domínio ou sem suporte | 3 | Rejeição de evidências irrelevantes e resposta sem invenção. |

Exemplos de formulação: “Qual é o endereço de [local revisado]?”, “Quero caminhar ao ar livre”, “E o horário desse lugar?” e uma pergunta fora do domínio. Substituir os exemplos e definir os resultados esperados a partir da base real; não presumir que todo local atende às restrições.

Separar os casos em **ajuste** e **avaliação final**, por exemplo 10 e 10. Evitar distribuir paráfrases quase idênticas entre os dois grupos. Usar o primeiro grupo para escolher limiar e quantidade de resultados; congelar os parâmetros antes de executar o segundo. Se os casos finais forem usados para corrigir o sistema, registrar isso e preparar uma nova avaliação independente.

Cada caso deve registrar `case_id`, grupo, consulta, histórico necessário, versão da base, documentos relevantes esperados, campos de suporte, expectativa de resposta e motivo de eventual abstenção. O avaliador precisa conhecer o conjunto relevante completo para calcular recall; se a anotação for parcial, declarar a limitação.

## Métricas e revisão das respostas

| Medida | Definição operacional |
| --- | --- |
| Hit@3 | Fração das consultas respondíveis com pelo menos um documento relevante entre os três primeiros. |
| Recall@3 | Documentos relevantes recuperados nos três primeiros divididos pelo total de relevantes anotados por consulta. |
| Precisão dos retornados | Documentos relevantes retornados divididos pelo total efetivamente retornado. Retorno vazio tem medida não aplicável e deve ser contado separadamente. |
| Abstenção correta | Fração dos casos sem suporte em que o sistema reconhece a falta de evidência. |
| Abstenção indevida | Fração dos casos respondíveis em que o sistema deixa de responder por falta de evidência. |
| Fundamentação | Afirmações factuais sustentadas pelos trechos recuperados divididas pelo total de afirmações factuais verificáveis. |
| Cobertura de referências | Afirmações factuais com referência válida e pertinente divididas pelo total de afirmações que exigem fonte. |
| Latência | Tempo da recuperação separado do tempo de geração da resposta. |

Relatar recuperação sobre os casos respondíveis e abstenção sobre os casos sem suporte. Uma consulta pode recuperar o passeio correto e ainda não ter evidência para responder a um campo ausente. Classificar esse caso explicitamente. Falhas de infraestrutura e índice incompleto devem aparecer à parte, sem serem contadas como abstenção correta.

Revisar manualmente afirmações sobre preço, horários, acessibilidade e adequação infantil. Uma referência válida pode apontar para um trecho que não sustenta a afirmação; a conferência deve avaliar o conteúdo. Não atribuir pontuação de fundamentação a uma resposta sem afirmações factuais; registrar como não aplicável.

Antes da avaliação final, registrar as metas numéricas adotadas pela equipe. Elas ainda não foram definidas neste plano. O relatório deve mostrar denominadores, resultados por caso e falhas, mesmo quando as metas não forem atingidas. Testes de contratos com serviços simulados complementam essa análise e não a substituem.

## Pré-requisitos da demonstração

1. Congelar o recorte curado e o inventário de pelo menos 20 documentos-fonte.
2. Configurar Supabase e Ollama conforme o [guia de execução](../../../COMO_RODAR.md) e o [guia do backend](../../../backend/README.md).
3. Conferir as migrações necessárias do índice e da busca. Não reaplicar indiscriminadamente todas as migrações sobre um projeto já configurado.
4. Para isolar o caminho vetorial, selecionar uma tabela: `SUPABASE_CATALOG_TABLE=passeios` e `SUPABASE_CATALOG_TABLES=passeios`, ou ambas com `passeios_catalogo`, conforme a base escolhida. Usar `CATALOG_SOURCE=supabase`.
5. Manter a base estável durante a medição e registrar a configuração efetiva. O padrão do código é até três documentos e limiar 0,3; o relatório anterior usou 0,5.

Os comandos abaixo são instruções para execução futura, a partir da raiz do projeto. Não foram executados como parte desta documentação.

## Execução por terminal e API

### 1. Exportar e conferir os documentos

```sh
.venv/bin/python -m backend.search_documents --source supabase
```

Conferir contagem, identidades, conteúdo, metadados, fontes e datas. Verificar o vínculo com o inventário; o comando não faz curadoria das páginas originais.

### 2. Indexar e registrar a verificação

```sh
.venv/bin/python -m backend.index_catalog
```

Esse comando grava no Supabase e requer a configuração de escrita do servidor. Salvar a saída, conferir `stored_and_verified` e a cobertura da base. Para preparar vetores e SQL locais sem gravar no banco:

```sh
.venv/bin/python -m backend.index_catalog --prepare-only
```

O modo de preparação não comprova que os vetores foram armazenados remotamente. Mais detalhes e parâmetros estão no guia do backend.

### 3. Inspecionar a recuperação sem geração

```sh
.venv/bin/python -m backend.retrieval "Qual é o endereço da Catedral Metropolitana de Brasília?" --match-count 3 --min-similarity 0.3
```

A pergunta é um exemplo e depende de o local fazer parte da base revisada. O limiar do exemplo demonstra a opção do comando; substituir pelo parâmetro escolhido na calibração. Salvar o JSON completo com pergunta efetiva, status, método, documentos, conteúdo, metadados, pontuações, versões e tempo.

### 4. Submeter consultas por HTTP

Iniciar a API em um terminal:

```sh
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Em outro terminal, consultar a recuperação:

```sh
curl --fail-with-body http://127.0.0.1:8000/api/retrieve \
  -H 'Content-Type: application/json' \
  --data '{"message":"Qual é o endereço da Catedral Metropolitana de Brasília?","history":[]}'
```

Para demonstrar a resposta gerada, chamar `/api/chat` com o contrato completo:

```sh
curl --fail-with-body http://127.0.0.1:8000/api/chat \
  -H 'Content-Type: application/json' \
  --data '{"message":"Qual é o endereço da Catedral Metropolitana de Brasília?","history":[],"catalog_source":"supabase","catalog_table":"passeios","catalog_tables":["passeios"],"context":{"month":"2026-11","participants":1,"available_centavos":10000,"origin":"Plano Piloto","children":false,"free_dates":[]}}'
```

Adequar tabela/lista à configuração do backend e o mês ao momento da execução. O exemplo é informativo, sem dias livres para roteiro. O contrato atual ainda não retorna referências gerais para lugares fixos; esse incremento deve ser implementado antes de considerar concluída a demonstração de rastreabilidade.

Executar inspeção e chat sobre a mesma base congelada e com os mesmos parâmetros. Idealmente, o incremento de rastreabilidade deve registrar as evidências da própria chamada de chat, para que uma consulta separada não seja a única indicação do contexto utilizado.

## Roteiro de apresentação

Apresentar pelo menos um caso factual, uma paráfrase, um pedido com restrições, uma pergunta sobre campo ausente e uma consulta fora do domínio. Para cada caso:

1. Mostrar a consulta e a configuração efetiva.
2. Exibir os chunks recuperados, sua ordem, pontuação e procedência.
3. Mostrar a resposta do sistema.
4. Relacionar as afirmações aos trechos utilizados e abrir as fontes/cópias correspondentes.
5. Explicar lacunas ou abstenção quando não houver suporte.

Não preencher respostas, pontuações ou fontes com valores inventados para completar o relatório. Uma falha observada deve permanecer identificada junto da análise e do encaminhamento.

## Pacote de evidências proposto

Manter uma pasta versionada de entrega, por exemplo `documentos/semana-2/Entrega/evidencias/`, contendo:

- Inventário das fontes, relações por campo/chunk e base final ou referência acessível à sua versão.
- Perguntas separadas entre ajuste e avaliação, com anotações de relevância e suporte.
- Perfil da execução: data, revisão do código, base, modelos/digests disponíveis, dimensões, versões, limiar e quantidade de resultados.
- Saída da indexação e respostas reais de recuperação e chat, identificadas por caso.
- Revisão das afirmações e referências, métricas agregadas e limitações.
- Cópias das fontes ou indicação de onde a equipe pode acessá-las, com hashes e localizadores.

Essa pasta e seus resultados ainda precisam ser produzidos. Ao salvar a evidência final, não incluir credenciais ou cabeçalhos de autenticação. Um vídeo pode complementar os arquivos, mas não substitui consultas e resultados inspecionáveis.
