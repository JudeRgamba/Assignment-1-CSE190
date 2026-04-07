import asyncio
import json
import websockets

JETSTREAM_URL = "wss://jetstream2.us-east.bsky.network/subscribe"

async def consume_firehose(queue: asyncio.Queue, console):
    params = ["app.bsky.feed.post"]
    query = "&".join(f"wantedCollections={c}" for c in params)
    url = f"{JETSTREAM_URL}?{query}"

    while True:
        try:
            async with websockets.connect(url) as ws:
                console.print("[green]Connected to Jetstream (WebSocket)[/green]")

                async for raw in ws:
                    try:
                        event = json.loads(raw)
                    except json.JSONDecodeError:
                        continue

                    if event.get("kind") != "commit":
                        continue

                    commit = event.get("commit", {})
                    if commit.get("operation") != "create":
                        continue
                    if commit.get("collection") != "app.bsky.feed.post":
                        continue

                    record = commit.get("record", {})
                    if not record.get("text"):
                        continue

                    record["uri"] = (
                        f"at://{event.get('did','')}/app.bsky.feed.post/"
                        f"{commit.get('rkey','')}"
                    )

                    await queue.put(record)

        except Exception as e:
            console.print(f"[yellow]Reconnecting WebSocket: {e}[/yellow]")
            await asyncio.sleep(3)