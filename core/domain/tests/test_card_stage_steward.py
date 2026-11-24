"""A state's stage steward (ADR 0040): the agent a board's state names by its role, owned by the board, told each card that enters the
state. A message, never a barrier; one the pause refused is told by the engine's pass, once. Through the interface, on an in-memory ledger."""

import pytest

from debussy.card import NewCard
from debussy.kernel.errors import DomainError

TEMPO = """
[board]
name = "Tempo"

[[types]]
id = "work"
label = "Travail"

[[states]]
id = "build"

[[states]]
id = "staging"
steward = "promoter"

[[states]]
id = "prod"
end = "success"

"""


@pytest.fixture
def tempo(world):
    world.define("tempo", TEMPO)
    return world


def new(w):
    return w.cards.create(NewCard(title="Une carte", board="tempo")).id


def promoter(w):
    return [a for a in w.assignments.list(owner="board:tempo").assignments if a.role == "promoter"]


def said(w):
    return [m.body for m in w.sessions.get(promoter(w)[0].current.id).messages]


def test_a_card_entering_the_state_births_its_steward_and_tells_it_the_card(tempo):
    c = new(tempo)
    assert promoter(tempo) == []  # the state is not entered yet
    tempo.cards.set_state(str(c), "staging")
    (a,) = promoter(tempo)
    assert (a.name, a.owner) == ("stage-tempo-staging", "board:tempo")
    assert f"carte {c}" in said(tempo)[-1] and "build" in said(tempo)[-1]


def test_the_next_card_wakes_the_same_steward_and_names_the_cards_already_there(tempo):
    a, b = new(tempo), new(tempo)
    tempo.cards.set_state(str(a), "staging")
    tempo.cards.set_state(str(b), "staging")
    assert len(promoter(tempo)) == 1
    assert f"carte {b}" in said(tempo)[-1] and f"{a}" in said(tempo)[-1]


def test_a_post_of_two_draws_the_steward_once_born_and_the_next_cards_wake_it_whatever_is_drawn(tempo):
    two = TEMPO.replace('steward = "promoter"', "steward = { promoter = 1, releaser = 1 }") + ""
    tempo.define("tempo", two)
    a, b = new(tempo), new(tempo)
    tempo.chance = lambda ids, weights: "releaser"
    tempo.cards.set_state(str(a), "staging")
    tempo.chance = lambda ids, weights: "promoter"
    tempo.cards.set_state(str(b), "staging")  # promoter is drawn, the releaser already holds the relief: it is told
    (steward,) = tempo.assignments.list(owner="board:tempo").assignments
    assert (steward.name, steward.role) == ("stage-tempo-staging", "releaser")
    assert f"carte {b}" in tempo.sessions.get(steward.current.id).messages[-1].body


def test_a_state_without_a_steward_tells_no_one(tempo):
    c = new(tempo)
    tempo.cards.set_state(str(c), "prod")
    assert promoter(tempo) == []


def test_the_pass_tells_once_a_card_the_pause_refused(tempo):
    c = new(tempo)
    tempo.paused = True
    tempo.cards.set_state(str(c), "staging")  # nothing is refused to the card
    assert tempo.cards.get(str(c)).card.state == "staging" and not any(a.current for a in promoter(tempo))
    tempo.cards.sweep()
    assert not any(a.current for a in promoter(tempo))  # still paused: nothing told
    tempo.paused = False
    tempo.cards.sweep()
    n = len(said(tempo))
    assert f"carte {c}" in said(tempo)[-1]
    tempo.cards.sweep()
    assert len(said(tempo)) == n  # told once


def test_a_card_that_comes_back_to_the_state_is_told_again(tempo):
    c = new(tempo)
    tempo.cards.set_state(str(c), "staging")
    tempo.cards.set_state(str(c), "build")
    n = len(said(tempo))
    tempo.cards.set_state(str(c), "staging")
    assert len(said(tempo)) == n + 1


def test_a_board_whose_state_names_an_undeclared_role_does_not_read(world):
    with pytest.raises(DomainError) as e:
        world.boards.check(TEMPO.replace('steward = "promoter"', 'steward = "inconnu"'))
    assert "states[1].steward" in e.value.why


ARCHIVIST = TEMPO.replace('steward = "promoter"', 'steward = "promoter"\nsteward_after = "7d"')
DAY = "2026-11-{:02d}T10:00:00Z"


@pytest.fixture
def slow(world):
    world.define("tempo", ARCHIVIST)
    return world


def test_a_steward_with_a_delay_is_told_a_card_only_once_it_has_stayed_that_long(slow):
    c = new(slow)
    slow.at = DAY.format(1)
    slow.cards.set_state(str(c), "staging")
    assert promoter(slow) == []  # entering tells nothing
    slow.at = DAY.format(7)
    slow.cards.sweep()
    assert promoter(slow) == []  # six days: not yet
    slow.at = DAY.format(8)
    slow.cards.sweep()
    assert f"carte {c}" in said(slow)[-1] and "depuis" in said(slow)[-1]
    n = len(said(slow))
    slow.cards.sweep()
    assert len(said(slow)) == n  # once per entry


def test_a_card_that_leaves_and_comes_back_starts_its_delay_again(slow):
    c = new(slow)
    slow.at = DAY.format(1)
    slow.cards.set_state(str(c), "staging")
    slow.at = DAY.format(6)
    slow.cards.set_state(str(c), "build")
    slow.cards.set_state(str(c), "staging")
    slow.at = DAY.format(9)  # eight days after the first entry, three after the second
    slow.cards.sweep()
    assert promoter(slow) == []


def test_a_delay_without_a_steward_or_out_of_range_does_not_read(world):
    for text, why in (
        (TEMPO.replace('steward = "promoter"', 'steward_after = "7d"'), "states[1].steward_after"),
        (ARCHIVIST.replace('"7d"', '"8d"'), "states[1].steward_after"),
        (ARCHIVIST.replace('"7d"', "7"), "states[1].steward_after"),
    ):
        with pytest.raises(DomainError) as e:
            world.boards.check(text)
        assert why in e.value.why


def test_a_stage_steward_past_its_threshold_is_relieved_by_the_pass_and_the_next_card_goes_to_its_relief(tempo):
    a, b = new(tempo), new(tempo)
    tempo.cards.set_state(str(a), "staging")
    (first,) = promoter(tempo)
    run = tempo.sessions.get(first.current.id).runs[-1].id
    tempo.agent.usage(run, used=150_000, window=200_000)  # 75 %: past the instance's 70
    tempo.agent.finish(run, result="La PR de promotion est ouverte.")
    tempo.sessions.sweep()
    tempo.cards.set_state(str(b), "staging")  # told while it is full: held for its relief
    assert len(tempo.agent.launches) == 1  # the first stage steward's run, nothing more: the second card waits for its relief
    tempo.debussy.sweep()

    found = tempo.assignments.list(owner="board:tempo", archived=None).assignments
    assert [(x.name, x.archived) for x in found if x.role == "promoter"] == [("stage-tempo-staging", False), ("stage-tempo-staging", True)]
    prompt = tempo.agent.launches[-1][0].prompt
    assert "La PR de promotion est ouverte." in prompt and f"carte {b}" in prompt
    lines = [x.text for x in tempo.journal.page("board:tempo").lines if x.kind == "handover"]
    assert lines == ["stage-tempo-staging : La PR de promotion est ouverte."]


def test_a_stage_steward_keeps_its_thread_and_its_relief_is_found_by_it_whatever_its_assignment_is_called(tempo):
    a, b = new(tempo), new(tempo)
    tempo.cards.set_state(str(a), "staging")
    (first,) = promoter(tempo)
    assert first.thread == "stage:staging"
    run = tempo.sessions.get(first.current.id).runs[-1].id
    tempo.agent.usage(run, used=150_000, window=200_000)
    tempo.agent.finish(run, result="Fait.")
    tempo.sessions.sweep()
    tempo.cards.set_state(str(b), "staging")  # held for its relief
    tempo.ledger.db.execute("UPDATE assignments SET name = 'renamed' WHERE role = 'promoter'")
    tempo.debussy.sweep()
    found = tempo.assignments.list(owner="board:tempo", archived=None).assignments
    assert [(x.name, x.thread, x.archived) for x in found if x.role == "promoter"] == [
        ("renamed", "stage:staging", False),
        ("renamed", "stage:staging", True),
    ]


# ---- a card the stage steward has in hand (card 82): `handed`, neither idle nor stalled

HANDED = """
[board]
name = "Flux"

[[types]]
id = "idea"
handler = "card-handler"

[watch]
steward = "gardien"
stalled = "1m"

[[states]]
id = "build"

[[states]]
id = "landing"
steward = "lander"

[[states]]
id = "done"
end = "success"
"""


def hand(w, text=HANDED):
    """A card of the board `flux` whose handler has ended its run and rests, in `build`."""
    w.define("flux", text)
    c = str(w.cards.create(NewCard(title="Une carte", board="flux")).id)
    w.agent.finish(w.sessions.get(f"card-{c}").runs[-1].id)
    w.sessions.sweep()
    return c


def seen(w, c):
    """The card's activity from its page and from its board's, which say the same."""
    on = w.cards.on_board("flux")
    page = next(p for col in on.columns for s in col.states for p in s.cards if str(p.card.id) == c)
    assert page.activity == w.cards.get(c).activity
    return page.activity


def minutes(w, n):
    for _ in range(n * 60):
        w.clock()


def test_a_card_told_to_its_stage_steward_is_handed_and_says_who_has_it(world):
    c = hand(world)
    assert seen(world, c).word == "idle"
    world.cards.set_state(c, "landing")
    a = seen(world, c)
    assert (a.word, a.kept_by, a.waits_for) == ("handed", "stage-flux-landing", "stage")
    assert "landing" in a.waits_on


def test_a_handed_card_is_not_stalled_nor_unsaid_and_wakes_no_task_steward(world):
    c = hand(world)
    world.cards.set_state(c, "landing")
    minutes(world, 5)
    assert not seen(world, c).stalled
    guard = next(m for m in world.cards.stewards("flux").stewards if m.id == "watch")  # the guard's cards not told yet: none
    assert [x.card for x in guard.cards if not x.told] == []
    world.cards.sweep()
    assert not [x for x in world.assignments.list(owner="board:flux").assignments if x.name.startswith("task-")]


def test_a_card_is_idle_until_the_stage_steward_is_told(world):
    c = hand(world, HANDED.replace('steward = "lander"', 'steward = "lander"\nsteward_after = "7d"'))
    world.cards.set_state(c, "landing")
    a = seen(world, c)
    assert (a.word, a.kept_by) == ("idle", "")  # the delay has not passed: nothing was said


def test_a_stage_steward_switched_off_after_it_was_told_no_longer_has_the_card(world):
    c = hand(world)
    world.cards.set_state(c, "landing")
    world.cards.switch_steward("flux", "stage:landing", False)
    a = seen(world, c)
    assert (a.word, a.kept_by) == ("idle", "")


def test_a_card_that_changes_state_is_not_handed_until_the_new_steward_is_told(world):
    c = hand(world, HANDED.replace('id = "done"', 'id = "review"\nsteward = "reviewer"\nsteward_after = "7d"\n\n[[states]]\nid = "done"'))
    world.cards.set_state(c, "landing")
    assert seen(world, c).word == "handed"
    world.cards.set_state(c, "review")
    assert seen(world, c).word == "idle"


def test_a_card_put_aside_that_enters_a_stewarded_state_summons_no_one_until_it_resumes(tempo):
    c = new(tempo)
    tempo.cards.pause(str(c))
    tempo.cards.set_state(str(c), "staging")  # a run under way may move it
    tempo.cards.sweep()
    assert not any(a.current for a in promoter(tempo))
    tempo.cards.resume(str(c))
    tempo.cards.sweep()
    assert f"carte {c}" in said(tempo)[-1]
