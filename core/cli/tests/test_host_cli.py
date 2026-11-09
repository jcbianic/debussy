"""`debussy host …` through typer, on the in-memory bricks: each verb calls `Host` and prints its view."""

import json

from typer.testing import CliRunner

from debussy.host import Reading
from debussy_cli import app as debussy
from debussy_cli import wiring

run = CliRunner()
GIB = 2**30


def host(world, monkeypatch, *args):
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy)
    return run.invoke(debussy.app, ["host", *args])


def test_show_prints_each_measure_its_level_and_the_numbers_behind_it(world, monkeypatch):
    world.machine = Reading(
        at="", cores=8, load=2.0, cpu_wait=1.5, mem_total=32 * GIB, mem_available=8 * GIB, swap_total=4 * GIB, swap_used=GIB,
        disk_used=450 * GIB, disk_free=50 * GIB,
    )  # fmt: skip
    r = host(world, monkeypatch, "show")
    assert r.exit_code == 0
    lines = r.output.splitlines()
    assert lines[0].startswith("machine warn  (2026-11-08T10:")
    assert lines[1:] == [
        "CPU      25.0 %  ok    load 2.00 / 8 cores · waiting 1.5 %",
        "RAM      75.0 %  ok    24.0 / 32.0 GiB",
        "Swap     25.0 %  ok    1.0 / 4.0 GiB",
        "Disk     90.0 %  warn  450.0 GiB used · 50.0 GiB free",
    ]
    assert json.loads(host(world, monkeypatch, "show", "--json").output)["level"] == "warn"


def test_show_prints_only_what_could_be_read(world, monkeypatch):
    world.machine = Reading(at="", cores=4, load=1.0, mem_total=8 * GIB)  # no available memory read: no RAM measure
    r = host(world, monkeypatch, "show")
    assert r.output.splitlines()[1:] == ["CPU      25.0 %  ok    load 1.00 / 4 cores"]


def test_history_prints_a_line_per_point_and_refuses_an_unknown_period(world, monkeypatch):
    assert host(world, monkeypatch, "history").output.strip() == "24h: no sample yet"
    world.host.sample()
    r = host(world, monkeypatch, "history", "--period", "30d")
    assert r.exit_code == 0
    head, columns, point = r.output.splitlines()
    assert head.startswith("30d: a point per hour, since 2026-11-08T10:") and columns.split() == ["CPU", "RAM", "Swap", "Disk"]
    assert point.split() == ["2026-11-08T10:00:00Z", "25.0", "-", "-", "-"]
    assert json.loads(host(world, monkeypatch, "history", "--json").output)["step"] == 300
    bad = host(world, monkeypatch, "history", "--period", "1y")
    assert bad.exit_code == 2 and "PERIOD" in bad.output
