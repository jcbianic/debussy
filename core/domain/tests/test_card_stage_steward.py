"""A state's stage steward (ADR 0040): the agent a board's state names by its role, owned by the board, told each card that enters the
state. A message, never a barrier; one the pause refused is told by the engine's pass, once. Through the interface, on an in-memory ledger."""

import pytest

from debussy.card import Change, NewCard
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
    assert promoter(tempo) == []
    tempo.cards.set(str(c), Change.to_state("staging"))
    (a,) = promoter(tempo)
    assert (a.name, a.owner) == ("stage-tempo-staging", "board:tempo")
    assert f"carte {c}" in said(tempo)[-1] and "build" in said(tempo)[-1]


def test_the_next_card_wakes_the_same_steward_and_names_the_cards_already_there(tempo):
    a, b = new(tempo), new(tempo)
    tempo.cards.set(str(a), Change.to_state("staging"))
    tempo.cards.set(str(b), Change.to_state("staging"))
    assert len(promoter(tempo)) == 1
    assert f"carte {b}" in said(tempo)[-1] and f"{a}" in said(tempo)[-1]


def test_a_state_without_a_steward_tells_no_one(tempo):
    c = new(tempo)
    tempo.cards.set(str(c), Change.to_state("prod"))
    assert promoter(tempo) == []


def test_the_pass_tells_once_a_card_the_pause_refused(tempo):
    c = new(tempo)
    tempo.paused = True
    tempo.cards.set(str(c), Change.to_state("staging"))
    assert tempo.cards.get(str(c)).card.state == "staging" and not any(a.current for a in promoter(tempo))
    tempo.sweep()
    assert not any(a.current for a in promoter(tempo))
    tempo.paused = False
    tempo.sweep()
    n = len(said(tempo))
    assert f"carte {c}" in said(tempo)[-1]
    tempo.sweep()
    assert len(said(tempo)) == n


def test_a_card_that_comes_back_to_the_state_is_told_again(tempo):
    c = new(tempo)
    tempo.cards.set(str(c), Change.to_state("staging"))
    tempo.cards.set(str(c), Change.to_state("build"))
    n = len(said(tempo))
    tempo.cards.set(str(c), Change.to_state("staging"))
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
    slow.cards.set(str(c), Change.to_state("staging"))
    assert promoter(slow) == []
    slow.at = DAY.format(7)
    slow.sweep()
    assert promoter(slow) == []
    slow.at = DAY.format(8)
    slow.sweep()
    assert f"carte {c}" in said(slow)[-1] and "depuis" in said(slow)[-1]
    n = len(said(slow))
    slow.sweep()
    assert len(said(slow)) == n


def test_a_card_that_leaves_and_comes_back_starts_its_delay_again(slow):
    c = new(slow)
    slow.at = DAY.format(1)
    slow.cards.set(str(c), Change.to_state("staging"))
    slow.at = DAY.format(6)
    slow.cards.set(str(c), Change.to_state("build"))
    slow.cards.set(str(c), Change.to_state("staging"))
    slow.at = DAY.format(9)
    slow.sweep()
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
    tempo.cards.set(str(a), Change.to_state("staging"))
    (first,) = promoter(tempo)
    run = tempo.sessions.get(first.current.id).runs[-1].id
    tempo.agent.usage(run, used=150_000, window=200_000)
    tempo.agent.finish(run, result="La PR de promotion est ouverte.")
    tempo.sessions.sweep()
    tempo.cards.set(str(b), Change.to_state("staging"))
    assert len(tempo.agent.launches) == 1
    tempo.debussy.sweep()
    tempo.leave()

    found = tempo.assignments.list(owner="board:tempo", archived=None).assignments
    assert [(x.name, x.archived) for x in found if x.role == "promoter"] == [("stage-tempo-staging", False), ("stage-tempo-staging", True)]
    prompt = tempo.agent.launches[-1][0].prompt
    assert "La PR de promotion est ouverte." in prompt and f"carte {b}" in prompt
    lines = [x.text for x in tempo.journal.page("board:tempo").lines if x.kind == "handover"]
    assert lines == ["stage-tempo-staging, fin de son dernier run : La PR de promotion est ouverte."]


def test_a_stage_steward_keeps_its_thread_and_its_relief_is_found_by_it_whatever_its_assignment_is_called(tempo):
    a, b = new(tempo), new(tempo)
    tempo.cards.set(str(a), Change.to_state("staging"))
    (first,) = promoter(tempo)
    assert first.thread == "stage:staging"
    run = tempo.sessions.get(first.current.id).runs[-1].id
    tempo.agent.usage(run, used=150_000, window=200_000)
    tempo.agent.finish(run, result="Fait.")
    tempo.sessions.sweep()
    tempo.cards.set(str(b), Change.to_state("staging"))
    tempo.ledger.db.execute("UPDATE assignments SET name = 'renamed' WHERE role = 'promoter'")
    tempo.debussy.sweep()
    tempo.leave()
    found = tempo.assignments.list(owner="board:tempo", archived=None).assignments
    assert [(x.name, x.thread, x.archived) for x in found if x.role == "promoter"] == [
        ("renamed", "stage:staging", False),
        ("renamed", "stage:staging", True),
    ]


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
    on = w.cards.reads.on_board("flux")
    page = next(p for col in on.columns for s in col.states for p in s.cards if str(p.card.id) == c)
    assert page.activity == w.cards.get(c).activity
    return page.activity


def minutes(w, n):
    for _ in range(n * 60):
        w.clock()


def test_a_card_told_to_its_stage_steward_is_handed_and_says_who_has_it(world):
    c = hand(world)
    assert seen(world, c).word == "idle"
    world.cards.set(c, Change.to_state("landing"))
    a = seen(world, c)
    assert (a.word, a.kept_by, a.waits_for) == ("handed", "stage-flux-landing", "stage")
    assert "landing" in a.waits_text


def test_a_handed_card_is_not_stalled_nor_unsaid_and_wakes_no_task_steward(world):
    c = hand(world)
    world.cards.set(c, Change.to_state("landing"))
    minutes(world, 5)
    assert not seen(world, c).stalled
    guard = next(m for m in world.boards.stewards.on_board("flux").stewards if m.id == "watch")
    assert [x.card for x in guard.cards if not x.told] == []
    world.sweep()
    assert not [x for x in world.assignments.list(owner="board:flux").assignments if x.name.startswith("task-")]


def test_a_card_is_idle_until_the_stage_steward_is_told(world):
    c = hand(world, HANDED.replace('steward = "lander"', 'steward = "lander"\nsteward_after = "7d"'))
    world.cards.set(c, Change.to_state("landing"))
    a = seen(world, c)
    assert (a.word, a.kept_by) == ("idle", "")


def test_a_stage_steward_switched_off_after_it_was_told_no_longer_has_the_card(world):
    c = hand(world)
    world.cards.set(c, Change.to_state("landing"))
    world.boards.stewards.switch("flux", "stage:landing", False)
    a = seen(world, c)
    assert (a.word, a.kept_by) == ("idle", "")


def test_a_card_that_changes_state_is_not_handed_until_the_new_steward_is_told(world):
    c = hand(world, HANDED.replace('id = "done"', 'id = "review"\nsteward = "reviewer"\nsteward_after = "7d"\n\n[[states]]\nid = "done"'))
    world.cards.set(c, Change.to_state("landing"))
    assert seen(world, c).word == "handed"
    world.cards.set(c, Change.to_state("review"))
    assert seen(world, c).word == "idle"


def test_a_card_put_aside_that_enters_a_stewarded_state_summons_no_one_until_it_resumes(tempo):
    c = new(tempo)
    tempo.cards.set(str(c), Change.aside())
    tempo.cards.set(str(c), Change.to_state("staging"))
    tempo.sweep()
    assert not any(a.current for a in promoter(tempo))
    tempo.cards.set(str(c), Change.aside(on=False))
    tempo.sweep()
    assert f"carte {c}" in said(tempo)[-1]


@pytest.mark.proves("661:C1")
def test_at_the_threshold_the_stage_steward_is_asked_for_its_handover(tempo):
    a, b = new(tempo), new(tempo)
    tempo.cards.set(str(a), Change.to_state("staging"))
    (first,) = promoter(tempo)
    run = tempo.sessions.get(first.current.id).runs[-1].id
    tempo.agent.usage(run, used=150_000, window=200_000)
    tempo.agent.finish(run, result="Fait.")
    tempo.sessions.sweep()
    tempo.cards.set(str(b), Change.to_state("staging"))
    tempo.debussy.sweep()
    tempo.sessions.sweep()
    assert tempo.agent.launches[-1][0].prompt.startswith("Tu vas être relevé : ton contexte est plein. Ceci est ton dernier run.")
    tempo.leave("La 12 attend.")
    assert "dont le contexte s'est rempli. Voici la passation qu'il t'a écrite :\n\nLa 12 attend." in tempo.agent.launches[-1][0].prompt
    lines = [x.text for x in tempo.journal.page("board:tempo").lines if x.kind == "handover"]
    assert lines == ["stage-tempo-staging : La 12 attend."]
