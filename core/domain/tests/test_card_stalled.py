"""A card stalled (ADR 0046, D2): the word its brick computes, with its clock, when its orchestrator stopped without a word for longer than
its board's `[watch] stalled`. Never kept, no state's name. Through the interface, on an in-memory ledger."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.card import NewCard, Write
from debussy.cycle import Facts
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.queue import SetQueueCeilings
from debussy.session import Start, Tell

WATCHED = """
[board]
name = "Veille"

[[types]]
id = "idea"
orchestrator = "card-orchestrator"

[[types.journal]]
id = "note"
label = "Une note"

[watch]
master = "gardien"
stalled = "1m"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""

ORCHESTRATOR = Caller("session", "id-0001")  # the first session of the world: the orchestrator of the first card


@pytest.fixture
def watched(world):
    world.define("veille", WATCHED)
    return world


def new(w, board="veille"):
    return str(w.cards.create(NewCard(title="Une carte", board=board)).id)


def end_run(w, name="card-1", **kw):
    w.agent.finish(w.sessions.get(name).runs[-1].id, **kw)
    w.sessions.sweep()


def tick(w, minutes):
    """The world's clock moves on: one second a reading."""
    for _ in range(minutes * 60):
        w.clock()


def stalled(w, c, board="veille"):
    """Whether the card is stalled, read from its page and from its board's, which say the same."""
    on = w.cards.on_board(board)
    page = next(p for col in on.columns for s in col.states for p in s.cards if str(p.card.id) == c)
    assert page.activity.stalled == w.cards.get(c).activity.stalled
    return page.activity.stalled


def test_an_idle_card_is_stalled_once_it_stood_still_longer_than_its_board_says_and_nothing_explains_it(watched):
    c = new(watched)
    end_run(watched)
    assert watched.cards.get(c).activity.word == "idle" and not stalled(watched, c)  # not yet
    tick(watched, 1)
    assert stalled(watched, c)


def test_a_failed_card_is_stalled_too(watched):
    c = new(watched)
    end_run(watched, rc=1, error=True)
    tick(watched, 1)
    assert watched.cards.get(c).activity.word == "failed" and stalled(watched, c)


def test_a_card_whose_orchestrator_the_pause_refused_is_stalled_since_it_entered_its_state(watched):
    watched.paused = True
    c = new(watched)
    assert watched.cards.get(c).activity.word == "unstarted" and not stalled(watched, c)
    tick(watched, 1)
    assert stalled(watched, c)


def test_a_progress_line_written_after_the_stop_explains_it(watched):
    c = new(watched)
    end_run(watched)
    tick(watched, 1)
    watched.cards.progress(c, "J'attends la CI.", ORCHESTRATOR)
    assert not stalled(watched, c)


def test_a_progress_line_written_before_the_stop_explains_nothing(watched):
    c = new(watched)
    watched.cards.progress(c, "Je commence.", ORCHESTRATOR)
    end_run(watched)
    tick(watched, 1)
    assert stalled(watched, c)


def test_a_line_of_a_kind_its_type_declares_explains_it_as_well(watched):
    c = new(watched)
    end_run(watched)
    tick(watched, 1)
    watched.cards.write(c, Write(kind="note", text="Bloquée par la CI."), ORCHESTRATOR)
    assert not stalled(watched, c)


def test_a_card_that_goes_on_and_stops_again_is_stalled_again_from_its_new_stop(watched):
    c = new(watched)
    end_run(watched)
    tick(watched, 1)
    assert stalled(watched, c)
    watched.cards.relaunch(c)
    assert watched.cards.get(c).activity.word == "running" and not stalled(watched, c)
    end_run(watched)
    assert not stalled(watched, c)  # its new stop is a minute from old
    tick(watched, 1)
    assert stalled(watched, c)


def test_a_card_that_works_awaits_waits_its_turn_is_done_or_is_manual_is_never_stalled(watched):
    working = new(watched)
    tick(watched, 5)
    assert watched.cards.get(working).activity.word == "running" and not stalled(watched, working)
    done = new(watched)
    watched.cards.set_state(done, "done")
    tick(watched, 5)
    assert watched.cards.get(done).activity.word == "done" and not stalled(watched, done)
    watched.define("manuel", WATCHED.replace('orchestrator = "card-orchestrator"\n', ""))
    by_hand = new(watched, "manuel")
    tick(watched, 5)
    assert watched.cards.get(by_hand).activity.word == "manual" and not stalled(watched, by_hand, "manuel")


def test_a_card_whose_orchestrator_waits_for_a_place_is_never_stalled(watched):
    for name in "abcd":  # the capacity of sessions is full
        watched.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    c = new(watched)
    tick(watched, 5)
    assert watched.cards.get(c).activity.word == "queued" and not stalled(watched, c)


def test_a_card_whose_resting_orchestrator_has_a_message_waiting_a_place_is_never_stalled(watched):
    c = new(watched)
    end_run(watched)
    for name in "abcd":  # the capacity is full
        watched.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    watched.cards.tell(c, "reprends")
    tick(watched, 5)  # well beyond the minute the board allows
    assert watched.cards.get(c).activity.word == "queued" and not stalled(watched, c)


def test_a_board_without_a_watch_has_no_stalled_card(watched):
    watched.define("libre", WATCHED.replace('[watch]\nmaster = "gardien"\nstalled = "1m"\n', ""))
    c = new(watched, "libre")
    end_run(watched)
    tick(watched, 60)
    assert watched.cards.get(c).activity.word == "idle" and not stalled(watched, c, "libre")


def test_a_relieved_orchestrator_dates_its_stop_from_its_new_session_s_last_run(watched):
    """ADR 0042, D5: the assignment changes session at its threshold; the card dates its stop from the session now current."""
    c = new(watched)
    first = watched.cards.get(c).orchestrator
    assert first is not None
    run = watched.sessions.get("card-1").runs[-1].id
    watched.agent.usage(run, used=150_000, window=200_000)  # 75 %: past the instance's 70
    end_run(watched)
    watched.cards.relaunch(c)  # the same assignment, a new session
    d = watched.cards.get(c)
    assert d.activity.word == "running" and d.orchestrator is not None
    second = d.orchestrator.id
    assert second != first.id
    end_run(watched, name=d.orchestrator.name)
    d = watched.cards.get(c)
    assert d.orchestrator is not None and d.orchestrator.id == second and d.orchestrator.ended_at
    assert (d.activity.word, d.activity.since) == ("idle", d.orchestrator.ended_at)
    assert not stalled(watched, c)
    tick(watched, 1)
    assert stalled(watched, c)


def test_the_kinds_that_explain_a_stop_are_those_of_the_cards_own_type(watched):
    """A line of a kind another type declares says nothing of this card (`CycleRules.kinds`, read by the card's facts)."""
    watched.define("deux", WATCHED + '\n[[types]]\nid = "plain"\norchestrator = "card-orchestrator"\n')
    cards = watched.boards.cycles("deux").cards
    assert (cards.kinds(Facts(type="idea")), cards.kinds(Facts(type="plain"))) == (("note",), ())


# ---- what explains a stop without a word: a run, a delegation, a message waiting for a place, a job (ADR 0046, D2)


def delegate(w, c, name="relecture"):
    """The card's orchestrator delegates to a session of its assignment: owned by the assignment, in no session's tree."""
    key = w.assignments.owned(f"card:{c}").assignments[0].key
    w.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role="reviewer", owner=key)))


def submit(w, owner):
    """A job of `owner` (a session's id) that waits or runs (the fake executor keeps it)."""
    w.executor.stay = True
    return w.queue.submit(["sleep", "9"], "/w", Caller("session", owner))


def at_rest_for_a_minute(w, c, **kw):
    end_run(w, **kw)
    tick(w, 1)
    return c


def test_a_failed_orchestrator_whose_delegation_runs_is_not_stalled(watched):
    c = new(watched)
    end_run(watched, rc=1, error=True)
    delegate(watched, c)
    tick(watched, 1)
    assert stalled(watched, c) is False
    watched.agent.finish(watched.sessions.get("relecture").runs[-1].id)
    watched.sessions.sweep()
    tick(watched, 1)
    assert watched.cards.get(c).activity.word == "failed" and stalled(watched, c)  # the delegation ended: nothing explains it


def test_a_lost_orchestrator_whose_delegation_waits_for_a_place_is_not_stalled(watched):
    c = new(watched)
    watched.agent.vanish(watched.sessions.get("card-1").runs[-1].id)
    watched.sessions.sweep()
    for name in "abcd":  # the capacity is full
        watched.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    delegate(watched, c)
    tick(watched, 1)
    assert stalled(watched, c) is False


def test_a_done_orchestrator_with_a_message_waiting_for_a_place_is_queued_not_stalled(watched):
    c = new(watched)
    end_run(watched)
    for name in "abcd":  # the capacity is full
        watched.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    assert watched.cards.relaunch(c).outcome == "held"
    tick(watched, 1)
    assert watched.cards.get(c).activity.word == "queued" and stalled(watched, c) is False


def test_a_detached_job_of_one_of_the_card_s_sessions_keeps_it_from_being_stalled(watched):
    c = new(watched)
    submit(watched, "id-0001")  # the orchestrator's: it ends its run, the job goes on
    at_rest_for_a_minute(watched, c)
    assert watched.cards.get(c).activity.word == "running" and stalled(watched, c) is False  # a live job is a wait: running (card 50)


def test_a_job_of_a_delegation_keeps_it_from_being_stalled_too(watched):
    c = new(watched)
    end_run(watched)
    delegate(watched, c)
    watched.agent.finish(watched.sessions.get("relecture").runs[-1].id)
    watched.sessions.sweep()
    submit(watched, watched.sessions.get("relecture").session.id)
    tick(watched, 1)
    assert watched.cards.get(c).activity.word == "running" and stalled(watched, c) is False  # a live job is a wait: running (card 50)


def test_a_test_run_waiting_in_line_counts_as_well(watched):
    c = new(watched)
    watched.queue.set_ceilings(SetQueueCeilings(cap=1), DIRECTOR)  # one place: the first job takes it, the next one waits
    submit(watched, "director")
    job = submit(watched, "id-0001")
    assert job.state == "queued"
    at_rest_for_a_minute(watched, c)
    assert stalled(watched, c) is False


def test_a_job_that_ended_no_longer_counts_and_the_card_is_stalled_again(watched):
    c = new(watched)
    job = submit(watched, "id-0001")
    at_rest_for_a_minute(watched, c)
    assert stalled(watched, c) is False
    watched.executor.finish(job.id, 0)
    watched.queue.sweep()
    assert stalled(watched, c)


def test_another_card_s_job_explains_nothing(watched):
    c, other = new(watched), new(watched)
    submit(watched, "id-0002")  # the second card's orchestrator
    end_run(watched, name="card-1")
    tick(watched, 1)
    assert stalled(watched, c) and stalled(watched, other) is False
