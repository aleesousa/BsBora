# Arquitetura e execução do BSBora

O FastAPI serve a interface web e as rotas de IA no mesmo endereço. O chat usa a recuperação do catálogo como contexto para o Ollama. Em **Planejar com custos**, a presença de uma imagem aciona o fluxo de OCR, conciliação com o catálogo e avaliação da viabilidade do passeio. Os dois caminhos usam a mesma aplicação e devem ser verificados no ambiente de entrega.

```mermaid
flowchart TD
    Web[Interface web] --> API[FastAPI]
    API -->|Consulta de texto| RAG[Recuperação de evidências]
    RAG <--> DB[(Supabase e pgvector)]
    RAG --> LLM[LLM no Ollama]
    LLM --> Chat[Resposta com evidências]
    API -->|Pergunta com cartaz| P[Planejador]
    P --> OCR[RapidOCR]
    OCR --> E[Eventos e conciliação com o catálogo]
    E -->|Consulta ao catálogo| DB
    E --> T[Transporte]
    T --> F[Financeiro]
    F --> Plano[Sessão, custo e saldo]
    Chat --> Web
    Plano --> Web
    API -.-> Logs[Logs estruturados]
```

| Camada | Stack e responsabilidade |
| --- | --- |
| Interface | HTML, CSS e JavaScript em `web/dist`. Formulários, anexo e apresentação dos resultados. [Guia da interface](../../web/README.md) |
| API e agentes | Python, FastAPI, Uvicorn e HTTPX. O Planejador coordena Eventos, Transporte e Financeiro. [Contratos e observabilidade do Planejador](../../backend/agents/planner/README.md) |
| Dados e RAG | PostgreSQL e `pgvector` no Supabase, com embeddings de 768 dimensões via `embeddinggemma:300m`. A consulta a sessões de cinema usa texto e filtros. [Banco e índice](../../supabase/README.md) |
| LLM | Ollama com `OLLAMA_MODEL` configurável, por exemplo `qwen3:8b`. [Configuração do backend](../../backend/README.md) |
| Imagem e rotas | RapidOCR com ONNX Runtime e Pillow. Nominatim e OSRM apoiam as estimativas de deslocamento. [OCR da Semana 5](../semana-5/contrato_leitura_cartazes.md) · [Agentes e serviços](../../backend/agents/README.md) |
| Monitoramento | Eventos JSON do backend com duração, status e identificadores por requisição. [Logs do chat](../../backend/README.md#tempo-de-resposta-e-observabilidade) · [Logs do Planejador](../../backend/agents/planner/README.md#observabilidade-do-planejador) |

## Execução local

1. Prepare Python, o ambiente virtual e o Ollama seguindo o guia do sistema. [Mac](../../COMO_RODAR_MAC.md) · [Windows](../../COMO_RODAR_WINDOWS.md)
2. Configure `backend/.env` a partir de [`.env.example`](../../backend/.env.example). Use `CATALOG_SOURCE=supabase`, inclua `passeios` em `SUPABASE_CATALOG_TABLES` e confirme que a tabela tem dados publicados e vetores do modelo configurado. Alinhe o catálogo em `web/dist/config.mjs` com o backend e use a chave pública no frontend. [Configuração do catálogo](../../COMO_RODAR.md) · [Migrações e indexação](../../supabase/README.md)
3. Com o Ollama ativo, instale o modelo escolhido em `OLLAMA_MODEL` e `embeddinggemma:300m`. Para o ensaio real, use `PLANNER_AGENTS_MODE=real`, `PLANNER_MOCK_AGENTS` vazio e `PLANNER_LLM_MODE=ollama`. Registre a configuração usada, incluindo quais fontes do catálogo estão habilitadas.
4. Execute na raiz do repositório, com o ambiente Python ativado:

   ```sh
   python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --log-level info
   ```

5. Abra `http://127.0.0.1:8000`. Confira a configuração em `/api/health` e faça uma consulta textual e um planejamento com cartaz. As chamadas reais verificam a disponibilidade do Supabase, do Ollama e dos serviços usados pelos agentes. [Roteiro de demonstração](demonstracao.md)

## Implantação para a demonstração

1. Escolha a máquina da apresentação ou um servidor da equipe. Use a mesma revisão para o backend e para `web/dist`, instale `backend/requirements.txt` e configure o ambiente conforme a execução local.
2. Use o catálogo Supabase da equipe com o índice pronto. Em um ambiente novo, aplique as migrações necessárias e gere os vetores antes do ensaio. Guarde a chave de serviço no backend da máquina responsável pela indexação. [Guia de migrações](../../supabase/README.md) · [Guia de indexação](../../backend/README.md#gerar-e-armazenar-vetores--terceiro-passo)
3. Mantenha o Ollama acessível ao backend e rode o comando acima sem recarga automática. Use um processo de Uvicorn durante a demonstração, pois `/planejar` e `/detalhar` compartilham a sessão em memória. Se a equipe disponibilizar um endereço remoto, publique por HTTPS com o proxy do ambiente e mantenha o Ollama em acesso interno.
4. Abra a aplicação pelo endereço final e repita o roteiro. Registre a revisão do Git, o ambiente, o modelo, as tabelas utilizadas e como coletar os logs. Inclua essas informações com a demonstração.
