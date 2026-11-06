# Avaliação e demonstração do primeiro RAG

[← Semana 2](../README.md) · [Índice da entrega](README.md) · [Como executar](demonstracao-simples.md)

**Atualizado em 06/11/2026.** O fluxo atual atende aos quatro itens solicitados para a demonstração: consulta submetida, recuperação dos documentos, resposta fundamentada e evidência das fontes.

## Executar uma consulta

Com o ambiente Python preparado, Ollama funcionando e o Supabase configurado em `backend/.env`, execute na raiz do projeto:

```powershell
.\testar-rag.cmd
```

Digite a pergunta e pressione Enter. O comando usa as mesmas funções de busca e resposta do backend e abre o relatório no navegador. Não é necessário iniciar a API.

Para enviar a pergunta diretamente:

```powershell
.\testar-rag.cmd "Qual é o endereço da Catedral Metropolitana de Brasília?"
```

O [roteiro de demonstração simples](demonstracao-simples.md) explica o perfil inicial, o uso de histórico/contexto específicos e a execução em outros sistemas.

## Conferir os quatro itens da entrega

| Item solicitado | Evidência no relatório | O que conferir |
| --- | --- | --- |
| Consulta submetida ao sistema | Seção 1: pergunta, perfil e histórico. | A pergunta corresponde ao caso apresentado e o contexto está adequado. |
| Recuperação dos chunks ou documentos relevantes | Seção 2: documentos na ordem retornada, IDs, pontuações e conteúdo. | Os documentos contêm a informação solicitada. Similaridade não é percentual de acerto. |
| Resposta fundamentada no conteúdo recuperado | Seção 3: resposta real, acompanhada do contexto da mesma geração. | Cada afirmação é sustentada por um campo ou trecho efetivamente fornecido ao modelo. |
| Evidência das fontes utilizadas na resposta | Seção 4: fontes dos registros enviados à geração e links para os documentos correspondentes. | A fonte e o trecho sustentam o fato apresentado. A presença de uma fonte no contexto não prova uso em cada frase. |

Os documentos completos ficam visíveis na seção 2. A opção **Campos exatos fornecidos ao modelo** mostra quais campos chegaram à geração, incluindo eventuais abreviações. Use esses campos para conferir a fundamentação.

## Exemplo real disponível

A [consulta sobre o endereço da Catedral](evidencias/demonstracoes/20261106-183411-2dd223c1/relatorio.html) foi executada em 06/11/2026. A resposta informou o endereço presente no documento `PSS-002`, fornecido ao modelo naquela mesma chamada.

O [registro JSON](evidencias/demonstracoes/20261106-183411-2dd223c1/registro.json) preserva a consulta, configuração, recuperação, campos fornecidos à geração e resposta. O relatório permite conferir essa ligação sem executar uma segunda busca.

## Organizar os arquivos para entrega

Cada consulta cria uma pasta exclusiva em:

```text
documentos/semana-2/Entrega/evidencias/demonstracoes/
```

Mantenha juntos `relatorio.html` e `registro.json`. O relatório pode ser apresentado no navegador ou impresso em PDF. O JSON preserva os dados inspecionáveis da execução.

Escolha consultas sustentadas pela base publicada e confira as afirmações antes de apresentar. Casos sem suporte devem mostrar essa ausência; falhas técnicas devem permanecer identificadas no relatório. O comando não reconsulta nem arquiva automaticamente as páginas externas das fontes.

O relatório registra as evidências e a resposta real; a conferência da fundamentação é feita pela equipe. A curadoria, o inventário das fontes e a preparação do índice continuam documentados no [plano de entregas](plano-entregas-rag.md) e no [guia do backend](../../../backend/README.md).
