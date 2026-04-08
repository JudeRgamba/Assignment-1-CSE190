# #!/usr/bin/env python3
# """
# Eval harness — measures precision, recall, F1, and estimated cost
# against a gold-labeled dataset.
# """

import argparse
import asyncio
import json
import sys
import httpx
from pathlib import Path

from eval.runner import run_eval
from eval.labeling import label_interactive
from rich.console import Console
from rich.table import Table
from rich import box

from eval.runner import run_eval
from eval.labeling import label_interactive

# ── constants ────────────────────────────────────────────────────
GOLD_PATH = "gold_dataset.json"

console = Console()

# ── CLI ──────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", default=GOLD_PATH)
    parser.add_argument("--no-llm", action="store_true")
    parser.add_argument("--label", action="store_true")

    args = parser.parse_args()

    if args.label:
        label_interactive(Path(args.gold))
    else:
        gold_path = Path(args.gold)
        if not gold_path.exists():
            console.print(f"[red]Missing dataset: {args.gold}[/red]")
            sys.exit(1)

        asyncio.run(run_eval(gold_path, use_llm=not args.no_llm))


if __name__ == "__main__":
    main()