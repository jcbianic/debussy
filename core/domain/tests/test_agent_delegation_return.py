"""The return of a delegation (ADR 0028, « Ce qui suit », 2; ADR 0016, D2): the Agent brick's pass reads the runs of Session that ended
since it last read, and tells the end of each run of a delegation to the current session of its owner, in the delegation's session's
name. The owners are made up (`ticket:7`): Agent names no brick above it."""

import pytest

from debussy.agent import AssignmentTell, Birth, Delegation
from debussy.kernel.caller import Caller
from debussy.kernel.errors import refused


@pytest.fixture
def line(world):
    folder = world.folder.parent / "agents"
    folder.mkdir()
    (folder / "ravel.toml").write_text("")
    (folder / "satie.toml").write_text('reports_to = "ravel"\n')
    world.assignments.report()  # the first pass reads from now on
    return world


def delegated(w, text="Relis."):
    ravel = w.assignments.tell(AssignmentTell(name="ravel-7", text="go", birth=Birth(role="ravel", owner="ticket:7")))
    w.agent.finish(ravel.run, result="J'attends satie.")
    w.sessions.sweep()
    told = w.assignments.delegate(Delegation(to="satie", name="relecture", text=text), Caller("session", ravel.session))
    return ravel, told


def test_the_end_of_a_run_of_a_delegation_is_told_to_its_owners_current_session_which_goes_on(line):
    ravel, told = delegated(line)
    line.agent.finish(told.run, result="Tout est bon.")
    line.sessions.sweep()
    assert line.assignments.report() == 1
    s = line.sessions.get(ravel.session)
    last = s.messages[-1]
    assert (last.sender, last.sender_name) == (told.session, "relecture")
    assert "La délégation relecture (satie) a fini son run 1 : done." in last.body and "Tout est bon." in last.body
    assert s.runs[-1].n == 2  # woken to go on
    assert line.assignments.report() == 0  # told once


def test_a_run_stopped_on_purpose_tells_no_one_and_a_run_of_an_assignment_that_is_no_delegation_neither(line):
    _, told = delegated(line)
    line.sessions.stop(told.session)
    line.sessions.sweep()
    assert line.assignments.report() == 0
    other = line.assignments.tell(AssignmentTell(name="satie-8", text="x", birth=Birth(role="satie", owner="ticket:8")))
    line.agent.finish(other.run)
    line.sessions.sweep()
    assert line.assignments.report() == 0


def test_an_owner_that_never_spoke_is_told_nothing(line):
    # the Instance Steward's case: it owns, has no session
    keeper = line.assignments.birth("keeper", Birth(role="keeper", owner="ticket:7"))
    subject = line.assignments.tell(AssignmentTell(text="x", birth=Birth(role="subject", owner=keeper.key)))
    line.agent.finish(subject.run)
    line.sessions.sweep()
    assert line.assignments.report() == 0
    assert line.assignments.get("keeper").assignment.current is None


def test_the_first_pass_reads_from_now_on(world):
    t = world.assignments.birth("keeper", Birth(role="keeper", owner="ticket:7"))
    sub = world.assignments.tell(AssignmentTell(text="x", birth=Birth(role="subject", owner=t.key)))
    world.agent.finish(sub.run)
    world.sessions.sweep()
    assert world.assignments.report() == 0


def test_while_debussy_is_paused_nothing_is_read_and_what_ended_is_told_at_its_resumption(line):
    ravel, told = delegated(line)
    line.agent.finish(told.run, result="")
    line.sessions.sweep()
    line.paused = True
    assert line.assignments.report() == 0
    line.paused = False
    assert line.assignments.report() == 1
    body = line.sessions.get(ravel.session).messages[-1].body
    assert body.startswith("La délégation relecture (satie) a fini son run 1 : done.\n\nTout ce qu'elle a fait")  # no result: none said


def test_a_word_refused_on_its_way_leaves_the_others_told(line, monkeypatch):
    ravel, told = delegated(line)
    other = line.assignments.delegate(Delegation(to="satie", name="autre", text="Et ça."), Caller("session", ravel.session))
    line.agent.finish(told.run)
    line.agent.finish(other.run)
    line.sessions.sweep()
    tell, calls = line.sessions.tell, []

    def paused_at_first(req, caller):
        calls.append(req)
        if len(calls) == 1:
            raise refused("PAUSE", "Debussy est en pause")
        return tell(req, caller)

    monkeypatch.setattr(line.sessions, "tell", paused_at_first)
    assert line.assignments.report() == 1
