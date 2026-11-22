"""`debussy host …` through typer, on the in-memory bricks: each verb calls `Host` and prints its view."""

import json

from debussy.host import Reading, Sensor

GIB = 2**30


def test_show_prints_each_measure_its_level_and_the_numbers_behind_it(world, cli):
    world.machine = Reading(
        at="", cores=8, load=2.0, cpu_wait=1.5, mem_total=32 * GIB, mem_available=8 * GIB, swap_total=4 * GIB, swap_used=GIB,
        disk_used=450 * GIB, disk_free=50 * GIB,
    )  # fmt: skip
    r = cli("host", "show")
    assert r.exit_code == 0
    lines = r.output.splitlines()
    assert lines[0].startswith("machine warn  (2026-11-08T10:")
    assert lines[1:] == [
        "CPU      25.0 %  ok    load 2.00 / 8 cores · waiting 1.5 %",
        "RAM      75.0 %  ok    24.0 / 32.0 GiB",
        "Swap     25.0 %  ok    1.0 / 4.0 GiB",
        "Disk     90.0 %  warn  450.0 GiB used · 50.0 GiB free",
    ]
    assert json.loads(cli("host", "show", "--json").output)["level"] == "warn"


def test_show_prints_only_what_could_be_read(world, cli):
    world.machine = Reading(at="", cores=4, load=1.0, mem_total=8 * GIB)  # no available memory read: no RAM measure
    r = cli("host", "show")
    assert r.output.splitlines()[1:] == ["CPU      25.0 %  ok    load 1.00 / 4 cores"]


def test_history_prints_a_line_per_point_and_refuses_an_unknown_period(world, cli):
    assert cli("host", "history").output.strip() == "24h: no sample yet"
    world.host.sample()
    r = cli("host", "history", "--period", "30d")
    assert r.exit_code == 0
    head, columns, point = r.output.splitlines()
    assert head.startswith("30d: a point per hour, since 2026-11-08T10:") and columns.split() == ["CPU", "RAM", "Swap", "Disk"]
    assert point.split() == ["2026-11-08T10:00:00Z", "25.0", "-", "-", "-"]
    h = json.loads(cli("host", "history", "--json").output)
    assert h["step"] == 300 and {"cpu_c": None, "nvme_c": None, "pressure": None}.items() <= h["points"][0].items()
    bad = cli("host", "history", "--period", "1y")
    assert bad.exit_code == 2 and "PERIOD" in bad.output


def test_show_adds_a_line_a_component_in_degrees_and_json_carries_the_thermal(world, cli):
    world.machine = Reading(at="", cores=4, load=1.0, sensors=(Sensor("cpu", "Tdie", 52.0), Sensor("nvme", "Composite", 41.9)))
    lines = cli("host", "show").output.splitlines()
    assert lines[1:] == [
        "CPU      25.0 %  ok    load 1.00 / 4 cores",
        "52.0 °C  ok  cpu Tdie",
        "41.9 °C  ok  nvme Composite",
    ]
    thermal = json.loads(cli("host", "show", "--json").output)["thermal"]
    assert thermal["level"] == "ok" and thermal["temperatures"][0]["celsius"] == 52.0
    world.machine = Reading(at="", cores=4, load=1.0)
    assert json.loads(cli("host", "show", "--json").output)["thermal"] is None


def test_show_says_the_thermal_pressure_of_a_mac_in_a_line_and_json_carries_it(world, cli):
    world.machine = Reading(at="", cores=4, load=1.0, pressure=0)
    assert cli("host", "show").output.splitlines()[-1] == "thermal  pressure nominal (0)  ok"
    world.machine = Reading(at="", cores=4, load=1.0, pressure=2)
    assert cli("host", "show").output.splitlines()[-1] == "thermal  pressure heavy (2)  bad"
    assert json.loads(cli("host", "show", "--json").output)["thermal"]["pressure"] == 2
