# Catálogo de lugares fixos do DF

Pesquisa de **3 de novembro de 2026**, baseada no CSV fornecido pelo usuário. Mantém as **24 colunas originais**, na mesma ordem, e os identificadores existentes.

O resultado contém **185 locais: 137 preservados da origem e 48 novos**. Foram consultados novos dados para **20 registros originais**. O Eixão do Lazer foi retirado por representar uma atividade recorrente de fechamento da via, em vez de um lugar fixo. A origem completa, com 138 registros, permanece preservada.

## Arquivos para usar

| Arquivo | Conteúdo |
| --- | --- |
| `catalogo_locais_fixos.xlsx` | Excel com catálogo, novos locais, revisões, evidências, candidatos, exclusões, origem e cobertura por RA. |
| `catalogo_locais_fixos.csv` | Catálogo combinado com 185 registros. CSV UTF-8 com BOM, separado por vírgula, com campos textuais entre aspas quando necessário. |
| `somente_novos_locais.csv` | Os 48 novos locais, IDs PSS-139 a PSS-186. |
| `locais_revisados.csv` | Os 20 registros originais com algum campo consultado nesta pesquisa. |
| `evidencias.csv` | Valor, fonte e método por campo, distinguindo pesquisa, normalização editorial e herança da origem. |
| `candidatos_a_confirmar.csv` | 53 entradas fora da seleção principal: visitação/endereço insuficientes, unidades restritas, instituições sem perfil de atrativo ou equivalências a resolver. |
| `fora_do_catalogo.csv` | Registro excluído e justificativa. |
| `origem.csv` | Cópia integral do arquivo fornecido, sem alterações. |

Incluídos parques, museus, memoriais, equipamentos culturais e atrações permanentes. Não foram criadas entradas para shows, festas, festivais, feiras sazonais ou exposições temporárias. Equipamentos permanentes que recebem programação variável continuam identificados como lugares, com as condições de acesso que foi possível localizar. O marcador `Eventos` foi removido das categorias dos equipamentos herdados, mantendo as demais categorias.

## Como interpretar a qualidade

- `parcial`: houve consulta de pelo menos parte dos campos. **Não significa validação de toda a linha.** Os campos efetivamente pesquisados constam de `evidencias.csv`.
- `pendente`: registro preservado sem nova consulta; `data_verificacao` fica vazia. As marcações antigas permanecem consultáveis na origem.
- Campo vazio: informação não localizada ou não confirmada. Não significa entrada gratuita, falta de acessibilidade ou inadequação para crianças.
- `preco_minimo_brl`: foi mantida a convenção da origem, de **preço de referência da inteira/entrada regular adulta**. O nome do campo não representa, nesta entrega, o menor valor entre meias, gratuidades e dias promocionais. As diferenças estão em `regras_preco`; isso precisa ser considerado antes de usar o campo no cálculo de orçamento.
- `data_verificacao`: data da consulta nesta pesquisa, não data de atualização do conteúdo da fonte.
- `ra_confirmada=nao`: a RA pode ser classificação editorial do endereço, ainda sem confirmação específica de limites administrativos.
- Adequação infantil e público são classificações editoriais. Equipamentos infantis ou proposta educativa explícita sustentam os novos preenchimentos; não constituem certificação de segurança.

As coordenadas novas vêm do cadastro público de museus e da camada cartográfica oficial de **sedes administrativas** dos parques. Pontos de sede não equivalem necessariamente a portarias. Coordenadas conhecidamente inconsistentes foram omitidas; outros pontos declarados em cadastros ainda podem exigir conferência de localização. Coordenadas herdadas permanecem identificadas como não revalidadas.

Divergências de horário entre páginas oficiais foram registradas. Horários administrativos, de visitação e de atividades guiadas não foram automaticamente tratados como equivalentes. Duração não foi estimada por suposição; a nova duração preenchida é a do tour da CLDF, informada pela instituição. O Museu de Valores foi sinalizado com restrição à visitação presencial conforme informação indexada do Banco Central; sua página depende de JavaScript e não teve conteúdo integral renderizado na consulta.

O guia histórico do IBRAM, edição 2013/2014, foi usado para descrição/existência de quatro parques, cruzando os nomes com a listagem consultada em 2026. **Seus horários, preços e telefones antigos não foram adotados como atuais.** A visitação desses lugares permanece a confirmar.

## Fontes principais

- [Brasília Ambiental: fichas administrativas dos parques](https://www.ibram.df.gov.br/organizacao-administrativa-das-unidades-de-conservacao), [horários](https://www.ibram.df.gov.br/horario-de-funcionamento-dos-parques-ecologicos-do-df/) e [listagem de unidades](https://www.ibram.df.gov.br/listagem-de-unidades-de-conservacao/).
- [Visite Museus / Ibram](https://visite.museus.gov.br/estado-instituicoes/df/): cadastro declarado pelas instituições, filtrado para o DF e revisado para duplicações e perfil de visitação.
- [Camada cartográfica oficial de sedes de unidades de conservação](https://onda.ibram.df.gov.br/server/rest/services/IDE_Brasilia_Ambiental/Espacos_Territoriais_Especialmente_Protegidos_ETEPs/MapServer/2).
- Páginas próprias de operadores e instituições: ICMBio, Jardim Botânico, Zoológico, Correios, SESI Lab, Secec, tribunais, CLDF, SLU, Chapada Imperial e Nicolândia. Links específicos em cada registro e no arquivo de evidências.

`fontes/` guarda respostas públicas utilizadas e cópias disponíveis das páginas complementares. O manifesto registra também os downloads indisponíveis: nesses casos a pesquisa utilizou o conteúdo retornado pela consulta web. Os trechos do guia histórico indicam as páginas do PDF original.

## Regenerar e conferir

Com Python e as dependências de `requirements.txt` instaladas, executar `python gerar_catalogo.py`. O gerador lê somente os arquivos locais; não faz pesquisa automática na rede. As verificações cobrem preservação das 24 colunas, IDs únicos, contagens, leitura dos CSVs, pares de coordenadas, valores monetários dos novos registros e integridade do Excel, incluindo ausência de fórmulas introduzidas por dados externos.

Este é um levantamento de fontes disponíveis, sem garantia de exaustividade ou de abertura atual de todos os locais. **117 registros herdados ainda não tiveram nova consulta.** Não houve importação no Supabase nem alteração dos arquivos do catálogo usado pelo site. Os valores de status e as múltiplas URLs em `fonte_url` exigem mapeamento se o material for importado no esquema da aplicação.
