"""Adapta sessões publicadas sem alterar a tabela nem depender do CSV local."""

from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel, Field, StrictBool, ValidationError

from .config import Settings
from .contracts import CinemaTour, today_local
from .errors import AssistantError


def _inferir_ra_cinema(cinema_nome: str, cinema_endereco: str | None) -> str:
    """Infere a Região Administrativa do DF a partir do nome ou endereço do cinema."""
    texto = f"{cinema_nome} {cinema_endereco or ''}".lower()
    regras = (
        (("lago sul", "cine araujo lago sul", "cine araújo lago sul", "gilberto salomão", "gilberto salomao"), "Lago Sul"),
        (("lago norte", "iguatemi"), "Lago Norte"),
        (("águas claras", "aguas claras", "df plaza", "felicitta"), "Águas Claras"),
        (("taguatinga", "alameda", "jk shopping"), "Taguatinga"),
        (("parkshopping", "park shopping", "guará", "guara"), "Guará"),
        (("ceilândia", "ceilandia"), "Ceilândia"),
        (("samambaia",), "Samambaia"),
        (("gama",), "Gama"),
        (("sobradinho",), "Sobradinho"),
        (("planaltina",), "Planaltina"),
        (("sudoeste", "terraço", "terraco"), "Sudoeste/Octogonal"),
        (("asa sul", "asa norte", "pier 21", "conjunto nacional", "pátio brasil", "patio brasil",
          "venâncio", "venancio", "liberty mall", "boulevard", "casa park", "casapark",
          "cine brasília", "cine brasilia", "drive-in", "drive in", "eixo monumental"), "Plano Piloto"),
    )
    for termos, ra in regras:
        if any(t in texto for t in termos):
            return ra
    return "Não informada"


class CinemaSession(BaseModel):
    id: UUID
    cinema_nome: Annotated[str, Field(min_length=1, max_length=300)]
    cinema_endereco: str | None = None
    filme: Annotated[str, Field(min_length=1, max_length=300)]
    genero: str | None = None
    duracao_min: Annotated[int, Field(ge=0)] | None = None
    classificacao: str | None = None
    data: date
    horario: time
    sala: str | None = None
    tipo_sessao: str | None = None
    preco_inteira: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    preco_meia_estimado: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    publicado: StrictBool
    coletado_em: datetime

    def as_tour(self):
        details = [self.genero, f"Classificação: {self.classificacao or 'não informada'}",
                   self.sala, self.tipo_sessao]
        rules = "Inteira com taxa de conveniência online."
        if self.preco_meia_estimado is not None:
            rules += f" Meia-entrada estimada pelo BSBora: R$ {self.preco_meia_estimado:.2f}; não é preço confirmado."
        rules += " O orçamento usa a inteira. Confirme preços e condições na Ingresso.com."
        collected = self.coletado_em
        if collected.tzinfo:
            collected = collected.astimezone(ZoneInfo("America/Sao_Paulo"))
        return CinemaTour(
            codigo=f"CIN-{self.id}", nome=f"{self.filme} — {self.cinema_nome}",
            descricao=" · ".join(d for d in details if d), categoria="entretenimento",
            regiao_administrativa=_inferir_ra_cinema(self.cinema_nome, self.cinema_endereco), endereco=self.cinema_endereco,
            cinema_nome=self.cinema_nome,
            ambiente="coberto", adequado_criancas=None,
            horarios=f"{self.data.strftime('%d/%m/%Y')} às {self.horario.strftime('%H:%M')}",
            preco_minimo=self.preco_inteira, preco_maximo=self.preco_inteira,
            regras_preco=rules, duracao_estimada_minutos=self.duracao_min or None,
            fonte_url="https://www.ingresso.com/cinemas", verificado_em=collected.date(),
            publicado=self.publicado, sessao_data=self.data, sessao_horario=self.horario,
        )


async def load_cinema(settings: Settings, client: httpx.AsyncClient) -> list[CinemaTour]:
    """Lê todas as páginas; nunca assume que o limite do servidor é 1000."""
    tours, seen, offset = [], set(), 0
    try:
        while True:
            response = await client.get(f"{settings.supabase_url}/rest/v1/sessoes_cinema", params={
                "select": "*", "publicado": "eq.true", "data": f"gte.{today_local().isoformat()}",
                "order": "data.asc,horario.asc,id.asc", "limit": 500, "offset": offset,
            }, headers={"apikey": settings.supabase_publishable_key}, timeout=12)
            if response.status_code == 404:
                raise AssistantError(503, "A tabela sessoes_cinema não está disponível. Confira as migrações no Supabase.")
            response.raise_for_status()
            page = response.json()
            if not isinstance(page, list):
                raise ValueError("Resposta inválida.")
            if not page:
                return tours
            for row in page:
                session = CinemaSession.model_validate(row)
                if session.id in seen:
                    raise ValueError("Paginação sem avanço ou sessão duplicada.")
                seen.add(session.id)
                # Repete a checagem de visibilidade mesmo que o servidor ignore o filtro.
                if session.publicado and session.data >= today_local():
                    tour = session.as_tour()
                    if tour.upcoming:
                        tours.append(tour)
            offset += len(page)
    except (httpx.HTTPError, ValueError, ValidationError) as exc:
        raise AssistantError(503, "Não foi possível consultar as sessões publicadas. Confira a estrutura e a conexão do Supabase.") from exc
