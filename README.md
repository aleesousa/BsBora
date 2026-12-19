# BsBora

**Seu rolê, seu tempo, seu bolso.**

O BsBora é uma aplicação web que ajuda moradores do Distrito Federal a planejar passeios. A pessoa informa do que gosta, quando está livre e quanto pode gastar. O sistema busca opções em um catálogo, estima o transporte e monta um roteiro que cabe no orçamento.

Projeto em equipe da **Residência em Inteligência Artificial, Challenge 2**, com o tema **Qualidade de Vida**. É um protótipo acadêmico, sem operação em produção.

![Tela inicial do BsBora no tema escuro, com chat, filtros de passeios e calendário](web/previews/desktop.png)

<sub>Tela inicial com os dados fictícios do modo de demonstração.</sub>

**Navegue:** [O que faz](#o-que-faz) · [Como funciona](#como-funciona) · [Resultados](#resultados) · [Equipe](#equipe) · [Como executar](#como-executar) · [Documentação](#documentação)

## O que faz

| Área | O que a pessoa encontra |
| --- | --- |
| **Explorar** | Passeios, eventos e sessões de cinema do DF, com filtros por interesse e região. |
| **Chat** | Respostas a perguntas sobre o catálogo, com as fontes consultadas. |
| **Plano com custo** | Opções e roteiro a partir de um pedido em texto ou da foto de um cartaz, com ingresso, transporte e saldo. |
| **Meu mês** | Agenda dos passeios escolhidos, orçamento mensal e reserva para imprevistos. |

No exemplo abaixo, o sistema leu o cartaz de um espetáculo e confirmou a sessão no catálogo. O ingresso de R$ 20 e o transporte estimado em R$ 12 couberam no teto de R$ 80.

| Roteiro com os custos | Agenda e saldo do mês |
| --- | --- |
| ![Roteiro aprovado, com total de R$ 32 e saldo de R$ 48](documentos/semana-7/evidencias/issue-79/navegador/03-roteiro-custos.jpg) | ![Meu mês com um passeio de R$ 32 e saldo mensal de R$ 218](documentos/semana-7/evidencias/issue-79/navegador/05-meu-mes-apos-recarregar.jpg) |

## Como funciona

```mermaid
flowchart LR
    Fontes["Sites e APIs de eventos, cinemas e locais"] -->|Coleta agendada| DB["Supabase<br/>PostgreSQL + pgvector"]
    Web["Interface web"] <--> API["API FastAPI"]
    API <-->|Busca por texto e significado| DB
    API --> OCR["Leitura de cartazes<br/>RapidOCR"]
    API <--> P["Agente Planejador"]
    P <--> E["Agente de Eventos"]
    P <--> T["Agente de Transporte"]
    P <--> F["Agente Financeiro"]
    P <--> C["Clima"]
    API <--> LLM["Qwen 2.5 3B via Ollama<br/>ou DeepSeek Flash"]
```

- **Respostas com base no catálogo (RAG).** A busca recupera registros no Supabase antes de o modelo responder. Os vetores são gerados com EmbeddingGemma.
- **Agentes com papéis separados.** O Planejador coordena Eventos, Transporte e Financeiro, e consulta a previsão do tempo. Uma opção acima do teto volta para revisão.
- **Contas feitas por código.** Custos, orçamento e horários seguem regras em Python, com valores em centavos. O modelo de linguagem seleciona e explica as opções, sem decidir o resultado da conta.
- **Incerteza visível.** Quando falta preço ou rota, o total fica em aberto. Quando o cartaz diverge do catálogo, o sistema pede confirmação.

| Camada | Tecnologias |
| --- | --- |
| Interface | HTML, CSS e JavaScript |
| API e agentes | Python, FastAPI e Pydantic |
| Dados | Supabase, PostgreSQL e pgvector |
| IA | Ollama, Qwen 2.5 3B, EmbeddingGemma, DeepSeek Flash e RapidOCR |
| Serviços externos | Open-Meteo (clima), Nominatim (endereços) e OSRM (rotas) |
| Automação e implantação | GitHub Actions, Docker e Azure Container Apps |

Detalhes em [arquitetura e execução](documentos/semana-6/arquitetura-e-execucao.md), [agentes](backend/agents/README.md) e [coleta de dados](documentos/arquitetura_scrapers_e_apis.md).

## Resultados

Medições feitas pela equipe em dezembro de 2026. Cada linha usa um conjunto e um ambiente próprios, por isso os números não devem ser somados nem comparados entre si.

| O que foi medido | Resultado |
| --- | --- |
| Chat na demonstração em nuvem, 21 perguntas | 21 respostas em até 5 s, com mediana de 3,2 s. O item esperado apareceu entre os três primeiros nas 11 perguntas com alvo definido. [Evidência](documentos/semana-7/evidencia_issue_131.md) |
| Chat local com DeepSeek Flash | 15 de 15 respostas entregues em uma bateria e 29 de 30 em outra. Só 9 e 3 delas, respectivamente, chegaram em até 5 s. [Evidência](documentos/semana-7/avaliacao%20de%20modelos/deepseek/projeto-final-deepseek-2026-12-11.md) |
| Proximidade das respostas com o gabarito, 30 perguntas com RAG | Similaridade semântica de 0,836 com DeepSeek Flash e 0,807 com Qwen 2.5 3B. [Evidência](documentos/semana-7/avaliacao%20de%20modelos/deepseek/similaridade-semantica.md) |
| Leitura de cartazes, 10 imagens de teste | 70 de 70 campos extraídos conforme a referência. [Evidência](documentos/semana-5/relatorio_avaliacao_ocr.md) |

**Limitações conhecidas**

- A [auditoria das respostas](documentos/semana-7/avaliacao%20de%20modelos/deepseek/fidelidade-e-restricoes.md) encontrou erros de preço e de calendário que as métricas de similaridade não mostram.
- A satisfação dos usuários e o erro do transporte em relação a trajetos reais não foram medidos.
- O tempo de ônibus é aproximado a partir de rotas de carro.
- Preços e horários mudam. Confira a fonte antes de sair.

O [relatório final](documentos/semana-7/relatorio-final-bsbora.md) reúne o método, os testes e a análise completa.

## Equipe

<table width="100%">
<tr>
<td align="center" valign="top" width="20%">
<a href="https://github.com/aleesousa"><img src="https://avatars.githubusercontent.com/u/173936404?v=4" width="105" height="105" alt="Perfil de Alexandre Sousa"></a>
<br><strong>Alexandre Sousa</strong>
<br><sub>Engenheiro de Dados</sub>
<br><a href="https://github.com/aleesousa"><img src="https://img.shields.io/badge/GitHub-aleesousa-181717?logo=github&logoColor=white" alt="GitHub aleesousa"></a>
</td>
<td align="center" valign="top" width="20%">
<a href="https://github.com/dudsstar16"><img src="https://github.com/dudsstar16.png" width="105" height="105" alt="Perfil de Eduarda"></a>
<br><strong>Eduarda</strong>
<br><sub>Cientista de Dados</sub>
<br><a href="https://github.com/dudsstar16"><img src="https://img.shields.io/badge/GitHub-dudsstar16-181717?logo=github&logoColor=white" alt="GitHub dudsstar16"></a>
</td>
<td align="center" valign="top" width="20%">
<a href="https://github.com/IsabelaA99"><img src="https://github.com/IsabelaA99.png" width="105" height="105" alt="Perfil de Isabela"></a>
<br><strong>Isabela</strong>
<br><sub>Operação</sub>
<br><a href="https://github.com/IsabelaA99"><img src="https://img.shields.io/badge/GitHub-IsabelaA99-181717?logo=github&logoColor=white" alt="GitHub IsabelaA99"></a>
</td>
<td align="center" valign="top" width="20%">
<a href="https://github.com/LarissaGiffoni"><img src="https://github.com/LarissaGiffoni.png" width="105" height="105" alt="Perfil de Larissa"></a>
<br><strong>Larissa</strong>
<br><sub>Arquiteta de Software</sub>
<br><a href="https://github.com/LarissaGiffoni"><img src="https://img.shields.io/badge/GitHub-LarissaGiffoni-181717?logo=github&logoColor=white" alt="GitHub LarissaGiffoni"></a>
</td>
<td align="center" valign="top" width="20%">
<a href="https://github.com/Br3n0G"><img src="https://github.com/Br3n0G.png" width="105" height="105" alt="Perfil de Breno"></a>
<br><strong>Breno</strong>
<br><sub>Operação e MLOps</sub>
<br><a href="https://github.com/Br3n0G"><img src="https://img.shields.io/badge/GitHub-Br3n0G-181717?logo=github&logoColor=white" alt="GitHub Br3n0G"></a>
</td>
</tr>
</table>

| Integrante | Papel | Principais frentes no projeto |
| --- | --- | --- |
| **Alexandre** | Engenharia de Dados | Catálogo e banco vetorial, busca e chat com RAG, interface web e Agente Financeiro. |
| **Eduarda** | Ciência de Dados | Pesquisa de público e personas, protocolo e métricas de avaliação, leitura de cartazes por OCR e ferramenta de clima. |
| **Isabela** | Operação | Agente Planejador e sua API, integração do cartaz ao planejamento, registros de execução, testes de ponta a ponta e fotos do catálogo. |
| **Larissa** | Arquitetura de Software | Requisitos, decisões de arquitetura e contrato de evidências, Agente de Transporte e geolocalização na interface. |
| **Breno** | Operação e MLOps | Coleta automática de eventos e cinemas, Agente de Eventos, conciliação com o catálogo, implantação na Azure e monitoramento. |

As frentes indicam a atuação principal. Planejamento, revisão, testes e apresentações foram divididos entre o grupo.

## Como executar

Siga o guia do seu sistema: **[Windows](COMO_RODAR_WINDOWS.md)** ou **[Mac](COMO_RODAR_MAC.md)**. São necessários Python 3.11 ou superior, Git e Ollama.

Para conhecer o projeto sem acesso ao banco, escolha o modo de demonstração na [configuração do catálogo](COMO_RODAR.md#configurar-o-catálogo). Ele usa seis passeios fictícios.

Depois da instalação, inicie na raiz do projeto, com o ambiente virtual ativado, e abra <http://127.0.0.1:8000>:

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Para rodar os testes (os da interface precisam do Node.js):

```bash
python -m pytest backend/tests -q
node --test web/tests/*.test.mjs
```

## Estrutura do repositório

| Pasta | Conteúdo |
| --- | --- |
| [backend/](backend/README.md) | API, agentes, busca, experimentos e testes |
| [web/](web/README.md) | Interface e testes do frontend |
| [dados/](dados/scraper/README.md) | Catálogo e coletores |
| [supabase/](supabase/README.md) | Estrutura do banco e permissões |
| [documentos/](documentos/) | Entregas semanais, decisões e evidências |

## Documentação

O projeto foi desenvolvido em sete semanas:

| Semana | Entrega |
| --- | --- |
| 1 | [Problema, público, riscos, métricas e requisitos](documentos/semana-1/README.md) |
| 2 | [Catálogo e primeira busca com RAG](documentos/semana-2/README.md) |
| 3 | [Comparação do modelo com e sem RAG](documentos/semana-3/README.md) |
| 4 | [Sistema multiagentes](documentos/semana-4/Entrega/README.md) |
| 5 | [Leitura de cartazes](documentos/semana-5/README.md) |
| 6 | [Integração completa](documentos/semana-6/README.md) |
| 7 | [Avaliação dos modelos](documentos/semana-7/avaliacao%20de%20modelos/avaliacao-deepseek-semana-7.md) e [testes de ponta a ponta](documentos/semana-7/evidencia_issue_79.md) |

As decisões técnicas estão registradas em [documentos/ADRs](documentos/ADRs/).

## Licença

O código e a documentação produzidos pela equipe estão sob a [licença MIT](LICENSE).

A licença não cobre materiais de terceiros incluídos no repositório, que seguem os próprios termos:

- **Fotos e fonte da interface:** créditos e licenças em [Recursos visuais](web/README.md#recursos-visuais). A foto da capa usa CC BY-SA 3.0.
- **Dados do catálogo:** informações de eventos, cinemas e locais, e páginas salvas como evidência, pertencem às respectivas fontes. Os locais do OpenStreetMap usam a [ODbL](https://www.openstreetmap.org/copyright).
