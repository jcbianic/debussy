"""The Queue brick's pure rules: the admission of a job, and the bounds of the instance's cap."""

import pytest

from debussy.kernel.errors import DomainError
from debussy.queue.model import (
    Facts,
    Go,
    Held,
    Pressure,
    Refused,
    admit,
    baseline,
    checked_hold_at,
    checked_mem,
    duration,
    ending,
    mem_default,
    size,
    utf8_cut,
)

GIB = 1 << 30


def test_a_job_goes_when_a_place_is_free():
    assert admit(Facts(running=0, cap=1)) == Go()
    assert admit(Facts(running=1, cap=2)) == Go()


def test_a_full_queue_holds_the_job_and_says_how_full():
    assert admit(Facts(running=1, cap=1)) == Held("CAPACITY", "1 job en cours sur 1 : en attente d'une place")
    assert admit(Facts(running=2, cap=2)) == Held("CAPACITY", "2 jobs en cours sur 2 : en attente d'une place")


def test_a_machine_at_the_holding_level_holds_the_job_and_says_what_is_loaded():
    cpu = Pressure("bad", "cpu 91 %")
    assert admit(Facts(cap=2, machine=cpu)) == Held("MACHINE", "machine saturée : cpu 91 % : en attente")
    assert admit(Facts(cap=2, machine=Pressure("warn", "mémoire 88 %"), hold_at="warn")) == Held(
        "MACHINE", "machine saturée : mémoire 88 % : en attente"
    )
    assert admit(Facts(cap=2, machine=Pressure("ok"), hold_at="warn")) == Go()
    assert admit(Facts(cap=2, machine=Pressure("warn", "cpu 60 %"))) == Go()  # `warn` holds nothing when the line holds at `bad`


def test_at_warn_with_the_line_holding_at_bad_one_job_starts_per_pass():
    warn = Pressure("warn", "cpu 60 %")
    assert admit(Facts(cap=4, machine=warn, started=0)) == Go()
    assert admit(Facts(cap=4, machine=warn, started=1)) == Held("MACHINE_STEP", "machine chargée : cpu 60 % : un job par passe")
    assert admit(Facts(cap=4, machine=Pressure("ok"), started=3)) == Go()


def test_a_machine_the_line_has_to_itself_never_holds_it():
    for machine in (Pressure("bad", "cpu 91 %"), Pressure("warn", "cpu 60 %")):
        assert admit(Facts(cap=2, machine=machine, hold_at="never", started=1)) == Go()
    assert baseline({"DEBUSSY_QUEUE_HOLD_AT": "never"}, GIB * 16).hold_at == "never"
    with pytest.raises(DomainError, match="warn, bad ou never, pas « hot »"):  # a wrong value is told every one the variable takes
        baseline({"DEBUSSY_QUEUE_HOLD_AT": "hot"}, GIB * 16)
    with pytest.raises(DomainError, match="est warn ou bad, pas « never »"):  # the environment's alone: the Director's ceiling is a level
        checked_hold_at("never")


def test_the_capacity_and_the_pause_come_before_the_machine():
    bad = Pressure("bad", "cpu 91 %")
    assert admit(Facts(running=1, cap=1, machine=bad)).code == "CAPACITY"  # type: ignore[union-attr]
    assert admit(Facts(paused=True, machine=bad)).code == "PAUSE"  # type: ignore[union-attr]


def test_the_pause_refuses_before_the_capacity_holds():
    assert admit(Facts(paused=True, running=5, cap=1)) == Refused("PAUSE", "Debussy est en pause (<runtime>/PAUSE)")


def test_the_baseline_is_the_environments_within_the_bounds_or_the_code_defaults():
    nothing = baseline({}, GIB * 16)
    assert (nothing.cap, nothing.timeout_s, nothing.hold_at, nothing.mem_mib) == (1, 1800, "bad", 4096)
    assert {nothing.source(n) for n in ("cap", "timeout", "hold_at", "mem")} == {"default"}
    said = baseline(
        {"DEBUSSY_QUEUE_CAP": "3", "DEBUSSY_QUEUE_TIMEOUT": "45m", "DEBUSSY_QUEUE_HOLD_AT": "warn", "DEBUSSY_QUEUE_MEM": "8G"}, GIB * 16
    )
    assert (said.cap, said.timeout_s, said.hold_at, said.mem_mib) == (3, 2700, "warn", 8192)
    assert {said.source(n) for n in ("cap", "timeout", "hold_at", "mem")} == {"env"}
    assert baseline({"DEBUSSY_QUEUE_MEM": "0"}, GIB * 16).mem_mib == 0
    for var, bad in (
        ("DEBUSSY_QUEUE_CAP", "0"),
        ("DEBUSSY_QUEUE_CAP", "9"),
        ("DEBUSSY_QUEUE_CAP", "two"),
        ("DEBUSSY_QUEUE_CAP", ""),
        ("DEBUSSY_QUEUE_TIMEOUT", "30"),
        ("DEBUSSY_QUEUE_TIMEOUT", "25h"),
        ("DEBUSSY_QUEUE_TIMEOUT", "soon"),
        ("DEBUSSY_QUEUE_HOLD_AT", "hot"),
        ("DEBUSSY_QUEUE_MEM", "32M"),
        ("DEBUSSY_QUEUE_MEM", "2T"),
        ("DEBUSSY_QUEUE_MEM", "abc"),
    ):
        with pytest.raises(DomainError, match=var):
            baseline({var: bad}, GIB * 16)


def test_a_duration_is_seconds_with_an_optional_unit():
    assert [duration(x) for x in ("90", "90s", "5m", "2h")] == [90, 90, 300, 7200]
    for bad in ("", "m", "1.5h", "-5m", "5 m", "5d"):
        with pytest.raises(DomainError, match="durée"):
            duration(bad)


def test_a_size_is_mebibytes_from_a_number_or_with_a_unit():
    assert [size(x) for x in ("512M", "8G", "100", "0", "1T")] == [512, 8192, 100, 0, 1 << 20]
    for bad in ("", "abc", "1.5G", "-1G", "8 G", "8K", "G"):
        with pytest.raises(DomainError, match="taille"):
            size(bad)


def test_the_memory_ceiling_is_zero_or_from_64_mib_to_1_tib():
    assert [checked_mem(x) for x in (0, 64, 8192, 1 << 20)] == [0, 64, 8192, 1 << 20]
    for bad in (-1, 1, 63, (1 << 20) + 1):
        with pytest.raises(DomainError, match="MEM"):
            checked_mem(bad)


def test_the_memory_default_is_a_quarter_of_the_ram_in_mebibytes():
    assert mem_default(16 * GIB) == 4096


def test_the_queues_pause_holds_with_its_reason():
    assert admit(Facts(queue_paused=True)) == Held("PAUSED", "file en pause")


def test_the_global_pause_refuses_before_the_queues_pause_holds():
    assert admit(Facts(paused=True, queue_paused=True)) == Refused("PAUSE", "Debussy est en pause (<runtime>/PAUSE)")


def test_the_queues_pause_comes_before_the_capacity_the_group_and_the_machine():
    bad = Pressure("bad", "cpu 99 %")
    facts = Facts(queue_paused=True, running=5, cap=1, machine=bad, group="g", group_running=3, group_share=1)
    assert admit(facts) == Held("PAUSED", "file en pause")


def test_an_ascii_window_is_cut_nowhere():
    assert utf8_cut(b"plain", head=True, tail=True) == (b"plain", 0, 0)


@pytest.mark.parametrize("char", ["é", "€", "😀"], ids=["2 bytes", "3 bytes", "4 bytes"])
def test_a_window_cut_inside_a_character_loses_the_broken_part_at_the_end_and_at_the_start(char):
    raw = ("a" + char + "b").encode()
    n = len(char.encode())
    for kept in range(1, n):  # the window stops after `kept` bytes of the character
        window = raw[: 1 + kept]
        assert utf8_cut(window, head=False, tail=True) == (b"a", 0, kept)
        assert utf8_cut(window, head=False, tail=False) == (window, 0, 0)
    for lost in range(1, n):  # the window starts `lost` bytes into the character
        window = raw[1 + lost :]
        assert utf8_cut(window, head=True, tail=False) == (b"b", n - lost, 0)
        assert utf8_cut(window, head=False, tail=False) == (window, 0, 0)


def test_a_whole_character_at_either_end_is_kept():
    assert utf8_cut("é€".encode(), head=True, tail=True) == ("é€".encode(), 0, 0)


def test_a_window_of_continuation_bytes_alone_drops_at_most_three_at_the_start_and_nothing_at_the_end():
    assert utf8_cut(b"\x80\x80\x80\x80\x80", head=True, tail=True) == (b"\x80\x80", 3, 0)
    assert utf8_cut(b"\x80\x80", head=False, tail=True) == (b"\x80\x80", 0, 0)  # no lead byte: the bytes are invalid, not unfinished
    assert utf8_cut(b"", head=True, tail=True) == (b"", 0, 0)


@pytest.mark.parametrize(
    ("state", "returncode", "lost", "stopped_by", "how"),
    [
        ("queued", None, False, "", ""),
        ("running", None, False, "", ""),
        ("done", 0, False, "", "ok"),
        ("done", 1, False, "", "failed"),
        ("expired", None, False, "", "expired"),
        ("done", -9, False, "memory", "memory"),
        ("done", None, True, "", "lost"),
        ("cancelled", None, False, "", "cancelled"),
        ("done", None, True, "memory", "memory"),  # the memory comes before lost
        ("done", 0, True, "", "lost"),  # lost comes before the code
        ("expired", -15, False, "memory", "memory"),
    ],
)
def test_a_job_says_how_it_ended(state, returncode, lost, stopped_by, how):
    assert ending(state, returncode, lost, stopped_by) == how
