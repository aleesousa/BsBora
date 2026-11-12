# Relatório de Conformidade e Gaps: LLM com RAG × Requisitos BSBora

- **Data:** 10 de novembro de 2026
- **Responsável:** Larissa (Arquiteta de Software)
- **Objetivo:** Auditar as respostas do modelo `qwen3:8b` (utilizando o RAG) contra os Requisitos Funcionais (RF) e Não Funcionais (RNF) do projeto, identificando o que já está excelente e o que precisa de correção antes da entrega final.

---

## 1. O que já está funcionando (Pontos Fortes)
*O sistema com RAG resolveu problemas críticos mapeados no piloto.*

- **Eliminação de Alucinações:** O modelo parou de inventar URLs falsas, preços irreais e locais que não existem no DF. Ele agora se mantém estritamente ancorado no catálogo (Cumprimento do RNF03).
- **Recuperação de Dados (Hit@3):** A busca vetorial no Supabase está 100% funcional. Para todas as perguntas testadas, o documento correto foi retornado entre os 3 primeiros.
- **Citação de Fontes:** O modelo está retornando as fontes oficiais e a data de verificação nas respostas, conforme o RF44.
- **Abstenção Correta:** Quando questionado sobre locais fora do domínio (ex: MASP, Beto Carrero), o modelo reconhece que não está no catálogo e não tenta inventar (Cumprimento do RF50).

---

## 2. Gaps Identificados (O que não está conforme os Requisitos)

### 🟢 Gap 1: Regra de Transporte Público no Feriado e Domingos (RF54 — Programa Vai de Graça) [RESOLVIDO]
- **Requisito:** RF54 — O sistema deve retornar custo de transporte R$ 0 quando o deslocamento ocorrer em domingo ou feriado e o meio escolhido for transporte público.
- **Fundamentação Real:** Programa distrital **"Vai de Graça"** do Governo do Distrito Federal (GDF), que instituiu Tarifa Zero no transporte público coletivo (ônibus urbanos, BRT e Metrô-DF) em todos os domingos e feriados oficiais das 00h às 23h59.
- **Status da Resolução:** **CONCLUÍDO (Aprovado)**.
  - **No Frontend (`web/dist/model.mjs`):** A função determinística `estimateTrip(trip, profile, date)` agora verifica através de `isSundayOrHoliday(date)` se o passeio ocorre em domingo ou feriado oficial do DF. Caso positivo e o meio escolhido seja ônibus, o custo de transporte é calculado automaticamente como R$ 0,00, atualizando o total do roteiro e a nota de transparência orçamentária.
  - **No Backend (`backend/assistant.py` e `run_comparison.py`):** Injetamos a regra de negócio do Programa "Vai de Graça" no prompt do assistente, garantindo que respostas a dúvidas de usuários sobre gratuidade aos domingos/feriados sejam respondidas com exatidão factual, mantendo a simulação de R$ 5,00 por trecho/pessoa nos demais dias.

### 🟢 Gap 2: Latência e Desempenho (RNF07) [RESOLVIDO]
- **Requisito:** RNF07 — O sistema deve apresentar tempo de resposta de até 5 segundos para gerar recomendações em condições normais de uso.
- **Status da Resolução:** **CONCLUÍDO (Aprovado)**.
  - Com a execução dos experimentos comparativos e otimização para o modelo **`qwen2.5:3b`**, a mediana de latência com RAG despencou de ~30,6s (no `qwen3:8b`) para **4,52 segundos** (⚡ **dentro da meta de 5s**).
  - A qualidade semântica não foi comprometida: a similaridade cosseno subiu de 0.4788 para **0.5114** e o ROUGE-1 F1 aumentou de 0.3346 para **0.3737**, mantendo **100% de Hit@3** na recuperação do catálogo com `embeddinggemma:300m`.

---

## 3. Conclusão da Auditoria
O sistema com RAG provou ser **superior, factual e viável para produção**. Ambos os gaps identificados inicialmente foram 100% solucionados pela equipe técnica:
1. O **RF54** está em plena conformidade determinística e alinhado com o programa real "Vai de Graça" do DF.
2. O **RNF07** foi plenamente atendido pela homologação do modelo `qwen2.5:3b`.
Portanto, a arquitetura de IA com RAG do BSBora está declarada como **APROVADA** para o encerramento da Semana 3.
