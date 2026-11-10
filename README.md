# BSBora

**Seu rolê, seu tempo, seu bolso.**

Para instalar e executar o projeto, siga o passo a passo do seu sistema: **[Mac](COMO_RODAR_MAC.md)** ou **[Windows](COMO_RODAR_WINDOWS.md)**. A [configuração do catálogo e as soluções de problemas](COMO_RODAR.md) ficam no guia complementar.

## O que é o BSBora, em poucas palavras

O BSBora é um **site** que ajuda moradores do Distrito Federal a planejar os passeios do mês:

1. Você diz **do que gosta**, **quais dias tem livres** e **quanto pode gastar**.
2. O sistema **sugere passeios** e explica por que escolheu cada um.
3. Ele mostra **quanto vai custar** (incluindo o transporte) e **quanto sobra** do seu orçamento.

Projeto da **Residência em Inteligência Artificial — Challenge 2**, alinhado à Big Idea **Qualidade de Vida**.

> **Status:** protótipo web interativo implementado em [web/](web/README.md), com filtros, preferências, favoritos, agenda, orçamento mensal e temas claro e escuro. O [catálogo Supabase](supabase/README.md) usa tabelas separadas por fonte; a configuração atual combina `passeios`, incluindo opções ao ar livre, com as sessões publicadas em `sessoes_cinema`, que têm datas e horários fixos. As tabelas de passeios continuam compatíveis com os vetores de 768 dimensões gerados localmente pelo `embeddinggemma:300m`. A [API de conversa local](backend/README.md), em Python/FastAPI, recupera sessões por texto e filtros ou passeios por similaridade de cosseno, integra Ollama com `qwen3:8b` configurável e retorna roteiros validados contra o catálogo. A avaliação sistemática da recuperação e a calibração do limiar continuam pendentes. O modo de demonstração mantém exemplos fictícios. Login, sincronização por usuário e agentes especialistas ainda precisam ser implementados. O restante deste planejamento continua como **proposta**, sujeito à revisão da equipe e dos mentores, com base em pesquisa documental e fontes confiáveis. O nome e o slogan também são provisórios.

**Foco:** o projeto será um **sistema web** (abre no navegador do computador ou do celular). O aplicativo mobile fica apenas como **plano de backup / evolução futura**.

Para abrir o site com o LLM local, seguir a [configuração da API e do Ollama](backend/README.md) e executar `python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000` na raiz. Acessar **http://127.0.0.1:8000**. Veja os [fluxos implementados, dados de demonstração e limitações](web/README.md).

---

## Sumário

- [Equipe](#equipe)
- [Glossário para iniciantes](#glossário-para-iniciantes)
- [Problema e objetivo](#problema-e-objetivo)
- [Funcionalidades planejadas](#funcionalidades-planejadas)
- [Fluxo de uso](#fluxo-de-uso)
- [Arquitetura e tecnologias propostas](#arquitetura-e-tecnologias-propostas)
- [Dados, estimativas e cuidados](#dados-estimativas-e-cuidados)
- [Riscos e métricas](#riscos-e-métricas)
- [Cronograma (roadmap do Challenge)](#cronograma-roadmap-do-challenge)
- [Evoluções futuras](#evoluções-futuras)
- [Decisões em aberto](#decisões-em-aberto)
- [Documentação](#documentação)

---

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
<br><sub>Operação</sub>
<br><a href="https://github.com/Br3n0G"><img src="https://img.shields.io/badge/GitHub-Br3n0G-181717?logo=github&logoColor=white" alt="GitHub Br3n0G"></a>
</td>
</tr>
</table>


---

## Glossário para iniciantes

| Termo | O que significa |
| --- | --- |
| **MVP / protótipo** | A versão mais simples do sistema que já funciona e pode ser demonstrada. |
| **Frontend** | A parte que o usuário vê e usa: telas, botões, formulários. |
| **Backend / API** | A parte "por trás" que recebe os pedidos do site, faz cálculos e acessa o banco de dados. |
| **Banco de dados** | Onde ficam guardadas as informações (usuários, passeios, planos). |
| **Supabase** | Serviço pronto que oferece banco de dados (PostgreSQL) e login de usuários. |
| **LLM** | Modelo de linguagem, a "IA que escreve texto" (ex.: Claude, GPT). |
| **RAG** | Técnica em que a IA primeiro **busca informações em uma base confiável** (o catálogo de passeios) e só depois responde. Reduz respostas inventadas. |
| **Agentes** | Partes da IA com tarefas específicas (ex.: um cuida do orçamento, outro do transporte) que trabalham juntas. |
| **Regras determinísticas** | Cálculos feitos por código comum (somas, limites, datas), sem IA, para garantir que o resultado está sempre certo. |

---

## Problema e objetivo

Descobrir passeios, conciliar preferências e horários, estimar deslocamentos e controlar gastos pode dificultar o aproveitamento dos dias livres. O objetivo do BSBora é transformar essas informações em um plano mensal de lazer explicado, viável e compatível com o limite financeiro definido pelo usuário.

**Pergunta norteadora:** como utilizar inteligência artificial para ajudar moradores de todo o Distrito Federal a planejar momentos de lazer personalizados, respeitando sua disponibilidade de tempo e suas limitações financeiras, de modo a favorecer o bem-estar e a qualidade de vida?

**Público:** moradores do Distrito Federal que buscam passeios de fim de semana, incluindo pessoas sozinhas, casais, famílias e grupos de amigos.

**Cobertura:** **todo o Distrito Federal**, abrangendo todas as suas Regiões Administrativas.

---

## Funcionalidades planejadas

| Módulo | Escopo previsto |
| --- | --- |
| Perfil e preferências | Interesses, região de partida aproximada, quantidade de participantes e teto mensal de lazer. Preferências opcionais de acessibilidade e duração máxima do deslocamento. |
| Agenda mensal | Seleção de dias e períodos livres, com inclusão, edição, exclusão e substituição de passeios. |
| Recomendações | Catálogo curado de passeios no Distrito Federal, com sugestões compatíveis com o perfil, justificativas e fontes identificáveis. |
| Transporte | Comparação de custos estimados de ida e volta por ônibus, carro e transporte por aplicativo, mostrando total e custo por pessoa. |
| Orçamento | Cálculo dos gastos planejados e do saldo restante, com possibilidade de reserva para imprevistos e validação do teto mensal. |
| Assistente de IA | Consultas e respostas por texto, com explicação das sugestões e apresentação de alternativas. |
| Transparência | Identificação de fontes, data de verificação, hipóteses de cálculo e informações não confirmadas. |

A meta inicial sugerida para o catálogo é de **30 a 50 passeios**, condicionada à disponibilidade de dados confiáveis.

A interação com o assistente será por texto.

---

## Fluxo de uso

1. Informar interesses, região de partida e número de participantes.
2. Definir o orçamento mensal de lazer e, opcionalmente, uma reserva para imprevistos.
3. Marcar dias e períodos livres no calendário.
4. Receber sugestões explicadas e comparar meios de transporte e custos.
5. Aprovar ou substituir passeios e acompanhar o total planejado e o saldo disponível.

---

## Arquitetura e tecnologias propostas

```
[ Site (HTML + JS) ]  →  [ API Python/FastAPI ]  →  [ Supabase: banco + login ]
                                   ↓
                     [ IA: LLM + RAG + agentes ]  →  [ Mapas / fontes de passeios ]
```

| Camada | Tecnologia e responsabilidade |
| --- | --- |
| Frontend web | **HTML + JavaScript simples** no início, com possibilidade de evoluir para um framework se o projeto crescer. Telas responsivas com calendário e cartões de passeios. |
| API e regras | **Python + FastAPI**: primeira API de chat local implementada; perfis persistentes e demais serviços continuam previstos. |
| Dados | **Supabase/PostgreSQL** para login, perfis, passeios e planos; **pgvector** para a recuperação vetorial do RAG. |
| Inteligência artificial | **Ollama + `embeddinggemma:300m` + `qwen3:8b` configurável**, recuperação vetorial no Supabase e validação de roteiro. Avaliação sistemática da recuperação e agentes especialistas continuam pendentes. |
| Serviços externos | Fontes de passeios e serviços de rotas/mapas, escolhidos conforme cobertura, licença, custo e disponibilidade. |

No fluxo técnico proposto, a interface web consulta a API, o motor de IA recupera informações do catálogo por RAG e os serviços calculam trajetos e custos. Regras de negócio validam datas e orçamento antes da apresentação das opções ao usuário.

### Papéis dos agentes (Semanas 4 e 5)

O sistema conta com **5 agentes especializados que reportam para um agente principal**, responsável por gerar a resposta final personalizada ao usuário. Seguindo o roadmap do Challenge, a primeira versão dos agentes é entregue na **Semana 4** (primeiro sistema multiagentes) e a integração de cada agente com suas fontes de dados e APIs é concluída na **Semana 5** (agentes multimodais):

- **Agente Principal (Orquestrador):** recebe as preferências e restrições do usuário, distribui as demandas para os especialistas, consolida os resultados e formula o roteiro final personalizado e justificado.
- **Lazer e Eventos:** recupera passeios e eventos do catálogo curado (RAG com `pgvector`), validando categorias (incluindo rotinas para famílias com crianças), horários, preços e regras de visitação.
- **Mobilidade:** consulta distâncias e rotas para estimar custos e opções de deslocamento (ônibus, carro, aplicativo).
- **Clima:** consome uma **API de previsão do tempo** para checar as condições climáticas nas datas planejadas e avaliar a viabilidade de passeios abertos ou cobertos.
- **Financeiro:** valida o cumprimento estrito do teto orçamentário mensal, custos por participante, reserva de imprevistos e saldo restante (regras determinísticas).
- **Planejador:** aloca os passeios nos dias e turnos livres marcados na agenda mensal, propondo substituições viáveis.

> **Estratégia de desenvolvimento (em fases):**
> 1. **Início — foco no Agente Principal:** o desenvolvimento começa apenas pelo agente principal, com uma **base pequena de passeios (demo) com 30 passeios**, suficiente para acompanhar se ele responde de forma eficiente. A divisão da pesquisa entre os 5 integrantes será definida na Semana 2.
> 2. **Semana 4 em diante (multiagentes) — um agente por vez:** com o agente principal funcionando, a equipe passa a desenvolver cada agente especialista individualmente (Lazer e Eventos, Mobilidade, Clima, Financeiro, Planejador) e a ampliar a base de dados.
>
> **Clima — decisão adiada para o início dos multiagentes (Semana 4):** há duas opções a testar na prática, e nenhuma será implementada antes disso.
> - **Opção 1 (recomendada para testar primeiro) — Lazer + Clima:** o agente de Lazer, com duas ferramentas (busca no catálogo e API de clima), já sugere alternativa coberta quando houver previsão de chuva em passeio ao ar livre, evitando troca excessiva de mensagens com o Orquestrador. Mobilidade fica só com rotas e custos de deslocamento.
> - **Opção 2 (contingência) — Mobilidade + Clima:** o agente de Mobilidade agrupa rotas e previsão do tempo, apenas sinalizando o risco de chuva; o Orquestrador pede outro passeio ao Lazer, que fica só com a busca vetorial. Adotar se a Opção 1 ficar pesada ou lenta.
> - Em ambas, o ideal é manter no máximo 1 ou 2 ferramentas por agente.

Somas, limites financeiros e validações de datas devem ser implementados com **regras determinísticas e testes**. A IA apoia a recuperação, a interpretação e a explicação das opções.

---

## Dados, estimativas e cuidados

- Priorizar fontes verificáveis, como portais oficiais de turismo e cultura do DF, páginas dos atrativos, dados abertos e operadores de transporte.
- Mostrar a origem e a data de verificação das informações, considerando que preços, horários e itinerários podem mudar.
- Para carro, considerar distância de ida e volta, consumo, combustível, estacionamento e pedágios quando aplicáveis.
- Para ônibus, considerar tarifas, embarques e integração quando houver dados disponíveis.
- Para transporte por aplicativo, apresentar faixas **não oficiais**, sem depender de cotação oficial da Uber ou de eventos em tempo real no MVP.
- Exibir “estimativa indisponível” quando faltarem dados confiáveis.
- Usar localização aproximada e coleta mínima de dados; renda e extratos bancários ficam fora do MVP.
- Respeitar o teto definido pelo usuário, oferecendo opções gratuitas ou próximas quando o saldo estiver baixo, sem incentivar endividamento.

O sistema pretende apoiar organização, autonomia e bem-estar percebido. Não há alegação de prevenção ou tratamento de burnout, nem benefício clínico comprovado.

---

## Riscos e métricas

Para manter este README curto, os detalhes estão em arquivos separados:

- **[Riscos e medidas de mitigação](documentos/semana-1/3-riscos.md):** 11 riscos mapeados (informações desatualizadas, custos subestimados, IA inventando dados, privacidade, escopo excessivo, entre outros), cada um com seu impacto e as medidas propostas.
- **[Métricas e avaliação planejada](documentos/semana-1/4-metricas.md):** metas como 100% de respeito ao orçamento e aos dias livres, ≥ 95% de afirmações com fonte e satisfação média ≥ 4/5.

---

## Cronograma (roadmap do Challenge)

O cronograma segue o roadmap oficial do Challenge 2, com **7 semanas**. Cada semana tem um entregável principal.

| Semana | Foco (slide) | Entregável principal | No BSBora |
| --- | --- | --- | --- |
| 1 | Problema, stakeholders, riscos e métricas | Definições do projeto | [Documentos da Semana 1](documentos/semana-1/README.md) e wireframes. |
| 2 | Base de conhecimento e recuperação | Primeiro mecanismo RAG | [Catálogo, planilha e integração](documentos/semana-2/README.md), recuperação com pgvector e telas básicas. |
| 3 | Comparação LLM x RAG | Respostas baseadas em evidências | Mesmo conjunto de perguntas para o LLM com e sem RAG. |
| 4 | Sistema multiagentes | Primeiro sistema multiagentes | Primeira versão dos 5 agentes especializados (lazer/eventos, mobilidade, clima, financeiro, planejador) reportando ao agente principal orquestrador, com regras de negócio determinísticas. |
| 5 | Multimodalidade | Agentes multimodais | Cada agente passa a combinar diferentes fontes de dados por APIs (catálogo, mapas e rotas, previsão do clima). |
| 6 | Integração completa | Aplicação funcional | Telas, API e IA no fluxo completo do sistema web. |
| 7 | Testes e refinamento | Relatório final + apresentação | Testes de usabilidade, avaliação das métricas e apresentação. |

A entrega planejada inclui **sistema web funcional**, backend acessível, repositório documentado e avaliação das recomendações.

---

## Evoluções futuras

- Aplicativo mobile para Android e iOS, após validação da versão web. React Native, Expo e TypeScript são possibilidades registradas no plano mobile, sem adoção definida para esta etapa.
- Alertas em tempo real de mudança de tempo com sugestão de troca automática do passeio.
- Filtros detalhados de faixa etária e preços específicos/gratuidade infantil por atrativo.
- Integração com Google Calendar e reservas de ingressos.
- Importação de despesas bancárias e histórico de preferências.
- Leitura de cartazes e imagens de eventos, com confirmação das informações críticas.
- Expansão para o Entorno e outras cidades.

Essas evoluções dependem de tempo, disponibilidade de dados e consentimento quando aplicável.

---

## Decisões em aberto

- Pesquisar e reunir dados confiáveis sobre o público-alvo, passeios e necessidades de lazer no DF, usando fontes documentais e bases públicas.
- Distribuir responsabilidades de dados/RAG, agentes, backend, frontend e avaliação. **Papéis definidos:** Engenharia de Dados (Alexandre), Arquitetura de Software (Larissa), Ciência de Dados (Eduarda) e Operação (Isabela e Breno). Ainda falta detalhar a distribuição das atividades por módulo.
- ~~Definir as tecnologias do frontend web.~~ **Decidido:** HTML + JavaScript simples no início, com evolução possível.
- Validar o tamanho do catálogo e as fontes de estimativa de cada transporte.
- Verificar licenças, custos e cotas dos serviços de mapas e IA.
- Definir perguntas e cenários de teste desde a primeira semana.
- Definir as APIs de cada agente (mapas e rotas, clima, fontes de passeios).

---

## Documentação

- [Proposta preliminar — Challenge 2](documentos/BSBora_Proposta_Challenge_2.pdf): referência para o sistema web, com contexto, público, experiência de uso, arquitetura, riscos, métricas e pontos a validar.
- [Plano resumido do aplicativo mobile](documentos/BSBora_Plano_Resumido_App_Mobile.pdf): estudo de uma possível evolução futura (backup); seu cronograma e suas entregas não representam o escopo atual.
- [Semana 1 — Definições do projeto](documentos/semana-1/README.md): problema, requisitos, stakeholders, riscos e métricas.
- [Semana 2 — Catálogo e primeiro RAG](documentos/semana-2/README.md): divisão do trabalho e campos compartilhados pela planilha e pelo frontend.
- [Semana 3 — Comparação LLM sem RAG × LLM com RAG](documentos/semana-3/README.md): planejamento de terça, quinta e sexta, avaliação e pacote de evidências.
- [Decisão técnica — Recuperação semântica local](documentos/semana-2/decisao-rag-semantico-local.md) ([PDF](documentos/semana-2/decisao-rag-semantico-local.pdf)): modelo de embeddings candidato, arquitetura, alternativas e critérios de validação do primeiro RAG.
- [Banco inicial — Supabase](supabase/README.md): aplicação da estrutura SQL, importação do catálogo e consulta dos passeios publicados.
- [Assistente local — FastAPI e Ollama](backend/README.md): configuração, conversa, roteiro, testes e limites da primeira integração com LLM.
- [Riscos e medidas de mitigação](documentos/semana-1/3-riscos.md)
- [Métricas e avaliação planejada](documentos/semana-1/4-metricas.md)


As instruções do catálogo estão no [guia do banco](supabase/README.md). A execução e a validação do protótipo estão no [guia web](web/README.md); a primeira API está documentada no [guia do assistente local](backend/README.md).
