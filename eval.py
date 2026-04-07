# #!/usr/bin/env python3
# """
# Eval harness — measures precision, recall, F1, and estimated cost
# against a gold-labeled dataset.
# """

# import argparse
# import asyncio
# import json
# import sys
# from pathlib import Path

# import httpx
# from rich.console import Console
# from rich.table import Table
# from rich import box

# console = Console()

# # ── import stage functions ───────────────────────────────────────
# sys.path.insert(0, str(Path(__file__).parent))
# from monitor import (
#     stage_basic,
#     stage_structural,
#     stage_profanity,
#     stage_llm_mini,
#     stage_llm_full,
# )

# # ── constants ────────────────────────────────────────────────────
# GOLD_PATH = "gold_dataset.json"
# AVG_POST_TOKENS = 80

# # Set these if you know real pricing
# MISTRAL_INPUT_COST = 0.0
# MISTRAL_OUTPUT_COST = 0.0
# GPTOSS_INPUT_COST = 0.0
# GPTOSS_OUTPUT_COST = 0.0


# # ── cost estimation ──────────────────────────────────────────────
# def estimate_cost(n_mistral: int, n_gptoss: int) -> float:
#     mistral = n_mistral * AVG_POST_TOKENS * (
#         MISTRAL_INPUT_COST + MISTRAL_OUTPUT_COST * 0.1
#     )
#     gptoss = n_gptoss * AVG_POST_TOKENS * (
#         GPTOSS_INPUT_COST + GPTOSS_OUTPUT_COST * 0.1
#     )
#     return mistral + gptoss


# # ── labeling mode ────────────────────────────────────────────────
# def label_interactive(path: Path):
#     console.print("[bold cyan]Interactive Labeler[/bold cyan] (y/n/s/q)\n")

#     dataset = []
#     if path.exists():
#         dataset = json.loads(path.read_text())

#     raw_path = Path("raw_posts.json")
#     if not raw_path.exists():
#         console.print("[red]No raw_posts.json found.[/red]")
#         return

#     raw = json.loads(raw_path.read_text())
#     labeled_uris = {d["uri"] for d in dataset}
#     unlabeled = [p for p in raw if p.get("uri") not in labeled_uris]

#     console.print(f"{len(unlabeled)} unlabeled posts\n")

#     for post in unlabeled:
#         console.print(f"[dim]{post.get('uri','')}[/dim]")
#         console.print(post.get("text", ""), "\n")

#         choice = console.input("Relevant? (y/n/s/q): ").strip().lower()

#         if choice == "q":
#             break
#         if choice == "s":
#             continue

#         dataset.append({
#             "text": post.get("text", ""),
#             "uri": post.get("uri", ""),
#             "label": choice == "y"
#         })

#     path.write_text(json.dumps(dataset, indent=2))
#     console.print(f"[green]Saved {len(dataset)} examples[/green]")


# # ── evaluation ───────────────────────────────────────────────────
# async def run_eval(gold_path: Path, use_llm: bool):
#     dataset = json.loads(gold_path.read_text())

#     console.print(f"[bold cyan]Eval Harness[/bold cyan] — {len(dataset)} examples")
#     console.print(f"LLM stages: {'enabled' if use_llm else 'disabled'}\n")

#     stage_names = ["basic", "structural", "profanity"]
#     if use_llm:
#         stage_names += ["llm-mini", "llm"]

#     stage_results = {
#         s: {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
#         for s in stage_names
#     }

#     n_mistral_calls = 0
#     n_gptoss_calls = 0

#     async with httpx.AsyncClient(timeout=30) as client:
#         for ex in dataset:
#             text = ex["text"]
#             gold = ex["label"]

#             survivors = True

#             # ── basic
#             if survivors:
#                 survivors = stage_basic(text)
#             _record(stage_results["basic"], gold, survivors)

#             # ── structural
#             if survivors:
#                 survivors = stage_structural(text)
#             _record(stage_results["structural"], gold, survivors)

#             # ── profanity
#             if survivors:
#                 survivors = stage_profanity(text)
#             _record(stage_results["profanity"], gold, survivors)

#             if not use_llm:
#                 continue

#             # ── llm mini
#             if survivors:
#                 result = await stage_llm_mini(text, client)
#                 survivors = result
#                 n_mistral_calls += 1
#             _record(stage_results["llm-mini"], gold, survivors)

#             # ── llm full
#             if survivors:
#                 result = await stage_llm_full(text, client)
#                 survivors = result
#                 n_gptoss_calls += 1
#             _record(stage_results["llm"], gold, survivors)

#     # ── build table ───────────────────────────────────────────────
#     table = Table(box=box.SIMPLE)
#     table.add_column("Stage")
#     table.add_column("Precision", justify="right")
#     table.add_column("Recall", justify="right")
#     table.add_column("F1", justify="right")
#     table.add_column("Passed", justify="right")
#     table.add_column("Est. Cost ($)", justify="right")

#     cumulative_cost = 0.0

#     for stage in stage_names:
#         r = stage_results[stage]

#         p = _precision(r)
#         r_ = _recall(r)
#         f1 = _f1(p, r_)
#         passed = r["tp"] + r["fp"]

#         if stage == "llm-mini":
#             cumulative_cost += estimate_cost(n_mistral_calls, 0)
#         elif stage == "llm":
#             cumulative_cost += estimate_cost(0, n_gptoss_calls)

#         table.add_row(
#             stage,
#             f"{p:.1%}",
#             f"{r_:.1%}",
#             f"{f1:.1%}",
#             str(passed),
#             f"${cumulative_cost:.4f}",
#         )

#     console.print(table)

#     # ── summary ───────────────────────────────────────────────────
#     total_positive = sum(1 for ex in dataset if ex["label"])

#     console.print(f"\nGold positives: {total_positive}/{len(dataset)}")
#     if use_llm:
#         total_cost = estimate_cost(n_mistral_calls, n_gptoss_calls)
#         console.print(f"Mistral calls: {n_mistral_calls}")
#         console.print(f"GPT-OSS calls: {n_gptoss_calls}")
#         console.print(f"Total cost: ${total_cost:.4f}")


# # ── metrics ──────────────────────────────────────────────────────
# def _record(bucket, gold, pred):
#     if gold and pred:
#         bucket["tp"] += 1
#     elif not gold and pred:
#         bucket["fp"] += 1
#     elif gold and not pred:
#         bucket["fn"] += 1
#     else:
#         bucket["tn"] += 1


# def _precision(r):
#     d = r["tp"] + r["fp"]
#     return r["tp"] / d if d else 0.0


# def _recall(r):
#     d = r["tp"] + r["fn"]
#     return r["tp"] / d if d else 0.0


# def _f1(p, r):
#     return 2 * p * r / (p + r) if (p + r) else 0.0

import argparse
import asyncio
from pathlib import Path

from eval.runner import run_eval
from eval.labeling import label_interactive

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