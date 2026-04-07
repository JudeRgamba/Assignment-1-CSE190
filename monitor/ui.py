from rich.table import Table
from rich.text import Text
from rich import box
from monitor.stats import stats, STAGES

def build_status(queue_size: int) -> Text:
    t = Text()
    t.append(f"{stats.total_seen:,}", style="bold white")
    t.append(" seen", style="dim")
    for stage in STAGES:
        rej = stats.stage_rejected[stage]
        if rej > 0:
            t.append(f" | {stage}: ", style="dim")
            t.append(f"-{rej}", style="red")
        elif stats.stage_passed[stage] > 0 or stats.stage_rejected[stage] > 0:
            t.append(f" | {stage}: ", style="dim")
            t.append("0", style="dim red")
    t.append(f" | ", style="dim")
    t.append(f"{stats.rate():.1f}/s", style="cyan")
    t.append(f" | queue: ", style="dim")
    t.append(str(queue_size), style="yellow" if queue_size > 100 else "green")
    found = len(stats.relevant)
    if found:
        t.append(f" | ✓ ", style="dim")
        t.append(str(found), style="bold green")
        t.append(" found", style="dim green")
    return t

def build_summary_table() -> Table:
    table = Table(
        title="Pipeline Stats",
        box=box.HEAVY_HEAD,
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("Stage", style="bold")
    table.add_column("Passed", justify="right", style="green")
    table.add_column("Rejected", justify="right", style="red")
    table.add_column("Pass Rate", justify="right")

    for stage in STAGES:
        passed = stats.stage_passed[stage]
        rejected = stats.stage_rejected[stage]
        total = passed + rejected
        rate = f"{100*passed/total:.1f}%" if total else "—"
        table.add_row(stage, str(passed), str(rejected), rate)

    return table