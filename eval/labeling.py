import json
from pathlib import Path

from rich.console import Console

console = Console()

def label_interactive(path: Path):
    console.print("[bold cyan]Interactive Labeler[/bold cyan] (y/n/s/q)\n")

    dataset = []
    if path.exists():
        dataset = json.loads(path.read_text())

    raw_path = Path("raw_posts.json")
    if not raw_path.exists():
        console.print("[red]No raw_posts.json found.[/red]")
        return

    raw = json.loads(raw_path.read_text())
    labeled_uris = {d["uri"] for d in dataset}
    unlabeled = [p for p in raw if p.get("uri") not in labeled_uris]

    console.print(f"{len(unlabeled)} unlabeled posts\n")

    for post in unlabeled:
        console.print(f"[dim]{post.get('uri','')}[/dim]")
        console.print(post.get("text", ""), "\n")

        choice = console.input("Relevant? (y/n/s/q): ").strip().lower()

        if choice == "q":
            break
        if choice == "s":
            continue

        dataset.append({
            "text": post.get("text", ""),
            "uri": post.get("uri", ""),
            "label": choice == "y"
        })

    path.write_text(json.dumps(dataset, indent=2))
    console.print(f"[green]Saved {len(dataset)} examples[/green]")
