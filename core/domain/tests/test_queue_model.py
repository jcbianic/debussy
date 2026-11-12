"""The Queue brick's pure rules: the admission of a job, and the bounds of the instance's cap."""

import pytest

from debussy.kernel.errors import DomainError
from debussy.queue.model import Facts, Go, Held, Pressure, Refused, admit, baseline, duration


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
    assert admit(Facts(cap=4, machine=Pressure("ok"), started=3)) == Go()  # nothing limits the starts of an unloaded machine


def test_the_capacity_and_the_pause_come_before_the_machine():
    bad = Pressure("bad", "cpu 91 %")
    assert admit(Facts(running=1, cap=1, machine=bad)).code == "CAPACITY"  # type: ignore[union-attr]
    assert admit(Facts(paused=True, machine=bad)).code == "PAUSE"  # type: ignore[union-attr]


def test_the_pause_refuses_before_the_capacity_holds():
    assert admit(Facts(paused=True, running=5, cap=1)) == Refused("PAUSE", "Debussy est en pause (<runtime>/PAUSE)")


def test_the_baseline_is_the_environments_within_the_bounds_or_the_code_defaults():
    nothing = baseline({})
    assert (nothing.cap, nothing.timeout_s, nothing.hold_at) == (1, 1800, "bad")
    assert {nothing.source(n) for n in ("cap", "timeout", "hold_at")} == {"default"}
    said = baseline({"DEBUSSY_QUEUE_CAP": "3", "DEBUSSY_QUEUE_TIMEOUT": "45m", "DEBUSSY_QUEUE_HOLD_AT": "warn"})
    assert (said.cap, said.timeout_s, said.hold_at) == (3, 2700, "warn")
    assert {said.source(n) for n in ("cap", "timeout", "hold_at")} == {"env"}
    for var, bad in (
        ("DEBUSSY_QUEUE_CAP", "0"),
        ("DEBUSSY_QUEUE_CAP", "9"),
        ("DEBUSSY_QUEUE_CAP", "two"),
        ("DEBUSSY_QUEUE_CAP", ""),
        ("DEBUSSY_QUEUE_TIMEOUT", "30"),
        ("DEBUSSY_QUEUE_TIMEOUT", "25h"),
        ("DEBUSSY_QUEUE_TIMEOUT", "soon"),
        ("DEBUSSY_QUEUE_HOLD_AT", "hot"),
    ):
        with pytest.raises(DomainError, match=var):
            baseline({var: bad})


def test_a_duration_is_seconds_with_an_optional_unit():
    assert [duration(x) for x in ("90", "90s", "5m", "2h")] == [90, 90, 300, 7200]
    for bad in ("", "m", "1.5h", "-5m", "5 m", "5d"):
        with pytest.raises(DomainError, match="durée"):
            duration(bad)
