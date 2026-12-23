"""An assignment changes session at its threshold (ADR 0042, D5, D6): read at the launch of a run, never during one; the same assignment,
the same agent, a new session told its brief again and where the former one stopped. Through `Assignments`, on the world's ledger and
a FakeAgent; the owners are made up (`ticket:7`): Agent names no brick above it."""

import pytest

from debussy.agent import Assignments, AssignmentTell, Birth, Relief
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import Relief as ReliefRules
from debussy.session import Kit, LaunchTerms

OPUS = Kit(agent="lead", model="opus")
HELP = "\n\nSi tu hésites sur la commande à lancer : `debussy help`."  # the last line of every brief
LEAD = Birth(role="lead", owner="ticket:7", cwd="/w", brief="Tu mènes le ticket 7.")


@pytest.fixture(autouse=True)
def lead(world):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "lead.toml").write_text('model = "opus"\n')


def tell(assignments, text, birth=LEAD):
    return assignments.tell(AssignmentTell(name="lead-7", text=text, birth=birth))


def ends(w, told, used, result="Fini."):
    """The run `told` started ends, its context holding `used` tokens of 200 000."""
    w.agent.usage(told.run, used=used, window=200_000)
    w.agent.finish(told.run, result=result)
    w.sessions.sweep()


def test_past_the_instance_s_threshold_the_same_assignment_starts_a_new_session_told_its_brief_again(world):
    first = tell(world.assignments, "Commence.")
    ends(world, first, 150_000, result="Étape 1 faite.")  # 75 %, past the 70 % of an instance that says none
    second = tell(world.assignments, "Continue.")

    assert second.outcome == "started" and second.session != first.session and second.name == "lead-7"
    a = world.assignments.get("lead-7")
    assert (a.assignment.key, a.assignment.sessions, a.assignment.current.id) == ("assignment:1", 2, second.session)
    assert [s.archived for s in a.sessions] == [False, True]
    prompt = world.agent.launches[-1][0].prompt
    assert prompt.startswith("Tu mènes le ticket 7." + HELP) and "Étape 1 faite." in prompt and prompt.endswith("Continue.")
    assert world.assignments.owned_by(["ticket:7"])["ticket:7"].assignments[0].sessions == 2


def test_a_relief_s_first_message_has_the_brief_as_its_preamble_and_the_succession_note_as_its_text(world):
    first = tell(world.assignments, "Commence.")
    ends(world, first, 150_000, result="Étape 1 faite.")
    second = tell(world.assignments, "Continue.")

    m = world.sessions.get(second.session).messages[0]
    assert m.preamble == "Tu mènes le ticket 7." + HELP and m.text.startswith("Tu prends la suite")


def test_a_birth_with_no_text_has_the_brief_as_its_preamble_and_an_empty_text(world):
    told = world.assignments.tell(AssignmentTell(birth=LEAD))

    m = world.sessions.get(told.session).messages[0]
    assert (m.preamble, m.text) == ("Tu mènes le ticket 7." + HELP, "")


def test_below_its_threshold_the_session_is_resumed(world):
    first = tell(world.assignments, "Commence.")
    ends(world, first, 130_000)  # 65 %
    assert tell(world.assignments, "Continue.").session == first.session


def test_a_model_s_threshold_comes_over_the_instance_s_and_a_post_s_over_both(world):
    strict = Assignments(
        world.ledger,
        world.sessions,
        ids=world.registry,
        agents=world.folder.parent / "agents",
        relief=ReliefRules(threshold=90, models={"opus": 60}),
    )
    world.terms_of = strict.terms
    first = tell(strict, "Commence.")
    ends(world, first, 130_000)  # 65 %: past opus's 60, under the instance's 90
    assert tell(strict, "Continue.").session != first.session

    posted = Birth(**{**LEAD.model_dump(), "threshold": 80})
    one = strict.tell(AssignmentTell(name="lead-8", text="Commence.", birth=posted.model_copy(update={"owner": "ticket:8"})))
    ends(world, one, 150_000)  # 75 %: past opus's 60, under its post's 80
    assert strict.tell(AssignmentTell(name="lead-8", text="Continue.")).session == one.session


def test_the_pass_gives_a_message_that_waited_on_a_full_session_to_a_new_one_of_the_same_assignment(world):
    first = tell(world.assignments, "Commence.")
    tell(world.assignments, "Et ensuite ?")
    world.agent.usage(first.run, used=170_000, window=200_000)
    world.agent.finish(first.run)
    world.debussy.sweep()
    a = world.assignments.get("lead-7")
    assert a.assignment.sessions == 2 and a.assignment.current.id != first.session
    assert world.agent.launches[-1][0].prompt.endswith("Et ensuite ?")


def test_the_terms_of_an_assignment_s_sessions_are_its_threshold_and_its_brief_and_nothing_for_another_owner(world):
    tell(world.assignments, "Commence.")
    assert world.assignments.terms("assignment:1", "lead") == LaunchTerms(at=0.7, instructions="Tu mènes le ticket 7." + HELP, kit=OPUS)
    assert world.assignments.terms("ticket:7", "lead") is None and world.assignments.terms("assignment:99", "lead") is None
    assert world.assignments.terms("assignment:1", "other") is None  # a sub-session's role is not the assignment's


KEEPER = Birth(role="keeper", owner="ticket:9", cwd="/w", brief="Tu veilles le ticket 9.", relief=True)


def kept(w, text):
    return w.assignments.tell(AssignmentTell(name="keeper-9", text=text, birth=KEEPER))


def test_a_relief_past_its_threshold_starts_no_session_it_is_due_and_what_it_is_told_waits(world):
    first = kept(world, "Commence.")
    assert not world.assignments.get("keeper-9").assignment.due
    ends(world, first, 150_000)
    held = kept(world, "Et ensuite ?")
    a = world.assignments.get("keeper-9").assignment
    assert (held.outcome, held.session, a.sessions, a.due) == ("held", first.session, 1, True)
    assert world.assignments.terms("assignment:1", "keeper") == LaunchTerms(
        at=0.7, instructions="Tu veilles le ticket 9." + HELP, hold=True, kit=Kit(agent="keeper")
    )
    assert world.assignments.owned_by(["ticket:9"])["ticket:9"].assignments[0].due


def test_a_run_lost_on_a_one_million_window_model_is_not_due_at_143k(world):
    first = kept(world, "Commence.")
    world.agent.init(first.run, model="claude-sonnet-5-5")
    world.agent.usage(first.run, used=143_000)
    world.agent.vanish(first.run)
    world.sessions.sweep()
    held = kept(world, "Et ensuite ?")
    assert (held.outcome, world.assignments.get("keeper-9").assignment.due) == ("resumed", False)


def test_a_model_whose_window_is_unknown_never_makes_its_session_due(world):
    first = kept(world, "Commence.")
    world.agent.init(first.run, model="claude-foo-9")
    world.agent.usage(first.run, used=150_000)
    world.agent.finish(first.run, result="Fini.")
    world.sessions.sweep()
    held = kept(world, "Et ensuite ?")
    assert (held.outcome, world.assignments.get("keeper-9").assignment.due) == ("resumed", False)


def test_a_relief_is_relieved_by_a_new_assignment_of_its_name_told_its_handover_then_what_waited(world):
    first = kept(world, "Commence.")
    ends(world, first, 150_000)
    kept(world, "Et ensuite ?")
    told = world.assignments.tell(
        Relief(key="keeper-9", tell=AssignmentTell(name="keeper-9", text="La passation.", birth=KEEPER), why="relevée"), DIRECTOR
    )
    old, new = world.assignments.get("assignment:1"), world.assignments.get("keeper-9")
    assert old.assignment.archived and old.sessions[0].archived_reason == "relevée"
    assert (new.assignment.key, new.assignment.current.id, told.outcome) == ("assignment:2", told.session, "started")
    assert world.agent.launches[-1][0].prompt == "Tu veilles le ticket 9." + HELP + "\n\n---\n\nLa passation.\n\n---\n\nEt ensuite ?"


def test_a_relief_while_paused_is_refused_and_no_assignment_is_born(world):
    kept(world, "Commence.")
    world.paused = True
    with pytest.raises(DomainError) as e:
        world.assignments.tell(
            Relief(key="keeper-9", tell=AssignmentTell(name="keeper-9", text="x", birth=KEEPER), why="relevée"), DIRECTOR
        )
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "PAUSED")
    assert world.assignments.list(owner="ticket:9").total == 1


def test_what_an_assignment_last_said_is_the_end_of_its_current_session_s_last_run(world):
    first = tell(world.assignments, "Commence.")
    assert world.assignments.last_said("lead-7") == ""
    ends(world, first, 10_000, result="Étape 1 faite.")
    assert world.assignments.last_said("assignment:1") == "Étape 1 faite."
    world.assignments.birth("quiet", LEAD)
    assert world.assignments.last_said("quiet") == ""


def test_a_session_is_named_through_agent_for_a_brick_above_that_names_no_session(world):
    told = tell(world.assignments, "Commence.")
    assert world.assignments.names([told.session, "id-nowhere"]) == {
        told.session: "lead"
    }  # an unknown id is left out; the label an owner gives, not the name


def test_an_archived_relief_past_its_threshold_told_by_the_director_renews_archived_with_no_relief_awaited(world):
    first = kept(world, "Commence.")
    ends(world, first, 150_000)
    world.assignments.archive("keeper-9", reason="rotation finie")
    told = world.assignments.tell(AssignmentTell(name="assignment:1", text="Encore ?"))
    world.debussy.sweep()

    assert told.outcome == "started"
    a = world.assignments.get("assignment:1")
    assert a.assignment.archived and a.assignment.sessions == 2 and all(s.archived for s in a.sessions)
    assert world.assignments.list(owner="ticket:9").total == 0


@pytest.mark.proves("661:C8")
def test_an_assignment_whose_run_goes_on_is_not_relieved(world):
    first = tell(world.assignments, "Commence.")
    req = Relief(key="lead-7", tell=AssignmentTell(name="lead-7", text="suite", birth=LEAD), why="plein")

    with pytest.raises(DomainError) as e:
        world.assignments.tell(req)

    assert e.value.code == "WORKING"
    a = world.assignments.get("lead-7").assignment
    assert (a.sessions, a.current.id) == (1, first.session)
    assert [x.name for x in world.assignments.list(owner="ticket:7", archived=None).assignments] == ["lead-7"]


@pytest.mark.proves("661:C4")
def test_what_an_agent_hands_over_is_the_end_of_its_last_run_done_that_said_something(world):
    first = tell(world.assignments, "Commence.")
    assert world.assignments.handover("lead-7") == ""
    ends(world, first, 1_000, result="La carte 15 est fusionnée.")
    ends(world, tell(world.assignments, "Encore."), 1_000, result="  ")
    failed = tell(world.assignments, "Encore.")
    world.agent.finish(failed.run, result="Plantage.", rc=1, error=True)
    world.sessions.sweep()

    assert world.assignments.handover("lead-7") == "La carte 15 est fusionnée."
