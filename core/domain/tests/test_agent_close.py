"""A conversation closed by its outcome (`Assignments.close`, ADR 0092): its sessions and its delegations' archived, then `done` or `dropped`
kept on the assignment; refused while anything works; idempotent. Through `Assignments`, on the world's ledger and a FakeAgent."""

import pytest

from debussy.agent import AssignmentTell, AssignmentView, Birth, Delegation
from debussy.agent.model import AssignmentEntry, Listed
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

KEEPER = Birth(role="keeper", owner="ticket:9", cwd="/w", brief="Tu veilles le ticket 9.")


@pytest.fixture(autouse=True)
def agents(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ("keeper", "satie"):
        (folder / f"{id}.toml").write_text('model = "opus"\n')


def kept(w):
    return w.assignments.tell(AssignmentTell(name="keeper-9", text="Commence.", birth=KEEPER))


def rests(w, told):
    w.agent.finish(told.run, result="Fini.")
    w.sessions.sweep()


@pytest.mark.parametrize("outcome", ["done", "dropped"])
def test_closing_archives_the_conversation_and_its_delegations_and_keeps_the_outcome(world, outcome):
    first = kept(world)
    sub = world.assignments.delegate(Delegation(to="satie", brief="Relis.", text="Dis-moi."), Caller("session", first.session))
    rests(world, sub)
    rests(world, first)

    shown = world.assignments.close("keeper-9", outcome)

    assert shown.archived and shown.outcome == outcome
    assert world.assignments.get(sub.name).assignment.archived
    assert world.assignments.get("assignment:1").assignment.outcome == outcome
    assert world.assignments.list(owner="ticket:9").assignments == []


def test_an_unknown_outcome_is_invalid_and_nothing_is_archived(world):
    rests(world, kept(world))
    with pytest.raises(DomainError) as e:
        world.assignments.close("keeper-9", "maybe")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "OUTCOME")
    assert not world.assignments.get("keeper-9").assignment.archived


def test_a_conversation_that_works_is_refused_and_nothing_is_archived_or_written(world):
    kept(world)  # its run goes on
    with pytest.raises(DomainError) as e:
        world.assignments.close("keeper-9", "done")
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "WORKING")
    got = world.assignments.get("keeper-9").assignment
    assert not got.archived and got.outcome == ""


def test_an_unknown_conversation_is_not_found(world):
    with pytest.raises(DomainError) as e:
        world.assignments.close("personne", "done")
    assert e.value.kind == Kind.NOT_FOUND


def test_closing_twice_is_harmless_and_the_last_word_stands(world):
    rests(world, kept(world))
    assert world.assignments.close("keeper-9", "done").outcome == "done"
    assert world.assignments.close("keeper-9", "dropped").outcome == "dropped"


def test_an_outcome_is_read_only_while_the_assignment_is_archived():
    live = Listed(AssignmentEntry(name="k", born_at="2026-11-23T10:00:00Z", role="keeper", outcome="done", id=1), sessions=1, live=1)
    assert AssignmentView.of(live, {}, None).outcome == ""
    shut = Listed(AssignmentEntry(name="k", born_at="2026-11-23T10:00:00Z", role="keeper", outcome="done", id=1), sessions=1, live=0)
    assert AssignmentView.of(shut, {}, None).outcome == "done"


def test_the_serialized_view_carries_working_and_outcome(world):
    kept(world)
    dumped = world.assignments.get("keeper-9").assignment.model_dump()
    assert dumped["working"] is True and dumped["outcome"] == ""
