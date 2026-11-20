"""A run that lacks a tool its owner expects of it stops, saying which (ADR 0042): the owner says at each launch what the session must
have (`LaunchTerms.expects`), the run keeps it, the pass compares it with Claude Code's `init` and fails the run, kills it if it lives, and
keeps the messages delivered. Through `Sessions`, on a FakeAgent and an in-memory ledger."""

from debussy.session import LaunchTerms, Start, Tell

OWNER, ROLE = "ticket:12", "lead"
START = Start(cwd="/w", model="opus", title="Le ticket 12", instructions="Tu mènes.")


def owner_expects(w, *tools):
    w.terms_of = lambda owner, role: LaunchTerms(at=0.7, expects=tuple(tools)) if owner == OWNER else None


def tell(w, text="un", owner=OWNER):
    return w.sessions.tell(Tell(name="lead-12", text=text, owner=owner, role=ROLE, start=START))


def test_a_run_whose_init_lacks_an_expected_tool_fails_naming_it_and_is_killed(world):
    owner_expects(world, "Bash", "Read")
    told = tell(world)
    world.agent.init(told.run, mode="bypassPermissions", model="opus", tools=("Read", "Write"))
    world.sessions.sweep()

    run = world.sessions.get(told.session).runs[-1]
    assert run.status == "failed" and "Bash" in run.result and "Read" not in run.result
    assert [r.run for r in world.agent.stopped] == [told.run]
    assert world.sessions.get(told.session).session.failure == run.result


def test_the_messages_of_a_stopped_run_stay_delivered_and_the_pass_does_not_launch_it_again(world):
    owner_expects(world, "Bash")
    told = tell(world)
    world.agent.init(told.run, tools=("Read",), model="opus")
    world.sessions.sweep()
    world.sessions.sweep()

    detail = world.sessions.get(told.session)
    assert detail.session.pending == 0 and len(detail.runs) == 1 and len(world.agent.launches) == 1


def test_a_run_that_has_every_tool_it_expects_is_judged_as_before(world):
    owner_expects(world, "Bash", "Read")
    told = tell(world)
    world.agent.init(told.run, model="opus", tools=("Read", "Bash", "Write"))
    world.agent.finish(told.run, result="Fait.", cost=0.5)
    world.sessions.sweep()

    run = world.sessions.get(told.session).runs[-1]
    assert (run.status, run.result, run.cost_usd) == ("done", "Fait.", 0.5)
    assert world.agent.stopped == [] and world.sessions.get(told.session).session.failure == ""


def test_a_session_whose_owner_expects_nothing_or_has_no_word_is_left_alone(world):
    for terms in (lambda o, r: None, lambda o, r: LaunchTerms(at=0.7)):
        world.terms_of = terms
        told = tell(world, owner=f"ticket:{id(terms) % 1000}")
        world.agent.init(told.run, model="opus", tools=())
        world.sessions.sweep()
        assert world.sessions.get(told.session).runs[-1].status == "running"


def test_no_verdict_before_the_init_is_read(world):
    owner_expects(world, "Bash")
    told = tell(world)
    world.agent.say(told.run, "Je commence.")
    world.sessions.sweep()
    assert world.sessions.get(told.session).runs[-1].status == "running" and world.agent.stopped == []


def test_a_run_already_ended_with_a_clean_exit_fails_all_the_same_when_the_pass_sees_it(world):
    owner_expects(world, "Bash")
    told = tell(world)
    world.agent.init(told.run, model="opus", tools=("Read",))
    world.agent.finish(told.run, result="Fait.", rc=0)
    world.sessions.sweep()

    run = world.sessions.get(told.session).runs[-1]
    assert run.status == "failed" and "Bash" in run.result


def test_a_tool_missing_other_than_bash_stops_the_run_the_same_way(world):
    owner_expects(world, "WebFetch")
    told = tell(world)
    world.agent.init(told.run, model="opus", tools=("Bash",))
    world.sessions.sweep()
    assert "WebFetch" in world.sessions.get(told.session).runs[-1].result


def test_a_run_keeps_what_its_owner_expected_when_it_was_launched(world):
    owner_expects(world, "Bash", "Read")
    told = tell(world)
    assert world.sessions.get(told.session).runs[-1].expects == ["Bash", "Read"]


def test_a_tell_by_name_alone_launches_a_run_that_expects_what_the_owner_says(world):
    owner_expects(world, "Bash")
    first = tell(world)
    world.agent.finish(first.run, result="Fait.")
    world.sessions.sweep()
    again = world.sessions.tell(Tell(name="lead-12", text="encore"))  # `debussy session tell --name`: no owner given
    assert world.sessions.get(again.session).runs[-1].expects == ["Bash"]


def test_the_pass_launches_a_waiting_message_with_the_owner_s_word(world):
    owner_expects(world, "Bash")
    first = tell(world)
    tell(world, "et ensuite")  # waits: the run goes
    world.agent.finish(first.run, result="Fait.")
    world.sessions.sweep()
    assert world.sessions.get(first.session).runs[-1].expects == ["Bash"]
