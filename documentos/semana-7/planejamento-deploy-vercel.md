# Semana 7 — Planejamento do deploy do BSBora

## Decisão sobre a Azure

A equipe não conseguiu obter os créditos da Azure e decidiu encerrar o plano de publicação nessa plataforma, previsto na Semana 6. Para a Semana 7, a proposta é publicar o site e a API na Vercel, com uma VPS Linux dedicada à geração de embeddings. A meta é disponibilizar uma URL HTTPS e validar o chat com fontes e o fluxo **Planejar com custos** com cartaz. [Planejamento da Semana 6](../semana-6/planejamento-deploy-azure.md)

Em 8 de dezembro de 2026, a implantação está pendente. O provedor da VPS, o orçamento e a janela de disponibilidade ainda precisam ser definidos.

## Arquitetura proposta

| Componente | Ambiente | Responsabilidade |
| --- | --- | --- |
| Site estático (`web/dist`) | Vercel | Servir HTML, CSS e JavaScript e manter os caminhos `/api/*` que o site já usa. |
| API FastAPI | Vercel Functions | Atender o chat e o Planejador, validar respostas e consultar os serviços externos. |
| Ollama com `embeddinggemma:300m` | VPS Linux | Transformar o texto de busca em vetores de 768 dimensões e informar a versão instalada do modelo. |
| DeepSeek | API externa | Gerar respostas do chat e dos agentes que usam um modelo de linguagem. |
| Supabase | Projeto da equipe | Servir o catálogo e executar a busca por similaridade no índice `pgvector`. |

Para responder a um pedido de passeio, o FastAPI envia o texto preparado para a VPS, recebe o vetor e consulta o Supabase. Os registros recuperados fornecem o contexto usado para gerar a resposta na DeepSeek. [Configuração do backend](../../backend/README.md) · [Busca vetorial](../../backend/retrieval.py) · [FastAPI na Vercel](https://vercel.com/docs/frameworks/backend/fastapi)

## Sequência de implantação

1. **Definir os recursos.** Confirmar o orçamento da VPS, o plano da Vercel, o saldo da DeepSeek e o período em que a demonstração deve ficar online. Escolher a revisão Git que será publicada.
2. **Preparar a VPS de embeddings.** Instalar o Ollama como serviço e baixar o modelo com `ollama pull embeddinggemma:300m`. Manter o Ollama em `127.0.0.1:11434`. Configurar um proxy HTTPS com autenticação por token que aceite `POST /api/embed` para gerar vetores e `GET /api/tags` para consultar a versão do modelo. Validar que chamadas sem token sejam recusadas e que a porta `11434` fique restrita à VPS. [Instalação no Linux](https://docs.ollama.com/linux) · [Autenticação do Ollama](https://docs.ollama.com/api/authentication) · [Rotas de embeddings](https://docs.ollama.com/api/embed) · [Lista de modelos](https://docs.ollama.com/api/tags)
3. **Adaptar o cliente de embeddings.** Adicionar `EMBEDDINGS_URL` e `EMBEDDINGS_API_TOKEN` à configuração do backend para as duas chamadas remotas. Hoje, `OLLAMA_URL` só aceita endereços HTTP locais. Conferir que o modelo remoto tem o mesmo `digest` registrado no índice e responde com 768 dimensões. Preservar o formato atual de entrada para reaproveitar os vetores existentes. Se a versão do modelo mudar, alinhar consulta e indexação antes de publicar. [Validação da configuração](../../backend/config.py) · [Cliente de embeddings](../../backend/embeddings.py) · [Perfil de embeddings](../../backend/embedding_profile.py)
4. **Configurar um ambiente de prévia na Vercel.** Servir os arquivos de `web/dist` como conteúdo estático e direcionar `/api/*` ao FastAPI. Configurar `CHAT_PROVIDER=deepseek`, `DEEPSEEK_MODEL`, `DEEPSEEK_API_KEY`, `EMBEDDINGS_URL` e `EMBEDDINGS_API_TOKEN` no ambiente do backend. Alinhar as tabelas do Supabase com o site, usar a chave Publishable e manter `AUTO_INDEX_ENABLED=false` no deploy de consulta. Executar a indexação, quando necessária, fora da função com a credencial de escrita. [Exemplo de ambiente do backend](../../backend/.env.example) · [Rewrites da Vercel](https://vercel.com/docs/routing/rewrites) · [Variáveis de ambiente da Vercel](https://vercel.com/docs/environment-variables)
5. **Validar o Planejador em ambiente serverless.** As etapas de planejamento e detalhamento compartilham sessões em memória no código atual. Usar armazenamento compartilhado com expiração para que requisições atendidas por instâncias diferentes recuperem a mesma sessão. Validar também o OCR e o limite do upload. O Planejador aceita arquivos de até 5 MiB, enquanto o limite padrão de uma Vercel Function é 4,5 MB para a requisição inteira, incluindo os campos do formulário. Preservar o tamanho aceito pelo Planejador exige confirmar um limite maior no plano escolhido ou enviar o arquivo diretamente a um serviço de armazenamento e processá-lo a partir de uma referência. [Sessões do Planejador](../../backend/agents/planner/sessions.py) · [Limite do cartaz](../../backend/agents/planner/leitura_cartaz.py) · [Limites de requisição na Vercel](https://vercel.com/docs/errors/function_payload_too_large)

## Critérios de publicação

- [ ] Abrir o site pela URL HTTPS e confirmar o catálogo real e `provider: deepseek` em `GET /api/health`.
- [ ] Consultar um passeio indexado em `POST /api/retrieve` e conferir se a busca retorna um registro com fonte e similaridade. Repetir no chat e verificar a chamada à DeepSeek pelos logs da API.
- [ ] Planejar com um cartaz legível, detalhar a opção aprovada em uma requisição separada e repetir com orçamento insuficiente. Testar o envio próximo ao limite suportado e a mensagem para arquivos acima dele.
- [ ] Registrar a URL, o SHA, o modelo e seu `digest`, os tempos da busca e do Planejador e as evidências dos testes. Remover credenciais e dados pessoais das capturas e dos logs compartilhados. [Roteiro de demonstração](../semana-6/demonstracao.md)

## Contingência

Se o FastAPI na Vercel não atender aos requisitos de sessão, upload ou OCR a tempo da entrega, avaliar a API em um serviço persistente e usar um rewrite da Vercel para manter `/api/*` no endereço do site. Se a publicação continuar bloqueada, usar a demonstração local e registrar o ponto pendente com as evidências. [Rewrites para serviços externos](https://vercel.com/docs/routing/rewrites) · [Execução local](../../COMO_RODAR.md)
