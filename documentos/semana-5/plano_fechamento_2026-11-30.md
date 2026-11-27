# Plano de fechamento da entrega do BsBora

**A entrega vence na segunda-feira, 30/11/2026, às 8h00 (horário de Brasília).**

Enviar **um PDF do relatório e os artefatos da Semana 5** para a **pasta da equipe no Teams**, no canal **Segundo Desafio**, conforme as entregas anteriores. A demonstração do fluxo funcional fica registrada no PDF e nos artefatos.

Na sexta-feira, 27/11, os seis critérios de aceite passaram em 12 cenários no Chrome, com a API local e o RapidOCR. O PR #61 foi integrado à `main`, e a revisão conjunta consta como pendente no checklist. As capturas e o JSON de sexta podem ser reaproveitados com a data da execução (27/11) e a data do evento fictício (28/11) identificadas. [Checklist de entrega](checklist_entrega.md) · [Relatório de aceite](relatorio_aceite_navegador.md) · [PR #61](https://github.com/aleesousa/BsBora/pull/61)

## Checklist até o prazo

Os blocos de sábado e domingo são sugestões. A equipe definirá a divisão das tarefas.

- [ ] **Até sábado, 28/11 — Fechar a revisão técnica.** Revisem a versão final e o registro de 27/11. Confiram os campos extraídos, a procedência dos dados, a interface, as estimativas e a inclusão em **Meu mês**. Registrem o commit final e a revisão no checklist. Se houver mudança funcional após o aceite, executem os testes e os cenários afetados e salvem a nova evidência com data e commit. Se esse teste ocorrer depois de 28/11, usem a mesma data futura no cartaz e no formulário e confiram a tarifa e a janela de chegada. [Checklist de entrega](checklist_entrega.md) · [Comandos de teste](api-planejador.md) · [Instruções de reprodução](relatorio_aceite_navegador.md#reprodução)
- [ ] **Até domingo, 29/11 — Finalizar e exportar o relatório.** Consolidem o conteúdo a partir de `relatorio_entrega.md` e confiram a descrição da leitura de cartazes e os resultados financeiros. Abram o PDF exportado e verifiquem se tabelas, imagens, legendas e links estão legíveis. Usem o PDF da Semana 3 como referência de organização. [Relatório da Semana 5](relatorio_entrega.md) · [PDF da Semana 3](../semana-3/Entrega/BsBora_Semana_3.pdf)
- [ ] **Até domingo, 29/11 — Organizar os artefatos.** Reúnam os cartazes de entrada, as capturas dos casos mostrados no PDF e o JSON das 12 execuções. Incluam os arquivos de controle referenciados no JSON e preservem os caminhos relativos ou expliquem onde localizar os anexos. Juntem uma instrução curta com o link do repositório, o commit de referência e como reproduzir o fluxo. Se incluírem o script de demonstração, identifiquem que ele usa OCR real e transporte simulado, enquanto a rodada de navegador usou a API e o transporte reais. [Cartazes principais](cartazes/) · [Arquivos de controle](evidencias/aceite-2026-11-27/) · [Capturas e JSON](evidencias/aceite-2026-11-27-revalidacao/) · [Script de demonstração](demonstrar_multimodal.py)
- [ ] **Domingo, 29/11 — Fazer o upload.** Enviem o PDF e os artefatos para a pasta da equipe no canal **Segundo Desafio**, no Teams. Abram os arquivos a partir da pasta para confirmar o conteúdo e o acesso. Registrem o link da pasta e o horário do envio.
- [ ] **Segunda, 30/11, antes das 8h — Confirmar a entrega no Teams.** Confiram se o PDF e os artefatos finais estão na pasta da equipe e concluam qualquer ajuste de upload antes do prazo.

## O que o PDF precisa mostrar

- **Modalidades suportadas.** Texto da pergunta, que informa disponibilidade e orçamento, e imagem do cartaz ou print, da qual o RapidOCR extrai evento, data, local, sessões e preço quando legíveis.
- **Uso conjunto das informações.** Mostrar a entrada (pergunta e cartaz), os campos extraídos e pelo menos uma captura da resposta de **Planejar com custos**. Explicar como o Planejador cruza os dados com o catálogo, verifica se dá tempo de chegar, soma ingresso e transporte estimado e calcula o saldo. Identificar as fontes do preço e do horário.
- **Limitações, falhas e mitigação.** Cobrir legibilidade da imagem, preço cortado, evento ausente ou divergente no catálogo, origem ausente e imprecisão da estimativa de deslocamento. Incluir a associação incorreta encontrada na primeira rodada e como a conferência de local e data mitigou o problema. Se citar os 70 campos verificados nos 10 cartazes, identificar o resultado como avaliação da amostra. [Avaliação do OCR](relatorio_avaliacao_ocr.md) · [Falhas e revalidação](relatorio_aceite_navegador.md)

## Evidências da demonstração a incluir

Use a rodada de 27/11 como base. Os dois primeiros casos usam o mesmo cartaz fictício do Cine Brasília, com sessões às 16h e 19h e ingresso de R$ 30. Alterar somente o orçamento da pergunta mantém a sessão escolhida e muda a conclusão financeira, mostrando a contribuição do texto e da imagem no mesmo fluxo.

| Entrada | Resultado registrado | Evidência |
| --- | --- | --- |
| Cartaz completo e pergunta com R$ 50 e saída após as 18h | Sessão das 19h, total estimado de R$ 42 e sobra de R$ 8. O evento só entra em **Meu mês** após confirmação explícita. | [Resposta na interface](evidencias/aceite-2026-11-27-revalidacao/01_cartaz_r50.png) · [Inclusão em Meu mês](evidencias/aceite-2026-11-27-revalidacao/01_cartaz_r50_meu_mes.png) |
| Mesmo cartaz e pergunta com R$ 35 | Mesma sessão e mesmo total. Faltam R$ 7 e **Meu mês** permanece vazio. | [Resposta na interface](evidencias/aceite-2026-11-27-revalidacao/02_cartaz_r35.png) |
| Cartaz com preço cortado e preço indisponível no catálogo | Total em aberto e pedido do preço ou de imagem mais legível. | [Resposta na interface](evidencias/aceite-2026-11-27-revalidacao/03_preco_cortado.png) |

Identifique no PDF o nome e a localização do JSON das execuções na pasta do Teams. O arquivo reúne as perguntas, as imagens ou suas referências, os campos extraídos e as respostas completas da API, incluindo os controles de origem ausente e divergências. [Registro das 12 execuções](evidencias/aceite-2026-11-27-revalidacao/execucoes.json)

## Pendências técnicas conhecidas

Na comparação de sexta, as seis falhas de exportação CSV no Windows e a falha do teste do Cine Drive-in também ocorreram na `main`. Registrem o resultado e o impacto dessas pendências. Se uma nova falha afetar a demonstração multimodal, priorizem a correção e a revalidação antes de fechar o pacote. [Comparação da suíte completa](relatorio_aceite_navegador.md#suíte-completa-do-backend)

## Critério de fechamento

O PDF documenta **texto e imagem**, demonstra como as duas entradas geram a resposta e registra **limitações, falhas e mitigações**. O PDF e os artefatos abrem na pasta da equipe em **Teams → Segundo Desafio** e o envio está conferido **até segunda-feira, 30/11, às 8h00**.
