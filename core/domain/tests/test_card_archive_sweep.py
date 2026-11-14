"""The archivist (ADR 0055): when the instance's `[archive]` names one, it holds the stage master's post at the final states of every
board that names no master of its own, and is told each card that stayed there `after`, once per entry, at most three a pass. Through
the interface, on an in-memory ledger."""

import pytest

from debussy.card import NewCard
from debussy.kernel.instance import Archive

BOARD = """
[board]
name = "{id}"

[[types]]
id = "work"
label = "Travail"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"

[[states]]
id = "closed"
end = "failure"

[[states]]
id = "promoted"
end = "success"
master = "promoter"

[agents.promoter]
function = "stage-master"
instructions = "Prépare la PR."
"""
DAY = "2026-11-{:02d}T10:00:00Z"


@pytest.fixture
def archiving(world):
    """Two boards, `alpha` and `beta`, and the instance's archivist `nadia`, a stage master it declares, `after` a week."""
    for id in ("alpha", "beta"):
        world.define(id, BOARD.format(id=id))
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    (agents / "nadia.toml").write_text('function = "stage-master"\ninstructions = "Tu archives."\n')
    world.archive = Archive(agent="nadia")
    world.at = DAY.format(1)
    return world


def finish(w, board="alpha", state="done"):
    n = w.cards.create(NewCard(title="Une carte", board=board)).id
    w.cards.set_state(str(n), state)
    return n


def said(w, board="alpha"):
    (a,) = [a for a in w.assignments.list(owner=f"board:{board}").assignments if a.role == "nadia" and a.current]
    return [m.body for m in w.sessions.get(a.current.id).messages]


def told(w, board="alpha"):
    return any(a.role == "nadia" and a.current for a in w.assignments.list(owner=f"board:{board}").assignments)


def test_without_an_archive_table_no_final_state_has_an_archivist(archiving):
    archiving.archive = None
    finish(archiving)
    archiving.at = DAY.format(30)
    archiving.cards.sweep()
    assert not told(archiving)


def test_a_card_stays_untold_until_it_has_stayed_the_delay_then_is_told_once(archiving):
    c = finish(archiving)
    archiving.at = DAY.format(7)
    archiving.cards.sweep()
    assert not told(archiving)  # six days
    archiving.at = DAY.format(8)
    archiving.cards.sweep()
    n = len(said(archiving))
    archiving.cards.sweep()
    assert len(said(archiving)) == n and f"carte {c}" in said(archiving)[-1]


def test_the_message_is_the_data_of_the_card_and_where_to_read_it_never_what_to_do(archiving):
    c = finish(archiving)
    archiving.at = DAY.format(9)
    archiving.cards.sweep()
    text = said(archiving)[-1]
    assert f"carte {c} « " in text and "est livrée" in text and "`done`" in text and f"`debussy card show --id {c}`" in text
    assert not any(w in text for w in ("card recap", "card archive", "card prune", "À toi")), (
        text
    )  # the archivist's own: its template (ADR 0055, D6)


def test_with_prune_the_message_says_the_instance_asks_for_it_without_it_not(archiving):
    finish(archiving)
    archiving.at = DAY.format(9)
    archiving.cards.sweep()
    assert "élagage" not in said(archiving)[-1]
    archiving.archive = Archive(agent="nadia", prune=True)
    c = finish(archiving, "beta")
    archiving.at = DAY.format(19)
    archiving.cards.sweep()
    text = said(archiving, "beta")[-1]
    assert f"carte {c}" in text and "L'instance demande l'élagage" in text and "card prune" not in text


def test_a_failure_is_told_as_a_delivery_is(archiving):
    finish(archiving, state="closed")
    archiving.at = DAY.format(9)
    archiving.cards.sweep()
    assert told(archiving)


def test_every_board_has_it_the_cards_of_another_board_too(archiving):
    finish(archiving, "alpha")
    finish(archiving, "beta")
    archiving.at = DAY.format(9)
    archiving.cards.sweep()
    assert told(archiving, "alpha") and told(archiving, "beta")


def test_a_card_in_progress_is_never_told(archiving):
    n = archiving.cards.create(NewCard(title="En cours", board="alpha")).id
    archiving.cards.set_state(str(n), "build")
    archiving.at = DAY.format(30)
    archiving.cards.sweep()
    assert not told(archiving)


def test_a_card_that_leaves_and_comes_back_starts_its_delay_again(archiving):
    c = finish(archiving)
    archiving.at = DAY.format(5)
    archiving.cards.set_state(str(c), "build")
    archiving.cards.set_state(str(c), "done")
    archiving.at = DAY.format(9)
    archiving.cards.sweep()
    assert not told(archiving)  # four days since it came back
    archiving.at = DAY.format(13)
    archiving.cards.sweep()
    assert told(archiving)


def test_a_state_that_names_its_own_master_keeps_it_and_the_archivist_is_not_told(archiving):
    finish(archiving, state="promoted")
    archiving.at = DAY.format(30)
    archiving.cards.sweep()
    assert not told(archiving)
    (promoter,) = [a for a in archiving.assignments.list(owner="board:alpha").assignments if a.role == "promoter"]
    assert promoter.current  # told on entry, by its own state's rule


def test_the_pause_holds_the_word_and_a_later_pass_gives_it(archiving):
    finish(archiving)
    archiving.at = DAY.format(9)
    archiving.paused = True
    archiving.cards.sweep()
    assert not told(archiving)
    archiving.paused = False
    archiving.cards.sweep()
    assert told(archiving)


def test_five_finished_cards_are_told_three_a_pass_the_oldest_first(archiving):
    ids = []
    for day in range(1, 6):
        archiving.at = DAY.format(day)
        ids.append(finish(archiving))
    archiving.at = DAY.format(20)
    archiving.cards.sweep()
    assert len(said(archiving)) == 3 and all(f"carte {i} " in " ".join(said(archiving)) for i in ids[:3])
    archiving.cards.sweep()
    assert len(said(archiving)) == 5
    archiving.cards.sweep()
    assert len(said(archiving)) == 5


def test_the_cap_is_a_pass_s_across_boards(archiving):
    for board in ("alpha", "beta"):
        for _ in range(2):
            finish(archiving, board)
    archiving.at = DAY.format(20)
    archiving.cards.sweep()
    assert len(said(archiving, "alpha")) + len(said(archiving, "beta")) == 3


def test_an_archived_card_is_never_told_again(archiving):
    c = finish(archiving)
    archiving.cards.archive(str(c))
    archiving.at = DAY.format(20)
    archiving.cards.sweep()
    assert not told(archiving)
