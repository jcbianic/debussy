"""The drain of a column (card 175, ADR 0078 D11): `Cards.stays(...).drains`, for each column that declares `drain = true`, its stock (the
cards not archived standing in it), its exits over the 30 days before the read and the time it would take to empty it at that pace.
Through the interface, on an in-memory ledger, the clock held still. The read is made on 1 December 2026."""

import pytest

from debussy.card import NewCard, Split, SubCard

HEAD = """
[board]
name = "Vidage"

[[types]]
id = "plain"
label = "Simple"

[[states]]
id = "framing"

[[states]]
id = "build"

[[states]]
id = "validation"

[[states]]
id = "landing"

[[states]]
id = "done"
end = "success"

[[states]]
id = "dropped"
end = "failure"
"""

COLUMNS = """
[[columns]]
id = "framing"
states = ["framing"]

[[columns]]
id = "build"
states = ["build"]
drain = true

[[columns]]
id = "ship"
states = ["validation", "landing"]

[[columns]]
id = "ends"
states = ["done", "dropped"]
"""

NOW = "2026-12-01T00:00:00Z"
DAY = 86400


def at(day: int, hour: int = 0, month: int = 11) -> str:
    return f"2026-{month:02d}-{day:02d}T{hour:02d}:00:00Z"


def born(w, when) -> int:
    w.at = when
    n: int = w.cards.create(NewCard(title="Une carte", board="d")).id
    return n


def move(w, n, to, when):
    w.at = when
    w.cards.set_state(str(n), to)


def drains(w, now=NOW):
    w.at = now
    return {d.column: d for d in w.cards.stays("d").drains}


def in_build(w, entered, left=None, to="validation"):
    """A card that enters build when `entered`, and leaves it for `to` when `left` (None: still there)."""
    n = born(w, entered)
    move(w, n, "build", entered)
    if left:
        move(w, n, to, left)
    return n


@pytest.fixture
def w(world):
    world.define("d", HEAD + COLUMNS)
    return world


def test_a_board_with_no_drain_has_no_drains_and_no_column_marked(world):
    world.define("d", HEAD)
    world.at = NOW
    assert world.cards.stays("d").drains == []
    assert not any(c.drain for c in world.cards.on_board("d").columns)


def test_only_the_columns_that_declare_it_are_drains(w):
    w.at = NOW
    assert list(drains(w)) == ["build"]
    assert [(c.id, c.drain) for c in w.cards.on_board("d").columns] == [
        ("framing", False),
        ("build", True),
        ("ship", False),
        ("ends", False),
    ]


def test_a_move_inside_a_column_is_not_an_exit_and_a_move_out_is(w):
    cols = HEAD + COLUMNS.replace("drain = true", "").replace('id = "ship"', 'id = "ship"\ndrain = true')
    w.define("d", cols)
    for i in range(5):
        n = born(w, at(2, i))
        move(w, n, "validation", at(3, i))
        move(w, n, "landing", at(4, i))  # inside the column: no exit
        move(w, n, "build", at(5, i))  # out of it: an exit
        move(w, n, "validation", at(6, i))
    got = drains(w)["ship"]
    assert got.exits == 5  # one each; the last phase (validation, still open) is none
    assert got.cards == 5


def test_the_last_phase_of_a_card_is_never_an_exit_open_or_archived(w):
    n = in_build(w, at(3))
    m = in_build(w, at(3, 1), at(4), to="done")
    w.at = at(5)
    w.cards.archive(str(m), reason="fini")
    got = drains(w)["build"]
    assert got.exits == 1  # m left build for done: that is an exit; n, still in build, none
    assert got.cards == 1
    w.at = at(6)
    w.cards.archive(str(n), reason="fini")
    assert drains(w)["build"].exits == 1


def test_an_exit_at_exactly_30_days_counts_and_a_second_before_does_not(w):
    n = in_build(w, at(1, month=10), at(1))  # leaves at 1 Nov 00:00, i.e. now - 30 d
    m = in_build(w, at(1, month=10), "2026-10-31T23:59:59Z")
    assert drains(w)["build"].exits == 1
    assert n != m


def test_under_5_exits_the_estimate_is_none_and_at_5_it_is_stock_times_30_days_over_exits(w):
    for i in range(3):
        in_build(w, at(2, i))
    for i in range(4):
        in_build(w, at(2, i), at(10, i))
    got = drains(w)["build"]
    assert (got.cards, got.exits, got.seconds) == (3, 4, None)
    in_build(w, at(2, 5), at(10, 5))
    got = drains(w)["build"]
    assert (got.cards, got.exits, got.seconds) == (3, 5, 3 * 30 * DAY // 5)  # 18 days


def test_an_empty_column_is_zero_even_under_5_exits_and_nothing_to_count_otherwise_none(w):
    in_build(w, at(2), at(10))
    in_build(w, at(2, 1), at(10, 1))
    got = drains(w)["build"]
    assert (got.cards, got.exits, got.seconds) == (0, 2, 0)


def test_the_stock_counts_a_card_that_has_not_moved_for_90_days(w):
    in_build(w, "2026-09-01T00:00:00Z")  # stuck for 90 days: older than what the stays replay
    for i in range(5):
        in_build(w, at(2, i), at(10, i))
    got = drains(w)["build"]
    assert (got.cards, got.exits) == (1, 5)
    assert got.seconds == 30 * DAY // 5


def test_a_parent_card_counts_neither_in_the_stock_nor_in_the_exits_and_its_sub_cards_do(w):
    mother = born(w, at(2))
    w.at = at(2, 1)
    subs = w.cards.split(str(mother), Split(cards=[SubCard(title="A"), SubCard(title="B")]))
    move(w, mother, "build", at(3))
    move(w, mother, "validation", at(4))  # the mother leaves build: not an exit
    move(w, mother, "build", at(5))  # and is back: not in the stock
    for s in subs:
        move(w, s.id, "build", at(3))
    move(w, subs[0].id, "validation", at(6))
    got = drains(w)["build"]
    assert (got.cards, got.exits) == (1, 1)


def test_the_drain_of_a_column_the_board_no_longer_has_breaks_nothing(w):
    assert drains(w)["build"].cards == 0
