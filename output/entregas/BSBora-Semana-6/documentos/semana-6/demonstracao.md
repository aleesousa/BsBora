# Roteiro de demonstração da Semana 6

## Preparar os dados e validar o ambiente

- Escolha um passeio publicado e indexado, com fonte verificável, para demonstrar a recuperação vetorial no chat.
- Prepare um cartaz legível para uma data futura disponível no formulário e uma versão com um campo necessário cortado. Os cartazes da Semana 5 usavam datas de novembro e servem como referência para o novo ensaio. [Cartazes de teste da Semana 5](../semana-5/contrato_leitura_cartazes.md)
- Escolha uma origem aproximada e um evento com sessão compatível com o tempo de deslocamento. Calcule os orçamentos de aprovação e reprovação a partir dos valores obtidos no ensaio. O exemplo da Semana 5 usava ingresso de R$ 30 e transporte simulado de R$ 12. [Evidência da Semana 5](../semana-5/evidencia_demonstracao_multimodal.json)
- Abra o navegador e os logs da API. Confira as tabelas e o modelo configurados em `/api/health`. Use o mesmo ambiente nos dois fluxos principais.

## Gravar a jornada

1. **Consultar o chat.** Peça informações sobre o passeio escolhido. Mostre a resposta e a fonte no navegador. Em `/docs`, envie a mesma pergunta em `POST /api/retrieve`, com o texto em `message` e `history` vazio. Mostre o passeio recuperado e a similaridade. Localize no log `chat_response` o `request_id` da resposta do chat e confirme `model_called: true`.
2. **Analisar um cartaz.** Em **Planejar com custos**, informe data, origem, disponibilidade e orçamento e anexe a imagem. Mostre a sessão escolhida, o ingresso, o deslocamento estimado, o total e o saldo. Selecione uma opção aprovada e abra o detalhamento. Na evidência técnica, destaque os campos extraídos pelo OCR, o cruzamento com o catálogo e os resultados de Transporte e Financeiro. Se alguma etapa estiver ausente dos logs, inclua seu status e duração antes da gravação final.
3. **Repetir com um orçamento menor.** Use o mesmo cartaz e a mesma data. Confira que a interface informa o valor faltante e impede a inclusão da opção em **Meu mês**.
4. **Mostrar uma falha recuperável.** Envie uma imagem com preço ilegível e sem valor correspondente no catálogo. A interface deve pedir a informação faltante ou uma imagem mais nítida, com o total em aberto. Corrija a entrada e conclua uma nova consulta.

## Conferir antes da gravação

| Cenário | Resultado esperado |
| --- | --- |
| Cartaz inválido ou ilegível | Mensagem clara e nova tentativa disponível. |
| Origem ausente | Saldo parcial após o ingresso, se houver preço conhecido, e pedido do ponto de partida. |
| Evento ausente ou divergente no catálogo | Análise preliminar ou indicação da divergência, com identificação das fontes disponíveis. |
| Supabase ou Ollama indisponível | Mensagem compreensível para a pessoa e registro da dependência afetada. Se houver fallback, identifique a origem dos dados exibidos. |
| Remoção do cartaz seguida de novo envio | Formulário volta a consultar só com texto e atualiza a resposta. |

## Evidências para a pasta da equipe

- Vídeo, gravação de tela ou sequência de capturas com as entradas e as respostas finais.
- Para cada cenário principal, registre a data, a revisão do Git, a pergunta, o cartaz de teste quando aplicável, as fontes e o resultado. Inclua o `request_id` e os recortes de logs com duração e status de cada etapa disponível.
- Indique na evidência quais chamadas usaram serviços reais e quais usaram simulação ou fallback. Use dados de teste e revise os arquivos antes do envio para remover credenciais e informações pessoais.
- Inclua a [documentação técnica](arquitetura-e-execucao.md) e as instruções para abrir a revisão demonstrada.
