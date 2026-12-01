"""Compara as três sugestões de eventos com relevância avaliada por código."""

import asyncio
from dataclasses import replace
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from statistics import median
from time import perf_counter

import httpx

from ..config import Settings
from ..contracts import SearchRequest, today_local
from ..embedding_profile import model_digest
from ..events_adapter import load_events
from ..retrieval import search_events

K = 3
CASES = Path(__file__).with_name("event_retrieval_cases.json")


def respects_filters(metadata, filters):
    day = metadata["data_inicio"]
    hour = (metadata["hora_inicio"] or "")[:5]
    minimum = metadata["preco_minimo"]
    return (
        ("date" not in filters or day == filters["date"])
        and ("region" not in filters or metadata["regiao_administrativa"] == filters["region"])
        and ("time" not in filters or hour == filters["time"])
        and ("from" not in filters or hour >= filters["from"])
        and ("through" not in filters or bool(hour) and hour <= filters["through"])
        and ("before" not in filters or bool(hour) and hour < filters["before"])
        and (not filters.get("free") or metadata["gratuito"] is True)
        and ("max_price" not in filters or minimum is not None and Decimal(minimum) <= filters["max_price"])
    )


async def compare():
    settings = replace(Settings.from_env(), catalog_source="supabase", catalog_table="eventos_brasilia",
                       catalog_tables=(), retrieval_match_count=K)
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    results = []
    async with httpx.AsyncClient(trust_env=False) as client:
        start = perf_counter()
        tours = await load_events(settings, client)
        load_ms = round((perf_counter() - start) * 1000, 2)
        labeled = {code for case in cases for code in case["relevant"]}
        if missing := labeled - {tour.codigo for tour in tours}:
            raise ValueError(f"Atualize os casos para o catálogo disponível. Eventos ausentes: {', '.join(sorted(missing))}")
        digest = await model_digest(settings, client)
        for case in cases:
            result = {**case}
            for mode in ("text", "hybrid"):
                search = await search_events(SearchRequest(message=case["message"]),
                                             replace(settings, event_ranking=mode), client, tours=tours)
                if mode == "hybrid" and (search.event_ranking == "text_fallback"
                                         or search.model_digest and search.model_digest != digest):
                    raise RuntimeError("Comparação interrompida por falha ou troca do modelo de embeddings.")
                ranked = [{"code": match.codigo, "title": match.title, "text_score": match.text_score,
                           "similarity": match.similarity, "relevant": match.codigo in case["relevant"],
                           "respects_filters": respects_filters(match.metadata, case.get("filters", {}))}
                          for match in search.matches]
                result[mode] = {"elapsed_ms": search.elapsed_ms, "ranked": ranked}
            results.append(result)

    metrics = {}
    for mode in ("text", "hybrid"):
        rankings = [case[mode]["ranked"] for case in results]
        relevant = sum(match["relevant"] for ranking in rankings for match in ranking)
        metrics[mode] = {
            "returned_top_3": sum(map(len, rankings)),
            "relevant_top_3": relevant,
            "precision_at_3": round(relevant / (len(cases) * K), 4),
            "queries_with_relevant_result": sum(any(match["relevant"] for match in ranking) for ranking in rankings),
            "relevant_first": sum(bool(ranking) and ranking[0]["relevant"] for ranking in rankings),
            "invalid_filter_results": sum(not match["respects_filters"] for ranking in rankings for match in ranking),
            "no_match_checks_passed": sum(not case["relevant"] and not case[mode]["ranked"] for case in results),
            "first_query_ms": results[0][mode]["elapsed_ms"],
            "median_ms_after_first_query": round(median(case[mode]["elapsed_ms"] for case in results[1:]), 2),
        }
    snapshot = "\n".join(tour.model_dump_json() for tour in sorted(tours, key=lambda tour: tour.codigo))
    return {"date": today_local().isoformat(), "table": settings.catalog_table, "catalog_size": len(tours),
            "catalog_sha256": hashlib.sha256(snapshot.encode()).hexdigest(), "catalog_load_ms": load_ms,
            "model": settings.ollama_embedding_model, "model_digest": digest, "k": K,
            "min_similarity": settings.retrieval_min_similarity, "metrics": metrics, "cases": results}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(compare()), ensure_ascii=False, indent=2))
