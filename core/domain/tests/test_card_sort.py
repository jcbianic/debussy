"""A state's sort (card 84): the order of the cards a board's page shows at one of its states, ruled by its file's `sort`.
Through the interface, on an in-memory ledger shared with `Boards`."""

import random

from debussy.card import Change, NewCard
from debussy.cycle import ActivityWord, Sort

SORT = """
[board]
name = "Sort"

[[types]]
id = "idea"
label = "Idée"

[[states]]
id = "todo"

[[states]]
id = "doing"

[[states]]
id = "done"
end = "success"
"""


def new(w, board="sort"):
    return w.cards.create(NewCard(title="Une carte", board=board)).id


def numbers(w, state, board="sort"):
    """The numbers of the cards a board's page shows at `state`, in the order it shows them."""
    on = w.cards.reads.on_board(board)
    return [p.card.id for col in on.columns for s in col.states if s.state == state for p in s.cards]


def test_a_state_that_declares_no_sort_keeps_its_cards_newest_first(world):
    world.define("sort", SORT)
    cards = [new(world) for _ in range(5)]
    for c in (cards[3], cards[1]):
        world.cards.set(str(c), Change.to_state("doing"))
    assert numbers(world, "todo") == [cards[4], cards[2], cards[0]]
    assert numbers(world, "doing") == [cards[3], cards[1]]


# ---- the rule, pure

T1, T2, T3 = "2026-11-20T10:00:00Z", "2026-11-20T11:00:00Z", "2026-11-20T12:00:00Z"
ALL: tuple[ActivityWord, ...] = ("asks", "awaits", "running", "idle")


def ordered(sort, cards):
    """The numbers of `cards` (number, entered, word) in the order `sort` gives them."""
    return [n for n, e, w in sorted(cards, key=lambda c: sort.key(*c))]


def test_a_sort_that_says_nothing_ranks_by_number_whatever_the_entry_and_the_word():
    cards = [(1, T3, "idle"), (3, "", "asks"), (2, T1, "running")]
    assert ordered(Sort(), cards) == [3, 2, 1]


def test_by_entered_puts_the_last_entry_first_whatever_the_number():
    cards = [(5, T1, "idle"), (1, T3, "idle"), (3, T2, "idle")]
    assert ordered(Sort(by="entered"), cards) == [1, 3, 5]


def test_by_entered_breaks_a_tie_by_number_and_ends_with_the_cards_that_have_no_date():
    cards = [(1, "", "idle"), (2, T2, "idle"), (4, T2, "idle"), (3, "", "idle"), (5, T1, "idle")]
    assert ordered(Sort(by="entered"), cards) == [4, 2, 5, 3, 1]


def test_the_words_named_come_first_in_that_order_and_the_others_after_in_one_group():
    cards = [
        (7, "", "queued"),
        (6, "", "idle"),
        (5, "", "running"),
        (4, "", "failed"),
        (3, "", "awaits"),
        (2, "", "asks"),
        (1, "", "manual"),
    ]
    assert ordered(Sort(activity=ALL), cards) == [2, 3, 5, 6, 7, 4, 1]


def test_within_a_group_the_date_breaks_the_tie_when_the_sort_is_by_entered():
    cards = [(1, T1, "asks"), (2, T3, "asks"), (3, T2, "idle"), (4, T1, "idle"), (5, T3, "queued")]
    assert ordered(Sort(activity=ALL, by="entered"), cards) == [2, 1, 3, 4, 5]


def test_the_order_does_not_depend_on_the_order_the_cards_come_in():
    cards = [(n, [T1, T2, T3, ""][n % 4], ["asks", "idle", "queued", "running"][n % 3]) for n in range(1, 25)]
    sort = Sort(activity=("running", "asks"), by="entered")
    want = ordered(sort, cards)
    for seed in range(5):
        shuffled = random.Random(seed).sample(cards, len(cards))
        assert ordered(sort, shuffled) == want


# ---- the board's page


WORK = """
[board]
name = "Work"

[[types]]
id = "idea"
handler = "card-handler"
label = "Idée"

[[states]]
id = "doing"
{doing}

[[states]]
id = "done"
end = "success"
{done}
"""


def work(w, doing="", done=""):
    w.define("work", WORK.format(doing=doing, done=done))


def tick(w, minutes):
    """The world's clock moves on: one second a reading."""
    for _ in range(minutes * 60):
        w.clock()


def test_a_state_sorted_by_entered_shows_the_last_entry_first_whatever_the_number(world):
    work(world)
    c1, c2 = new(world, "work"), new(world, "work")
    world.cards.set(str(c2), Change.to_state("done"))
    tick(world, 1)
    world.cards.set(str(c1), Change.to_state("done"))
    assert numbers(world, "done", "work") == [c2, c1]
    work(world, done='sort = { by = "entered" }')
    assert numbers(world, "done", "work") == [c1, c2]


def test_a_state_sorted_by_activity_groups_its_cards_by_what_they_do(world):
    work(world)
    c1, c2 = new(world, "work"), new(world, "work")
    world.agent.finish(world.sessions.get("card-1").runs[-1].id)
    world.sessions.sweep()
    on = world.cards.reads.on_board("work")
    words = {p.card.id: p.activity.word for col in on.columns for s in col.states for p in s.cards}
    assert words == {c1: "idle", c2: "running"}
    assert numbers(world, "doing", "work") == [c2, c1]
    work(world, doing='sort = { activity = ["idle"] }')
    assert numbers(world, "doing", "work") == [c1, c2]


def test_the_sort_changes_with_the_file_and_without_a_restart(world):
    work(world, done='sort = { by = "entered" }')
    c1, c2 = new(world, "work"), new(world, "work")
    world.cards.set(str(c2), Change.to_state("done"))
    tick(world, 1)
    world.cards.set(str(c1), Change.to_state("done"))
    assert numbers(world, "done", "work") == [c1, c2]
    work(world)  # the file rewritten with no sort: the order as before
    assert numbers(world, "done", "work") == [c2, c1]


def test_a_sorted_column_does_not_move_while_nothing_changes(world):
    work(world, doing='sort = { activity = ["running", "idle"], by = "entered" }', done='sort = { by = "entered" }')
    cards = [new(world, "work") for _ in range(4)]
    for c in cards[:2]:
        world.cards.set(str(c), Change.to_state("done"))
    before = [numbers(world, s, "work") for s in ("doing", "done")]
    tick(world, 60)
    assert [numbers(world, s, "work") for s in ("doing", "done")] == before
