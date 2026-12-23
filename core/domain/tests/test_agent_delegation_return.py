"""The return of a delegation (ADR 0028, « Ce qui suit », 2; ADR 0016, D2): the Agent brick's pass reads the runs of Session that ended
since it last read, and tells the end of each run of a delegation to the current session of its owner, in the delegation's session's
name. The owners are made up (`ticket:7`): Agent names no brick above it."""

import pytest

from debussy.agent import AssignmentTell, Birth, Delegation
from debussy.kernel.caller import Caller
from debussy.kernel.errors import refused
from debussy.session import SetCeilings, Tell


@pytest.fixture
def line(world):
    folder = world.folder.parent / "agents"
    folder.mkdir()
    (folder / "ravel.toml").write_text("")
    (folder / "satie.toml").write_text("")
    (folder / "faure.toml").write_text("")
    world.assignments.report()
    return world


def delegated(w, text="Relis."):
    ravel = w.assignments.tell(AssignmentTell(name="ravel-7", text="go", birth=Birth(role="ravel", owner="ticket:7")))
    w.agent.finish(ravel.run, result="J'attends satie.")
    w.sessions.sweep()
    told = w.assignments.tell(Delegation(to="satie", name="relecture", text=text), Caller("session", ravel.session))
    return ravel, told


def test_the_end_of_a_run_of_a_delegation_is_told_to_its_owners_current_session_which_goes_on(line):
    ravel, told = delegated(line)
    line.agent.finish(told.run, result="Tout est bon.")
    line.sessions.sweep()
    assert line.assignments.report() == 1
    s = line.sessions.get(ravel.session)
    last = s.messages[-1]
    assert (last.sender, last.sender_name) == (told.session, "satie · pour ravel")
    assert "La délégation relecture (satie) a fini son run 1 : done." in last.body and "Tout est bon." in last.body
    assert s.runs[-1].n == 2
    # in fields, for who shows it: the sentence above is for the agent
    assert last.report is not None
    report = last.report
    assert (report.id, report.name, report.label, report.n, report.status, report.result) == (
        told.session,
        "relecture",
        "relecture",
        1,
        "done",
        "Tout est bon.",
    )
    assert [m.report for m in s.messages[:-1]] == [None] * (len(s.messages) - 1)
    assert line.assignments.report() == 0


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
    assert body.startswith("La délégation relecture (satie) a fini son run 1 : done.\n\nTout ce qu'elle a fait")


def test_at_rest_the_pass_reads_the_ledger_s_mark_alone_and_what_ends_next_is_told(line):
    _, told = delegated(line)
    line.assignments.report()  # what ended above moves its cursor: a write
    line.assignments.report()  # read once more, nothing found: settled
    with line.ledger.metered() as took:
        assert line.assignments.report() == 0
    assert took.statements <= 1  # the mark (ADR 0087, D7); before, the pause, the cursor and the runs ended, in a write transaction
    line.agent.finish(told.run, result="Tout est bon.")
    line.sessions.sweep()  # Session's pass writes the run's end: the next report reads again
    assert line.assignments.report() == 1


def test_a_word_refused_on_its_way_leaves_the_others_told(line, monkeypatch):
    ravel, told = delegated(line)
    other = line.assignments.tell(Delegation(to="satie", name="autre", text="Et ça."), Caller("session", ravel.session))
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


def test_a_delegation_that_waits_on_its_own_does_not_wake_its_owner(line):
    ravel, satie = delegated(line)
    faure = line.assignments.tell(Delegation(to="faure", name="harmonie", text="Vérifie."), Caller("session", satie.session))
    line.agent.finish(satie.run, result="J'attends fauré.")
    line.sessions.sweep()
    assert line.assignments.report() == 0
    assert line.sessions.get(ravel.session).session.runs == 1
    line.agent.finish(faure.run, result="Harmonie ok.")
    line.sessions.sweep()
    assert line.assignments.report() == 1
    woken = line.sessions.get(satie.session)
    assert woken.runs[-1].n == 2
    line.agent.finish(woken.runs[-1].id, result="Tout est bon.")
    line.sessions.sweep()
    assert line.assignments.report() == 1
    assert line.sessions.get(ravel.session).runs[-1].n == 2


def test_a_delegation_with_a_message_waiting_does_not_wake_its_owner(line):
    ravel, satie = delegated(line)
    line.sessions.tell(Tell(name=line.sessions.get(satie.session).session.name, text="Encore une chose."), Caller("session", ravel.session))
    line.agent.finish(satie.run, result="Fini.")
    line.sessions.sweep()
    assert line.sessions.get(satie.session).runs[-1].n == 2
    assert line.assignments.report() == 0
    assert line.sessions.get(ravel.session).session.runs == 1


def test_a_delegation_held_by_a_gate_still_has_the_end_of_its_run_told(line):
    ravel, satie = delegated(line)
    line.sessions.set_ceilings(SetCeilings(cap=1))
    held = line.assignments.tell(Delegation(to="faure", name="harmonie", text="Vérifie."), Caller("session", satie.session))
    assert line.sessions.get(held.session).session.status == "held"
    line.agent.finish(satie.run, result="Fini sans fauré.")
    line.paused = True  # the sweep settles satie's run but starts nothing: faure is still held when the pass reads
    line.sessions.sweep()
    line.paused = False
    assert line.sessions.get(held.session).session.status == "held"
    assert line.assignments.report() == 1  # a delegation held by a barrier works on nothing: satie's end is told to ravel
    last = line.sessions.get(ravel.session).messages[-1]  # ravel's wake is held by the same full machine: the word waits there
    assert (last.sender, last.sender_name) == (satie.session, "satie · pour ravel") and "a fini son run 1" in last.body
