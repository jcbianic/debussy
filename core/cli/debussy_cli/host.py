"""host: the Host brick in the CLI, `debussy host`. Each verb calls `Host` and prints its view.

debussy host show [--json]                          the machine now: each measure, its share used, its level; a line a temperature
                                                    (`52.0 °C  ok  cpu Tdie`, degrees, never a %), on a Mac its
                                                    thermal pressure (`thermal  pressure nominal (0)  ok`); the host's level
debussy host history [--period 24h|7d|30d] [--json] its samples over the period, a line per point (`…` after a silence)"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.host import HostHistory, HostView
from debussy.kernel.period import PERIODS
from debussy_cli import wiring
from debussy_cli.common import Json, guarded, output

app = typer.Typer(help="The machine Debussy runs on: its measures now, and their history.", no_args_is_help=True)

LABELS = {"cpu": "CPU", "mem": "RAM", "swap": "Swap", "disk": "Disk"}
PRESSURES = ("nominal", "moderate", "heavy", "trapping", "sleeping")  # macOS's thermal pressure levels, 0 to 4
GIB = 2**30


def _n(x: float, digits: int = 1) -> str:
    return f"{x:.{digits}f}"


def _gib(x: int) -> str:
    return _n(x / GIB)


def detail(v: HostView, key: str) -> str:
    """What the numbers behind a measure are, in words."""
    if key == "cpu":
        return f"load {_n(v.load or 0, 2)} / {v.cores} cores" + (f" · waiting {_n(v.cpu_wait)} %" if v.cpu_wait is not None else "")
    if key == "mem" and v.mem_total is not None and v.mem_used is not None:
        return f"{_gib(v.mem_used)} / {_gib(v.mem_total)} GiB"
    if key == "swap" and v.swap_total is not None and v.swap_used is not None:
        return f"{_gib(v.swap_used)} / {_gib(v.swap_total)} GiB"
    if key == "disk" and v.disk_used is not None and v.disk_free is not None:
        return f"{_gib(v.disk_used)} GiB used · {_gib(v.disk_free)} GiB free"
    return ""


def host_text(v: HostView) -> str:
    lines = [f"machine {v.level}  ({v.at})"]
    lines += [f"{LABELS[m.key]:<7} {_n(m.pct):>5} %  {m.level:<4}  {detail(v, m.key)}".rstrip() for m in v.measures]
    if v.thermal:
        lines += [f"{_n(t.celsius)} °C  {t.level}  {t.kind} {t.label}" for t in v.thermal.temperatures]
        if v.thermal.pressure is not None:
            lines.append(f"thermal  pressure {PRESSURES[v.thermal.pressure]} ({v.thermal.pressure})  {v.thermal.level}")
    return "\n".join(lines)


def _cell(x: float | None) -> str:
    return f"{_n(x) if x is not None else '-':>6}"


def history_text(h: HostHistory) -> str:
    if not h.points:
        return f"{h.period}: no sample yet"
    step = f"{h.step // 60} min" if h.step < 3600 else "hour"
    lines = [f"{h.period}: a point per {step}, since {h.since}", "                       CPU    RAM   Swap    Disk"]
    for p in h.points:
        lines.append(f"{'…' if p.gap else ' '} {p.at}{_cell(p.cpu)}{_cell(p.mem)}{_cell(p.swap)}{_cell(p.disk)}")
    return "\n".join(lines)


@app.command()
@guarded
def show(as_json: Json = False) -> None:
    """The machine now: each measure, its share used, its level (ok, warn, bad); the machine's level, its worst measure's."""
    output(wiring.debussy().host.now(), as_json, host_text)


@app.command()
@guarded
def history(
    period: Annotated[str, typer.Option(help=f"The period: {', '.join(PERIODS)}.")] = "24h",
    as_json: Json = False,
) -> None:
    """The machine's samples over the period, in % used: a point every 5 min (24h), 30 min (7d), an hour (30d). `…`: nothing was
    sampled just before (Debussy was stopped)."""
    output(wiring.debussy().host.history(period), as_json, history_text)
