"""An assignment changes session at its threshold (ADR 0042, D5, D6): read at the launch of a run, never during one; the same assignment,
the same agent, a new session told its brief again and where the former one stopped. Through `Assignments`, on the world's ledger and
a FakeAgent; the owners are made up (`ticket:7`): Agent names no brick above it."""

from debussy.agent import Agent, Assignments, AssignmentTell, Birth
from debussy.kernel.instance import Relief
from debussy.session import Renewal

LEAD = Birth(role="lead", owner="ticket:7", cwd="/w", brief="Tu mènes le ticket 7.", default=Agent("lead", model="opus"))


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
    assert [s.archived for s in a.sessions] == [False, True]  # the former one archived, the assignment not
    prompt = world.agent.launches[-1][0].prompt
    assert prompt.startswith("Tu mènes le ticket 7.") and "Étape 1 faite." in prompt and prompt.endswith("Continue.")
    assert world.assignments.owned("ticket:7").assignments[0].sessions == 2  # still one assignment for its owner


def test_below_its_threshold_the_session_is_resumed(world):
    first = tell(world.assignments, "Commence.")
    ends(world, first, 130_000)  # 65 %
    assert tell(world.assignments, "Continue.").session == first.session


def test_a_model_s_threshold_comes_over_the_instance_s_and_a_post_s_over_both(world):
    strict = Assignments(world.ledger, world.sessions, relief=Relief(threshold=90, models={"opus": 60}))
    first = tell(strict, "Commence.")
    ends(world, first, 130_000)  # 65 %: past opus's 60, under the instance's 90
    assert tell(strict, "Continue.").session != first.session

    posted = Birth(**{**LEAD.model_dump(), "threshold": 80})
    one = strict.tell(AssignmentTell(name="lead-8", text="Commence.", birth=posted.model_copy(update={"owner": "ticket:8"})))
    ends(world, one, 150_000)  # 75 %: past opus's 60, under its post's 80
    assert strict.tell(AssignmentTell(name="lead-8", text="Continue.")).session == one.session


def test_the_pass_gives_a_message_that_waited_on_a_full_session_to_a_new_one_of_the_same_assignment(world):
    first = tell(world.assignments, "Commence.")
    tell(world.assignments, "Et ensuite ?")  # queued while it runs
    world.agent.usage(first.run, used=170_000, window=200_000)
    world.agent.finish(first.run)
    world.debussy.sweep()
    a = world.assignments.get("lead-7")
    assert a.assignment.sessions == 2 and a.assignment.current.id != first.session
    assert world.agent.launches[-1][0].prompt.endswith("Et ensuite ?")


def test_the_renewal_of_an_assignment_s_sessions_is_its_threshold_and_its_brief_and_nothing_for_another_owner(world):
    tell(world.assignments, "Commence.")
    assert world.assignments.renewal("assignment:1", "lead") == Renewal(at=0.7, instructions="Tu mènes le ticket 7.")
    assert world.assignments.renewal("ticket:7", "lead") is None and world.assignments.renewal("assignment:99", "lead") is None
    assert world.assignments.renewal("assignment:1", "other") is None  # a sub-session's role is not the assignment's
