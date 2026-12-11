import httpx

from .config import Settings
from .errors import AssistantError


async def deepseek_content(client: httpx.AsyncClient, settings: Settings,
                           messages: list[dict[str, str]], *,
                           max_tokens: int, usage: dict[str, int],
                           response_format: str = "json_object", temperature: float | None = None) -> str:
    payload = {
        "model": settings.deepseek_model, "messages": messages, "stream": False,
        "thinking": {"type": "disabled"}, "response_format": {"type": response_format},
        "max_tokens": max_tokens,
    }
    if temperature is not None:
        payload["temperature"] = temperature
    response = await client.post(
        "https://api.deepseek.com/chat/completions",
        headers={"Authorization": f"Bearer {settings.deepseek_api_key.strip()}"},
        json=payload, timeout=120,
    )
    if response.status_code == 402:
        raise AssistantError(503, "A DeepSeek está sem saldo para responder. Confira o saldo da API.")
    if response.status_code in {401, 403}:
        raise AssistantError(503, "A DeepSeek recusou as credenciais. Confira a configuração da API.")
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise ValueError("Resposta inesperada da DeepSeek.")
    reported_usage = data.get("usage")
    if isinstance(reported_usage, dict):
        usage.update({
            key: reported_usage[key]
            for key in ("prompt_tokens", "prompt_cache_hit_tokens", "prompt_cache_miss_tokens", "completion_tokens")
            if type(reported_usage.get(key)) is int
        })
    choice = data["choices"][0]
    if choice["finish_reason"] != "stop":
        raise ValueError("Resposta incompleta da DeepSeek.")
    return choice["message"]["content"]
