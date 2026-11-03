# Catálogo de TESTES preparado para o Supabase

**Uso exclusivo em desenvolvimento e testes. Este dataset não é um catálogo oficial ou validado para produção.** Os locais são reais; a preparação confere formato, sem confirmar as informações de visitação. Ver [avisos dos catálogos](README.md).

O arquivo [passeios_supabase.csv](passeios_supabase.csv) contém os 30 passeios do dataset enviado, com as 17 colunas do [modelo de importação](../modelo_passeios.csv). O formato corresponde à tabela `public.passeios` definida na [migração do projeto](../../../supabase/migrations/20261103000100_criar_catalogo_passeios.sql); realizar a importação somente em uma instância de desenvolvimento ou teste.

[passeios_origem.csv](passeios_origem.csv) é uma cópia integral do arquivo original. Ele preserva coordenadas, público, categorias múltiplas e os status de confirmação, que não têm colunas equivalentes na tabela atual. Esses status são rótulos de origem e não atestam uma nova revisão. Para testar o modelo de 17 colunas, importar somente `passeios_supabase.csv` na tabela de teste correspondente.

## Conversões realizadas

- `id_passeio` → `codigo`, preservando `PSS-001` a `PSS-030`. O banco gera o UUID e os timestamps.
- `descricao_curta` → `descricao`.
- `data_verificacao` → `verificado_em`, em formato `AAAA-MM-DD`.
- Preços sem `R$`, com ponto decimal e duas casas. O valor adulto informado foi copiado para `preco_minimo` e `preco_maximo`; não foi calculada uma faixa entre modalidades de ingresso. Essa limitação aparece em `regras_preco`.
- Categorias em minúsculas. Foi escolhida a primeira categoria da lista original que tem equivalente no banco: `cultura`, `natureza`, `gastronomia`, `esporte` ou `entretenimento`. `Esportes` virou `esporte`; sem categoria equivalente, foi usado `outros`. Assim, `Religioso` e listas contendo apenas `Ar livre` ficaram como `outros`. As classificações podem ser revistas pela equipe antes da publicação.
- `ambiente` foi preservado, independentemente da categoria principal.
- Os cinco registros sem RA receberam o marcador explícito `Não confirmada`, pois a tabela exige texto preenchido. Esse marcador não é uma Região Administrativa real e não representa uma localização inferida. Confirmar e substituir antes de publicar esses registros.
- `adequado_criancas` e `duracao_estimada_minutos` ficaram vazios, representando `NULL`. A etiqueta `familia` do dataset não foi convertida em confirmação de adequação infantil.
- Todos os registros receberam `publicado = false`.

Nomes, descrições, endereços, horários, ambientes, informações de acessibilidade, fontes e datas foram preservados. Esta preparação valida formato e compatibilidade com a estrutura SQL local; não verifica a exatidão das informações dos locais nem confirma o esquema do banco remoto.

## Regiões que precisam de confirmação

| Código | Passeio |
| --- | --- |
| PSS-006 | Ponte JK |
| PSS-009 | Parque Nacional de Brasília (Água Mineral) |
| PSS-017 | MAB Museu de Arte de Brasília |
| PSS-022 | Zoológico de Brasília |
| PSS-024 | Catetinho |

Há também 14 fontes que apontam para pesquisas do Google. Os links originais foram mantidos; revisar as evidências antes de publicar os passeios.

## Importação em ambiente de testes

1. Usar um projeto de desenvolvimento ou teste com a tabela já preparada, conforme o [guia do banco](../../../supabase/README.md). A criação de estruturas não faz parte deste envio dos catálogos.
2. Abrir **Table Editor → passeios → Insert → Import Data from CSV** e selecionar `passeios_supabase.csv`.
3. Conferir os 30 registros na prévia. Os campos vazios de duração e adequação infantil devem ser tratados como `NULL`; não preencher com `0` ou `false`. `publicado` deve permanecer `false`.
4. Importar, conferir o resultado do teste e manter `publicado = false`. Uma eventual promoção para uso real exige uma revisão separada dos dados.

O arquivo se destina à primeira carga. Se os códigos já estiverem cadastrados, editar os registros existentes: uma nova inserção com o mesmo `codigo` viola a restrição de unicidade.

## Conferência local

Foram conferidos: leitura completa do CSV gerado, cabeçalho igual ao modelo, 30 códigos únicos, campos obrigatórios preenchidos, categorias e ambientes permitidos, preços não negativos, ordem dos limites de preço, datas ISO, formato dos links e preservação dos campos de origem correspondentes. A cópia original também foi comparada byte a byte com o arquivo enviado.
