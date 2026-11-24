"""Gera a bateria de 10 cartazes de teste da Semana 5 para avaliação de OCR.

Inclui os 2 cartazes oficiais da demonstração (`cartaz_completo.png` e
`cartaz_preco_cortado.png`) e mais 8 cenários variados do Distrito Federal
(gratuito, minutos quebrados, centavos, horário cortado, local ausente,
baixa resolução/JPEG e imagem borrada/ilegível).

Uso:
    .venv/bin/python scripts/gerar_cartazes_semana5.py
"""

from __future__ import annotations

import io
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "documentos" / "semana-5" / "cartazes"

FONT_CANDIDATES_BOLD = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

FONT_CANDIDATES_REGULAR = [
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def desenhar_cartaz_base(
    *,
    header: str = "MOSTRA CULTURAL BSBORA",
    titulo_l1: str,
    titulo_l2: str = "",
    data_str: str,
    local_str: str | None,
    endereco_str: str | None = None,
    sessoes_str: str | None,
    preco_str: str | None,
    cor_primaria: tuple[int, int, int] = (20, 52, 92),
    cor_fundo: tuple[int, int, int] = (248, 246, 240),
) -> Image.Image:
    width, height = 800, 1000
    img = Image.new("RGB", (width, height), color=cor_fundo)
    draw = ImageDraw.Draw(img)

    font_tag = _load_font(FONT_CANDIDATES_BOLD, 26)
    font_title = _load_font(FONT_CANDIDATES_BOLD, 42)
    font_label = _load_font(FONT_CANDIDATES_BOLD, 32)
    font_body = _load_font(FONT_CANDIDATES_REGULAR, 29)
    font_price = _load_font(FONT_CANDIDATES_BOLD, 46)

    # Faixa superior
    draw.rectangle([(0, 0), (width, 110)], fill=cor_primaria)
    draw.text((40, 38), header, fill=(255, 255, 255), font=font_tag)

    # Moldura principal
    draw.rectangle([(30, 140), (width - 30, 820)], outline=cor_primaria, width=3)

    # Título do evento
    draw.text((60, 175), titulo_l1, fill=cor_primaria, font=font_label)
    if titulo_l2:
        draw.text((60, 235), titulo_l2, fill=cor_primaria, font=font_label)

    draw.line([(60, 315), (width - 60, 315)], fill=(210, 150, 40), width=4)

    # Data
    draw.text((60, 355), f"DATA: {data_str}", fill=(25, 25, 25), font=font_label)

    # Local e Endereço
    if local_str:
        draw.text((60, 440), f"LOCAL: {local_str}", fill=(25, 25, 25), font=font_label)
    if endereco_str:
        draw.text((60, 495), endereco_str, fill=(45, 45, 45), font=font_body)

    # Caixa de Sessões
    draw.rectangle([(60, 585), (width - 60, 705)], fill=(232, 240, 250), outline=cor_primaria, width=2)
    if sessoes_str is not None:
        draw.text((90, 628), sessoes_str, fill=(15, 40, 75), font=font_title)

    # Faixa inferior de Preço
    draw.rectangle([(30, 845), (width - 30, 965)], fill=cor_primaria)
    if preco_str is not None:
        draw.text((60, 882), preco_str, fill=(255, 255, 255), font=font_price)

    return img


def gerar_cartaz_completo() -> Image.Image:
    return desenhar_cartaz_base(
        titulo_l1="EVENTO: FESTIVAL DE TEATRO",
        titulo_l2="E CINEMA DE BRASÍLIA",
        data_str="28/11/2026",
        local_str="CINE BRASÍLIA",
        endereco_str="EQS 106/107, ASA SUL (PLANO PILOTO)",
        sessoes_str="SESSÕES: 16h e 19h",
        preco_str="INGRESSO: R$ 30,00",
    )


def gerar_cartaz_preco_cortado(cartaz_completo: Image.Image) -> Image.Image:
    cropped = cartaz_completo.copy()
    draw = ImageDraw.Draw(cropped)
    draw.rectangle([(315, 845), (800, 1000)], fill=(248, 246, 240))
    return cropped.crop((0, 0, 800, 935))


def gerar_bateria_10_cartazes() -> list[Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    arquivos: list[Path] = []

    # CTZ-01: Cartaz oficial completo (16h e 19h, R$ 30,00)
    c1 = gerar_cartaz_completo()
    p1 = OUT_DIR / "cartaz_completo.png"
    c1.save(p1, format="PNG")
    arquivos.append(p1)

    # CTZ-02: Cartaz oficial com preço cortado
    c2 = gerar_cartaz_preco_cortado(c1)
    p2 = OUT_DIR / "cartaz_preco_cortado.png"
    c2.save(p2, format="PNG")
    arquivos.append(p2)

    # CTZ-03: Show no CCBB Brasília (18h e 21h, R$ 20,00)
    c3 = desenhar_cartaz_base(
        titulo_l1="EVENTO: SHOW JAZZ NO",
        titulo_l2="CERRADO DE BRASÍLIA",
        data_str="29/11/2026",
        local_str="CCBB BRASÍLIA",
        endereco_str="SCES TRECHO 2 (PLANO PILOTO)",
        sessoes_str="SESSÕES: 18h e 21h",
        preco_str="INGRESSO: R$ 20,00",
        cor_primaria=(35, 75, 55),
    )
    p3 = OUT_DIR / "cartaz_03_show_ccbb.png"
    c3.save(p3, format="PNG")
    arquivos.append(p3)

    # CTZ-04: Evento gratuito em Taguatinga (10h, 14h e 17h, Entrada Franca)
    c4 = desenhar_cartaz_base(
        titulo_l1="EVENTO: FEIRA CULTURAL",
        titulo_l2="DE TAGUATINGA",
        data_str="30/11/2026",
        local_str="PRAÇA DO RELÓGIO",
        endereco_str="CENTRO (TAGUATINGA)",
        sessoes_str="SESSÕES: 10h, 14h e 17h",
        preco_str="ENTRADA FRANCA",
        cor_primaria=(115, 45, 35),
    )
    p4 = OUT_DIR / "cartaz_04_gratuito_taguatinga.png"
    c4.save(p4, format="PNG")
    arquivos.append(p4)

    # CTZ-05: Teatro Infantil no Guará com minutos quebrados (15h30 e 18h30, R$ 15,00)
    c5 = desenhar_cartaz_base(
        titulo_l1="EVENTO: MOSTRA DE TEATRO",
        titulo_l2="INFANTIL DO GUARÁ",
        data_str="05/12/2026",
        local_str="AUDITÓRIO DO GUARÁ",
        endereco_str="QE 25 AREA ESPECIAL (GUARÁ)",
        sessoes_str="SESSÕES: 15h30 e 18h30",
        preco_str="INGRESSO: R$ 15,00",
        cor_primaria=(80, 40, 110),
    )
    p5 = OUT_DIR / "cartaz_05_teatro_guara.png"
    c5.save(p5, format="PNG")
    arquivos.append(p5)

    # CTZ-06: Exposição no Museu Nacional com centavos (14h e 17h, R$ 25,50)
    c6 = desenhar_cartaz_base(
        titulo_l1="EVENTO: EXPOSIÇÃO ARTE",
        titulo_l2="MODERNA CANDANGA",
        data_str="06/12/2026",
        local_str="MUSEU NACIONAL",
        endereco_str="SETOR CULTURAL SUL (PLANO PILOTO)",
        sessoes_str="SESSÕES: 14h e 17h",
        preco_str="INGRESSO: R$ 25,50",
        cor_primaria=(25, 80, 95),
    )
    p6 = OUT_DIR / "cartaz_06_exposicao_museu.png"
    c6.save(p6, format="PNG")
    arquivos.append(p6)

    # CTZ-07: Cartaz com horário das sessões cortado/ausente (preço visível R$ 40,00)
    c7 = desenhar_cartaz_base(
        titulo_l1="EVENTO: FESTIVAL DE",
        titulo_l2="HUMOR DE BRASÍLIA",
        data_str="12/12/2026",
        local_str="TEATRO NACIONAL",
        endereco_str="SCTN VIA N2 (PLANO PILOTO)",
        sessoes_str="SESSÕES:",
        preco_str="INGRESSO: R$ 40,00",
        cor_primaria=(95, 55, 25),
    )
    p7 = OUT_DIR / "cartaz_07_horario_cortado.png"
    c7.save(p7, format="PNG")
    arquivos.append(p7)

    # CTZ-08: Cartaz sem local e sem endereço informados (13h e 16h, R$ 35,00)
    c8 = desenhar_cartaz_base(
        titulo_l1="EVENTO: ENCONTRO GEEK",
        titulo_l2="E GAMES DO DF",
        data_str="13/12/2026",
        local_str=None,
        endereco_str=None,
        sessoes_str="SESSÕES: 13h e 16h",
        preco_str="INGRESSO: R$ 35,00",
        cor_primaria=(45, 45, 85),
    )
    p8 = OUT_DIR / "cartaz_08_local_ausente.png"
    c8.save(p8, format="PNG")
    arquivos.append(p8)

    # CTZ-09: Print comprimido / resolução reduzida tipo WhatsApp (19h e 21h30, R$ 45,00)
    c9_raw = desenhar_cartaz_base(
        titulo_l1="EVENTO: SESSÃO ESPECIAL",
        titulo_l2="CINE CULTURA",
        data_str="19/12/2026",
        local_str="CINE CULTURA LIBERTY MALL",
        endereco_str="SCN QUADRA 2, ASA NORTE (PLANO PILOTO)",
        sessoes_str="SESSÕES: 19h e 21h30",
        preco_str="INGRESSO: R$ 45,00",
    )
    # Reduz resolução e aplica compressão JPEG para simular print reenviado
    c9_small = c9_raw.resize((520, 650))
    buf = io.BytesIO()
    c9_small.save(buf, format="JPEG", quality=60)
    buf.seek(0)
    c9_jpeg = Image.open(buf).convert("RGB")
    p9 = OUT_DIR / "cartaz_09_baixa_resolucao.png"
    c9_jpeg.save(p9, format="PNG")
    arquivos.append(p9)

    # CTZ-10: Imagem totalmente borrada / ilegível (teste de rejeição segura)
    c10_base = Image.new("RGB", (800, 1000), color=(235, 235, 235))
    draw10 = ImageDraw.Draw(c10_base)
    draw10.rectangle([(100, 200), (700, 800)], fill=(210, 210, 210))
    c10_blur = c10_base.filter(ImageFilter.GaussianBlur(radius=30))
    p10 = OUT_DIR / "cartaz_10_ilegivel_borrado.png"
    c10_blur.save(p10, format="PNG")
    arquivos.append(p10)

    return arquivos


def main() -> None:
    arquivos = gerar_bateria_10_cartazes()
    for arq in arquivos:
        print(f"Gerado: {arq.name}")


if __name__ == "__main__":
    main()
