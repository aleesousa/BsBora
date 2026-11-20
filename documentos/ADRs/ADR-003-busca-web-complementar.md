# ADR-003: Busca web complementar para passeios fixos

- **Status:** Proposto (aguardando decisão da equipe)
- **Data:** 19/11/2026
- **Autor(a):** [nome]
- **Decisores:** [nomes da equipe]
- **Relacionados:** ADR-002 (fonte e data da coleta), RNF07 (resposta em até 5s)

## 1. Contexto

Hoje, perguntas sobre passeios fixos são respondidas apenas com o catálogo (RAG no Supabase, com busca vetorial). Quando o catálogo não tem o passeio ou não traz o dado pedido (horário, preço, endereço), o sistema não consegue complementar a resposta.

Restrições do projeto que pesam nesta decisão:

- O `config.py` exige que o Ollama seja local, para evitar encaminhar conversas à nuvem.
- O RNF07 pede resposta em até 5s. Por isso a equipe escolheu o `qwen2.5:3b` na semana 3.
- O projeto valida as respostas por código (`grounding.py`, `security.py`, validação de códigos de passeios), e não pela LLM.
- O ADR-002 pede que as respostas mostrem a fonte e a data da coleta.
- Eventos já têm scrapers próprios (Sympla, Ingresso, cinemas). Esta decisão trata **somente de passeios fixos**.

## 2. Decisão proposta

Adotar um **pipeline híbrido com gatilho** (opção C da análise de arquitetura):

1. Regras classificam a pergunta (passeio fixo, evento ou outro) e extraem os critérios em JSON.
2. O RAG é consultado primeiro.
3. Um código comum decide se o catálogo responde ao que foi pedido, combinando três sinais: local identificado, campo pedido preenchido e similaridade.
4. Somente se o catálogo não bastar: busca web restrita a domínios permitidos, download das páginas em paralelo, extração de campos pela LLM **com citação literal**, e validação por código.

A LLM não recebe ferramentas e não escolhe o que buscar. Ela apenas extrai dados de um texto. A conferência da citação e a comparação com o catálogo são feitas por código.

A funcionalidade nasce **desligada por padrão** (`WEB_FALLBACK_ENABLED=false`).

## 3. Decisões que a equipe precisa tomar

### 3.1 O sistema pode enviar consultas a um serviço de busca externo?

**Proposta: sim, com minimização de dados.**

O que pode sair do sistema:
- apenas os **critérios extraídos** (por exemplo, "Jardim Botânico de Brasília horário de funcionamento"), nunca a mensagem original do usuário;
- sem identificador de usuário, sessão, histórico de conversa ou dados de contexto.

Argumentos:
- A regra atual (Ollama local) busca evitar o encaminhamento de conversas à nuvem. Enviar somente "local + campo" preserva essa intenção: o serviço externo não recebe a conversa.
- A mensagem livre do usuário pode conter dados pessoais (nome, localização, plano de viagem). Ao enviar só os critérios, esses dados deixam de sair do sistema. Convém confirmar com o orientador ou a equipe se isso atende às exigências da LGPD para o projeto.
- Sem a busca externa, perguntas fora do catálogo continuam sem resposta. O ganho é real, mas só aparece depois da medição da etapa 2.

Cuidados adicionais:
- registrar nos logs apenas os critérios enviados, e não o texto do usuário;
- documentar para o usuário (na interface) que, em alguns casos, a resposta pode usar uma fonte da web;
- manter a opção de desligar a funcionalidade por configuração.

**Alternativa de recusa:** manter 100% local. Nesse caso, a melhoria deve vir de um catálogo maior e da busca híbrida (vetor + texto) no Supabase.

### 3.2 Qual provedor de busca?

**Proposta: uma API de busca oficial, nunca raspagem de buscadores** (Google e DuckDuckGo proíbem isso nos termos de uso).

Comparação feita em **19/11/2026**, a partir das páginas públicas de preços, termos e documentação de cada provedor. Preços e termos mudam: reconferir antes de contratar. Onde não achei a informação, está escrito "não informado" (deve ser perguntado ao suporte, sem presumir).

O Google Programmable Search (Custom Search JSON API) foi descartado: está fechado para novos clientes e será desativado em 01/01/2027.

| Critério | Tavily | Brave Search API | Exa |
|---|---|---|---|
| Termos permitem armazenar (cache) os resultados? | **Não.** O contrato proíbe armazenar a saída da API e derivados e fazer cache ou base de dados do conteúdo (restrições 1 e 13), e usar o conteúdo para treinar modelos. Atenção: o documento consultado indica atualização em 30/11/2023, então confirmar a versão vigente | **Não nos termos gerais.** Proíbe armazenar, fazer cache ou criar base de dados dos resultados, salvo armazenamento transitório. Direito de armazenar só em plano específico, sob contato com o suporte | Não informado |
| Cota gratuita e preço depois dela | 1.000 créditos/mês grátis, sem cartão. Busca básica = 1 crédito. Pay-as-you-go: US$ 0,008 por crédito. Plano Project: US$ 30/mês por 4.000 créditos. Teto de gasto: não informado | Sem plano gratuito desde fev/2026. US$ 5 por 1.000 requisições, com US$ 5 de crédito grátis por mês (cerca de 1.000 buscas). Uma fonte diz que é preciso cartão para ativar. Teto de gasto: não informado | Crédito gratuito inicial e cobrança por requisição, a partir de cerca de US$ 4 por 1.000 (varia por tipo de busca). Teto de gasto: não informado |
| Filtro por domínio permitido | **Sim.** `include_domains` (até 300 domínios), que por padrão funciona como filtro rígido | **Parcial.** Só pelo operador `site:` dentro da consulta, sem parâmetro com lista de domínios | **Sim.** `includeDomains` e `excludeDomains` |
| Qualidade de resultados em português do Brasil | Não informado. Há parâmetros de país e de idioma, mas é preciso testar | Há suporte declarado: `country=BR` e `search_lang=pt-br`. Qualidade ainda precisa ser testada | Não informado |
| Política de retenção de dados do provedor | Guarda os dados de consulta enquanto a conta existir. Pode usar parte deles para melhorar respostas, "salvo disposição em contrato". Pode compartilhar consultas com provedores de índice (como o Google) em situações limitadas. Zero retenção não é mencionada. Dados nos EUA | Zero retenção de dados só no plano Enterprise. O cliente é responsável por avisar os usuários sobre privacidade (cláusula 3b dos termos). Existe contrato de tratamento de dados (DPA) | Zero retenção de dados só no plano Enterprise (anual, pago adiantado, segundo a página de preços). Nos planos comuns, não informado |

**Alerta sobre cache e RAG:** se os termos gerais do Tavily e do Brave valem para o projeto, **não podemos guardar os resultados da busca nem derivados deles**. Isso afeta dois pontos do desenho: o cache dos resultados da web e a gravação de dados vindos da web no RAG (mesmo com revisão humana). Antes de implementar essas partes, perguntar por escrito ao suporte do provedor escolhido se (a) usar a API só para descobrir os links e guardar dados extraídos diretamente das páginas oficiais é permitido e (b) existe plano ou autorização para cache.

**Provedor escolhido:** [a definir, após a pergunta ao suporte e o teste com 10 perguntas reais de passeios do DF]

Fontes consultadas em 19/11/2026: tavily.com/policy, tavily.com/privacy, docs.tavily.com (créditos e parâmetros de busca), api-dashboard.search.brave.com (termos de uso, operadores de busca, ajuda), brave.com/search/api, exa.ai/pricing, developers.google.com/custom-search/v1/overview.

### 3.3 Começar só com domínios oficiais?

**Proposta: sim.**

- Lista inicial: sites `df.gov.br` e sites oficiais dos atrativos.
- Domínios novos só entram por decisão da equipe e registro neste ADR.
- Argumentos: menor risco de informação errada, menor risco de conteúdo malicioso (prompt injection) e menos problemas com termos de uso e `robots.txt`.

## 4. Salvaguardas obrigatórias

- **Prompt injection:** o texto extraído passa por `reject_injection` (detector conservador, não pega tudo). A página é enviada à LLM como dado, separada das instruções. Só são aceitos campos com citação literal conferida por código.
- **Respeito aos sites:** consultar o `robots.txt` de cada domínio (com cache), usar User-Agent honesto que identifique o projeto, limitar a taxa por domínio. A fonte web **não** deve repetir a prática de se passar por navegador usada em fontes específicas de eventos.
- **Limites técnicos:** timeout curto, no máximo 3 páginas por consulta, limite de tamanho por página.
- **Transparência:** toda informação vinda da web aparece com fonte e data da coleta (ADR-002) e com o selo "fonte da web, não verificada pela equipe".
- **Cache:** com prazo de validade, **somente se os termos do provedor escolhido permitirem**. Nos termos gerais do Tavily e do Brave, cache dos resultados é proibido (ver tabela da seção 3.2). Sem essa autorização, o cache não deve ser implementado.
- **Nada vai direto para o RAG:** dados da web entram numa fila de revisão (`publicado=false`) e só são publicados após aprovação humana. Esse passo também depende dos termos do provedor (ver alerta na seção 3.2) e fica desativado até haver confirmação.

## 5. Alternativas consideradas

| Alternativa | Por que não foi escolhida |
|---|---|
| A. Pipeline fixo (RAG, depois web, sempre) | Envia dados para fora e acrescenta latência mesmo quando o catálogo já responde |
| B. Tool calling livre | Modelos locais de 3B a 8B erram ao escolher ferramentas, é difícil de testar, aumenta a superfície de injection e contraria a validação por código do projeto |
| Não fazer a feature | Mantém o limite atual do catálogo (decisão válida se a etapa 2 mostrar que poucas perguntas ficam sem resposta) |

## 6. Consequências

**Positivas**
- O caminho comum (catálogo responde) mantém a latência atual.
- O catálogo pode crescer de forma controlada, com revisão humana.
- Respostas mais completas para passeios fora do catálogo.

**Negativas e riscos**
- O caminho pela web é mais lento. A estimativa é de +3 a 8s, o que ultrapassa o RNF07, e por isso o usuário deve ser avisado. As latências são estimativas e devem ser medidas.
- Dependência de um provedor externo, com custo e limite de uso.
- Possibilidade de informação desatualizada ou errada vinda da web.
- A calibração do gatilho e a qualidade da extração com um modelo de 3B são as maiores incertezas.

**Como validar**
- Etapa 2 (modo sombra): medir com perguntas reais quantas iriam à web. Se forem poucas, reavaliar a feature antes de construir a parte web.
- Os logs do modo sombra registram a decisão e as métricas, com o mesmo identificador da resposta do chat. O texto da consulta simulada aparece apenas no relatório das perguntas de teste versionadas.
- O gatilho cruza destinos com a lista de municípios do IBGE e com as regiões administrativas do DF. Quando um passeio citado não foi recuperado, o nome precisa constar do inventário local do DF para formar uma consulta simulada. O relatório contabiliza separadamente as menções que ainda exigem confirmação.
- Reavaliar com `perguntas_experimento.json`, acrescentando perguntas que o catálogo não cobre, e comparar acerto, latência, taxa de acionamento da web e alucinação.
- Todos os testes atuais devem continuar passando.

## 7. Registro da decisão

| Item | Decisão | Data | Responsável |
|---|---|---|---|
| 3.1 Envio a serviço externo | [aprovado / recusado] | | |
| 3.2 Provedor de busca | [a definir] | | |
| 3.3 Domínios iniciais | [aprovado / ajustado] | | |
