"""The Queue brick's pure rules: the admission of a job, and the bounds of the instance's cap."""

import pytest

from debussy.kernel.errors import DomainError
from debussy.queue.model import CAP_DEFAULT, Facts, Go, Held, Refused, admit, env_cap


def test_a_job_goes_when_a_place_is_free():
    assert admit(Facts(running=0, cap=1)) == Go()
    assert admit(Facts(running=1, cap=2)) == Go()


def test_a_full_queue_holds_the_job_and_says_how_full():
    assert admit(Facts(running=1, cap=1)) == Held("CAPACITY", "1 job en cours sur 1 : en attente d'une place")
    assert admit(Facts(running=2, cap=2)) == Held("CAPACITY", "2 jobs en cours sur 2 : en attente d'une place")


def test_the_pause_refuses_before_the_capacity_holds():
    assert admit(Facts(paused=True, running=5, cap=1)) == Refused("PAUSE", "Debussy est en pause (<runtime>/PAUSE)")


def test_the_cap_is_the_environments_within_its_bounds_or_the_default():
    assert (env_cap(None), env_cap("3"), env_cap("8")) == (CAP_DEFAULT, 3, 8)
    for bad in ("0", "9", "two", ""):
        with pytest.raises(DomainError, match="DEBUSSY_QUEUE_CAP"):
            env_cap(bad)
