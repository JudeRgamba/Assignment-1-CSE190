import httpx
from rich.console import Console
from monitor.stats import stats
from monitor.stages import (
    stage_basic,
    stage_structural,
    stage_profanity,
)
from monitor.llm import (
    stage_llm_mini,
    stage_llm_full,
)

console = Console()

async def process_post(record: dict, client: httpx.AsyncClient):
    text = record.get("text", "")
    meta = {
        "text": text,
        "uri": record.get("uri", ""),
        "created_at": record.get("createdAt", ""),
    }

    async with stats.lock:
        stats.total_seen += 1

    # Stage 1: basic
    if not stage_basic(text):
        async with stats.lock:
            stats.stage_rejected["basic"] += 1
        return
    async with stats.lock:
        stats.stage_passed["basic"] += 1

    # Stage 2: structural (keyword)
    if not stage_structural(text):
        async with stats.lock:
            stats.stage_rejected["structural"] += 1
        return
    async with stats.lock:
        stats.stage_passed["structural"] += 1

    # Stage 3: profanity
    if not stage_profanity(text):
        async with stats.lock:
            stats.stage_rejected["profanity"] += 1
        return
    async with stats.lock:
        stats.stage_passed["profanity"] += 1

    # Stage 4: llm-mini (haiku)
    if not await stage_llm_mini(text, client):
        async with stats.lock:
            stats.stage_rejected["llm-mini"] += 1
        return
    async with stats.lock:
        stats.stage_passed["llm-mini"] += 1

    # Stage 5: llm full (sonnet)
    result = await stage_llm_full(text, client)
    if not result:
        async with stats.lock:
            stats.stage_rejected["llm"] += 1
        return
    async with stats.lock:
        stats.stage_passed["llm"] += 1
        meta.update(result)
        stats.relevant.append(meta)
        console.print(
            f"\n[bold green]✓ INTERNSHIP POST[/bold green] "
            f"[dim](conf: {result.get('confidence','?')}%)[/dim]\n"
            f"[white]{text[:200]}[/white]\n"
            f"[dim cyan]{meta['uri']}[/dim cyan]\n"
        )