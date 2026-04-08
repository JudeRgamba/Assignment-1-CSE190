from rich.table import Table
from rich import box
from eval.cost import estimate_cost
import json
import httpx
from pathlib import Path
from rich.console import Console

from monitor.stages import (
    stage_basic,
    stage_structural,
    stage_profanity,
)
from monitor.llm import (
    stage_llm_mini,
    stage_llm_full,
)
from eval.metrics import _record, _precision, _recall, _f1

console = Console()

async def run_eval(gold_path: Path, use_llm: bool):
    dataset = json.loads(gold_path.read_text())

    console.print(f"[bold cyan]Eval Harness[/bold cyan] — {len(dataset)} examples")
    console.print(f"LLM stages: {'enabled' if use_llm else 'disabled'}\n")

    stage_names = ["basic", "structural", "profanity"]
    if use_llm:
        stage_names += ["llm-mini", "llm-large"]

    stage_results = {
        s: {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
        for s in stage_names
    }

    n_mistral_calls = 0
    n_gptoss_calls = 0

    async with httpx.AsyncClient(timeout=30) as client:
        for ex in dataset:
            text = ex["text"]
            gold = ex["label"]

            survivors = True

            # ── basic
            if survivors:
                survivors = stage_basic(text)
            _record(stage_results["basic"], gold, survivors)

            # ── structural
            if survivors:
                survivors = stage_structural(text)
            _record(stage_results["structural"], gold, survivors)

            # ── profanity
            if survivors:
                survivors = stage_profanity(text)
            _record(stage_results["profanity"], gold, survivors)

            if not use_llm:
                continue

            # ── llm mini
            if survivors:
                result = await stage_llm_mini(text, client)
                survivors = result
                n_mistral_calls += 1
            _record(stage_results["llm-mini"], gold, survivors)

            # ── llm full
            if survivors:
                result = await stage_llm_full(text, client)
                survivors = result
                n_gptoss_calls += 1
            _record(stage_results["llm-large"], gold, survivors)

    # ── build table ───────────────────────────────────────────────
    table = Table(box=box.SIMPLE)
    table.add_column("Stage")
    table.add_column("Precision", justify="right")
    table.add_column("Recall", justify="right")
    table.add_column("F1", justify="right")
    table.add_column("Passed", justify="right")
    table.add_column("Est. Cost ($)", justify="right")

    cumulative_cost = 0.0

    for stage in stage_names:
        r = stage_results[stage]

        p = _precision(r)
        r_ = _recall(r)
        f1 = _f1(p, r_)
        passed = r["tp"] + r["fp"]

        if stage == "llm-mini":
            cumulative_cost += estimate_cost(n_mistral_calls, 0)
        elif stage == "llm-large":
            cumulative_cost += estimate_cost(0, n_gptoss_calls)

        table.add_row(
            stage,
            f"{p:.1%}",
            f"{r_:.1%}",
            f"{f1:.1%}",
            str(passed),
            f"${cumulative_cost:.4f}",
        )

    console.print(table)

    # ── summary ───────────────────────────────────────────────────
    total_positive = sum(1 for ex in dataset if ex["label"])

    console.print(f"\nGold positives: {total_positive}/{len(dataset)}")
    if use_llm:
        total_cost = estimate_cost(n_mistral_calls, n_gptoss_calls)
        console.print(f"Mistral calls: {n_mistral_calls}")
        console.print(f"GPT-OSS calls: {n_gptoss_calls}")
        console.print(f"Total cost: ${total_cost:.4f}")