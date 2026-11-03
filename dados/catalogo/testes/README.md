# Catálogos de teste do BsBora

**Todos os catálogos desta pasta são destinados exclusivamente a testes de dados, planilhas, filtros e importação. Não constituem o catálogo oficial ou validado para produção.**

Os registros citam locais reais, mas preços, horários, acessibilidade, regiões e fontes ainda precisam de revisão. O uso em testes não significa que os locais sejam fictícios. Os campos de verificação do arquivo original foram preservados como dados de origem e não representam uma nova validação pela equipe.

## Arquivos

| Arquivo | Finalidade |
| --- | --- |
| [passeios_catalogo.xlsx](passeios_catalogo.xlsx) | Planilha de testes com 30 passeios, 19 colunas, instruções e dicionário. Imagens e créditos para preenchimento manual. |
| [passeios_catalogo.csv](passeios_catalogo.csv) | Versão inicial da planilha completa para testar importação. |
| [passeios_supabase.csv](passeios_supabase.csv) | Catálogo de testes com as 17 colunas do modelo atual. |
| [passeios_origem.csv](passeios_origem.csv) | Cópia integral do dataset que originou os testes, preservada para rastrear as conversões. |
| [imagens_passeios.csv](imagens_passeios.csv) | Modelo alternativo de teste para preencher somente URLs e créditos, identificado por código. |

Os arquivos normalizados têm `publicado = false`. Os campos de imagem começam vazios. Duração e adequação infantil continuam sem informação, e cinco registros mantêm o marcador de RA `Não confirmada`.

## Uso

- Abrir o Excel e consultar a aba **Instrucoes**, que identifica o material como teste.
- Preencher as imagens, quando necessário, sem alterar os códigos dos passeios.
- Depois de editar o Excel, exportar somente a aba **Passeios** como CSV UTF-8. O CSV inicial não acompanha automaticamente as alterações do Excel.
- Realizar eventuais importações somente em ambiente de desenvolvimento ou teste. A importação não cria tabelas nem atualiza registros existentes automaticamente.

Este envio contém somente os catálogos e sua documentação. Não inclui alterações no site, migrações SQL ou execução de operações no Supabase.

Guias: [planilha completa](CATALOGO-COMPLETO.md), [conversões do dataset](IMPORTACAO.md) e [preenchimento de imagens](IMAGENS.md).
