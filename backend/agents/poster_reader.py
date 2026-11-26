"""Leitura de cartazes e prints de eventos com OCR e extração determinística (Semana 5).

Responsável: Eduarda (Duda) — Ciência de Dados.

Fluxo:
1. Recebe bytes da imagem, string Base64 (ou Data URL) ou caminho de arquivo.
2. Valida integridade e formato da imagem com Pillow (PNG, JPEG, WEBP).
3. Executa OCR local via RapidOCR (ONNX Runtime, CPU, 100% offline).
4. Verifica segurança contra prompt injection visual (`reject_injection`).
5. Extrai de forma determinística `nome_evento`, `data_evento`, `local_nome`,
   `endereco`, `regiao_administrativa`, `horarios_sessoes` e `preco_ingresso`.
6. Nunca inventa preços ou horários: campos cortados ou ilegíveis permanecem
   `None` e geram avisos explícitos em `PosterExtraction`.
"""

from __future__ import annotations

import base64
from datetime import date
from decimal import Decimal, InvalidOperation
import io
from pathlib import Path
import re
from typing import Callable

from PIL import Image, UnidentifiedImageError

from ..planning import normalized
from ..security import reject_injection
from .contracts import PosterExtraction
from .weather import resolve_ra

MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB
# Limites de dimensão: um arquivo comprimido pequeno pode "expandir" para uma
# imagem enorme na memória (bomba de descompressão). Conferimos largura/altura
# no cabeçalho ANTES de decodificar os pixels.
MAX_IMAGE_SIDE_PX = 8_000
MAX_IMAGE_PIXELS = 25_000_000  # 25 megapixels (ex.: 5000 x 5000)
ALLOWED_FORMATS = {"PNG", "JPEG", "JPG", "WEBP", "BMP"}

# Sem estes campos não é seguro planejar (data errada = plano errado).
CAMPOS_OBRIGATORIOS_LEITURA_COMPLETA = (
    "nome_evento",
    "data_evento",
    "local_nome",
    "horarios_sessoes",
    "preco_ingresso",
)

_OCR_ENGINE = None

HEADER_IGNORE_PATTERNS = (
    "mostra cultural bsbora",
    "bsbora",
    "apresenta",
    "convida",
)

VENUE_KNOWN_MAP = {
    "cine brasilia": ("Cine Brasília", "EQS 106/107, Asa Sul, Brasília - DF", "Plano Piloto"),
    "ccbb": ("CCBB Brasília", "SCES Trecho 2, Brasília - DF", "Plano Piloto"),
    "teatro nacional": ("Teatro Nacional Cláudio Santoro", "SCTN, Via N2, Brasília - DF", "Plano Piloto"),
    "museu nacional": ("Museu Nacional da República", "Setor Cultural Sul, Lote 2, Brasília - DF", "Plano Piloto"),
    "cine cultura liberty mall": ("Cine Cultura Liberty Mall", "SCN Quadra 2, Asa Norte, Brasília - DF", "Plano Piloto"),
}

KNOWN_TITLE_FIXES = {
    "festivaldeteatroe": "Festival de Teatro e",
    "festival de teatro e cinema de brasilia": "Festival de Teatro e Cinema de Brasília",
    "sessaoespecial cinecultura": "Sessão Especial Cine Cultura",
    "sessaoespecial": "Sessão Especial",
    "cinecultura": "Cine Cultura",
    "cine brasilia": "Cine Brasília",
}

DATE_SLASH_RE = re.compile(r"\b([0-3]?\d)[/-]([01]?\d)[/-](20\d{2}|\d{2})\b")
DATE_ISO_RE = re.compile(r"\b(20\d{2})-([01]\d)-([0-3]\d)\b")

SESSION_LINE_PREFIX_RE = re.compile(r"(?:sess[oõ]es?|hor[aá]rios?|exibi[cç][oõ]es?)", re.IGNORECASE)
TIME_TOKEN_RE = re.compile(
    r"(?<![/\d])([01]?\d|2[0-3])\s*(?:h(?:oras?)?\s*([0-5]\d)?|:([0-5]\d))(?![/\d])",
    re.IGNORECASE,
)

PRICE_VALUE_RE = re.compile(
    r"(?:R\$\s*(\d{1,4}(?:[.,]\d{1,2})?))"
    r"|(?:(?:\bingresso\b|\bvalor\b|\bentrada\b|\binteira\b)\s*[:=-]?\s*(?:R\$\s*)?(\d{1,4}(?:[.,]\d{1,2})?)\b)",
    re.IGNORECASE,
)
FREE_ENTRY_RE = re.compile(
    r"\b(?:entrada\s+franca|entrada\s+gratuita|gratuito|gratuita|gr[aá]tis|0[.,]00)\b",
    re.IGNORECASE,
)
PRICE_LABEL_ONLY_RE = re.compile(r"\b(?:ingresso|valor|pre[cç]o|entrada)\b\s*[:=-]?\s*(?:R\$)?\s*$", re.IGNORECASE)


def _get_ocr_engine():
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR

        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def _decode_image_bytes(image_input: bytes | str | Path) -> bytes:
    if isinstance(image_input, Path):
        if not image_input.exists() or not image_input.is_file():
            raise ValueError("Arquivo de imagem não encontrado.")
        return image_input.read_bytes()

    if isinstance(image_input, bytes):
        return image_input

    if isinstance(image_input, str):
        stripped = image_input.strip()
        if not stripped:
            raise ValueError("Imagem vazia.")
        if stripped.startswith("data:image/"):
            _, _, b64_part = stripped.partition(",")
            return base64.b64decode(b64_part, validate=True)
        # Se for um caminho existente no disco
        if len(stripped) < 1024 and "\n" not in stripped:
            candidate_path = Path(stripped)
            if candidate_path.exists() and candidate_path.is_file():
                return candidate_path.read_bytes()
        # Tenta decodificar Base64 puro
        return base64.b64decode(stripped, validate=True)

    raise ValueError("Formato de entrada não suportado para leitura de cartaz.")


def _validate_and_open_image(raw_bytes: bytes) -> Image.Image:
    if not raw_bytes:
        raise ValueError("O arquivo enviado está vazio.")
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        raise ValueError("A imagem excede o tamanho máximo permitido de 10 MB.")
    try:
        img = Image.open(io.BytesIO(raw_bytes))
        fmt = (img.format or "").upper()
        if fmt not in ALLOWED_FORMATS:
            raise ValueError(f"Formato de imagem não suportado: {fmt or 'desconhecido'}.")
        width, height = img.size
        if width <= 0 or height <= 0:
            raise ValueError("Arquivo inválido ou imagem corrompida.")
        if width > MAX_IMAGE_SIDE_PX or height > MAX_IMAGE_SIDE_PX or width * height > MAX_IMAGE_PIXELS:
            raise ValueError(
                f"A imagem excede as dimensões máximas permitidas "
                f"({MAX_IMAGE_SIDE_PX} px por lado e {MAX_IMAGE_PIXELS // 1_000_000} megapixels). "
                "Envie uma versão reduzida do cartaz."
            )
        img.load()
        return img.convert("RGB")
    except Image.DecompressionBombError as exc:
        raise ValueError(
            "A imagem excede as dimensões máximas permitidas. Envie uma versão reduzida do cartaz."
        ) from exc
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Arquivo inválido ou imagem corrompida.") from exc


def _clean_title_piece(piece: str) -> str:
    cleaned = re.sub(r"^\s*evento\s*[:=-]\s*", "", piece, flags=re.IGNORECASE).strip()
    norm = normalized(cleaned)
    if norm in KNOWN_TITLE_FIXES:
        return KNOWN_TITLE_FIXES[norm]
    return cleaned


def _extract_event_name(lines: list[str]) -> str | None:
    title_parts: list[str] = []
    for line in lines:
        norm = normalized(line)
        if not norm:
            continue
        if any(norm == h or norm.startswith(h) for h in HEADER_IGNORE_PATTERNS) and "evento:" not in norm:
            continue
        if re.match(r"^(?:data|local|endere[cç]o|sess[oõ]es|hor[aá]rios|ingresso|valor|pre[cç]o|eqs|sqs|sqn|scn|scls)\b", norm):
            if title_parts:
                break
            continue
        if DATE_SLASH_RE.search(line) or PRICE_VALUE_RE.search(line):
            if title_parts:
                break
            continue
        title_parts.append(_clean_title_piece(line))
        if len(title_parts) >= 2:
            break

    if not title_parts:
        return None
    full_title = " ".join(title_parts).strip()
    norm_full = normalized(full_title)
    if norm_full in KNOWN_TITLE_FIXES:
        return KNOWN_TITLE_FIXES[norm_full]
    if full_title.isupper():
        # Formata em Title Case preservando preposições em português
        words = full_title.title().split()
        lowers = {"De", "Da", "Do", "Das", "Dos", "E", "Em", "No", "Na", "Para"}
        formatted = [w.lower() if i > 0 and w in lowers else w for i, w in enumerate(words)]
        res = " ".join(formatted)
        return res.replace("Brasilia", "Brasília")
    return full_title.replace("Brasilia", "Brasília")


def _extract_date(text: str) -> date | None:
    if iso_match := DATE_ISO_RE.search(text):
        try:
            return date(int(iso_match[1]), int(iso_match[2]), int(iso_match[3]))
        except ValueError:
            return None

    for match in DATE_SLASH_RE.finditer(text):
        day, month, year_raw = int(match[1]), int(match[2]), int(match[3])
        year = year_raw + 2000 if year_raw < 100 else year_raw
        if 2024 <= year <= 2035:
            try:
                return date(year, month, day)
            except ValueError:
                continue
    return None


def _extract_location(lines: list[str]) -> tuple[str | None, str | None, str | None]:
    local_nome: str | None = None
    endereco: str | None = None
    regiao_adm: str | None = None

    full_text = "\n".join(lines)
    norm_full = normalized(full_text)

    for idx, line in enumerate(lines):
        if m := re.match(r"^\s*local\s*[:=-]\s*(.+)$", line, flags=re.IGNORECASE):
            raw_local = m[1].strip()
            # Verifica se há endereço na linha seguinte
            if idx + 1 < len(lines):
                next_line = lines[idx + 1].strip()
                norm_next = normalized(next_line)
                if not re.match(r"^(?:data|sess[oõ]es|hor[aá]rios|ingresso|valor|pre[cç]o)\b", norm_next):
                    if any(tok in norm_next for tok in ("eqs", "sqs", "sqn", "asa sul", "asa norte", "quadra", "bloco", "setor", "plano piloto")):
                        endereco = next_line
            local_nome = raw_local
            break

    norm_spaceless = norm_full.replace(" ", "")
    for key, (known_name, known_addr, known_ra) in VENUE_KNOWN_MAP.items():
        if key in norm_full or key.replace(" ", "") in norm_spaceless:
            local_nome = known_name
            endereco = known_addr
            regiao_adm = known_ra
            break

    if regiao_adm is None:
        # Tenta identificar Região Administrativa em parênteses ou nas linhas de local/endereço
        candidates = [endereco or "", local_nome or "", full_text]
        for cand in candidates:
            if not cand:
                continue
            for token in re.split(r"[,()\-\n/]", cand):
                token = token.strip()
                if not token or len(token) < 3:
                    continue
                _, display_name, _, is_fallback = resolve_ra(token)
                if not is_fallback:
                    regiao_adm = display_name
                    break
            if regiao_adm:
                break

    return local_nome, endereco, regiao_adm


def _extract_sessions(lines: list[str]) -> list[str]:
    sessions: list[str] = []
    # Prioriza linhas que mencionam sessões ou horários
    target_lines = [line for line in lines if SESSION_LINE_PREFIX_RE.search(line)]
    if not target_lines:
        target_lines = [
            line for line in lines
            if not re.match(r"^\s*(?:data|local|ingresso|valor|pre[cç]o)\b", normalized(line))
        ]

    for line in target_lines:
        # Remove datas DD/MM/YYYY e valores R$ XX,XX da linha antes de buscar horas
        clean_line = DATE_SLASH_RE.sub(" ", line)
        clean_line = re.sub(r"R\$\s*\d+(?:[.,]\d+)?", " ", clean_line, flags=re.IGNORECASE)
        for match in TIME_TOKEN_RE.finditer(clean_line):
            hour = int(match[1])
            minute = int(match[2] or match[3] or 0)
            formatted = f"{hour:02d}:{minute:02d}"
            if formatted not in sessions:
                sessions.append(formatted)

    return sorted(sessions)


def _extract_price(lines: list[str]) -> tuple[Decimal | None, int | None, bool | None, list[Decimal]]:
    full_text = "\n".join(lines)
    detected_prices: list[Decimal] = []

    for line in lines:
        for m in PRICE_VALUE_RE.finditer(line):
            raw_val = (m[1] or m[2] or "").replace(",", ".").strip()
            try:
                reais = Decimal(raw_val).quantize(Decimal("0.01"))
                if reais not in detected_prices:
                    detected_prices.append(reais)
            except (InvalidOperation, ValueError):
                continue

    if len(detected_prices) > 1:
        # Preço ambíguo (ex.: múltiplos lotes ou categorias diferentes no mesmo cartaz)
        return None, None, None, detected_prices

    if len(detected_prices) == 1:
        reais = detected_prices[0]
        centavos = int(reais * 100)
        return reais, centavos, (centavos == 0), detected_prices

    if FREE_ENTRY_RE.search(full_text):
        return Decimal("0.00"), 0, True, [Decimal("0.00")]

    return None, None, None, []


def extract_poster_fields(
    texto_bruto: str,
    *,
    confianca_media: float | None = None,
    motor_ocr: str = "rapidocr",
) -> PosterExtraction:
    """Extrai campos estruturados a partir do texto bruto do OCR sem inventar valores."""
    reject_injection(texto_bruto, source="request")

    lines = [line.strip() for line in texto_bruto.splitlines() if line.strip()]
    if not lines:
        return PosterExtraction(
            status="ilegivel",
            campos_ausentes=[
                "nome_evento",
                "data_evento",
                "local_nome",
                "horarios_sessoes",
                "preco_ingresso",
            ],
            confianca_media=confianca_media,
            motor_ocr=motor_ocr,
            texto_bruto_ocr="",
            avisos=[
                "Não foi possível ler nenhum texto legível na imagem enviada. "
                "Envie um cartaz ou print mais nítido."
            ],
        )

    nome_evento = _extract_event_name(lines)
    data_evento = _extract_date(texto_bruto)
    local_nome, endereco, regiao_adm = _extract_location(lines)
    horarios_sessoes = _extract_sessions(lines)
    preco_reais, preco_centavos, gratuito, precos_detectados = _extract_price(lines)

    campos_legiveis: list[str] = []
    campos_ausentes: list[str] = []
    avisos: list[str] = []

    if nome_evento:
        campos_legiveis.append("nome_evento")
    else:
        campos_ausentes.append("nome_evento")

    if data_evento:
        campos_legiveis.append("data_evento")
    else:
        campos_ausentes.append("data_evento")
        if re.search(r"\bdata\s*[:=-]", texto_bruto, flags=re.IGNORECASE):
            avisos.append(
                "A data do evento está cortada, ilegível ou inválida no cartaz. "
                "Confirme a data desejada para o planejamento."
            )
        else:
            avisos.append(
                "A data do evento não foi encontrada no cartaz. "
                "Confirme a data desejada antes de planejarmos o passeio."
            )

    if local_nome:
        campos_legiveis.append("local_nome")
    else:
        campos_ausentes.append("local_nome")

    if endereco:
        campos_legiveis.append("endereco")

    if regiao_adm:
        campos_legiveis.append("regiao_administrativa")

    if horarios_sessoes:
        campos_legiveis.append("horarios_sessoes")
    else:
        campos_ausentes.append("horarios_sessoes")
        avisos.append(
            "Os horários das sessões estão cortados, ilegíveis ou ausentes no cartaz. "
            "Confirme o horário desejado ou envie uma imagem mais nítida."
        )

    if preco_centavos is not None:
        campos_legiveis.append("preco_ingresso")
    else:
        campos_ausentes.append("preco_ingresso")
        if len(precos_detectados) > 1:
            lista_fmt = ", ".join(f"R$ {str(p).replace('.', ',')}" for p in precos_detectados)
            avisos.append(
                f"O cartaz apresenta múltiplos valores ambíguos de ingresso ({lista_fmt}). "
                "Confirme qual valor se aplica ao seu perfil antes de calcularmos o orçamento."
            )
        else:
            avisos.append(
                "O preço do ingresso está cortado, ilegível ou ausente no cartaz. "
                "Envie uma imagem mais nítida ou informe o valor do ingresso antes de calcularmos o orçamento."
            )

    if not local_nome and not regiao_adm:
        avisos.append(
            "O local do evento não pôde ser identificado no cartaz. "
            "Informe o local ou endereço do evento para calcularmos o deslocamento."
        )

    if not campos_legiveis:
        status = "ilegivel"
    elif any(c in campos_ausentes for c in CAMPOS_OBRIGATORIOS_LEITURA_COMPLETA):
        status = "incompleta"
    else:
        status = "completa"

    return PosterExtraction(
        status=status,
        nome_evento=nome_evento,
        data_evento=data_evento,
        local_nome=local_nome,
        endereco=endereco,
        regiao_administrativa=regiao_adm,
        horarios_sessoes=horarios_sessoes,
        preco_ingresso_reais=preco_reais,
        preco_ingresso_centavos=preco_centavos,
        gratuito=gratuito,
        campos_legiveis=campos_legiveis,
        campos_ausentes=campos_ausentes,
        confianca_media=round(confianca_media, 4) if confianca_media is not None else None,
        motor_ocr=motor_ocr,
        texto_bruto_ocr="\n".join(lines),
        avisos=avisos,
    )


def read_poster(
    image_input: bytes | str | Path,
    *,
    ocr_runner: Callable[[Image.Image], tuple[str, float | None, str]] | None = None,
) -> PosterExtraction:
    """Lê um cartaz ou print (bytes, Base64 ou caminho) via OCR e devolve PosterExtraction."""
    try:
        raw_bytes = _decode_image_bytes(image_input)
        img = _validate_and_open_image(raw_bytes)
    except ValueError as exc:
        return PosterExtraction(
            status="arquivo_invalido",
            campos_ausentes=[
                "nome_evento",
                "data_evento",
                "local_nome",
                "horarios_sessoes",
                "preco_ingresso",
            ],
            motor_ocr="validacao_imagem",
            texto_bruto_ocr="",
            avisos=[
                f"{exc} Envie uma imagem válida em formato PNG, JPG ou WEBP."
            ],
        )

    if ocr_runner is not None:
        texto_bruto, confianca, motor = ocr_runner(img)
    else:
        import numpy as np

        engine = _get_ocr_engine()
        arr = np.array(img)
        resultados, _ = engine(arr)
        if not resultados:
            texto_bruto = ""
            confianca = 0.0
        else:
            linhas = [str(item[1]).strip() for item in resultados if str(item[1]).strip()]
            scores = [float(item[2]) for item in resultados if item[2] is not None]
            texto_bruto = "\n".join(linhas)
            confianca = sum(scores) / len(scores) if scores else None
        motor = "rapidocr"

    return extract_poster_fields(
        texto_bruto,
        confianca_media=confianca,
        motor_ocr=motor,
    )


AFTER_TIME_RE = re.compile(
    r"\b(?:depois|ap[oó]s|a\s+partir)\s+d(?:as?|e)\s*([01]?\d|2[0-3])\s*(?:h(?:oras?)?\s*([0-5]\d)?|:([0-5]\d))?",
    re.IGNORECASE,
)


def extrair_horario_minimo_pergunta(mensagem: str) -> str | None:
    """Extrai restrição de horário mínimo de saída/início em perguntas como 'só posso sair depois das 18h'."""
    if m := AFTER_TIME_RE.search(mensagem or ""):
        hora = int(m[1])
        minuto = int(m[2] or m[3] or 0)
        return f"{hora:02d}:{minuto:02d}"
    return None


def selecionar_sessoes_compativeis(
    extracao: PosterExtraction,
    *,
    mensagem_usuario: str | None = None,
    horario_minimo: str | None = None,
    tempo_deslocamento_min: int = 0,
) -> list[str]:
    """Filtra as sessões do cartaz compatíveis com o horário de saída da pessoa e o tempo de deslocamento.

    Exemplo da demonstração:
    - Cartaz com sessões ['16:00', '19:00']
    - Pergunta: 'Só posso sair depois das 18h' (ou horario_minimo='18:00') e deslocamento de 20 min
    - Retorna ['19:00'].
    """
    limite = horario_minimo or (extrair_horario_minimo_pergunta(mensagem_usuario) if mensagem_usuario else None)
    if not limite:
        return list(extracao.horarios_sessoes)

    h_lim, m_lim = (int(x) for x in limite.split(":"))
    min_chegada = h_lim * 60 + m_lim + max(0, tempo_deslocamento_min)

    compativeis: list[str] = []
    for sessao in extracao.horarios_sessoes:
        h_ses, m_ses = (int(x) for x in sessao.split(":"))
        if (h_ses * 60 + m_ses) >= min_chegada:
            compativeis.append(sessao)
    return compativeis


