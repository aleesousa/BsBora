"""Classificação de intenção e extração de critérios, por regras (etapa 1 do ADR-003).

Separa perguntas sobre passeios fixos (locais do catálogo) de perguntas sobre
eventos (shows, sessões, programação) e de assuntos fora desse fluxo. O
resultado alimenta o gatilho em modo sombra (web_trigger.py) e, no futuro, a
consulta externa — que só pode ser montada a partir dos critérios extraídos,
nunca da mensagem do usuário (ver ConsultaExterna).

Nada aqui chama rede, banco ou modelo. A LLM só seria usada nos casos ambíguos
e somente se couber no orçamento do RNF07; com os tempos medidos na semana 3,
não cabe, e a pergunta é classificada como "outro" (ver classificar()).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from functools import lru_cache
import json
import logging
from pathlib import Path
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .agents.weather import RA_COORDINATES
from .calendar_queries import MONTHS, WEEKDAYS, is_calendar_only
from .contracts import CinemaTour, Tour
from .grounding import normalized, requested_fields, select_places
from .planning import asks_to_schedule
from .security import injection_rule

logger = logging.getLogger("uvicorn.error")

Intencao = Literal["passeio_fixo", "evento", "outro"]
Campo = Literal["preco_entrada", "preco_minimo", "preco_maximo", "horarios", "endereco", "acessibilidade",
                "duracao_estimada_minutos", "adequado_criancas", "fonte_url"]
# Assuntos que requested_fields() exclui de propósito porque o catálogo não tem
# esse dado. Não são "campo vazio": o esquema simplesmente não cobre.
CampoSemCobertura = Literal["alimentacao", "servicos_no_local", "libras", "programacao_permanente",
                            "transporte_publico"]
Tipo = Literal["natureza", "cultura", "gastronomia", "esporte"]
Publico = Literal["criancas", "idosos", "pessoas_com_deficiencia", "pets"]

# RNF07: resposta em até 5 s. Mediana do qwen2.5:3b na semana 3: 3,66 s por chamada
# (documentos/semana-3/relatorio_de_entrega.md). A resposta principal já usa uma
# chamada; uma segunda chamada para classificar não cabe.
ORCAMENTO_RNF07_MS = 5000
LATENCIA_LLM_MEDIANA_MS = 3660


# --- Detectores ---------------------------------------------------------------

# Mesmo vocabulário de cinema usado em retrieval.search_cinema (retrieval.py:204).
CINEMA = r"\b(cinema|cinemas|cine|filme|filmes|sessao|sessoes|cartaz)\b"
PEDIDO_PARQUE = (r"\b(?:ir (?:a|ao|para|pra)|passear (?:em|no|num)|visitar|conhecer|"
                 r"quero|queria|indique|sugira|recomende) (?:um |o |algum )?parques?\b")
CONDICAO_CHUVA = r"(?:se chover|se houver (?:previsao de )?chuva|em caso de chuva)"
OPCAO_COBERTA = (r"(?:aceito|(?:pode )?(?:sugerir|recomendar)|sugira|recomende)\s+"
                r"(?:(?:um|uma) )?(?:(?:local|lugar|passeio|opcao|alternativa) )?"
                r"(?:cobert[oa]|fechad[oa])")
PEDIDO_COBERTO_COM_CHUVA = re.compile(
    rf"\b(?:{CONDICAO_CHUVA}\s*,?\s*{OPCAO_COBERTA}|"
    rf"{OPCAO_COBERTA}\s+(?:(?:so|apenas|somente) )?{CONDICAO_CHUVA})\b"
)
CONSULTA_PREVISAO = (r"\b(?:(?:previsao|chance|possibilidade|probabilidade|risco) de chuva|"
                    r"previsao do tempo|vai chover|(?:verifiqu\w*|chec\w*|consult\w*|veja) "
                    r"(?:(?:o )?clima|(?:o )?tempo|se chove(?:r)?))\b")
EVENTO_FORTE = (r"\b(shows?|festivais|festival|festas?|eventos?|programacao|espetaculos?|concertos?|"
                r"em cartaz|filmes?|estreias?|palestras?|oficinas?|workshops?|lancamentos?|"
                r"apresentac(?:ao|oes)|pecas? de teatro|stand ?up|baladas?|ingressos? a venda|"
                r"o que (?:vai ter|esta rolando|rola|acontece))\b")
EVENTO_FRACO = r"\b(sessao|sessoes|cinema|cinemas|peca|pecas)\b"
GENERICO_O_QUE_TEM = r"\bo que (?:tem|ha|fazer|da pra fazer|tem pra fazer)\b"
TEMPORAL = (rf"\b(hoje|amanha|depois de amanha|fim de semana|feriado|esta semana|essa semana|"
            rf"proxima semana|este mes|esse mes|neste mes|nesse mes|dia \d{{1,2}}|"
            rf"\d{{1,2}}/\d{{1,2}}|{'|'.join(MONTHS)}|{'|'.join(WEEKDAYS)}(?:-feira)?s?)\b")
PASSEIO = (r"\b(passeios?|visitar|visita|visitacao|conhecer|atrac(?:ao|oes)|lugar(?:es)?|locais|local|"
           r"parques?|museus?|trilhas?|cachoeiras?|mirantes?|igrejas?|templos?|catedral|santuarios?|"
           r"jardim|zoologico|feira|praca|palacio|memorial|monumentos?|ar livre|piquenique|"
           r"recomend\w*|indica\w*|sugest\w*|sugir\w*|roteiro|o que fazer|"
           r"onde (?:posso|da pra|tem|ha|fazer|ir))\b")
TRANSPORTE = (r"\b(passagem|passagens|linhas? de onibus|onibus|metro|uber|taxi|como chegar|"
              r"trajeto|rota|rotas|estacionar)\b")
ESTADOS_FORA_DO_DF = (
    "acre alagoas amapa amazonas bahia ceara goias maranhao minas para paraiba parana pernambuco "
    "piaui rondonia roraima sergipe tocantins ac al ap am ba ce es go ma mt ms mg pa pb pr pe pi "
    "rj rn rs ro rr sc sp se to"
).split() + [
    "espirito santo", "mato grosso", "mato grosso do sul", "minas gerais", "rio de janeiro",
    "rio grande do norte", "rio grande do sul", "santa catarina", "sao paulo",
]
OUTROS_DESTINOS_FORA_DO_DF = (
    "alto paraiso|aguas lindas|valparaiso|planaltina de goias|entorno|paris|europa|nova york|lisboa|"
    "buenos aires|disney|orlando|exterior"
).split("|")
# Atrações famosas de outros estados: contam em qualquer posição da frase.
ATRACOES_FORA_DO_DF = (
    r"masp|museu do amanha|beto carrero|museu egipcio|rosa cruz|cristo redentor|pao de acucar|"
    r"cataratas do iguacu|ibirapuera|inhotim|pelourinho|chapada dos veadeiros|chapada diamantina|"
    r"lencois maranhenses|fernando de noronha|jalapao|parque da monica"
)
ATRACAO_FORA_DO_DF = re.compile(rf"\b(?:{ATRACOES_FORA_DO_DF})\b")


TIPOS: dict[Tipo, str] = {
    "natureza": r"\b(natureza|trilhas?|cachoeiras?|parques?|verde|ecologic\w*|ar livre|bosque|lago|mata)\b",
    "cultura": r"\b(cultur\w*|museus?|exposic\w*|artes?|artistic\w*|historic\w*|historia|teatro|"
               r"patrimonio|arquitetura|monumentos?)\b",
    "gastronomia": r"\b(gastronom\w*|comida|comer|restaurantes?|bar|bares|cafes?|cafeteria|almoco|jantar|"
                   r"feira gastronomica|vinicolas?|vinhos?)\b",
    "esporte": r"\b(esportes?|esportiv\w*|estadio|pedalar|bicicleta|corrida|surf\w*|escalada|kart|tirolesa)\b",
}
PUBLICOS: dict[Publico, str] = {
    "criancas": r"\b(crianca|criancas|infantil|filhos?|filhas?|bebes?|criancada|kids)\b",
    "idosos": r"\b(idosos?|idosas?|terceira idade|avos?|avo)\b",
    "pessoas_com_deficiencia": (r"\b(cadeira de rodas|cadeirante|deficien\w*|mobilidade reduzida|pcd|"
                                r"acessivel|acessiveis|rampa|rampas)\b"),
    "pets": r"\b(pets?|cachorros?|cao|caes|gatos?)\b",
}
SEM_COBERTURA: dict[CampoSemCobertura, str] = {
    "alimentacao": r"\b(prato|pratos|almoco|refeicao|refeicoes|consumo|cardapio)\b",
    "servicos_no_local": r"\b(valet|manobrista|estacionamento pago|guarda volumes|wi ?fi)\b",
    "libras": r"\b(libras|interprete)\b",
    "programacao_permanente": r"\b(exposicao permanente|horarios? da exposicao|sessao das|horario da sessao|"
                              r"horarios das sessoes)\b",
    "transporte_publico": r"\b(onibus|passagem|linhas? de onibus|metro)\b",
}

# Regiões Administrativas: mesma lista do Agente de Clima, mais apelidos comuns.
REGIOES: dict[str, str] = {}
for _chave in RA_COORDINATES:
    for _apelido in _chave.split("/"):
        REGIOES[_apelido.strip()] = _chave
REGIOES.update({"asa sul": "plano piloto", "asa norte": "plano piloto", "esplanada": "plano piloto",
                "eixo monumental": "plano piloto", "lago oeste": "sobradinho", "estrutural": "scia/estrutural"})
DESTINOS_DO_DF = {*REGIOES, "brasilia", "distrito federal", "df"}
# Nomes do IBGE que também descrevem elementos de um passeio ou do próprio cadastro.
# A UF desambigua o município quando a pergunta se refere ao local de fora do DF.
NOMES_AMBIGUOS = {"datas", "mirante", "pedra", "pontao", "roteiro", "vinhedo"}
# Sem acento, "Pará" também pode ser a preposição que segue o nome do local.
QUALIFICADORES_UF = set(ESTADOS_FORA_DO_DF) - {"para"}
POSICAO_DESTINO = re.compile(
    r"\b(?:(?P<origem>moro|vivo|resido) )?(?P<preposicao>em|no|na|nos|nas|para|pra|ate|ao|perto de) "
)


@lru_cache(maxsize=1)
def _destinos_externos() -> tuple[set[str], int]:
    linhas = Path(__file__).with_name("municipios_ibge.txt").read_text(encoding="utf-8").splitlines()
    destinos = {linha for linha in linhas if linha and not linha.startswith("#")}
    destinos.update(ESTADOS_FORA_DO_DF)
    destinos.update(OUTROS_DESTINOS_FORA_DO_DF)
    return destinos, max(len(nome.split()) for nome in destinos | DESTINOS_DO_DF)


def _destino_fora_do_df(texto: str) -> bool:
    destinos, max_palavras = _destinos_externos()
    for posicao in POSICAO_DESTINO.finditer(texto):
        if posicao.group("origem"):
            continue
        palavras = texto[posicao.end():].split(maxsplit=max_palavras + 1)
        for tamanho in range(min(len(palavras), max_palavras), 0, -1):
            nome = " ".join(palavras[:tamanho])
            if nome in DESTINOS_DO_DF or nome in NOMES_AMBIGUOS:
                restante = " ".join(palavras[tamanho:])
                if any(restante == estado or restante.startswith(estado + " ") for estado in QUALIFICADORES_UF):
                    return True
                break
            if nome == "natal" and posicao.group("preposicao") == "no":
                break
            if nome in destinos:
                return True
    return False


def menciona_fora_do_df(texto: str) -> bool:
    texto = normalized(texto)
    return bool(ATRACAO_FORA_DO_DF.search(texto)) or _destino_fora_do_df(texto)

# Palavras capitalizadas que não são nomes de local.
NAO_LOCAL = set((
    "qual quais onde quando quanto quantos quanta como quero queria gostaria procuro tenho estou estamos "
    "esta existe existem tem ha vou vamos pode posso preciso sabe voce voces o a os as um uma em no na nos "
    "nas e mas para pra que me oi ola recomenda recomende indica indique sugira sugere hoje amanha "
    "domingo sabado segunda terca quarta quinta sexta brasilia df distrito federal bsbora r libras "
    "pix sim nao obrigado obrigada por favor eu nos ele ela isso esse essa aquele aquela"
).split())
SUBSTANTIVOS_LOCAL = (r"museu|parque|jardim|igreja|catedral|templo|santuario|teatro|cine|feira|cachoeira|"
                      r"trilha|mirante|praca|palacio|memorial|biblioteca|zoologico|estadio|torre|ponte|"
                      r"espaco|centro cultural|galeria|mosteiro|mesquita|planetario|vinicola|fazenda|"
                      r"ermida|casa|complexo|pontao|orla|calcadao|setor|vale|salto|morro|poco|lagoa|gruta|chapada")
ADJETIVOS_GENERICOS = set((
    "gratuito gratuita gratis coberto coberta aberto aberta ecologico ecologica cultural publico publica "
    "bonito bonita legal perto proximo proxima bom boa barato barata infantil grande pequeno pequena "
    "novo nova famoso famosa historico historica com sem para pra que onde no na em e ou de"
).split())


# --- Modelos ------------------------------------------------------------------

class CriteriosPasseio(BaseModel):
    """Critérios extraídos por regras. Nenhum campo guarda a mensagem do usuário."""

    model_config = ConfigDict(extra="forbid")

    local: str | None = Field(None, max_length=120, description="Nome do local como está no catálogo, "
                              "ou a menção encontrada na pergunta se o local não foi recuperado.")
    local_codigos: list[str] = Field(default_factory=list, description="Códigos do catálogo identificados.")
    local_status: Literal["identificado", "ambiguo", "mencionado_nao_recuperado", "nao_mencionado"] = "nao_mencionado"
    campos: list[Campo] = Field(default_factory=list)
    campos_sem_cobertura: list[CampoSemCobertura] = Field(default_factory=list)
    tipos: list[Tipo] = Field(default_factory=list)
    regiao: str | None = Field(None, description="Região Administrativa normalizada (sem acento).")
    gratuito: bool | None = None
    preco_maximo_centavos: int | None = Field(None, ge=0)
    duracao_maxima_minutos: int | None = Field(None, gt=0)
    publico: list[Publico] = Field(default_factory=list)
    ambiente: Literal["coberto", "aberto"] | None = None


class ResultadoIntencao(BaseModel):
    intencao: Intencao
    motivo: str = Field(description="Código curto da regra que decidiu, para logs e testes.")
    sinais: list[str] = Field(default_factory=list)
    ambigua: bool = False
    agendamento: bool = False
    criterios: CriteriosPasseio | None = None


_SEGURO = re.compile(r"^[\wÀ-ÿ'’()\-–. ]+$")


class ConsultaExterna(BaseModel):
    """Única forma de algo sair do sistema no futuro (ADR-003, seção 3.1).

    Só pode ser criada por ConsultaExterna.de_criterios(): contém o nome do local
    (até 12 palavras, sem pontuação de frase), os campos pedidos e, opcionalmente,
    tipo e região. Não há campo para mensagem, histórico, sessão ou perfil, e
    extra="forbid" impede acrescentá-los. Nesta fase, nada envia esta consulta.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    local: str | None = Field(None, max_length=120)
    campos: tuple[str, ...] = ()
    tipo: Tipo | None = None
    regiao: str | None = Field(None, max_length=40)

    @field_validator("local", "regiao")
    @classmethod
    def _sem_texto_livre(cls, value):
        if value is None:
            return value
        if len(value.split()) > 12 or not _SEGURO.fullmatch(value) or injection_rule(value):
            raise ValueError("A consulta externa aceita apenas um nome de local ou região.")
        nome = normalized(value)
        destinos, _ = _destinos_externos()
        if menciona_fora_do_df(value) or (nome in destinos and nome not in DESTINOS_DO_DF | NOMES_AMBIGUOS):
            raise ValueError("O BSBora só consulta locais do Distrito Federal.")
        return value

    @classmethod
    def de_criterios(cls, criterios: CriteriosPasseio) -> ConsultaExterna | None:
        regiao = criterios.regiao if criterios.regiao in RA_COORDINATES else None
        if not criterios.local and not criterios.tipos:
            return None
        rotulos = [ROTULO_CAMPO[c] for c in criterios.campos if c in ROTULO_CAMPO]
        rotulos += [ROTULO_SEM_COBERTURA[c] for c in criterios.campos_sem_cobertura]
        try:
            return cls(local=criterios.local, campos=tuple(dict.fromkeys(rotulos)),
                       tipo=None if criterios.local else criterios.tipos[0], regiao=regiao)
        except ValueError:
            return None  # Na dúvida, nada sai do sistema.

    def texto(self) -> str:
        partes = [self.local or self.tipo, *self.campos, self.regiao, "Distrito Federal"]
        return " ".join(p for p in partes if p)


ROTULO_CAMPO = {"preco_entrada": "preço entrada", "preco_minimo": "preço entrada", "preco_maximo": "preço entrada",
                "horarios": "horário de funcionamento", "endereco": "endereço",
                "acessibilidade": "acessibilidade", "duracao_estimada_minutos": "duração da visita",
                "adequado_criancas": "crianças"}
ROTULO_SEM_COBERTURA = {"alimentacao": "cardápio preços", "servicos_no_local": "serviços estacionamento",
                        "libras": "intérprete de libras", "programacao_permanente": "exposição permanente horário",
                        "transporte_publico": "como chegar transporte público"}


# --- Extração -----------------------------------------------------------------

def _mencoes_capitalizadas(mensagem: str) -> list[str]:
    """Sequências de palavras com inicial maiúscula (ou siglas), unidas por de/do/da."""
    tokens = re.findall(r"[\wÀ-ÿ'’\-–]+|[^\w\s]", mensagem)
    mencoes, atual = [], []
    conectivos = {"de", "do", "da", "dos", "das", "e"}

    def fechar():
        while atual and atual[-1].casefold() in conectivos:
            atual.pop()
        if atual:
            mencoes.append(" ".join(atual))
        atual.clear()

    for token in tokens:
        maiuscula = token[:1].isupper() and (len(token) >= 3 or token.isupper() and len(token) >= 2)
        apos_conectivo = bool(atual) and atual[-1].casefold() in conectivos
        # "Museu do Amanhã": depois de um conectivo, a palavra faz parte do nome.
        if maiuscula and (normalized(token) not in NAO_LOCAL or apos_conectivo):
            atual.append(token)
        elif atual and normalized(token) in {"brasilia", "df"}:
            atual.append(token)  # "Rodoviária de Brasília" é um nome; "Brasília" sozinha não.
        elif atual and token.casefold() in conectivos:
            atual.append(token)
        else:
            fechar()
    fechar()
    return [m for m in mencoes if normalized(m) not in REGIOES and normalized(m) not in NAO_LOCAL]


def _mencoes_minusculas(texto: str) -> list[str]:
    """Para mensagens sem maiúsculas: "do jardim botanico", "no museu do amanha"."""
    mencoes = []
    padrao = rf"(?:^|\b(?:o|a|do|da|no|na|ao|pelo|pela|sobre)\s)((?:{SUBSTANTIVOS_LOCAL})(?:\s[a-z0-9]+){{1,4}})"
    for match in re.finditer(padrao, texto):
        palavras = match.group(1).split()
        nome = [palavras[0]]
        for palavra in palavras[1:]:
            if palavra in {"de", "do", "da", "dos", "das"} and len(nome) < 4:
                nome.append(palavra)
                continue
            if palavra in ADJETIVOS_GENERICOS or palavra in NAO_LOCAL:
                break
            nome.append(palavra)
        while nome and nome[-1] in {"de", "do", "da", "dos", "das"}:
            nome.pop()
        if len(nome) >= 2:
            mencoes.append(" ".join(nome))
    return mencoes


def _regiao(texto: str, local: str | None) -> str | None:
    ocupado = normalized(local) if local else ""
    for apelido in sorted(REGIOES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(apelido)}\b", texto) and apelido not in ocupado:
            return REGIOES[apelido]
    return None


def _preco_maximo(texto: str) -> int | None:
    match = re.search(r"r\s?\$?\s?(\d+)(?:[,.](\d{2}))?|(\d+)(?:[,.](\d{2}))?\s?reais", texto)
    if not match:
        return None
    inteiro, centavos = (match.group(1), match.group(2)) if match.group(1) else (match.group(3), match.group(4))
    return int(inteiro) * 100 + int(centavos or 0)


def _duracao_maxima(texto: str) -> int | None:
    if re.search(r"\bmeia hora\b", texto):
        return 30
    if match := re.search(r"\b(\d+)\s?(?:h|horas?)\b", texto):
        return int(match.group(1)) * 60
    if match := re.search(r"\b(\d+)\s?(?:min|minutos?)\b", texto):
        return int(match.group(1))
    return None


def pede_previsao(texto: str) -> bool:
    texto = normalized(texto)
    return bool(re.search(CONSULTA_PREVISAO, texto) or PEDIDO_COBERTO_COM_CHUVA.search(texto))


def pede_parque_com_previsao(texto: str) -> bool:
    texto = normalized(texto)
    return bool(re.search(PEDIDO_PARQUE, texto) and pede_previsao(texto) and not re.search(CINEMA, texto))


def extrair_criterios(mensagem: str, tours: Sequence[Tour] = ()) -> CriteriosPasseio:
    """Extrai critérios da pergunta. `tours` são os passeios recuperados pelo RAG."""
    texto = normalized(mensagem)
    selecao = select_places(mensagem, list(tours)) if tours else None
    local, codigos, status = None, [], "nao_mencionado"
    if selecao is not None and selecao.status in {"named", "ambiguous"}:
        codigos = selecao.codes
        status = "identificado" if selecao.status == "named" else "ambiguo"
        local = selecao.tours[0].nome if selecao.status == "named" else None
    else:
        mencoes = _mencoes_capitalizadas(mensagem) or _mencoes_minusculas(texto)
        if mencoes:
            local, status = max(mencoes, key=len)[:120], "mencionado_nao_recuperado"
    gratuito = True if re.search(r"\b(gratuit\w*|gratis|de graca|sem custo|entrada franca)\b", texto) else None
    coberto = re.search(r"\b(?:cobert[oa]|fechad[oa])\b", texto)
    chuva_implicita = not pede_previsao(texto) and re.search(r"\b(?:chuva|chovendo|chover)\b", texto)
    ambiente = ("coberto" if coberto or chuva_implicita else
                "aberto" if re.search(r"\bar livre\b|\bao ar\b|\bdescoberto\b", texto) else None)
    return CriteriosPasseio(
        local=local, local_codigos=codigos, local_status=status,
        campos=requested_fields(mensagem),
        campos_sem_cobertura=[c for c, p in SEM_COBERTURA.items() if re.search(p, texto)],
        tipos=[t for t, p in TIPOS.items() if re.search(p, texto)],
        regiao=_regiao(texto, local),
        gratuito=gratuito,
        preco_maximo_centavos=None if gratuito else _preco_maximo(texto),
        duracao_maxima_minutos=_duracao_maxima(texto),
        publico=[p for p, padrao in PUBLICOS.items() if re.search(padrao, texto)],
        ambiente=ambiente,
    )


# --- Classificação ------------------------------------------------------------

ClassificadorLLM = Callable[[str], Intencao]


def classificar(mensagem: str, tours: Sequence[Tour] = (), *, llm: ClassificadorLLM | None = None,
                orcamento_restante_ms: float = ORCAMENTO_RNF07_MS - LATENCIA_LLM_MEDIANA_MS,
                latencia_llm_ms: float = LATENCIA_LLM_MEDIANA_MS) -> ResultadoIntencao:
    """Classifica por regras. A LLM só é consultada em caso ambíguo e se couber no orçamento.

    O padrão de `orcamento_restante_ms` desconta a chamada principal da resposta;
    por isso, com os tempos atuais, a LLM nunca é chamada e o caso ambíguo vira "outro".
    """
    texto = normalized(mensagem)
    criterios = extrair_criterios(mensagem, tours)
    agendamento = asks_to_schedule(mensagem)
    nomeado_cinema = any(isinstance(t, CinemaTour) for t in tours if t.codigo in criterios.local_codigos)
    nomeado = criterios.local_status in {"identificado", "ambiguo"} and not nomeado_cinema
    tem_campo = bool(criterios.campos or criterios.campos_sem_cobertura)

    sinais = []
    forte = bool(re.search(EVENTO_FORTE, texto))
    fraco = bool(re.search(EVENTO_FRACO, texto)) or nomeado_cinema
    temporal = bool(re.search(TEMPORAL, texto))
    passeio = bool(re.search(PASSEIO, texto)) or nomeado or bool(criterios.tipos)
    for nome, ativo in (("evento_forte", forte), ("evento_fraco", fraco), ("temporal", temporal),
                        ("passeio", passeio), ("local_nomeado", nomeado), ("campo", tem_campo)):
        if ativo:
            sinais.append(nome)

    def resultado(intencao, motivo, ambigua=False):
        return ResultadoIntencao(intencao=intencao, motivo=motivo, sinais=sinais, ambigua=ambigua,
                                 agendamento=agendamento,
                                 criterios=criterios if intencao == "passeio_fixo" else None)

    if re.fullmatch(r"(?:oi|ola|bom dia|boa tarde|boa noite)", texto):
        return resultado("outro", "saudacao")
    if is_calendar_only(mensagem):
        return resultado("outro", "somente_calendario")
    # Transporte é do Agente de Transporte; o fluxo de passeios não deve ir à web por isso.
    if menciona_fora_do_df(mensagem):
        return resultado("outro", "fora_do_df")
    if re.search(TRANSPORTE, texto) and not criterios.campos:
        return resultado("outro", "transporte")
    if forte:
        return resultado("evento", "evento_forte")
    if fraco and (temporal or not nomeado):
        return resultado("evento", "evento_fraco")
    if nomeado and tem_campo:
        return resultado("passeio_fixo", "local_e_campo")
    if re.search(GENERICO_O_QUE_TEM, texto) and temporal:
        # "O que tem no CCBB sábado?": programação do dia ou o próprio local.
        return _ambiguo(mensagem, resultado, llm, orcamento_restante_ms, latencia_llm_ms, criterios)
    if passeio or tem_campo or criterios.local_status == "mencionado_nao_recuperado":
        return resultado("passeio_fixo", "regras_passeio")
    return resultado("outro", "sem_sinal")


def _ambiguo(mensagem, resultado, llm, orcamento_restante_ms, latencia_llm_ms, criterios):
    if llm is None or latencia_llm_ms > orcamento_restante_ms:
        logger.info(json.dumps({"event": "intent_ambigua", "acao": "outro",
                                "motivo": "sem_llm" if llm is None else "llm_fora_do_orcamento_rnf07",
                                "orcamento_restante_ms": orcamento_restante_ms,
                                "latencia_llm_ms": latencia_llm_ms}))
        return resultado("outro", "ambigua_fora_do_orcamento", ambigua=True)
    try:
        intencao = llm(mensagem)
    except Exception:  # A LLM nunca derruba a classificação.
        intencao = "outro"
    if intencao not in {"passeio_fixo", "evento", "outro"}:
        intencao = "outro"
    return resultado(intencao, "ambigua_llm", ambigua=True)
