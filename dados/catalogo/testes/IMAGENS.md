# Planilha de TESTES para imagens

**Modelo para desenvolvimento e testes, sem publicação de dados em produção.** Ver [avisos dos catálogos](README.md).

[imagens_passeios.csv](imagens_passeios.csv) contém os códigos e nomes dos 30 passeios e duas colunas vazias para preencher fotos. É uma alternativa reduzida à [planilha completa de testes](passeios_catalogo.xlsx).

| Coluna | Preenchimento |
| --- | --- |
| `codigo` | Preservar o código existente para identificar o passeio. |
| `nome` | Referência para conferir se a foto corresponde ao local. |
| `imagem_url` | URL HTTPS pública que abre diretamente a imagem; deixar vazio quando não houver foto. |
| `imagem_credito` | Autor e licença da imagem, quando aplicáveis. |

O arquivo pode ser editado no Excel, Google Sheets ou LibreOffice e exportado como CSV UTF-8. Preservar os cabeçalhos e a relação entre código, nome e foto. Usar fotos próprias ou que permitam a utilização pretendida e preencher os créditos necessários.

Não usar links de pesquisa, páginas de compartilhamento ou URLs temporárias. O endereço deve abrir o arquivo da imagem.

Esta planilha reduzida não contém os campos obrigatórios do catálogo completo. Sua importação direta na tabela de passeios não atualiza os registros por código e pode gerar erros. Um fluxo de atualização específico precisa ser preparado separadamente para o ambiente de testes.

O envio destes catálogos não inclui migrações SQL, atualização do frontend ou alterações no Supabase.
