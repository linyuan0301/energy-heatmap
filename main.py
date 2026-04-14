#!/usr/bin/env python3
"""
energy-heatmap: CLI tool to log and visualize your daily energy levels.
"""

import csv
import sys
import os
from datetime import datetime, date, timedelta
from collections import defaultdict

from rich.console import Console
from rich.prompt import Prompt, IntPrompt
from rich.table import Table
from rich import box
from rich.text import Text
from rich.panel import Panel
from rich.columns import Columns

console = Console()

CSV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "energy_log.csv")
CSV_FIELDS = ["date", "hour", "energy", "activity"]


# ─── CSV helpers ─────────────────────────────────────────────────────────────

def ensure_csv():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()


def append_row(row: dict):
    ensure_csv()
    with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writerow(row)


def read_all() -> list[dict]:
    ensure_csv()
    with open(CSV_FILE, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def rows_for_date(target: date) -> list[dict]:
    ds = target.isoformat()
    return [r for r in read_all() if r["date"] == ds]


# ─── Color helpers ────────────────────────────────────────────────────────────

def energy_style(energy: int | None) -> str:
    if energy is None:
        return "color(240)"
    if energy >= 7:
        return "bright_green"
    if energy >= 4:
        return "yellow"
    return "red"


def energy_block(energy: int | None, width: int = 3) -> Text:
    char = "█" * width if energy is not None else "░" * width
    style = energy_style(energy)
    return Text(char, style=style)


# ─── Command: log ─────────────────────────────────────────────────────────────

def cmd_log():
    console.print(Panel("[bold cyan]⚡ 记录当前能量[/bold cyan]", expand=False))

    now_hour = datetime.now().hour
    hour_input = Prompt.ask(
        f"当前时段（0-23）",
        default=str(now_hour),
    )
    try:
        hour = int(hour_input)
        if not 0 <= hour <= 23:
            raise ValueError
    except ValueError:
        console.print("[red]时段无效，请输入 0-23 的整数[/red]")
        return

    console.print("能量刻度: 1[dim]😴[/dim]  5[dim]😐[/dim]  10[dim]⚡[/dim]")
    energy_input = Prompt.ask("能量值（1-10）")
    try:
        energy = int(energy_input)
        if not 1 <= energy <= 10:
            raise ValueError
    except ValueError:
        console.print("[red]能量值无效，请输入 1-10 的整数[/red]")
        return

    activity = Prompt.ask("做了什么").strip()
    if not activity:
        activity = "（未填写）"

    today = date.today().isoformat()
    append_row({"date": today, "hour": hour, "energy": energy, "activity": activity})

    style = energy_style(energy)
    console.print(
        f"\n[{style}]已记录 {today} {hour:02d}:xx  能量 {energy}  「{activity}」✓[/{style}]"
    )


# ─── Command: show ────────────────────────────────────────────────────────────

def cmd_show():
    today = date.today()
    rows = rows_for_date(today)

    # Build hour → (energy, activity) map; if multiple entries, take last
    hour_map: dict[int, dict] = {}
    for r in rows:
        h = int(r["hour"])
        hour_map[h] = r

    console.print(
        Panel(f"[bold cyan]今日能量热力图  {today.isoformat()}[/bold cyan]", expand=False)
    )

    # ── Top row: hour labels (4 chars each to match block width 3 + 1 space) ──
    header = Text()
    for h in range(24):
        label = f"{h:02d}  "  # 4 chars: 2-digit hour + 2 spaces
        header.append(label, style="dim")
    console.print(header)

    # ── Middle row: color blocks ──────────────────────────────────────────────
    blocks = Text()
    for h in range(24):
        r = hour_map.get(h)
        e = int(r["energy"]) if r else None
        blocks.append_text(energy_block(e, 3))
        blocks.append(" ")
    console.print(blocks)

    # ── Bottom row: activity names, 4 chars per slot to align with blocks ────
    act_row = Text()
    for h in range(24):
        r = hour_map.get(h)
        if r:
            name = r["activity"][:4].ljust(4)
            style = energy_style(int(r["energy"]))
        else:
            name = "    "
            style = "color(240)"
        act_row.append(name, style=style)
    console.print(act_row)

    console.print()

    # ── Summary ───────────────────────────────────────────────────────────────
    if not rows:
        console.print("[dim]今天还没有记录，快去 log 一条吧！[/dim]")
        return

    energies = [int(r["energy"]) for r in rows]
    avg = sum(energies) / len(energies)

    # Per-activity average vs overall avg
    act_energies: dict[str, list[int]] = defaultdict(list)
    for r in rows:
        act_energies[r["activity"]].append(int(r["energy"]))

    act_avg = {a: sum(v) / len(v) for a, v in act_energies.items()}

    best_act = max(act_avg, key=lambda a: act_avg[a] - avg)
    worst_act = min(act_avg, key=lambda a: act_avg[a] - avg)
    best_delta = act_avg[best_act] - avg
    worst_delta = act_avg[worst_act] - avg

    console.print(f"[bold]今日平均能量[/bold] [bright_green]{avg:.1f}[/bright_green] ⚡")
    if best_delta >= 0:
        console.print(
            f"[bold]最补能的事[/bold]: [bright_green]{best_act}[/bright_green]"
            f"  [dim](能量 +{best_delta:.1f})[/dim]"
        )
    if worst_delta <= 0:
        console.print(
            f"[bold]最耗能的事[/bold]: [red]{worst_act}[/red]"
            f"  [dim](能量 {worst_delta:.1f})[/dim]"
        )


# ─── Command: week ────────────────────────────────────────────────────────────

def cmd_week():
    today = date.today()
    console.print(
        Panel("[bold cyan]近 7 天能量概览[/bold cyan]", expand=False)
    )

    all_rows = read_all()

    for delta in range(6, -1, -1):
        d = today - timedelta(days=delta)
        ds = d.isoformat()
        day_rows = [r for r in all_rows if r["date"] == ds]

        hour_map: dict[int, int] = {}
        for r in day_rows:
            hour_map[int(r["hour"])] = int(r["energy"])

        day_label = Text(f"{ds}  ", style="bold")

        mini = Text()
        for h in range(24):
            e = hour_map.get(h)
            char = "█" if e is not None else "░"
            mini.append(char, style=energy_style(e))

        if day_rows:
            energies = [int(r["energy"]) for r in day_rows]
            avg = sum(energies) / len(energies)
            avg_text = Text(f"  {avg:.1f} ⚡", style="bright_green" if avg >= 7 else ("yellow" if avg >= 4 else "red"))
        else:
            avg_text = Text("  -- ", style="dim")

        line = day_label + mini + avg_text
        console.print(line)


# ─── Command: insight ────────────────────────────────────────────────────────

def cmd_insight():
    rows = read_all()
    if len(rows) < 3:
        console.print("[dim]数据太少，至少需要 3 条记录才能生成洞察。[/dim]")
        return

    console.print(Panel("[bold cyan]⚡ 能量洞察[/bold cyan]", expand=False))

    energies_by_hour: dict[int, list[int]] = defaultdict(list)
    for r in rows:
        energies_by_hour[int(r["hour"])].append(int(r["energy"]))

    avg_by_hour = {h: sum(v) / len(v) for h, v in energies_by_hour.items()}
    peak_hour = max(avg_by_hour, key=lambda h: avg_by_hour[h])

    high_acts: list[str] = [r["activity"] for r in rows if int(r["energy"]) >= 7]
    low_acts: list[str] = [r["activity"] for r in rows if int(r["energy"]) <= 4]

    def top_keyword(acts: list[str]) -> str:
        freq: dict[str, int] = defaultdict(int)
        for a in acts:
            freq[a] += 1
        if not freq:
            return "（暂无数据）"
        return max(freq, key=lambda k: freq[k])

    top_high = top_keyword(high_acts)
    top_low = top_keyword(low_acts)

    console.print(
        f"[bold cyan]1.[/bold cyan] 你能量最高的时段通常是 "
        f"[bright_green]{peak_hour:02d}:00[/bright_green]"
        f"（该时段平均能量 {avg_by_hour[peak_hour]:.1f}）"
    )
    console.print(
        f"[bold cyan]2.[/bold cyan] 高能量（≥7）记录里最常出现的活动是：[bright_green]{top_high}[/bright_green]"
    )
    console.print(
        f"[bold cyan]3.[/bold cyan] 低能量（≤4）记录里最常出现的活动是：[red]{top_low}[/red]"
    )


# ─── Entry point ─────────────────────────────────────────────────────────────

USAGE = """[bold]用法[/bold]

  [cyan]python main.py log[/cyan]      记录当前时段的能量
  [cyan]python main.py show[/cyan]     查看今天的能量热力图
  [cyan]python main.py week[/cyan]     查看最近 7 天概览
  [cyan]python main.py insight[/cyan]  获取 3 条能量洞察
"""

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "log":
        cmd_log()
    elif cmd == "show":
        cmd_show()
    elif cmd == "week":
        cmd_week()
    elif cmd == "insight":
        cmd_insight()
    else:
        console.print(USAGE)


if __name__ == "__main__":
    main()
