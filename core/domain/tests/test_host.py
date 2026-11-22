"""The Host brick through its interface: the machine read now and judged, its samples recorded by the pass, its history in buckets;
the probe on a made-up /proc, and on a made-up Mac."""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from debussy.host import Host, HostView, Reading, Sensor, wire
from debussy.host.probe import command, read
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger

GIB = 2**30
T0 = datetime(2026, 11, 9, 12, 0, tzinfo=UTC)


def at(minutes: float) -> str:
    return (T0 + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """A clock a test moves: `clock.minutes` after T0."""

    def __init__(self) -> None:
        self.minutes = 0.0

    def __call__(self) -> str:
        return at(self.minutes)


MACHINE = Reading(
    at="",
    cores=8,
    load=2.0,
    cpu_wait=1.5,
    mem_total=32 * GIB,
    mem_available=8 * GIB,
    swap_total=4 * GIB,
    swap_used=1 * GIB,
    disk_used=450 * GIB,
    disk_free=50 * GIB,
)


def host_on(clock: Clock, machine: Reading = MACHINE) -> tuple[Host, list[str]]:
    """A Host on a private ledger whose machine says `machine`, and the instants it was read at."""
    reads: list[str] = []

    def probe(when: str) -> Reading:
        reads.append(when)
        return Reading(**{**machine.__dict__, "at": when})

    return Host(open_ledger(":memory:"), probe, clock=clock), reads


def judged(r: Reading) -> HostView:
    """What Host says now of a machine that reads `r`."""
    return Host(open_ledger(":memory:"), lambda when: replace(r, at=when)).now()


def sampled(readings: dict[float, Reading], now: float) -> Host:
    """A Host that recorded a sample at each of the minutes `readings` names, its clock then at `now`."""
    clock = Clock()
    host = Host(open_ledger(":memory:"), lambda when: replace(readings[clock.minutes], at=when), clock=clock)
    for m in sorted(readings):
        clock.minutes = m
        host.sample()
    clock.minutes = now
    return host


# ------------------------------------------------------------------------------------------------------------------ the measures


def test_now_reads_the_machine_and_judges_each_measure():
    v = host_on(Clock())[0].now()
    assert (v.at, v.cores, v.load) == (at(0), 8, 2.0)
    assert {m.key: (m.pct, m.level) for m in v.measures} == {
        "cpu": (25.0, "ok"),  # load 2 on 8 cores, above the 1.5 % of pressure
        "mem": (75.0, "ok"),
        "swap": (25.0, "ok"),
        "disk": (90.0, "warn"),
    }
    assert v.level == "warn"
    assert (v.mem_used, v.mem_total) == (24 * GIB, 32 * GIB)  # the total minus what is available, once, here
    assert [(m.warn, m.bad) for m in v.measures if m.key == "swap"] == [(80, None)]


def test_the_cpu_is_the_higher_of_the_load_per_core_and_the_pressure():
    [cpu] = [m for m in judged(Reading(at="", cores=4, load=1.0, cpu_wait=60.0)).measures if m.key == "cpu"]
    assert (cpu.pct, cpu.level) == (60.0, "warn")
    [cpu] = judged(Reading(at="", cores=4, load=4.0)).measures
    assert (cpu.pct, cpu.level) == (100.0, "bad")


def test_a_measure_that_cannot_be_read_is_left_out_never_a_zero():
    nothing = judged(Reading(at="", cores=4))
    assert (nothing.measures, nothing.level) == ([], "ok")
    assert [m.key for m in judged(Reading(at="", cores=4, load=0.5, swap_total=None, swap_used=None)).measures] == ["cpu"]


def at_share(key: str, pct: float) -> Reading:
    """A machine whose measure `key` is at `pct` % used, the others unread."""
    used = round(pct * 10)
    return {
        "cpu": Reading(at="", cores=100, load=pct),
        "mem": Reading(at="", cores=1, mem_total=1000, mem_available=1000 - used),
        "swap": Reading(at="", cores=1, swap_total=1000, swap_used=used),
        "disk": Reading(at="", cores=1, disk_used=used, disk_free=1000 - used),
    }[key]


@pytest.mark.parametrize(
    ("key", "pct", "expected"),
    [("mem", 84.9, "ok"), ("mem", 85, "warn"), ("mem", 95, "bad"), ("swap", 99, "warn"), ("disk", 95, "bad"), ("cpu", 49, "ok")],
)
def test_a_level_is_judged_against_the_limits(key, pct, expected):
    [m] = [m for m in judged(at_share(key, pct)).measures if m.key == key]
    assert (m.pct, m.level) == (pct, expected)


def test_the_strain_is_the_worst_of_the_cpu_and_the_memory_and_says_what_is_loaded():
    cpu = judged(Reading(at="", cores=4, load=3.6, mem_total=10 * GIB, mem_available=GIB))  # cpu 90 %, memory 90 %: both bad
    assert (cpu.strain.level, cpu.strain.said) == ("bad", "cpu 90 %")
    mem = judged(Reading(at="", cores=4, load=1.0, mem_total=10 * GIB, mem_available=GIB))  # cpu 25 %, memory 90 %
    assert (mem.strain.level, mem.strain.said) == ("warn", "mémoire 90 %")
    room = judged(Reading(at="", cores=4, load=1.0, swap_total=10, swap_used=9, disk_used=99, disk_free=1))
    assert (room.level, room.strain.level, room.strain.said) == (
        "bad",
        "ok",
        "",
    )  # the swap and a full disk: no strain, waiting frees neither
    assert judged(Reading(at="", cores=4)).strain.model_dump() == {"level": "ok", "said": ""}  # nothing could be read


# ------------------------------------------------------------------------------------------------------------------ the pass


def test_the_pass_records_one_sample_in_each_slot_of_five_minutes():
    clock = Clock()
    host, reads = host_on(clock)
    assert host.sample().at == at(0)
    clock.minutes = 4.9
    assert host.sample().at == ""  # the same slot: the machine is not even read
    assert reads == [at(0)]
    clock.minutes = 5
    assert host.sample().at == at(5)
    assert [p.at for p in host.history("24h").points] == [at(0), at(5)]


def test_the_pass_drops_the_samples_older_than_31_days():
    clock = Clock()
    host = host_on(clock)[0]
    host.sample()
    clock.minutes = 31 * 24 * 60 - 5
    assert host.sample().pruned == 0
    clock.minutes = 31 * 24 * 60 + 5
    assert host.sample().pruned == 1


def test_the_pass_of_every_brick_samples_the_host(world):
    assert world.debussy.sweep()["host"].at != ""
    assert world.debussy.sweep()["host"].at == ""  # the same slot of the world's clock


# ------------------------------------------------------------------------------------------------------------------ the history


def test_the_history_gathers_the_samples_in_buckets_and_marks_a_silence():
    clock = Clock()
    host = host_on(clock)[0]
    for m in (0, 5, 10, 25):  # nothing recorded at 15 and 20: Debussy was stopped
        clock.minutes = m
        host.sample()
    h = host.history("24h")
    assert (h.period, h.step, h.start, h.end, h.since) == ("24h", 300, at(25 - 24 * 60), at(25), at(0))
    assert [(p.at, p.gap) for p in h.points] == [(at(0), False), (at(5), False), (at(10), False), (at(25), True)]
    assert h.points[0].model_dump() == {
        "at": at(0),
        "cpu": 25.0,
        "mem": 75.0,
        "swap": 25.0,
        "disk": 90.0,
        "gap": False,
        "cpu_c": None,
        "nvme_c": None,
        "pressure": None,
    }


def test_a_bucket_is_the_mean_of_its_samples_and_none_where_nothing_was_read():
    host = sampled({0: Reading(at="", cores=4, load=1.0), 10: Reading(at="", cores=4, load=3.0), 70: Reading(at="", cores=4)}, now=120)
    assert [(p.at, p.cpu, p.mem) for p in host.history("30d").points] == [(at(0), 50.0, None), (at(60), None, None)]


def test_the_history_keeps_only_its_period():
    host = sampled({-8 * 24 * 60: Reading(at="", cores=4, load=1.0), -60: Reading(at="", cores=4, load=1.0)}, now=0)
    assert [p.at for p in host.history("7d").points] == [at(-60)]
    assert [p.at for p in host.history("30d").points] == [at(-8 * 24 * 60), at(-60)]


def test_an_empty_history_says_since_nothing():
    h = host_on(Clock())[0].history("30d")
    assert (h.step, h.since, h.points) == (3600, None, [])


def test_an_unknown_period_is_invalid():
    with pytest.raises(DomainError) as e:
        host_on(Clock())[0].history("1y")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "PERIOD")


# ------------------------------------------------------------------------------------------------------------------ the probe


def proc(
    root: Path, *, pressure: str | None = "some avg10=0.00 avg60=12.50 avg300=3.00 total=1\nfull avg10=0 avg60=0 avg300=0 total=0\n"
) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "loadavg").write_text("3.20 2.10 1.00 2/900 12345\n")
    (root / "meminfo").write_text(
        "MemTotal:       16384000 kB\nMemFree:         1000 kB\nMemAvailable:    4096000 kB\nSwapTotal:       2048000 kB\nSwapFree:        1024000 kB\nHugePages_Total:       0\n"
    )
    if pressure is not None:
        (root / "pressure").mkdir(exist_ok=True)
        (root / "pressure" / "cpu").write_text(pressure)
    return root


def test_the_probe_reads_proc_and_the_disk_of_the_state(tmp_path):
    r = read(tmp_path / "state" / "not-yet", at(0), proc=proc(tmp_path / "proc"))  # a state not made yet: the disk above it
    assert (r.at, r.load, r.cpu_wait) == (at(0), 3.2, 12.5)
    assert (r.mem_total, r.mem_available) == (16384000 * 1024, 4096000 * 1024)
    assert (r.swap_total, r.swap_used) == (2048000 * 1024, 1024000 * 1024)
    assert r.disk_used is not None and r.disk_free is not None and r.cores >= 1


def test_without_proc_nor_its_commands_the_probe_reads_what_the_kernel_says_and_leaves_the_rest_out(tmp_path):
    r = read(tmp_path, at(0), proc=tmp_path / "no-proc", run=lambda argv: "")
    assert r.load is not None  # os.getloadavg(), as on macOS
    assert (r.cpu_wait, r.mem_total, r.mem_available, r.swap_total, r.swap_used) == (None,) * 5


VM_STAT = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                               1000.
Pages active:                            90000.
Pages inactive:                           2000.
Pages speculative:                         500.
Pages wired down:                        40000.
"""


def macos(swap: str = "total = 2048.00M  used = 512.00M  free = 1536.00M  (encrypted)") -> Callable[[Sequence[str]], str]:
    """A Mac's `sysctl` and `vm_stat`, as the probe runs them."""
    said = {"sysctl -n hw.memsize vm.swapusage": f"17179869184\n{swap}\n", "vm_stat": VM_STAT}
    return lambda argv: said.get(" ".join(argv), "")


def test_without_proc_the_probe_reads_the_memory_and_the_swap_as_macos_says_them(tmp_path):
    r = read(tmp_path, at(0), proc=tmp_path / "no-proc", run=macos())
    assert (r.mem_total, r.mem_available) == (16 * GIB, (1000 + 2000 + 500) * 16384)  # available: free, inactive, speculative
    assert (r.swap_total, r.swap_used) == (2048 * 2**20, 512 * 2**20)
    assert r.cpu_wait is None  # no pressure on macOS
    assert {m.key for m in judged(r).measures} >= {"mem", "swap"}


def test_a_mac_without_swap_has_no_swap_measure_and_a_vm_stat_it_cannot_read_no_memory_available(tmp_path):
    r = read(tmp_path, at(0), proc=tmp_path / "no-proc", run=macos("total = 0.00M  used = 0.00M  free = 0.00M  (encrypted)"))
    assert (r.swap_total, r.swap_used) == (None, None)
    said = macos()
    r = read(tmp_path, at(0), proc=tmp_path / "no-proc", run=lambda argv: "" if argv == ["vm_stat"] else said(argv))
    assert (r.mem_total, r.mem_available) == (16 * GIB, None)
    assert "mem" not in {m.key for m in judged(r).measures}


def test_a_command_says_what_it_printed_or_nothing_when_it_fails_or_cannot_run():
    assert command([sys.executable, "-c", "print('16')"]) == "16\n"
    assert command([sys.executable, "-c", "print('half'); raise SystemExit(1)"]) == ""
    assert command(["debussy-no-such-command"]) == ""


def test_a_pressure_line_without_avg60_or_without_some_is_no_pressure(tmp_path):
    assert read(tmp_path, at(0), proc=proc(tmp_path / "a", pressure="some avg10=1.0\n")).cpu_wait is None
    assert read(tmp_path, at(0), proc=proc(tmp_path / "b", pressure="full avg60=1.0\n")).cpu_wait is None


def test_wire_reads_this_machine_and_the_disk_of_the_runtime(tmp_path):
    host = wire(open_ledger(":memory:"), Settings(home=None, runtime=tmp_path))
    v = host.now()
    assert v.cores >= 1 and "disk" in {m.key for m in v.measures}


def test_a_load_or_a_disk_that_cannot_be_read_is_left_out(tmp_path, monkeypatch):
    (tmp_path / "loadavg").write_text("not-a-number\n")
    (tmp_path / "meminfo").write_text("MemTotal: unknown\n")

    def no_disk(_):
        raise OSError("no disk")

    monkeypatch.setattr("shutil.disk_usage", no_disk)
    r = read(tmp_path, at(0), proc=tmp_path)
    assert (r.load, r.mem_total, r.disk_used, r.disk_free) == (None, None, None, None)
    assert (read(Path("relative/nowhere"), at(0), proc=tmp_path).disk_used) is None  # no folder of it exists, not even above


def test_two_passes_in_the_same_slot_record_it_once():
    clock = Clock()
    host = host_on(clock)[0]
    probe = host._probe

    def racing(when: str) -> Reading:  # another pass records the slot while this one reads the machine
        host._probe = probe
        assert host.sample().at == when
        return probe(when)

    host._probe = racing
    assert host.sample().at == ""
    assert len(host.history("24h").points) == 1


# ------------------------------------------------------------------------------------------------------------------ the temperature


def hwmon(sys: Path, chip: str, temps: dict[int, tuple[str | None, str]]) -> None:
    """Add to the made-up /sys a hwmon chip `chip`, its inputs `temps` ({n: (label, raw)}, raw in millidegrees)."""
    root = sys / "class" / "hwmon"
    d = root / f"hwmon{len(list(root.glob('hwmon*'))) if root.exists() else 0}"
    d.mkdir(parents=True)
    (d / "name").write_text(chip + "\n")
    for n, (label, raw) in temps.items():
        (d / f"temp{n}_input").write_text(raw + "\n")
        if label is not None:
            (d / f"temp{n}_label").write_text(label + "\n")


def sensors(tmp_path: Path, sys: str = "sys") -> tuple[Sensor, ...]:
    return read(tmp_path, at(0), proc=tmp_path / "no-proc", run=lambda argv: "", sys=tmp_path / sys).sensors


def test_on_a_k10temp_only_tdie_is_kept_and_without_it_tctl(tmp_path):
    hwmon(tmp_path / "sys", "k10temp", {1: ("Tctl", "62000"), 2: ("Tdie", "52000")})
    assert sensors(tmp_path) == (Sensor("cpu", "Tdie", 52.0),)
    hwmon(tmp_path / "sys2", "k10temp", {1: ("Tctl", "62500")})
    assert sensors(tmp_path, "sys2") == (Sensor("cpu", "Tctl", 62.5),)


def test_the_probe_reads_the_packages_of_a_coretemp_and_the_composite_of_an_nvme(tmp_path):
    sys = tmp_path / "sys"
    hwmon(sys, "coretemp", {1: ("Package id 0", "48000"), 2: ("Core 0", "45000")})
    hwmon(sys, "nvme", {1: ("Composite", "41850"), 2: ("Sensor 1", "39000")})
    hwmon(sys, "amdgpu", {1: ("edge", "50000")})
    assert sensors(tmp_path) == (Sensor("cpu", "Package id 0", 48.0), Sensor("nvme", "Composite", 41.9))


def test_a_temperature_that_cannot_be_read_or_is_absurd_is_no_sensor_never_a_zero(tmp_path):
    hwmon(tmp_path / "sys", "k10temp", {1: ("Tdie", "garbage"), 2: ("Tctl", "0")})
    hwmon(tmp_path / "sys", "nvme", {1: ("Composite", "150000")})
    hwmon(tmp_path / "sys", "coretemp", {1: ("Package id 0", "-5000")})
    assert sensors(tmp_path) == ()
    assert judged(Reading(at="", cores=4, load=1.0)).thermal is None


def test_a_thermal_zone_stands_in_when_no_cpu_sensor_is_found(tmp_path):
    z = tmp_path / "sys" / "class" / "thermal" / "thermal_zone0"
    z.mkdir(parents=True)
    (z / "type").write_text("x86_pkg_temp\n")
    (z / "temp").write_text("55000\n")
    assert sensors(tmp_path) == (Sensor("cpu", "x86_pkg_temp", 55.0),)
    hwmon(tmp_path / "sys", "k10temp", {1: ("Tdie", "40000")})
    assert sensors(tmp_path) == (Sensor("cpu", "Tdie", 40.0),)  # a hwmon CPU sensor first


def test_reading_the_sensors_on_linux_runs_no_command(tmp_path):
    hwmon(tmp_path / "sys", "k10temp", {1: ("Tdie", "52000")})

    def no_command(argv):
        raise AssertionError(f"ran {argv}")

    r = read(tmp_path, at(0), proc=proc(tmp_path / "proc"), run=no_command, sys=tmp_path / "sys")
    assert r.sensors == (Sensor("cpu", "Tdie", 52.0),)


def test_the_temperatures_are_judged_and_ranked_from_the_worst():
    hot = (Sensor("nvme", "Composite", 72.0), Sensor("cpu", "Tdie", 52.0), Sensor("cpu", "Tctl", 90.0))
    t = judged(Reading(at="", cores=4, load=1.0, sensors=hot)).thermal
    assert t is not None
    assert [(x.kind, x.label, x.celsius, x.level) for x in t.temperatures] == [
        ("cpu", "Tctl", 90.0, "warn"),
        ("nvme", "Composite", 72.0, "warn"),
        ("cpu", "Tdie", 52.0, "ok"),
    ]
    assert t.level == "warn"
    nvme = judged(Reading(at="", cores=4, sensors=(Sensor("nvme", "Composite", 120.0),))).thermal
    assert nvme is not None and nvme.level == "warn"  # no bad limit for an nvme until recalibrated


def test_a_thermal_in_bad_makes_the_host_bad_and_leaves_the_strain_ok():
    v = judged(Reading(at="", cores=4, load=0.4, sensors=(Sensor("cpu", "Tdie", 96.0),)))
    assert (v.level, v.strain.level) == ("bad", "ok")
    assert [m.level for m in v.measures] == ["ok"]
    assert judged(Reading(at="", cores=4, load=0.4, sensors=(Sensor("cpu", "Tdie", 50.0),))).level == "ok"


def test_the_pass_records_a_reading_that_carries_sensors_without_a_migration():
    host, _ = host_on(Clock(), replace(MACHINE, sensors=(Sensor("cpu", "Tdie", 52.0),)))
    assert host.sample().at == at(0)
    assert host.history("24h").points[0].cpu == 25.0


def notifyutil(said: str) -> Callable[[Sequence[str]], str]:
    """A Mac's `notifyutil -g` for the thermal pressure, on top of `macos()`."""
    ran = {"notifyutil -g com.apple.system.thermalpressurelevel": said}
    return lambda argv: ran.get(" ".join(argv)) or macos()(argv)


@pytest.mark.parametrize(
    ("said", "pressure"),
    [
        ("com.apple.system.thermalpressurelevel 0\n", 0),
        ("com.apple.system.thermalpressurelevel 3\n", 3),
        ("com.apple.system.thermalpressurelevel 4\n", 4),
        ("com.apple.system.thermalpressurelevel 5\n", None),
        ("com.apple.system.thermalpressurelevel -1\n", None),
        ("com.apple.system.thermalpressurelevel hot\n", None),
        ("garbage", None),
        ("", None),
    ],
)
def test_without_proc_the_probe_reads_the_thermal_pressure_from_notifyutil_between_0_and_4(tmp_path, said, pressure):
    assert read(tmp_path, at(0), proc=tmp_path / "no-proc", run=notifyutil(said)).pressure == pressure


@pytest.mark.parametrize(("pressure", "level"), [(0, "ok"), (1, "warn"), (2, "bad"), (3, "bad"), (4, "bad")])
def test_the_thermal_pressure_is_judged_0_ok_1_warn_2_and_more_bad_and_counts_in_the_level_not_in_the_strain(pressure, level):
    v = judged(Reading(at="", cores=4, load=0.4, pressure=pressure))
    assert v.thermal is not None and (v.thermal.level, v.thermal.pressure, v.thermal.temperatures) == (level, pressure, [])
    assert (v.level, v.strain.level) == (level, "ok")


def test_a_pressure_that_could_not_be_read_is_no_thermal():
    assert judged(Reading(at="", cores=4, load=0.4, pressure=None)).thermal is None


def test_linux_reads_no_pressure(tmp_path):
    assert read(tmp_path, at(0), proc=proc(tmp_path / "proc"), run=lambda argv: "").pressure is None


# ------------------------------------------------------------------------------------------------------------------ the temperatures' history


def warm(cpu: float | None = None, nvme: float | None = None, pressure: int | None = None) -> Reading:
    ss = ((Sensor("cpu", "Tdie", cpu),) if cpu is not None else ()) + ((Sensor("nvme", "Composite", nvme),) if nvme is not None else ())
    return Reading(at="", cores=4, load=1.0, sensors=ss, pressure=pressure)


def test_a_bucket_carries_the_mean_of_the_hottest_cpu_and_nvme_of_its_samples_to_the_tenth():
    hot = replace(
        warm(cpu=50.0, nvme=40.0), sensors=(Sensor("cpu", "Core 0", 50.0), Sensor("cpu", "Core 1", 60.0), Sensor("nvme", "Composite", 40.0))
    )
    host = sampled({0: hot, 10: warm(cpu=61.0, nvme=41.0)}, now=20)
    p = host.history("30d").points[0]
    assert (p.cpu_c, p.nvme_c) == (60.5, 40.5)  # the hottest of Core 0 and Core 1, then the mean of 60 and 61


def test_a_bucket_without_a_temperature_says_none_never_zero():
    host = sampled({0: warm(cpu=50.0), 10: warm(), 70: warm()}, now=120)
    assert [(p.cpu_c, p.nvme_c, p.pressure) for p in host.history("30d").points] == [(50.0, None, None), (None, None, None)]


def test_a_bucket_keeps_the_worst_thermal_pressure_not_the_mean():
    host = sampled({0: warm(pressure=0), 5: warm(pressure=3), 10: warm(pressure=1), 70: warm(pressure=0)}, now=120)
    assert [p.pressure for p in host.history("30d").points] == [3, 0]


def test_the_migration_passes_on_a_ledger_that_holds_samples_whose_temperatures_are_none(tmp_path):
    path = tmp_path / "debussy.sqlite"
    old = Ledger(path, MIGRATIONS[:-1], migrate=True)
    old.db.execute("INSERT INTO host_samples (at, cores, load) VALUES (?, 4, 1.0)", (at(0),))
    old.db.commit()
    old.db.close()
    host = Host(Ledger(path, MIGRATIONS, migrate=True), lambda when: Reading(at=when, cores=4), clock=lambda: at(10))
    p = host.history("24h").points[0]
    assert (p.at, p.cpu, p.cpu_c, p.nvme_c, p.pressure) == (at(0), 25.0, None, None, None)
