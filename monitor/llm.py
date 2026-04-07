import json
import httpx

from monitor.config import TRITON_API_KEY, LLM_MINI_SYSTEM, LLM_FULL_SYSTEM

async def stage_llm_mini(text: str, client: httpx.AsyncClient) -> bool:
    """Fast cheap LLM classification — high recall target."""
    if not TRITON_API_KEY:
        return True  # pass-through if no key
    try:
        resp = await client.post(
            "https://tritonai-api.ucsd.edu/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {TRITON_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": "api-mistral-small-3.2-2506",
                "max_tokens": 32,
                "messages": [
                    {"role": "system", "content": LLM_MINI_SYSTEM},
                    {"role": "user", "content": text[:800]},
                ],
            },
            timeout=15,
        )
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        return parsed.get("relevant", False)
    except Exception:
        return False

async def stage_llm_full(text: str, client: httpx.AsyncClient) -> dict | None:
    """Full classification with confidence + summary."""
    if not TRITON_API_KEY:
        return True
    try:
        resp = await client.post(
            "https://tritonai-api.ucsd.edu/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {TRITON_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": "api-gpt-oss-120b",
                "max_tokens": 64,
                "messages": [
                    {"role": "system", "content": LLM_FULL_SYSTEM},
                    {"role": "user", "content": text[:1500]},
                ],
            },
            timeout=20,
        )
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        if parsed.get("relevant"):
            return parsed
        return None
    except Exception:
        return None