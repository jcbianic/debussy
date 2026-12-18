"""The follow-up of an update the Director asked, composed by the server (card 567, T5): `UpkeepState.update` says where the request
stands (asked, publishing, aligning, preparing, ready, switching, done), why it did not get through (`reason`) and whether nothing
takes it up any more (`held`). It reads the request the click wrote, how the publication went and the cycle's record."""

import dataclasses

import pytest

from debussy.kernel.caller import DIRECTOR
from debussy.runtime import Cycle


def lock(folder):
    (folder / "uv.lock").write_text("locked")


def named(r, pid="4242"):
    return dataclasses.replace(r.settings, env={**r.settings.env, "DEBUSSY_START_PID": pid})


def click(r, version="0.0.2"):
    r.world.published = [version]
    keeper = r.world.keeper(named(r))
    keeper.update(DIRECTOR, version, lock=lock)
    return keeper


@pytest.mark.proves("567:C3")
def test_an_older_update_done_never_reads_done_after_the_click(drafted_repo):
    r = drafted_repo
    cycle = Cycle(r.state)
    r.world.runtime_for(r.settings).update("0.0.1", agreed=True)
    cycle.take()
    cycle.settle("0.0.1")
    assert cycle.phase().state == "done"
    keeper = click(r, "0.0.2")
    up = keeper.state().update
    assert (up.step, up.target, up.reason) == ("asked", "0.0.2", "")
