#!/usr/bin/env python3
"""
BlueSky Internship Monitor
Multi-stage pipeline: firehose → basic → structural → profanity → llm-mini → llm
"""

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