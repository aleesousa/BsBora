# ADR-002: Contrato JSON de Evidências para Avaliação

**Status:** Aprovado
**Data:** 10 de novembro de 2026
**Responsável:** Larissa (Arquiteta de Software)

## Contexto
Para garantir a métrica de "Cobertura de referências" e facilitar a auditoria de alucinações (Semana 3), as respostas do endpoint `/api/chat` não podem ser apenas texto livre. O backend deve retornar a resposta estruturada em JSON, incluindo as evidências (fontes) que a IA usou para formular a resposta.

## Decisão
O endpoint de chat retornará o seguinte formato padrão:

```json
{
  "resposta_texto": "Recomendo o Parque da Cidade (PSS-007)...",
  "abstencao": false,
  "passeios_citados": [
    {
      "id_passeio": "PSS-007",
      "nome": "Parque da Cidade",
      "fonte_url": "https://site-oficial.com",
      "data_verificacao": "2026-11-03"
    }
  ],
  "metadados_execucao": {
    "tempo_recuperacao_ms": 350,
    "tempo_geracao_ms": 2500
  }
}
