# 🎬 Coletor de Sessões de Cinema (Ingresso.com) — BSBora

[← Voltar ao README principal do projeto](../../README.md) · [Catálogo de Dados](../esquema-catalogo.md)

Este módulo automatiza a coleta de **toda a programação dos cinemas de Brasília** diretamente da API pública da Ingresso.com. Ele foi desenvolvido para alimentar o catálogo de lazer e eventos do **BSBora**, permitindo que o sistema recomende passeios de cinema com dias, horários, salas e preços reais.

---

## 👥 Para os Membros da Equipe

- **Eduarda (Ciência de Dados / Curadoria):** Pode abrir o arquivo `sessoes_brasilia.csv` diretamente no Excel ou Google Planilhas. O arquivo foi salvo em `utf-8-sig` para abrir sem problemas de acentuação no português.
- **Alexandre (Engenharia de Dados) / Larissa (Arquitetura):** A estrutura em `sessoes_brasilia.json` ou a tabela Supabase `sessoes_cinema` podem ser consumidas diretamente pelo pipeline ou pelo mecanismo RAG do backend.
- **Breno / Isabela (Operação / MLOps):** O script é idempotente (pode rodar todo dia sem duplicar) e funciona em qualquer sistema operacional sem exigir chaves pagas.

---

## 📋 Dados Coletados

| Campo | Descrição | Exemplo |
|---|---|---|
| `cinema_nome` | Nome do cinema | `Cinemark Pier 21` |
| `cinema_endereco` | Endereço completo | `Setor de Clubes Esportivos Sul...` |
| `filme` | Título do filme | `Os Farofeiros 3` |
| `genero` | Gênero(s) da obra | `Comédia` |
| `duracao_min` | Duração em minutos | `102` |
| `classificacao` | Faixa etária | `12 anos` |
| `data` | Data da exibição (YYYY-MM-DD) | `2026-11-05` |
| `dia_semana` | Dia da semana | `quinta-feira` |
| `horario` | Horário da sessão (HH:MM) | `17:00` |
| `sala` | Identificação da sala | `Sala 11` |
| `tipo_sessao` | Tecnologias / formato | `Normal \| Nacional` ou `3D \| VIP` |
| `preco_inteira` | Inteira com taxa online | `41.04` |
| `preco_meia_estimado` | Estimativa de meia-entrada (50%) | `20.52` |
| `coletado_em` | Timestamp da coleta | `2026-11-04T22:56:46` |

> **Nota sobre preços:** A API da Ingresso.com retorna no campo de preço o valor da **inteira com a taxa de conveniência online**. Como no Brasil a maior parte do público utiliza meia-entrada ou benefícios de fidelidade/bancários (Cinemark Club, Bradesco, Vivo, Itaú), o script calcula automaticamente o campo `preco_meia_estimado` para manter os cálculos do Agente Financeiro do BSBora realistas.

---

## 🚀 Como Executar em Qualquer Computador

O script é 100% multiplataforma e roda em **Windows**, **macOS** e **Linux** com **Python 3.10 ou superior**.

### 1. Pré-requisito (Instalação das dependências)

As dependências são apenas `httpx` e `python-dotenv`. Elas já fazem parte do backend do BSBora.

Se você já instalou o backend, não precisa instalar nada a mais. Caso contrário:

```bash
# Na raiz do repositório BsBora:
pip install -r dados/scraper/requirements.txt
```

*(Ou se estiver usando ambiente virtual venv, certifique-se de que ele esteja ativado).*

### 2. Executar o Coletor

Abra o terminal na **raiz do projeto BsBora** e execute:

```bash
# Opção recomendada (módulo Python):
python -m dados.scraper.ingresso_cinemas

# Ou executando o arquivo diretamente:
python dados/scraper/ingresso_cinemas.py
```

No **Linux** ou **macOS**, use `python3`:
```bash
python3 -m dados.scraper.ingresso_cinemas
```

### 3. Onde ficam os resultados?

O script gera automaticamente na pasta `dados/scraper/`:
1. **`sessoes_brasilia.csv`**: Planilha com todas as sessões formatada para Excel / Google Sheets.
2. **`sessoes_brasilia.json`**: Arquivo estruturado para integração via código / RAG.

---

## 🗄️ Sincronização Opcional com o Supabase

Se a equipe quiser persistir as sessões diretamente no banco de dados na nuvem:

1. Acesse o **SQL Editor** do projeto Supabase e execute a migration:
   ```
   supabase/migrations/20261104000100_criar_sessoes_cinema.sql
   ```
2. Adicione a chave de serviço no arquivo `backend/.env` (atenção: usar a chave `service_role`, que tem permissão de escrita):
   ```env
   SUPABASE_URL=https://seu-projeto.supabase.co
   SUPABASE_SERVICE_KEY=eyJhbGciOi...
   ```
3. Ao rodar `python -m dados.scraper.ingresso_cinemas`, o robô detectará as variáveis e fará o envio em lotes automaticamente com suporte a *upsert* (não duplica dados se rodar várias vezes no mesmo dia).

---

## ⏰ Agendamento Automático (Opcional)

Para manter a programação sempre atualizada no servidor ou na máquina de operação:

### Windows (Agendador de Tarefas)
- Criar tarefa diária executando: `python -m dados.scraper.ingresso_cinemas`
- Campo "Iniciar em / Start in": caminho absoluto da pasta `BsBora`

### Linux / macOS (Cron)
Adicione ao `crontab -e`:
```bash
0 6 * * * cd /caminho/para/BsBora && python3 -m dados.scraper.ingresso_cinemas >> dados/scraper/scraper.log 2>&1
```

---

## 🛡️ Transparência e Boas Práticas (Challenge 2)

- **Sem dados pessoais:** Apenas horários públicos de estabelecimentos comerciais.
- **Identificação e rastreabilidade:** Todas as linhas registram a data/hora exata em que foram conferidas (`coletado_em`), cumprindo as diretrizes de confiabilidade e transparência descritas em `documentos/semana-1/3-riscos.md` e `dados/fontes.md`.
