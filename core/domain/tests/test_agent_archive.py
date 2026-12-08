"""An assignment archived at rest (`Assignments.archive`): its sessions and those of its delegations archived, no run stopped; refused
while anything works; idempotent. Through `Assignments`, on the world's ledger and a FakeAgent; the owners are made up (`ticket:7`)."""

import pytest

from debussy.agent import AssignmentTell, Birth, Delegation
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

KEEPER = Birth(role="keeper", owner="ticket:9", cwd="/w", brief="Tu veilles le ticket 9.", relief=True)


@pytest.fixture(autouse=True)
def agents(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ("keeper", "satie"):
        (folder / f"{id}.toml").write_text('model = "opus"\n')


def kept(w, text):
    return w.assignments.tell(AssignmentTell(name="keeper-9", text=text, birth=KEEPER))


def delegated(w, first):
    return w.assignments.tell(Delegation(to="satie", brief="Relis.", text="Dis-moi."), Caller("session", first.session))


def rests(w, told):
    w.agent.finish(told.run, result="Fini.")
    w.sessions.sweep()


def test_an_assignment_at_rest_is_archived_with_its_delegations_out_of_the_list_and_still_read_by_get(world):
    first = kept(world, "Commence.")
    sub = delegated(world, first)
    rests(world, sub)
    rests(world, first)

    assert world.assignments.archive("keeper-9", reason="rotation finie").archived

    assert world.assignments.list(owner="ticket:9").assignments == []
    got = world.assignments.get("assignment:1")
    assert got.assignment.archived and [s.archived for s in got.sessions] == [True]
    assert world.assignments.get(sub.name).assignment.archived


def test_an_assignment_that_works_is_refused_with_working_and_nothing_is_archived(world):
    first = kept(world, "Commence.")
    with pytest.raises(DomainError) as e:
        world.assignments.archive("keeper-9", reason="rotation finie")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "WORKING")
    assert not world.assignments.get("keeper-9").assignment.archived

    sub = delegated(world, first)  # its delegation works, itself at rest
    rests(world, first)
    with pytest.raises(DomainError) as e:
        world.assignments.archive("keeper-9", reason="rotation finie")
    assert e.value.code == "WORKING"
    assert not world.assignments.get(sub.name).assignment.archived


def test_archiving_twice_gives_the_same_result(world):
    rests(world, kept(world, "Commence."))
    assert world.assignments.archive("keeper-9", reason="r").archived
    again = world.assignments.archive("keeper-9", reason="r")  # nothing left to archive: nothing done
    assert again.archived and [s.archived for s in world.assignments.get("assignment:1").sessions] == [True]


def test_an_archived_assignment_told_answers_and_stays_archived(world):
    rests(world, kept(world, "Commence."))
    world.assignments.archive("keeper-9", reason="r")
    told = world.assignments.tell(AssignmentTell(name="assignment:1", text="Encore ?"))
    assert told.outcome == "resumed"
    assert world.assignments.get("assignment:1").assignment.archived
    assert world.assignments.list(owner="ticket:9").total == 0
