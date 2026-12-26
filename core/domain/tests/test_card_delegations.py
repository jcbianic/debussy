"""What a card's delegations are doing (`Cards.trace.delegations`), for the block at the end of its conversation: from the ledger alone,
which delegation is shown and in what state. Through the interface, on an in-memory ledger; the handler is the session `card-<n>`."""

import pytest

from conftest import touching
from debussy.agent import AssignmentTell, Birth
from debussy.card import NewCard
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import RateWindowView, Tell

BOARD = """
[board]
name = "Delegations"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"
"""


@pytest.fixture
def card(world):
    world.define("delegations", BOARD)
    at(world, "10:00:00")
    return world.cards.create(NewCard(title="Une carte", board="delegations")).id


def at(world, time):
    world.at = f"2026-11-08T{time}Z"


def end(world, run, time, **how):
    at(world, time)
    world.agent.finish(run, **how)
    world.sessions.sweep()


def delegate(world, card, name, role, text="Fais-le.", owner=None, brief=""):
    boss = owner or f"card-{card}"
    mine = world.assignments.get(boss).assignment
    sender = world.sessions.get(mine.current.id).session.id if mine.current else ""
    return world.assignments.tell(
        AssignmentTell(name=name, text=text, birth=Birth(role=role, owner=mine.key, cwd="/w", brief=brief)), Caller("session", sender)
    )


def handler(world, card):
    return world.sessions.get(f"card-{card}").session.id


def test_a_delegation_at_work_is_a_running_line_from_the_start_of_its_run_with_what_it_was_asked(world, card):
    at(world, "10:01:00")
    delegate(world, card, "archi-1", "architect", text="Conçois le bloc.")
    [line] = world.cards.trace.delegations(str(card)).delegations
    assert (line.state, line.since, line.ended_at, line.ask, line.depth) == ("running", "2026-11-08T10:01:00Z", None, "Conçois le bloc.", 1)
    assert (line.agent, line.said, line.failure) == ("architect", "", "")
    assert line.by == world.assignments.get(f"card-{card}").assignment.key


def test_a_delegation_told_a_brief_alone_shows_it_as_what_it_was_asked(world, card):
    at(world, "10:01:00")
    delegate(world, card, "archi-1", "architect", text="", brief="Tu es l'architecte.")
    [line] = world.cards.trace.delegations(str(card)).delegations
    assert line.ask == "Tu es l'architecte.\n\nSi tu hésites sur la commande à lancer : `debussy help`."


def test_a_delegation_that_gave_back_is_done_with_its_end_cost_and_last_word_until_the_handler_runs_again(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    end(world, told.run, "10:05:00", cost=1.5, result="Voici le plan.")
    [line] = world.cards.trace.delegations(str(card)).delegations
    assert (line.state, line.since, line.ended_at, line.cost_usd, line.said) == (
        "done",
        "2026-11-08T10:01:00Z",
        "2026-11-08T10:05:00Z",
        1.5,
        "Voici le plan.",
    )


def test_the_line_goes_when_a_run_of_the_handler_starts_at_the_end_or_after_and_stays_when_it_started_before(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    end(world, world.sessions.get(f"card-{card}").runs[0].id, "10:02:00")
    end(world, told.run, "10:05:00")
    assert len(world.cards.trace.delegations(str(card)).delegations) == 1
    at(world, "10:05:00")
    world.sessions.tell(Tell(name=f"card-{card}", text="Voici."), Caller("session", told.session))
    assert world.cards.trace.delegations(str(card)).delegations == []  # a run began at the very end: equal dates, it goes


def test_a_failed_run_is_a_failed_line_with_its_reason(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    end(world, told.run, "10:02:00", rc=1, error=True, result="Boom")
    [line] = world.cards.trace.delegations(str(card)).delegations
    assert line.state == "failed"


def test_two_parallel_delegations_are_two_lines_in_the_order_of_their_birth(world, card):
    at(world, "10:02:00")
    delegate(world, card, "dev-1", "developer")
    at(world, "10:01:00")
    delegate(world, card, "archi-1", "architect")
    got = world.cards.trace.delegations(str(card)).delegations
    assert [x.agent for x in got] == ["architect", "developer"]


def test_a_delegation_of_the_second_level_names_who_gave_it_and_goes_when_that_one_runs_again(world, card):
    at(world, "10:01:00")
    first = delegate(world, card, "archi-1", "architect")
    at(world, "10:02:00")
    second = delegate(world, card, "sous-1", "developer", owner="archi-1")
    third = delegate(world, card, "sous-2", "reviewer", owner="archi-1")
    got = world.cards.trace.delegations(str(card)).delegations
    assert [(x.agent, x.depth) for x in got] == [("architect", 1), ("developer", 2), ("reviewer", 2)]
    assert got[1].by == got[0].key and got[1].by_name == got[0].persona == "architect"
    end(world, second.run, "10:03:00")
    end(world, third.run, "10:03:00")
    end(world, first.run, "10:04:00")
    at(world, "10:05:00")
    world.sessions.tell(Tell(name="archi-1", text="Encore."), Caller("session", handler(world, card)))
    assert [x.agent for x in world.cards.trace.delegations(str(card)).delegations] == ["architect"]


def test_a_delegation_with_two_sessions_counts_by_the_last(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    end(world, told.run, "10:02:00")
    at(world, "10:03:00")
    again = world.sessions.tell(Tell(name="archi-1", text="Reprends."), Caller("session", handler(world, card)))
    [line] = world.cards.trace.delegations(str(card)).delegations
    assert (line.state, line.since, line.session) == ("running", "2026-11-08T10:03:00Z", again.session)


def test_a_card_without_delegation_has_none_and_the_handler_is_never_one(world, card):
    got = world.cards.trace.delegations(str(card))
    assert (got.card, got.delegations) == (card, [])


def test_a_card_unknown_is_not_found(world):
    with pytest.raises(DomainError) as e:
        world.cards.trace.delegations("99")
    assert e.value.kind == Kind.NOT_FOUND


def test_a_delegation_that_gave_back_reads_no_file_and_no_process(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    end(world, told.run, "10:02:00")
    with touching() as touched:
        world.cards.trace.delegations(str(card))
    assert touched == []


def counting(world, monkeypatch):
    seen = []
    get = world.sessions.get

    def counted(key, *, steps=0, **kw):
        seen.append((key, steps))
        return get(key, steps=steps, **kw)

    monkeypatch.setattr(world.sessions, "get", counted)
    return seen


def test_453_a_delegation_at_work_shows_its_last_step_and_the_others_none(world, card):
    at(world, "10:01:00")
    running = delegate(world, card, "archi-1", "architect")
    world.agent.call(running.run, "Read", "docs/GLOSSARY.md", at="2026-11-08T10:01:30Z")
    gave = delegate(world, card, "dev-1", "developer")
    world.agent.call(gave.run, "Read", "x", at="2026-11-08T10:01:40Z")
    end(world, gave.run, "10:02:00")
    by_agent = {x.agent: x for x in world.cards.trace.delegations(str(card)).delegations}
    step = by_agent["architect"].step
    assert (step.kind, step.line, step.at) == ("tool", "Read docs/GLOSSARY.md", "2026-11-08T10:01:30Z")
    assert by_agent["developer"].step is None


def test_453_the_stream_is_read_only_for_a_delegation_at_work_and_once_for_each_one_shown(world, card, monkeypatch):
    at(world, "10:01:00")
    delegate(world, card, "archi-1", "architect")
    delegate(world, card, "dev-1", "developer")
    gave = delegate(world, card, "ops-1", "devops")
    end(world, gave.run, "10:02:00")
    seen = counting(world, monkeypatch)
    world.cards.trace.delegations(str(card))
    assert sorted(steps for _, steps in seen) == [0, 1, 1]
    assert len({key for key, _ in seen}) == len(seen)


def test_453_a_delegation_that_went_from_the_block_is_not_read(world, card, monkeypatch):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    end(world, world.sessions.get(f"card-{card}").runs[0].id, "10:02:00")
    end(world, told.run, "10:02:00")
    at(world, "10:03:00")
    world.sessions.tell(Tell(name=f"card-{card}", text="Voici."), Caller("session", told.session))
    seen = counting(world, monkeypatch)
    assert world.cards.trace.delegations(str(card)).delegations == []
    assert seen == []


def test_453_a_delegation_at_work_reads_its_stream_and_that_is_what_the_poll_is_declared_for(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    world.agent.call(told.run, "Read", "x")
    with touching() as touched:
        world.cards.trace.delegations(str(card))
    assert touched != []


def test_453_a_second_level_comes_right_after_the_one_that_gave_it_whatever_the_dates_of_the_runs(world, card):
    at(world, "10:01:00")
    delegate(world, card, "archi-1", "architect")
    at(world, "10:02:00")
    delegate(world, card, "dev-1", "developer")
    at(world, "10:03:00")
    delegate(world, card, "sous-1", "reviewer", owner="archi-1")
    got = world.cards.trace.delegations(str(card)).delegations
    assert [x.agent for x in got] == ["architect", "reviewer", "developer"]


def test_453_a_delegation_run_again_keeps_its_place_among_its_younger_siblings(world, card):
    at(world, "10:01:00")
    first = delegate(world, card, "archi-1", "architect")
    at(world, "10:02:00")
    delegate(world, card, "dev-1", "developer")
    end(world, first.run, "10:03:00")
    at(world, "10:04:00")
    world.sessions.tell(Tell(name="archi-1", text="Reprends."), Caller("session", handler(world, card)))
    got = world.cards.trace.delegations(str(card)).delegations
    assert [x.agent for x in got] == ["architect", "developer"]


def waiting(world, card, child_ends=None, **how):
    at(world, "10:01:00")
    first = delegate(world, card, "archi-1", "architect")
    at(world, "10:02:00")
    second = delegate(world, card, "sous-1", "developer", owner="archi-1")
    if child_ends:
        end(world, second.run, child_ends, **how)
    end(world, first.run, "10:04:00")
    return {x.agent: x for x in world.cards.trace.delegations(str(card)).delegations}


def test_453_a_delegation_that_gave_back_waits_for_its_own_delegate_that_works(world, card):
    got = waiting(world, card)
    assert (got["architect"].state, got["architect"].waits, got["developer"].waits) == ("done", "developer", "")


def test_453_a_delegation_does_not_wait_for_a_delegate_that_failed(world, card):
    got = waiting(world, card, "10:03:00", rc=1, error=True, result="Boom")
    assert (got["developer"].state, got["architect"].waits) == ("failed", "")


def test_453_a_delegation_that_works_waits_for_no_one(world, card):
    at(world, "10:01:00")
    delegate(world, card, "archi-1", "architect")
    delegate(world, card, "sous-1", "developer", owner="archi-1")
    assert {x.waits for x in world.cards.trace.delegations(str(card)).delegations} == {""}


WENT = "API Error: Your computer went to sleep mid-response"


def test_a_delegation_held_by_a_sleep_cut_is_at_work_not_done(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect", text="Conçois le bloc.")
    end(world, told.run, "10:05:00", rc=1, error=True, result=WENT)
    [line] = world.cards.trace.delegations(str(card)).delegations
    assert (line.state, line.resumed, line.ask) == ("running", "sleep", "Conçois le bloc.")


def test_a_delegation_resumed_after_the_sleep_says_so(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect", text="Conçois le bloc.")
    end(world, told.run, "10:05:00", rc=1, error=True, result=WENT)
    at(world, "10:07:00")
    world.sessions.sweep()
    [line] = world.cards.trace.delegations(str(card)).delegations
    assert (line.state, line.resumed, line.run, line.ask) == ("running", "sleep", 2, "Conçois le bloc.")


def test_a_delegation_that_goes_on_after_a_resumed_run_says_nothing_once_it_ends_well(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    end(world, told.run, "10:05:00", rc=1, error=True, result=WENT)
    at(world, "10:07:00")
    world.sessions.sweep()
    end(world, world.sessions.get(told.session).runs[-1].id, "10:09:00", result="Voici.")
    [line] = world.cards.trace.delegations(str(card)).delegations
    assert (line.state, line.resumed) == ("done", "")


def test_a_delegation_held_by_the_quota_is_at_work(world, card):
    at(world, "10:01:00")
    told = delegate(world, card, "archi-1", "architect")
    world.agent.rate_limits(told.run, RateWindowView(kind="seven_day", used=1.0, resets_at="2026-11-30T16:00:00Z", status="rejected"))
    end(world, told.run, "10:05:00", rc=1, error=True, result="limit")
    [line] = world.cards.trace.delegations(str(card)).delegations
    assert (line.state, line.resumed) == ("running", "quota")
