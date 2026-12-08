"""Contratos de dados para o sistema multiagentes (Semana 4).

Define os modelos Pydantic de entrada e saída dos agentes especializados.
"""

from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..contracts import Period

class AgentContract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Centavos = Annotated[int, Field(ge=0, strict=True)]
CostCategory = Literal["entradas", "transporte", "alimentacao", "outros"]
CostIncidence = Literal["por_pessoa", "grupo"]
CostValueType = Literal["confirmado", "limite_conservador", "estimado"]


class FinancialCost(AgentContract):
    """Valor por participante ou pelo grupo inteiro; desconhecido permanece null."""

    descricao: Annotated[str, Field(min_length=1, max_length=300)]
    categoria: CostCategory
    valor_centavos: Centavos | None = None
    incidencia: CostIncidence | None = None
    tipo_valor: CostValueType | None = None
    fonte: Annotated[str, Field(min_length=1, max_length=1000)] | None = None
    observacao: Annotated[str, Field(max_length=1000)] | None = None


class FinancialRequest(AgentContract):
    """Proposta completa de gastos; [] declara que não há custos previstos."""

    participantes: Annotated[int, Field(ge=1, strict=True)] | None = None
    orcamento_disponivel_centavos: Centavos | None = None
    custos: list[FinancialCost] | None = Field(default=None, max_length=200)


class FinancialCostBreakdown(FinancialCost):
    quantidade: Annotated[int, Field(ge=1, strict=True)] | None
    subtotal_centavos: Centavos | None


class FinancialRevisionConstraints(AgentContract):
    """Limites que devem ser respeitados ao substituir a proposta."""

    custo_maximo_total_centavos: Centavos | None
    reducao_minima_centavos: Centavos | None
    participantes_a_manter: Annotated[int, Field(ge=1, strict=True)] | None
    orientacoes: list[str] = Field(default_factory=list)


class FinancialResponse(AgentContract):
    status: Literal["aprovado", "revisao_necessaria", "dados_insuficientes"]
    custos_discriminados: list[FinancialCostBreakdown]
    totais_por_categoria_centavos: dict[CostCategory, Centavos | None]
    total_conhecido_centavos: Centavos
    total_centavos: Centavos | None
    saldo_restante_centavos: Annotated[int, Field(strict=True)] | None
    excedente_orcamento_centavos: Centavos | None
    dados_faltantes: list[str]
    restricoes_nova_proposta: FinancialRevisionConstraints


class EventsFilter(AgentContract):
    """Filtros de perfil recebidos pelo Agente de Eventos."""

    execution_id: Annotated[str, Field(max_length=100)] | None = None
    query: Annotated[str, Field(max_length=500)] | None = None
    regiao: Annotated[str, Field(max_length=100)] | None = None
    categorias: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=10)
    categoria_grupo: Annotated[str, Field(max_length=40)] | None = None
    subcategoria: Annotated[str, Field(max_length=40)] | None = None
    publico_alvo: Annotated[str, Field(max_length=50)] | None = None
    criancas: bool | None = None
    acessibilidade: Annotated[str, Field(max_length=100)] | None = None
    ambiente: Literal["aberto", "coberto"] | None = None
    preco_maximo: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    entrada_gratuita: bool = False
    somente_cinema: bool = False
    somente_parques: bool = False
    periodo: Period | None = None
    periodos_ocupados: list[Period] = Field(default_factory=list, max_length=3)
    sessao_horario: time | None = None
    duracao_maxima_minutos: Annotated[int, Field(gt=0)] | None = None
    data_desejada: date | None = None
    checar_clima: bool = True
    exclude_codigos: list[Annotated[str, Field(max_length=80)]] = Field(default_factory=list, max_length=60)
    limite: Annotated[int, Field(ge=1, le=50)] = 10


class WeatherForecast(BaseModel):
    """Contrato de previsão do tempo retornado pela ferramenta de clima."""

    model_config = ConfigDict(str_strip_whitespace=True)

    regiao: str
    data: date
    status: Literal["disponivel", "indisponivel", "fora_da_cobertura"]
    temperatura_maxima: float | None = None
    temperatura_minima: float | None = None
    probabilidade_chuva: int | None = Field(default=None, ge=0, le=100)
    precipitacao_mm: float | None = None
    codigo_clima: int | None = None
    descricao_clima: str | None = None
    chove: bool = False
    recomendacao_ambiente: Literal["aberto", "coberto", "indiferente"] = "indiferente"
    aviso: str | None = None
    regiao_normalizada: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    localizacao_aproximada: bool = False
    fonte: str = "Open-Meteo"
    estimativa_sazonal_inmet: bool = False
    chove_preventivo: bool = False
    estacao_sazonal_df: str | None = None
    regiao_origem: str | None = None
    regiao_rota_intermediaria: str | None = None
    chove_no_trajeto: bool = False
    alerta_trajeto: str | None = None
    turno_avaliado: Literal["manha", "tarde", "noite", "dia_inteiro"] = "dia_inteiro"
    previsao_turnos: dict[str, dict] | None = None


class EventCandidate(BaseModel):
    """Passeio ou evento candidato retornado pelo Agente de Eventos."""

    model_config = ConfigDict(str_strip_whitespace=True)

    codigo: Annotated[str, Field(min_length=1, max_length=80)]
    nome: Annotated[str, Field(min_length=1, max_length=300)]
    descricao: Annotated[str, Field(min_length=1, max_length=5000)]
    categoria: Annotated[str, Field(max_length=40)]
    regiao_administrativa: Annotated[str, Field(max_length=100)]
    endereco: str | None = None
    horarios: str | None = None
    preco_minimo: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    preco_maximo: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    preco_minimo_centavos: Centavos | None = None
    preco_maximo_centavos: Centavos | None = None
    # Preenchido por Eventos somente após confirmar a tarifa para este perfil.
    preco_aplicavel_centavos: Centavos | None = None
    preco_aplicavel_confirmado: bool = False
    custo_base_tipo: Literal["por_pessoa", "grupo"] = "por_pessoa"
    regras_preco: str | None = None
    ambiente: str | None = None
    adequado_criancas: bool | None = None
    acessibilidade: str | None = None
    duracao_estimada_minutos: int | None = None
    fonte_url: str
    verificado_em: date
    tipo: Literal["passeio", "cinema", "evento"] = "passeio"
    sessao_data: date | None = None
    sessao_horario: time | None = None
    cinema_nome: str | None = None
    data_inicio: date | None = None
    data_fim: date | None = None
    fonte: str | None = None
    categoria_grupo: str | None = None
    subcategoria: str | None = None
    latitude: float | None = None
    longitude: float | None = None


class EventsResponse(AgentContract):
    """Resposta padronizada do Agente de Eventos para o Orquestrador."""

    execution_id: str | None = None
    agente_origem: Literal["eventos"] = "eventos"
    agente_destino: str = "orquestrador"
    tarefa: str = "descobrir_candidatos"
    situacao: Literal["ok", "revisao_necessaria", "dados_insuficientes", "erro"] = "ok"
    status: Literal["ok", "no_match", "error"] = "ok"
    total_encontrados: Annotated[int, Field(ge=0)]
    candidatos: list[EventCandidate]
    previsao_clima: WeatherForecast | None = None
    filtros_aplicados: EventsFilter
    mensagens_aviso: list[str] = Field(default_factory=list)
    avisos_clima: list[str] = Field(default_factory=list, exclude=True)


class StoreCheckRequest(AgentContract):
    """Requisição de consulta de funcionamento de lojas e comércios."""

    termo: Annotated[str, Field(min_length=1, max_length=200)]
    regiao_administrativa: Annotated[str | None, Field(default=None, max_length=120)] = None
    data_hora: datetime | None = None
    categoria_grupo: Annotated[str | None, Field(default=None, max_length=120)] = None
    subcategoria: Annotated[str | None, Field(default=None, max_length=120)] = None
    latitude: float | None = None
    longitude: float | None = None


class StoreCheckResponse(AgentContract):
    """Resposta padronizada sobre funcionamento de lojas e links do Google Maps."""

    termo_buscado: str
    no_catalogo: bool
    status: Literal["aberto", "fechado", "agendamento", "desconhecido"]
    aberto_agora: bool | None = None
    mensagem: str
    nome_local: str | None = None
    codigo_local: str | None = None
    regiao_administrativa: str | None = None
    endereco: str | None = None
    horario_cadastrado: str | None = None
    coletado_em: str | None = None
    maps_local: str
    maps_lojas_entorno: str
    maps_como_chegar: str
    resposta_formatada_chat: str


class PosterReadRequest(AgentContract):
    """Requisição HTTP para leitura de cartaz ou print de evento via OCR (Semana 5)."""

    imagem_base64: Annotated[str, Field(min_length=1, max_length=15_000_000)]
    nome_arquivo: Annotated[str, Field(max_length=255)] | None = None


class PosterExtraction(AgentContract):
    """Contrato dos campos extraídos de um cartaz ou print de evento via OCR (Semana 5).

    Valores ilegíveis, cortados ou ausentes permanecem None e são listados em
    `campos_ausentes`, sem inventar nem assumir preço zero.
    """

    status: Literal["completa", "incompleta", "ilegivel", "arquivo_invalido"]
    nome_evento: Annotated[str, Field(min_length=1, max_length=300)] | None = None
    data_evento: date | None = None
    local_nome: Annotated[str, Field(min_length=1, max_length=300)] | None = None
    endereco: Annotated[str, Field(min_length=1, max_length=500)] | None = None
    regiao_administrativa: Annotated[str, Field(min_length=1, max_length=100)] | None = None
    horarios_sessoes: list[Annotated[str, Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")]] = Field(
        default_factory=list, max_length=20
    )
    preco_ingresso_reais: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    preco_ingresso_centavos: Centavos | None = None
    gratuito: bool | None = None
    campos_legiveis: list[str] = Field(default_factory=list)
    campos_ausentes: list[str] = Field(default_factory=list)
    confianca_media: Annotated[float, Field(ge=0.0, le=1.0)] | None = None
    motor_ocr: str = "rapidocr"
    texto_bruto_ocr: str = ""
    avisos: list[str] = Field(default_factory=list)
    fonte: Literal["cartaz_ocr"] = "cartaz_ocr"

    @property
    def data(self) -> date | None:
        """Alias compatível com DadosCartaz (Eventos e catálogo)."""
        return self.data_evento

    @property
    def local(self) -> str | None:
        """Alias compatível com DadosCartaz (Eventos e catálogo)."""
        return self.local_nome

    @property
    def sessoes(self) -> list[str]:
        """Alias compatível com DadosCartaz (Eventos e catálogo)."""
        return list(self.horarios_sessoes)

    @property
    def preco_ingresso(self) -> Decimal | None:
        """Alias compatível com DadosCartaz (Eventos e catálogo)."""
        return self.preco_ingresso_reais

    @property
    def preco_cortado(self) -> bool:
        """Indica se o preço do ingresso ficou ausente/cortado na leitura do cartaz."""
        return "preco_ingresso" in self.campos_ausentes or self.preco_ingresso_centavos is None

    def to_dados_cartaz(self) -> dict[str, object]:
        """Converte para o formato esperado por `DadosCartaz` / `conciliar_evento_cartaz` (Frente Eventos)."""
        return {
            "nome_evento": self.nome_evento or "Evento não identificado no cartaz",
            "data": self.data_evento,
            "local": self.local_nome,
            "sessoes": list(self.horarios_sessoes),
            "preco_ingresso": self.preco_ingresso_reais,
            "preco_cortado": self.preco_cortado,
            "texto_bruto_ocr": self.texto_bruto_ocr,
        }

    def to_financial_cost(self, descricao: str | None = None) -> FinancialCost:
        """Converte o ingresso extraído do cartaz em um item `FinancialCost` para o Agente Financeiro."""
        titulo = descricao or (f"Ingresso: {self.nome_evento}" if self.nome_evento else "Ingresso do cartaz")
        return FinancialCost(
            descricao=titulo[:300],
            categoria="entradas",
            valor_centavos=self.preco_ingresso_centavos,
            incidencia="por_pessoa",
            tipo_valor="confirmado" if self.preco_ingresso_centavos is not None else None,
            fonte="Leitura de cartaz (OCR)",
            observacao=self.avisos[0] if self.preco_cortado and self.avisos else None,
        )

    def destino_transporte(self) -> str:
        """Retorna o melhor destino disponível no cartaz para o Agente de Transporte."""
        return self.regiao_administrativa or self.endereco or self.local_nome or ""


