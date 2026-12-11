# Planejamento do deploy do BSBora na Azure

Na sexta-feira, 4 de dezembro de 2026, a equipe vai publicar uma versão de demonstração do BSBora e validar, pelo navegador, o chat com fontes e o fluxo **Planejar com custos** com cartaz. O resultado esperado é uma URL HTTPS acompanhada da revisão do Git e das evidências da Semana 6. Os horários abaixo são sugeridos e seguem o horário de Brasília.

## Ambiente proposto

Usar uma VM Ubuntu LTS na Azure com Nginx, FastAPI e Ollama. O Nginx recebe HTTPS e encaminha o tráfego ao FastAPI em `127.0.0.1:8000`. O FastAPI serve `web/dist` e `/api` no mesmo endereço e consulta o Ollama em `127.0.0.1:11434`, conforme a configuração atual do backend. O catálogo e o índice `pgvector` vêm do Supabase da equipe. [Criação de VM Linux na Azure](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/quick-create-portal) · [Ollama no Linux](https://docs.ollama.com/linux) · [Arquitetura do BSBora](arquitetura-e-execucao.md)

## Preparação na sexta-feira, 4/12, das 9h às 10h

A equipe pode executar as três frentes em paralelo.

- **Breno e Larissa** conferem a assinatura Azure, a permissão para criar a VM e configurar a rede, a quota na região, a estimativa de custo e o hostname que receberá o certificado HTTPS. Começar a avaliação por uma VM de 4 vCPUs e 16 GiB de RAM, sujeita à quota, ao orçamento e aos tempos medidos com os modelos. Confirmar o período em que a URL deve ficar disponível para avaliação. [Alertas de orçamento na Azure](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets)
- **Breno e Alexandre** selecionam o SHA da revisão aprovada em `origin/main` após atualizar as referências do Git. Rodar `python -m pytest backend/tests -q` e `node --test web/tests/*.test.mjs` na revisão escolhida. Comparar eventuais falhas com a revisão de referência e tratar regressões dos fluxos da demonstração antes da publicação. [Guia de testes](../../COMO_RODAR.md) · [Resultados registrados na issue #84](evidencia_issue_84.md)
- **Alexandre e Eduarda** confirmam um passeio publicado e indexado, um cartaz legível e outro com preço cortado para data futura, além de uma origem aproximada com rota conhecida. Reunir os arquivos e ensaiar ambos os fluxos localmente para ter uma demonstração disponível em caso de contingência. [Roteiro de demonstração](demonstracao.md)

## Cronograma de sexta-feira, 4/12

| Horário | Atividade | Responsáveis sugeridos | Resultado esperado |
| --- | --- | --- | --- |
| 09h–10h | Conferir a Azure, definir e testar a revisão de entrega e ensaiar os fluxos localmente. | Breno, Larissa, Alexandre e Eduarda | Acesso à Azure confirmado, revisão escolhida e contingência local preparada. |
| 10h–11h | Provisionar VM, rede e IP público, configurar SSH e preparar DNS e certificado. | Breno e Larissa | VM acessível pela equipe e hostname apontando para o ambiente. |
| 11h–12h30 | Instalar a revisão aprovada, dependências Python e modelos do Ollama. Configurar os serviços e o proxy HTTPS. | Breno, Isabela e Eduarda | Site e API respondendo por HTTPS. Ollama e OCR verificados na VM. |
| 13h30–15h | Validar catálogo, RAG, cartaz, transporte e orçamento pelo endereço final. Conferir logs e latência. | Alexandre, Eduarda, Isabela e Larissa | Resultado de cada cenário com `request_id` e tempo de resposta. |
| 15h–16h | Corrigir e repetir os casos afetados. Às 16h, decidir se a URL pode ser compartilhada. | Breno e equipe | Critérios de publicação atendidos ou contingência acionada. |
| 16h–17h | Gravar a demonstração, reunir URL ou instruções de acesso, SHA, capturas e logs revisados. Enviar o material ao Teams e confirmar que os arquivos abrem. | Breno e equipe | Pacote disponível na pasta da equipe no canal **4_Second Challenge**. |

## Sequência de implantação

1. **Preparar a rede.** No grupo de segurança da VM, restringir SSH aos IPs administrativos e liberar HTTPS para o público combinado com a equipe. Usar HTTP para redirecionamento e emissão do certificado conforme o método adotado. Manter `8000` e `11434` acessíveis pelo loopback da VM. [Regras de rede da Azure](https://learn.microsoft.com/en-us/azure/virtual-network/manage-network-security-group)
2. **Instalar a revisão aprovada.** Transferir o checkout pelo acesso autorizado da equipe e preservar a estrutura com `backend/` e `web/dist/` na mesma raiz. Na VM, criar o ambiente virtual com Python 3.11 ou superior, instalar `backend/requirements.txt` e executar uma leitura real com RapidOCR para validar as dependências nativas no Linux. O frontend já vem em `web/dist`. [Guia técnico da Semana 6](arquitetura-e-execucao.md)
3. **Configurar dados e modelos.** Preparar `backend/.env` com base nos dois exemplos abaixo. Usar `CATALOG_SOURCE=supabase` e `SUPABASE_CATALOG_TABLES=passeios,sessoes_cinema,eventos_brasilia`, alinhados a `web/dist/config.mjs`. Usar a chave Publishable, `AUTO_INDEX_ENABLED=false` e deixar `SUPABASE_SECRET_KEY` vazia. Conferir no Supabase as tabelas usadas pelo SHA aprovado, a leitura de publicados e o índice correspondente ao modelo de embeddings. Se faltar uma migração indispensável, tratar a mudança de esquema com a pessoa responsável pelo banco antes de liberar a revisão. No Ollama, baixar `qwen2.5:3b`, usado no ensaio da Semana 6, e `embeddinggemma:300m` para os vetores de 768 dimensões. Configurar `PLANNER_AGENTS_MODE=real`, `PLANNER_MOCK_AGENTS` vazio e `PLANNER_LLM_MODE=ollama`. [API](../../backend/.env.example) · [Planejador](../../backend/agents/planner/.env.example) · [Supabase](../../supabase/README.md)
4. **Subir os serviços.** Configurar o Ollama e o BSBora como serviços do `systemd`. Usar um único worker do Uvicorn porque as etapas do Planejador compartilham estado em memória. Configurar o Nginx para encaminhar o site e a API ao FastAPI, com `client_max_body_size 6m` para comportar o cartaz de até 5 MiB e os campos do formulário. Usar `proxy_read_timeout 310s` como ponto de partida para cobrir o limite de 300 s do navegador no Planejador. Validar a configuração do proxy e o certificado antes do teste externo. [Limite de corpo no Nginx](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size) · [Timeout do proxy](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)

   Comando do serviço do BSBora, com diretório de trabalho na raiz do checkout:

   ```sh
   .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1 --log-level info
   ```

## Critérios para publicar a URL

- [ ] Outro integrante abre o endereço HTTPS, vê o catálogo real e confirma `status: "configured"` e as tabelas esperadas em `GET /api/health`. As próximas chamadas verificam as dependências em uso.
- [ ] A consulta sobre um passeio indexado retorna evidência com fonte e similaridade em `POST /api/retrieve`. O chat mostra a fonte e o log `chat_response` mostra `model_called: true` para o `request_id` da resposta.
- [ ] O cartaz legível passa pelo OCR real e o Planejador apresenta sessão, deslocamento, ingresso, total e saldo. O detalhamento da opção aprovada abre. A repetição com orçamento menor mostra o valor faltante e bloqueia a inclusão em **Meu mês**. O cartaz com preço ilegível e sem confirmação no catálogo permite corrigir a entrada e tentar novamente.
- [ ] Registrar os tempos com o modelo recém-carregado e já aquecido. Comparar com a meta de 5 s do RNF07 e registrar qualquer desvio. Falhas recorrentes de rota, erros de proxy ou timeouts que impeçam os fluxos principais bloqueiam a divulgação. [Medições locais e falhas de geocodificação](evidencia_issue_84.md)
- [ ] Guardar URL, SHA, modelos, tabelas, capturas e recortes de logs com duração, resultado e `request_id`. Usar dados de teste e remover credenciais e informações pessoais antes de reunir o material no Teams. [Roteiro e evidências](demonstracao.md)

## Contingência e encerramento

Se houver regressão no código ou na configuração, voltar ao último checkout validado com seu ambiente virtual e sua configuração, reiniciar o serviço e repetir os critérios de publicação. Se for a primeira publicação ou a Azure estiver indisponível, usar a demonstração local ensaiada, registrar o bloqueio e o responsável pela nova tentativa e manter o endereço em validação. [Execução local](arquitetura-e-execucao.md#execução-local)

Manter a VM disponível durante a janela combinada com a equipe. Ao fim dessa janela, desalocar a VM no portal e conferir o estado **Stopped (deallocated)**. Discos e IP público podem continuar gerando custo. [Estados e faturamento de VMs](https://learn.microsoft.com/en-us/azure/virtual-machines/states-billing)
