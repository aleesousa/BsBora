"""Recebimento da imagem do cartaz e contrato da leitura (Semana 5).

A frente de Leitura de cartazes implementa o OCR real. Até a integração, a API
usa `ler_cartaz_simulado`, que devolve o cartaz fictício da demonstração no
mesmo formato. Para trocar pela leitura real, basta registrar outra função com a
assinatura `LeitorCartaz` em `app.state.leitor_cartaz`.

Regra do contrato: um campo que não pôde ser lido fica com valor `None` e status
"desconhecido" (nunca 0 ou texto vazio); um campo lido com dúvida fica com o
valor encontrado e status "ambiguo", e o Planejador pede confirmação antes de usá-lo.
"""

from datetime import date, time
import hashlib
from typing import Annotated, Callable, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ...errors import AssistantError

LIMITE_BYTES = 5 * 1024 * 1024
StatusCampo = Literal["lido", "desconhecido", "ambiguo"]
MimeImagem = Literal["image/png", "image/jpeg", "image/webp"]


class ContratoCartaz(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _conferir_status(valor, status: StatusCampo, campo: str) -> None:
    vazio = valor is None or valor == []
    if status == "desconhecido" and not vazio:
        raise ValueError(f"{campo}: valor desconhecido deve ser nulo.")
    if status != "desconhecido" and vazio:
        raise ValueError(f"{campo}: informe o valor ou use o status 'desconhecido'.")


class LeituraCartaz(ContratoCartaz):
    """Campos que a frente de Leitura de cartazes devolve para o Planejador."""

    evento: Annotated[str, Field(min_length=1, max_length=300)] | None = None
    evento_status: StatusCampo = "desconhecido"
    data: date | None = None
    data_status: StatusCampo = "desconhecido"
    local: Annotated[str, Field(min_length=1, max_length=300)] | None = None
    local_status: StatusCampo = "desconhecido"
    sessoes: list[time] = Field(default_factory=list, max_length=20)
    sessoes_status: StatusCampo = "desconhecido"
    preco_centavos: Annotated[int, Field(ge=0, strict=True)] | None = None
    preco_status: StatusCampo = "desconhecido"
    texto_bruto: Annotated[str, Field(max_length=5000)] = ""
    fonte: Literal["ocr", "simulada"]

    @model_validator(mode="after")
    def validar_campos(self):
        for campo in ("evento", "data", "local", "sessoes", "preco_centavos"):
            status = getattr(self, f"{campo.removesuffix('_centavos')}_status")
            _conferir_status(getattr(self, campo), status, campo)
        self.sessoes = sorted(set(self.sessoes))
        return self


class ImagemRecebida(ContratoCartaz):
    """Metadados da imagem enviada, usados nas evidências da demonstração."""

    nome_arquivo: Annotated[str, Field(max_length=255)] | None = None
    mime: MimeImagem
    tamanho_bytes: int
    sha256: str


class CartazRecebido(ContratoCartaz):
    imagem: ImagemRecebida
    leitura: LeituraCartaz


LeitorCartaz = Callable[[bytes, str], LeituraCartaz]

OrigemDado = Literal["cartaz", "pedido", "catalogo", "estimativa", "indisponivel"]


class SessaoAvaliada(ContratoCartaz):
    horario: time
    compativel: bool
    motivo: str


class AnaliseCartaz(ContratoCartaz):
    """Como o Planejador combinou o cartaz com a pergunta e os agentes."""

    sair_apos: time | None = None
    voltar_ate: time | None = None
    tempo_deslocamento_min: int | None = None
    orcamento_considerado_centavos: int
    sessao_selecionada: time | None = None
    sessoes_avaliadas: list[SessaoAvaliada] = Field(default_factory=list)
    ingresso_centavos: int | None = None
    transporte_centavos: int | None = None
    total_estimado_centavos: int | None = None
    # Positivo: quanto sobra. Negativo: quanto falta. None: não dá para calcular ainda.
    saldo_centavos: int | None = None
    origem_dados: dict[str, OrigemDado] = Field(default_factory=dict)
    pendencias: list[str] = Field(default_factory=list)
    resumo: str


def detectar_mime(conteudo: bytes) -> MimeImagem | None:
    """Identifica o formato pelo conteúdo, sem confiar na extensão do arquivo."""
    if conteudo.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if conteudo.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if conteudo[:4] == b"RIFF" and conteudo[8:12] == b"WEBP":
        return "image/webp"
    return None


def validar_imagem(conteudo: bytes, nome_arquivo: str | None = None) -> ImagemRecebida:
    if not conteudo:
        raise AssistantError(422, "O arquivo do cartaz está vazio. Envie uma imagem PNG, JPEG ou WebP.")
    if len(conteudo) > LIMITE_BYTES:
        raise AssistantError(413, "A imagem do cartaz deve ter no máximo 5 MB.")
    mime = detectar_mime(conteudo)
    if mime is None:
        raise AssistantError(415, "Formato não suportado. Envie o cartaz como imagem PNG, JPEG ou WebP.")
    return ImagemRecebida(nome_arquivo=(nome_arquivo or None) and nome_arquivo[:255], mime=mime,
                          tamanho_bytes=len(conteudo), sha256=hashlib.sha256(conteudo).hexdigest())


def ler_cartaz_simulado(conteudo: bytes, mime: str) -> LeituraCartaz:
    """Cartaz fictício da demonstração: sessões às 16h e 19h, ingresso de R$ 30."""
    return LeituraCartaz(
        evento="Show de demonstração BsBora", evento_status="lido",
        local="Espaço Cultural de Demonstração", local_status="lido",
        sessoes=[time(16), time(19)], sessoes_status="lido",
        preco_centavos=3000, preco_status="lido",
        texto_bruto="SHOW DE DEMONSTRAÇÃO BSBORA | Sessões 16h e 19h | Ingresso R$ 30,00",
        fonte="simulada",
    )
