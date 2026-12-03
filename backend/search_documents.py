"""Um documento de busca por passeio, sem inferência nem escrita no Supabase."""

import argparse
import asyncio
from dataclasses import replace
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from typing import Literal

import httpx
from pydantic import BaseModel

from .catalog import load_catalog
from .errors import AssistantError
from .config import Settings
from .contracts import Tour


PROCESSING_VERSION = "passeio-documento-v1"
UNKNOWN = "Não informado."
ENVIRONMENTS = {"ao_ar_livre": "Ao ar livre", "coberto": "Coberto", "misto": "Misto"}


class SearchDocument(BaseModel):
    document_id: str
    catalog_source: Literal["supabase", "demo"]
    catalog_table: str
    codigo: str
    title: str
    content: str
    processing_version: str
    content_hash: str
    metadata: dict


def text(value: str | None) -> str:
    """Normaliza espaços sem abreviar o conteúdo cadastrado."""
    return " ".join(value.split()) if value and value.strip() else UNKNOWN


def money(value: Decimal | None) -> str:
    return UNKNOWN if value is None else f"R$ {value:.2f}".replace(".", ",")


def build_document(tour: Tour, settings: Settings) -> SearchDocument:
    settings.validate()
    if settings.catalog_source == "supabase" and not tour.publicado:
        raise ValueError(f"Passeio {tour.codigo} não publicado; não pode virar documento de busca.")
    if (tour.preco_minimo is not None and tour.preco_maximo is not None
            and tour.preco_maximo < tour.preco_minimo):
        raise ValueError(f"Passeio {tour.codigo} tem faixa de preço inválida.")
    if tour.duracao_estimada_minutos is not None and tour.duracao_estimada_minutos <= 0:
        raise ValueError(f"Passeio {tour.codigo} tem duração inválida.")

    children = {True: "Sim, conforme cadastro.", False: "Não, conforme cadastro.",
                None: "Não informada; sem confirmação no catálogo."}[tour.adequado_criancas]
    duration = (UNKNOWN if tour.duracao_estimada_minutos is None else
                f"{tour.duracao_estimada_minutos} minutos.")
    lines = [
        f"Nome: {text(tour.nome)}",
        f"Descrição: {text(tour.descricao)}",
        f"Categoria: {text(tour.categoria)}",
        f"Região administrativa: {text(tour.regiao_administrativa)}",
        f"Endereço: {text(tour.endereco)}",
        f"Ambiente: {ENVIRONMENTS.get(tour.ambiente, text(tour.ambiente))}",
        f"Adequação para crianças: {children}",
        f"Acessibilidade: {text(tour.acessibilidade)}",
        f"Horários cadastrados: {text(tour.horarios)}",
        f"Preço mínimo de entrada por pessoa: {money(tour.preco_minimo)}",
        f"Preço máximo de entrada por pessoa: {money(tour.preco_maximo)}",
        f"Regras de preço: {text(tour.regras_preco)}",
        f"Duração estimada: {duration}",
    ]
    if settings.catalog_source == "demo":
        lines.insert(0, "DEMONSTRAÇÃO: passeio e condições fictícios.")
    content = "\n".join(lines)
    table = getattr(tour, "origem_tabela", settings.catalog_table) if settings.catalog_source == "supabase" else "catalogo-demo"
    document_id = f"{settings.catalog_source}:{table}:{tour.codigo}"
    metadata = tour.model_dump(mode="json", exclude={"latitude", "longitude"} if type(tour) is Tour else None)
    # Inclui proveniência e versão: uma alteração na fonte/data também invalida o documento.
    fingerprint = json.dumps({
        "document_id": document_id, "processing_version": PROCESSING_VERSION,
        "content": content, "metadata": metadata,
    }, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return SearchDocument(
        document_id=document_id, catalog_source=settings.catalog_source, catalog_table=table,
        codigo=tour.codigo, title=tour.nome, content=content, processing_version=PROCESSING_VERSION,
        content_hash=hashlib.sha256(fingerprint.encode("utf-8")).hexdigest(), metadata=metadata,
    )


def build_documents(tours: list[Tour], settings: Settings) -> list[SearchDocument]:
    """Gera uma coleção ordenada e recusa códigos duplicados antes da exportação."""
    settings.validate()
    published = [tour for tour in tours if settings.catalog_source == "demo" or tour.publicado]
    codes = [tour.codigo for tour in published]
    if len(set(codes)) != len(codes):
        raise ValueError("Códigos de passeios duplicados; exportação de documentos cancelada.")
    return [build_document(tour, settings) for tour in sorted(published, key=lambda tour: tour.codigo)]


async def export_documents(settings: Settings, client: httpx.AsyncClient) -> dict:
    tours = await load_catalog(settings, client, all_records=True)
    documents = build_documents(tours, settings)
    return {
        "catalog_source": settings.catalog_source,
        "catalog_table": settings.catalog_table if settings.catalog_source == "supabase" else "catalogo-demo",
        "processing_version": PROCESSING_VERSION,
        "document_count": len(documents),
        "documents": [document.model_dump(mode="json") for document in documents],
    }


def write_export(output: Path, payload: dict):
    """Substitui a exportação somente depois de serializar e gravar todos os documentos."""
    serialized = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write(serialized)
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Exporta um documento de busca por passeio publicado.")
    parser.add_argument("--source", choices=["supabase", "demo"], help="Sobrescreve CATALOG_SOURCE somente nesta execução.")
    parser.add_argument("--output", type=Path, default=Path("dados/busca/documentos.json"))
    args = parser.parse_args(argv)

    async def run():
        settings = Settings.from_env()
        if args.source:
            settings = replace(settings, catalog_source=args.source)
        async with httpx.AsyncClient(trust_env=False) as client:
            return await export_documents(settings, client)

    try:
        payload = asyncio.run(run())
        write_export(args.output, payload)
    except AssistantError as exc:
        print(f"Falha na exportação: {exc.message}", file=sys.stderr)
        return 1
    except (ValueError, OSError) as exc:
        print(f"Falha na exportação: {exc}", file=sys.stderr)
        return 1
    print(f"{payload['document_count']} documentos de busca gravados em {args.output} "
          f"({payload['catalog_source']}/{payload['catalog_table']}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
