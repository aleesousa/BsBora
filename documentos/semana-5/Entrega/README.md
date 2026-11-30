# BsBora · Entrega Semana 5

O assistente multimodal combina a pergunta com a imagem de um cartaz em **Planejar com custos**. O Grupo 4 validou o fluxo no Chrome em 27/11/2026, com FastAPI local, RapidOCR e serviços reais de roteamento. O evento do Cine Brasília usado na demonstração é fictício e tem data de 28/11/2026.

## Arquivos da entrega

| Arquivo | Conteúdo |
| --- | --- |
| [Relatório em PDF](BsBora_Semana_5.pdf) | Modalidades, campos extraídos, capturas dos três casos principais, limitações e resultados dos testes. |
| [Registro das 12 execuções no Chrome](evidencias/aceite-2026-11-27-revalidacao/execucoes.json) | Perguntas, referências aos cartazes, campos extraídos, respostas HTTP e estado de **Meu mês**. |
| [Capturas da revalidação](evidencias/aceite-2026-11-27-revalidacao/) | Casos de R$ 50, R$ 35 e preço cortado, inclusão em **Meu mês** após confirmação e controles de origem ausente e divergência. |
| [Registro e arquivos de controle da rodada inicial](evidencias/aceite-2026-11-27/) | Cartazes de controle, arquivo inválido, capturas da primeira rodada e JSON que documenta a associação incorreta antes da correção. |
| [Cartazes de entrada](cartazes/) | Cartaz completo, versão com preço cortado e demais imagens da amostra de OCR. |
| [Chamadas à rota multipart](evidencias/multipart-2026-11-27/execucoes.json) | Três chamadas em 27/11 no commit `c6d3699`, com OCR real e transporte estimado por serviços reais. O campo `cartaz` aponta para o nome do arquivo na pasta de cartazes. |
| [Métricas da amostra de OCR](metricas_ocr_10_cartazes.csv) | Avaliação dos campos verificados nos 10 cartazes de teste. |

Os JSONs mantêm os caminhos originais do repositório. Na pasta da entrega, use o trecho após `documentos/semana-5/`. Por exemplo, `documentos/semana-5/cartazes/cartaz_completo.png` corresponde a [`cartazes/cartaz_completo.png`](cartazes/cartaz_completo.png).

## Como reproduzir

1. Clone o [repositório BsBora](https://github.com/aleesousa/BsBora) e use o commit de referência [`4abb1cf`](https://github.com/aleesousa/BsBora/commit/4abb1cf6fbc586bbd51a05b8b6258bf285acb991), com os PRs #62 e #63 integrados. A evidência original no Chrome está registrada no [PR #61](https://github.com/aleesousa/BsBora/pull/61).
2. Configure a API local, o catálogo Supabase e o Ollama conforme o [guia para Windows](https://github.com/aleesousa/BsBora/blob/4abb1cf6fbc586bbd51a05b8b6258bf285acb991/COMO_RODAR_WINDOWS.md). Na raiz do repositório, inicie a FastAPI com:

   ```powershell
   $env:PLANNER_AGENTS_MODE = 'real'
   $env:PLANNER_LLM_MODE = 'ollama'
   $env:PLANNER_MOCK_AGENTS = ' '
   $env:PLANNER_AGENT_TIMEOUT_SECONDS = '30'
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8767
   ```

3. Abra [Planejar com custos](http://127.0.0.1:8767/#financeiro). Use uma pessoa, saída da Asa Sul, ônibus e o cartaz completo. Pergunte “Só posso sair depois das 18h e tenho R$ 50. Esse rolê cabe no meu plano?”. Repita com R$ 35 e, por último, use R$ 50 com o cartaz de preço cortado. Use uma sessão nova para cada cenário e confira **Meu mês** antes e depois da confirmação no caso de R$ 50.
4. Para repetir depois de 28/11/2026, faça cópias dos cartazes com uma data futura e use essa mesma data no formulário. Confira a tarifa de ida e volta e a margem de 10 minutos antes da sessão das 19h. Os controles de conciliação dependem dos registros disponíveis no catálogo.

O [relatório técnico de aceite](https://github.com/aleesousa/BsBora/blob/d2afa9fae87d734efff58777d18b9674f3e691cb/documentos/semana-5/relatorio_aceite_navegador.md) descreve os controles e a configuração da rodada original.
