# Planilha completa de TESTES

**Material exclusivo para desenvolvimento e testes. Não utilizar como catálogo oficial ou validado de produção.** Ver [avisos e arquivos](README.md).

[passeios_catalogo.xlsx](passeios_catalogo.xlsx) contém os 30 registros e as 17 colunas de `passeios_supabase.csv`, na mesma ordem, seguidas de `imagem_url` e `imagem_credito`: 19 colunas no total. As abas **Instrucoes** e **Dicionario** explicam o preenchimento.

Os dois campos de imagem começam vazios e estão destacados. Categorias, ambientes e valores booleanos têm listas de seleção. Os dados disponíveis no CSV foram preservados, incluindo os campos ainda não confirmados e `publicado = false`.

## Editar a planilha de testes

1. Preencher `imagem_url` com uma URL HTTPS pública que abra diretamente a imagem. Deixar vazio quando ainda não houver foto.
2. Preencher `imagem_credito` com autor e licença quando aplicáveis.
3. Preservar o código associado a cada passeio e manter `publicado = false` durante os testes.
4. Salvar o Excel. Para testar uma importação, exportar somente a aba **Passeios** como CSV UTF-8, com datas `AAAA-MM-DD` e booleanos `true` ou `false`.

[passeios_catalogo.csv](passeios_catalogo.csv) é a exportação inicial com os mesmos cabeçalhos. Ele não acompanha automaticamente as alterações feitas no Excel.

## Testar a importação

O destino deve ser uma tabela de desenvolvimento ou teste com as 19 colunas da planilha. UUID e timestamps podem ser gerados pelo banco e não fazem parte do CSV. A criação da tabela e a integração do frontend não estão incluídas neste envio dos catálogos.

No Table Editor do Supabase, usar **Insert → Import Data from CSV** em uma tabela de teste já preparada. Conferir as 30 linhas, os nomes das colunas, o delimitador e os preços antes de importar. Campos opcionais vazios devem ser tratados como `NULL`. [Documentação de importação](https://supabase.com/docs/guides/database/import-data).

O código identifica cada passeio. Importar um CSV como novas linhas não substitui automaticamente os registros que já existem.

## Pendências preservadas

- Cinco passeios continuam com a região `Não confirmada`; nenhuma RA foi inferida.
- Duração e adequação infantil continuam sem preenchimento.
- Preços, regras, horários, acessibilidade, fontes e datas foram preservados do dataset, sem nova verificação factual.
- Os campos de imagem e crédito aguardam preenchimento manual.
