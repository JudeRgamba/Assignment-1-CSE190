
# #!/usr/bin/env python3
# """
# BlueSky Internship Monitor
# Multi-stage pipeline: firehose → basic → structural → profanity → llm-mini → llm
# """

# import asyncio
# import json
# import os
# import re
# import signal
# import sys
# import time
# from collections import defaultdict
# from datetime import datetime, timezone
# import websockets

# import httpx
# from rich.console import Console
# from rich.live import Live
# from rich.table import Table
# from rich.text import Text
# from rich import box

# # ── config ────────────────────────────────────────────────────────────────────
# TRITON_API_KEY = os.getenv("TRITON_API_KEY", "")
# FIREHOSE_URL = "https://jetstream2.us-east.bsky.network/subscribe?wantedCollections=app.bsky.feed.post"

# MIN_TEXT_LEN = 20
# MAX_TEXT_LEN = 3000

# INTERNSHIP_KEYWORDS = [
#     "intern", "internship", "internships", "co-op", "coop",
#     "new grad", "entry level", "entry-level", "hiring", "job opening",
#     "job posting", "we're hiring", "we are hiring", "apply now",
#     "open role", "open position", "summer 2025", "summer 2026",
#     "fall 2025", "fall 2026", "spring 2026", "SWE intern",
#     "software intern", "data intern", "PM intern", "research intern",
#     "careers", "recruiting", "recruiter", "job board",
# ]
# KEYWORD_PATTERN = re.compile(
#     r"\b(" + "|".join(re.escape(k) for k in INTERNSHIP_KEYWORDS) + r")\b",
#     re.IGNORECASE,
# )

# PROFANITY_LIST = [
#     r"\bf+u+c+k+\b", r"\bs+h+i+t+\b", r"\ba+s+s+h+o+l+e+\b",
#     r"\bb+i+t+c+h+\b", r"\bc+u+n+t+\b", r"\bd+i+c+k+\b",
#     r"\bp+u+s+s+y+\b", r"\bfagg?ot\b", r"\bn+i+g+g+e+r+\b",
# ]
# PROFANITY_PATTERN = re.compile("|".join(PROFANITY_LIST), re.IGNORECASE)

# URL_ONLY_PATTERN = re.compile(r"^[\s\W]*(https?://\S+[\s\W]*)+$")
# MOSTLY_HASHTAG_PATTERN = re.compile(r"(#\w+\s*){3,}")

# LLM_MINI_SYSTEM = """You are a strict binary classifier. Determine if a BlueSky post is about internship or early-career job opportunities.

# Respond ONLY with JSON: {"relevant": true} or {"relevant": false}

# Count as relevant:
# - Internship postings or announcements
# - New grad / entry-level job openings
# - Recruiting outreach for intern or new-grad roles
# - Sharing internship application links or deadlines
# - Companies announcing they are hiring interns

# Do NOT count:
# - General career advice without a specific opening
# - Someone asking for referrals (not posting a role)
# - Articles about the internship experience (not a job post)
# - Vague mentions of internship without a posting"""

# LLM_FULL_SYSTEM = """You are a precise classifier for internship/early-career job posts on BlueSky.

# Respond ONLY with JSON:
# {"relevant": true/false, "confidence": 0-100, "summary": "<10-word reason>"}

# Be strict: only mark relevant if this post IS an internship/job opportunity announcement."""

# console = Console()

# # ── stats ─────────────────────────────────────────────────────────────────────
# class Stats:
#     def __init__(self):
#         self.total_seen = 0
#         self.stage_passed = defaultdict(int)
#         self.stage_rejected = defaultdict(int)
#         self.relevant: list[dict] = []
#         self.start_time = time.time()
#         self.lock = asyncio.Lock()

#     def elapsed(self):
#         return time.time() - self.start_time

#     def rate(self):
#         e = self.elapsed()
#         return self.total_seen / e if e > 0 else 0

# stats = Stats()

# STAGES = ["basic", "structural", "profanity", "llm-mini", "llm"]

# # ── live status bar ────────────────────────────────────────────────────────────
# def build_status(queue_size: int) -> Text:
#     t = Text()
#     t.append(f"{stats.total_seen:,}", style="bold white")
#     t.append(" seen", style="dim")
#     for stage in STAGES:
#         rej = stats.stage_rejected[stage]
#         if rej > 0:
#             t.append(f" | {stage}: ", style="dim")
#             t.append(f"-{rej}", style="red")
#         elif stats.stage_passed[stage] > 0 or stats.stage_rejected[stage] > 0:
#             t.append(f" | {stage}: ", style="dim")
#             t.append("0", style="dim red")
#     t.append(f" | ", style="dim")
#     t.append(f"{stats.rate():.1f}/s", style="cyan")
#     t.append(f" | queue: ", style="dim")
#     t.append(str(queue_size), style="yellow" if queue_size > 100 else "green")
#     found = len(stats.relevant)
#     if found:
#         t.append(f" | ✓ ", style="dim")
#         t.append(str(found), style="bold green")
#         t.append(" found", style="dim green")
#     return t

# def build_summary_table() -> Table:
#     table = Table(
#         title="Pipeline Stats",
#         box=box.HEAVY_HEAD,
#         show_header=True,
#         header_style="bold cyan",
#     )
#     table.add_column("Stage", style="bold")
#     table.add_column("Passed", justify="right", style="green")
#     table.add_column("Rejected", justify="right", style="red")
#     table.add_column("Pass Rate", justify="right")

#     for stage in STAGES:
#         passed = stats.stage_passed[stage]
#         rejected = stats.stage_rejected[stage]
#         total = passed + rejected
#         rate = f"{100*passed/total:.1f}%" if total else "—"
#         table.add_row(stage, str(passed), str(rejected), rate)

#     return table

# # ── filtering stages ───────────────────────────────────────────────────────────
# def stage_basic(text: str) -> bool:
#     """Length check, not empty, not just a link."""
#     if not text or not text.strip():
#         return False
#     stripped = text.strip()
#     if len(stripped) < MIN_TEXT_LEN or len(stripped) > MAX_TEXT_LEN:
#         return False
#     if URL_ONLY_PATTERN.match(stripped):
#         return False
#     return True

# def stage_structural(text: str) -> bool:
#     """Keyword presence — cheap regex gate."""
#     return bool(KEYWORD_PATTERN.search(text))

# def stage_profanity(text: str) -> bool:
#     """Drop posts with heavy profanity (unlikely professional job posts)."""
#     return not bool(PROFANITY_PATTERN.search(text))

# async def stage_llm_mini(text: str, client: httpx.AsyncClient) -> bool:
#     """Fast cheap LLM classification — high recall target."""
#     if not TRITON_API_KEY:
#         return True  # pass-through if no key
#     try:
#         resp = await client.post(
#             "https://tritonai-api.ucsd.edu/v1/chat/completions",
#             headers={
#                 "Authorization": f"Bearer {TRITON_API_KEY}",
#                 "Content-Type": "application/json",
#             },
#             json={
#                 "model": "api-mistral-small-3.2-2506",
#                 "max_tokens": 32,
#                 "messages": [
#                     {"role": "system", "content": LLM_MINI_SYSTEM},
#                     {"role": "user", "content": text[:800]},
#                 ],
#             },
#             timeout=15,
#         )
#         data = resp.json()
#         content = data["choices"][0]["message"]["content"]
#         parsed = json.loads(content)
#         return parsed.get("relevant", False)
#     except Exception:
#         return False

# async def stage_llm_full(text: str, client: httpx.AsyncClient) -> dict | None:
#     """Full classification with confidence + summary."""
#     if not TRITON_API_KEY:
#         return True
#     try:
#         resp = await client.post(
#             "https://tritonai-api.ucsd.edu/v1/chat/completions",
#             headers={
#                 "Authorization": f"Bearer {TRITON_API_KEY}",
#                 "Content-Type": "application/json",
#             },
#             json={
#                 "model": "api-gpt-oss-120b",
#                 "max_tokens": 64,
#                 "messages": [
#                     {"role": "system", "content": LLM_FULL_SYSTEM},
#                     {"role": "user", "content": text[:1500]},
#                 ],
#             },
#             timeout=20,
#         )
#         data = resp.json()
#         content = data["choices"][0]["message"]["content"]
#         parsed = json.loads(content)
#         if parsed.get("relevant"):
#             return parsed
#         return None
#     except Exception:
#         return None

# # ── post processor ─────────────────────────────────────────────────────────────
# async def process_post(record: dict, client: httpx.AsyncClient):
#     text = record.get("text", "")
#     meta = {
#         "text": text,
#         "uri": record.get("uri", ""),
#         "created_at": record.get("createdAt", ""),
#     }

#     async with stats.lock:
#         stats.total_seen += 1

#     # Stage 1: basic
#     if not stage_basic(text):
#         async with stats.lock:
#             stats.stage_rejected["basic"] += 1
#         return
#     async with stats.lock:
#         stats.stage_passed["basic"] += 1

#     # Stage 2: structural (keyword)
#     if not stage_structural(text):
#         async with stats.lock:
#             stats.stage_rejected["structural"] += 1
#         return
#     async with stats.lock:
#         stats.stage_passed["structural"] += 1

#     # Stage 3: profanity
#     if not stage_profanity(text):
#         async with stats.lock:
#             stats.stage_rejected["profanity"] += 1
#         return
#     async with stats.lock:
#         stats.stage_passed["profanity"] += 1

#     # Stage 4: llm-mini (haiku)
#     if not await stage_llm_mini(text, client):
#         async with stats.lock:
#             stats.stage_rejected["llm-mini"] += 1
#         return
#     async with stats.lock:
#         stats.stage_passed["llm-mini"] += 1

#     # Stage 5: llm full (sonnet)
#     result = await stage_llm_full(text, client)
#     if not result:
#         async with stats.lock:
#             stats.stage_rejected["llm"] += 1
#         return
#     async with stats.lock:
#         stats.stage_passed["llm"] += 1
#         meta.update(result)
#         stats.relevant.append(meta)
#         console.print(
#             f"\n[bold green]✓ INTERNSHIP POST[/bold green] "
#             f"[dim](conf: {result.get('confidence','?')}%)[/dim]\n"
#             f"[white]{text[:200]}[/white]\n"
#             f"[dim cyan]{meta['uri']}[/dim cyan]\n"
#         )

# # ── firehose consumer ──────────────────────────────────────────────────────────
# JETSTREAM_URL = "wss://jetstream2.us-east.bsky.network/subscribe"

# async def consume_firehose(queue: asyncio.Queue):
#     params = ["app.bsky.feed.post"]
#     query = "&".join(f"wantedCollections={c}" for c in params)
#     url = f"{JETSTREAM_URL}?{query}"

#     while True:
#         try:
#             async with websockets.connect(url) as ws:
#                 console.print("[green]Connected to Jetstream (WebSocket)[/green]")

#                 async for raw in ws:
#                     try:
#                         event = json.loads(raw)
#                     except json.JSONDecodeError:
#                         continue

#                     if event.get("kind") != "commit":
#                         continue

#                     commit = event.get("commit", {})
#                     if commit.get("operation") != "create":
#                         continue
#                     if commit.get("collection") != "app.bsky.feed.post":
#                         continue

#                     record = commit.get("record", {})
#                     if not record.get("text"):
#                         continue

#                     record["uri"] = (
#                         f"at://{event.get('did','')}/app.bsky.feed.post/"
#                         f"{commit.get('rkey','')}"
#                     )

#                     await queue.put(record)

#         except Exception as e:
#             console.print(f"[yellow]Reconnecting WebSocket: {e}[/yellow]")
#             await asyncio.sleep(3)
import asyncio
import signal
import httpx
import json
from datetime import datetime, timezone

from rich.console import Console
from rich.live import Live

from monitor.firehose import consume_firehose
from monitor.processor import process_post
from monitor.stats import stats
from monitor.ui import build_status, build_summary_table

# ── worker pool ────────────────────────────────────────────────────────────────
async def worker(queue: asyncio.Queue, client: httpx.AsyncClient):
    while True:
        record = await queue.get()
        try:
            await process_post(record, client)
        except Exception:
            pass
        finally:
            queue.task_done()


console  = Console()

async def main():
    queue: asyncio.Queue = asyncio.Queue(maxsize=5000)
    NUM_WORKERS = 8  # concurrent LLM calls

    # Handle Ctrl-C gracefully
    loop = asyncio.get_running_loop()
    shutdown = asyncio.Event()

    def _sigint(*_):
        shutdown.set()

    loop.add_signal_handler(signal.SIGINT, _sigint)
    loop.add_signal_handler(signal.SIGTERM, _sigint)

    console.print("[bold cyan]BlueSky Internship Monitor[/bold cyan]")
    console.print("[dim]Connecting to firehose… press Ctrl-C to stop[/dim]\n")

    async with httpx.AsyncClient(timeout=30) as http_client:
        # Start firehose consumer + workers
        tasks = [
            asyncio.create_task(consume_firehose(queue, console)),
            *[asyncio.create_task(worker(queue, http_client)) for _ in range(NUM_WORKERS)],
        ]

        with Live(console=console, refresh_per_second=4) as live:
            while not shutdown.is_set():
                live.update(build_status(queue.qsize()))
                await asyncio.sleep(0.25)

        # Cancel all tasks
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    # Print summary
    elapsed = stats.elapsed()
    console.print()
    console.print(build_summary_table())
    console.print(
        f"\nTotal: [bold]{stats.total_seen:,}[/bold] posts in "
        f"[bold]{elapsed:.1f}s[/bold] "
        f"([cyan]{stats.rate():.1f} posts/sec[/cyan])"
    )

    if stats.relevant:
        console.print(f"\n[bold green]Found {len(stats.relevant)} internship posts![/bold green]")
        # Save to file
        out_path = f"internships_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        with open(out_path, "w") as f:
            json.dump(stats.relevant, f, indent=2)
        console.print(f"[dim]Saved to {out_path}[/dim]")
    else:
        console.print("\n[dim]No internship posts found in this session.[/dim]")

if __name__ == "__main__":
    asyncio.run(main())