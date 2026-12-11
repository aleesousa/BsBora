import json

import httpx
import pytest

from backend.config import Settings
from backend.experiments.contracts import ExperimentReport
from backend.experiments.replay_week3_deepseek import CATALOG, REFERENCE, catalog_answers, generate


@pytest.mark.anyio
@pytest.mark.parametrize("finish_reason", ["stop", "length"])
async def test_replay_usa_prompts_e_fundamentacao_do_e6(finish_reason):
    original = ExperimentReport.model_validate_json(REFERENCE.read_bytes())
    answers = catalog_answers(original, json.loads(CATALOG.read_bytes()))
    record = original.records[0]
    assert sum(answer is not None for answer in answers.values()) == 12
    assert answers[record.question_id] == record.mode_b_rag.response_text
    captured = []

    def respond(request):
        assert request.url == "https://api.deepseek.com/chat/completions"
        payload = json.loads(request.content)
        assert payload["model"] == "deepseek-flash"
        assert payload["max_tokens"] == 1024 and payload["temperature"] == 0
        assert payload["thinking"] == {"type": "disabled"}
        assert payload["response_format"] == {"type": "text"}
        captured.append(payload["messages"])
        return httpx.Response(200, json={"choices": [{
            "finish_reason": finish_reason, "message": {"content": "Texto retornado pelo modelo."},
        }]})

    settings = Settings(chat_provider="deepseek", deepseek_api_key="chave-de-teste")
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        no_rag = await generate(client, settings, record.mode_a_no_rag)
        rag = await generate(client, settings, record.mode_b_rag, answers[record.question_id])

    assert captured == [record.mode_a_no_rag.prompt_messages, record.mode_b_rag.prompt_messages]
    assert no_rag.retrieval is None
    assert rag.retrieval == record.mode_b_rag.retrieval
    if finish_reason == "stop":
        assert no_rag.status == rag.status == "ok"
        assert no_rag.response_text == rag.raw_response_text == "Texto retornado pelo modelo."
        assert rag.response_text == answers[record.question_id]
    else:
        assert no_rag.status == rag.status == "error"
        assert rag.response_text == ""
        assert rag.grounding["action"] == "not_applied"
