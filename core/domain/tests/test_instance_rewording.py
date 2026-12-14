"""A draft is reworded by an agent when the Director asks it, and nothing is sent (ADR 0081): an assignment of the agent the word `reword`
names, owned by `reword:<surface>`, one session per call, archived by Instance's pass (`sweep`) once its run ended. Through `Keeper`'s
interface, on the World's ledger (a FakeAgent runs nothing); the pointers are made up (`ticket:7`)."""

import pytest
from pydantic import ValidationError

from debussy.agent import FromTemplate
from debussy.instance import Reworded, Rewording
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError
from debussy.session import RateWindowView, SetCeilings, Start, Tell

DRAFT = "il faudrai que le bouton soi plus gros"


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def declare(world, id, text):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / f"{id}.toml").write_text(text)


def ask(world, surface="brief-form", about="ticket:7", draft=DRAFT):
    return world.instance.reword(Rewording(draft=draft, surface=surface, about=about), DIRECTOR)


def brief_of(world, told):
    return world.sessions.get(told.session).messages[0].body


# ---- the launch: the Director's, one session each


def test_a_reword_is_an_assignment_owned_by_its_surface_told_the_draft_the_word_and_the_pointer(world):
    told = ask(world)
    assert told.outcome == "started"
    a = world.assignments.get(told.name).assignment
    assert (a.owner, a.requester, a.thread, a.role) == ("reword:brief-form", "director", "reword", "reword")
    body = brief_of(world, told)
    assert DRAFT in body and "brief-form" in body and "ticket:7" in body


def test_the_brief_names_no_command_and_a_surface_with_no_pointer_says_none(world):
    body = brief_of(world, ask(world, surface="free-form", about=""))
    assert "debussy " not in body and "free-form" in body


def test_each_call_is_a_new_assignment_and_a_new_session(world):
    a, b = ask(world), ask(world)
    assert a.session != b.session and a.name != b.name


def test_with_no_file_a_generic_agent_serves_it_and_a_pulled_template_speaks_for_it(world):
    ask(world)
    kit = world.agent.launches[-1][0].kit
    assert kit.instructions == "" and kit.tools is None and kit.model == ""  # no file: generic (ADR 0042, D1 bis)
    pulled = world.assignments.create(FromTemplate(word="reword"), DIRECTOR)
    told = ask(world)
    kit = world.agent.launches[-1][0].kit
    assert kit.model == "haiku" and kit.tools == ("Read",) and "Tu clarifies" in kit.instructions
    assert world.assignments.get(told.name).assignment.role == pulled.id


def test_only_the_director_asks_and_never_while_debussy_is_paused(world):
    assert refusal(lambda: world.instance.reword(Rewording(draft=DRAFT, surface="reply"), Caller("session", "x"))) == (
        "refused",
        "DIRECTOR",
    )
    world.paused = True
    assert refusal(lambda: ask(world)) == ("refused", "PAUSED")
    assert world.assignments.list(owner="reword:brief-form").total == 0


@pytest.mark.parametrize("surface", ["", "Brief", "1form", "brief_form", "x" * 41, "brief form"])
def test_a_surface_is_a_lower_case_word(surface):
    with pytest.raises(ValidationError):
        Rewording(draft=DRAFT, surface=surface)


@pytest.mark.parametrize("draft", ["", "   \n"])
def test_an_empty_draft_is_invalid(world, draft):
    assert refusal(lambda: ask(world, draft=draft))[0] == "invalid"
    assert world.assignments.list(owner="reword:brief-form").total == 0


# ---- the proposal: read from the ledger alone


def test_a_run_going_is_working_then_done_with_its_text(world):
    told = ask(world)
    assert world.instance.reworded(told.session) == Reworded(state="working")
    world.agent.finish(told.run, result="Le bouton doit être plus gros.\n")
    world.sessions.sweep()
    assert world.instance.reworded(told.session) == Reworded(state="done", text="Le bouton doit être plus gros.")


def test_a_failed_run_says_why_and_an_empty_result_is_a_failure_too(world):
    told = ask(world)
    world.agent.finish(told.run, result="Limite atteinte", rc=1, error=True)
    world.sessions.sweep()
    r = world.instance.reworded(told.session)
    assert r.state == "failed" and r.text == "" and "Limite atteinte" in r.why
    empty = ask(world)
    world.agent.finish(empty.run, result="  ")
    world.sessions.sweep()
    assert world.instance.reworded(empty.session).state == "failed"


def test_a_stopped_run_is_failed_and_its_session_is_archived_by_the_pass(world):
    told = ask(world)
    world.sessions.stop(told.session)
    world.sessions.sweep()
    assert world.instance.reworded(told.session).state == "failed"
    world.instance.sweep()
    assert world.sessions.get(told.session).session.archived


def test_a_gate_that_holds_the_run_is_held_with_its_reason(world):
    world.sessions.set_ceilings(SetCeilings(budget_usd=0.01), DIRECTOR)
    first = ask(world)
    world.agent.finish(first.run, result="ok", cost=1.0)
    world.sessions.sweep()
    held = ask(world)
    assert held.outcome == "held"
    r = world.instance.reworded(held.session)
    assert r.state == "held" and "budget" in r.why


def test_a_run_held_for_the_quota_s_pace_says_the_pace(world):
    world.accounts.set_pace("target", "seven_day")
    run = world.sessions.tell(Tell(name="a", text="x", start=Start(cwd="/w", model="sonnet"))).run  # started under burn... then it reports
    world.agent.rate_limits(run, RateWindowView(kind="seven_day", used=0.9, resets_at="2026-11-09T15:00:00Z", status="allowed"))
    world.at = "2026-11-05T15:00:00Z"
    world.sessions.sweep()
    held = ask(world)
    assert held.outcome == "held"
    assert (
        world.instance.reworded(held.session).why == "le rythme du quota est dépassé : la reformulation partira quand la cible rattrapera"
    )


def test_the_pass_archives_a_session_once_its_run_ended_and_not_before(world):
    world.instance.sweep()
    told = ask(world)
    world.instance.sweep()
    assert not world.sessions.get(told.session).session.archived
    world.agent.finish(told.run, result="Clair.")
    world.sessions.sweep()
    world.instance.sweep()
    s = world.sessions.get(told.session).session
    assert s.archived and s.owner.startswith("assignment:")
    assert world.instance.reworded(told.session).text == "Clair."  # still readable, archived


def test_only_a_reword_s_session_is_read(world):
    from debussy.agent import AssignmentTell, Birth

    other = world.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")))
    assert refusal(lambda: world.instance.reworded(other.session)) == ("not_found", "REWORD")
    assert refusal(lambda: world.instance.reworded("nope"))[0] == "not_found"


def test_a_reword_is_charged_to_no_owner_but_its_surface(world):
    told = ask(world, surface="note-form", about="ticket:7")
    world.agent.finish(told.run, result="x", cost=0.5)
    world.sessions.sweep()
    assert world.assignments.owned_by(["ticket:7"])["ticket:7"].assignments == []
    assert [a.name for a in world.assignments.owned_by(["reword:note-form"])["reword:note-form"].assignments] == [told.name]


def test_a_rewording_ended_leaves_the_living_sessions_within_one_sweep(world):
    told = ask(world)
    world.instance.sweep()
    assert not world.sessions.get(told.session).session.archived  # its run goes on
    world.agent.finish(told.run, result="Clair.")
    world.sessions.sweep()
    world.instance.sweep()  # one pass is enough
    assert world.sessions.get(told.session).session.archived
    assert told.session not in [s.id for s in world.sessions.find(archived=False)]


@pytest.mark.parametrize("n", [1, 10])
def test_at_rest_the_pass_over_the_rewordings_reads_the_ledger_s_mark_alone(world, n):
    """Its decision reads the ledger alone (a run's end is written by Session's pass): while nothing was written, it runs again for
    nothing (ADR 0087, D7)."""
    told = [ask(world) for _ in range(n)]
    world.instance.sweep()
    with world.ledger.metered() as took:
        assert world.instance.sweep() == 0
    assert took.statements <= 1  # the mark; before, every assignment of the thread `reword` was read again
    world.agent.finish(told[0].run, result="Clair.")
    world.sessions.sweep()  # a write: the next pass reads again
    assert world.instance.sweep() == 1


def test_the_engine_s_pass_runs_the_rewordings_step_after_the_assignments_one(world):
    assert list(world.debussy.sweep())[list(world.debussy.sweep()).index("assignments") + 1] == "rewordings"


def test_reading_a_proposal_costs_one_read_more_than_its_session(world):
    """The console reads a proposal in a loop: the assignment is read for its thread alone, not as a whole view (one read of the ledger)."""
    told = ask(world)

    def reads(act):
        sent: list[str] = []
        world.ledger.db.set_trace_callback(sent.append)
        try:
            act()
        finally:
            world.ledger.db.set_trace_callback(None)
        return [s for s in sent if s.lstrip().upper().startswith(("SELECT", "WITH"))]

    session = reads(lambda: world.sessions.get(told.session))
    assert len(reads(lambda: world.instance.reworded(told.session))) <= len(session) + 2  # +1 the assignment, +1 the capacity read
