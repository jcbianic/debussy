"""The end states of a board's page (card 158): the cards in progress are all read, each end state gives the first `ENDED_SHOWN` of its
order and its total (not archived, under the same search and agent). Through the interface, on an in-memory ledger."""

from debussy.card import Cards, Change, NewCard

SHOWN = Cards.ENDED_SHOWN

BOARD = """
[board]
name = "Fins"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "doing"

[[states]]
id = "done"
end = "success"
{sort}
"""


def define(w, sort='sort = { by = "entered" }'):
    w.define("fins", BOARD.format(sort=sort))


def new(w, title="Une carte"):
    return w.cards.create(NewCard(title=title, board="fins")).id


def tick(w, seconds=1):
    for _ in range(seconds):
        w.clock()


def at(on, state):
    return next(s for c in on.columns for s in c.states if s.state == state)


def ended(w, count):
    """`count` cards, entered into `done` in a shuffled order; returns them in the order they entered."""
    made = [new(w) for _ in range(count)]
    order = sorted(made, key=lambda n: (n * 5) % count if count % 5 else n * 3 % count)
    for c in order:
        w.cards.set(str(c), Change.to_state("done"))
        tick(w)
    return order


def test_an_end_state_gives_its_first_ten_in_its_order_and_its_total(world):
    define(world)
    order = ended(world, 13)
    done = at(world.cards.reads.on_board("fins"), "done")
    assert done.end == "success" and done.total == 13
    assert [p.card.id for p in done.cards] == list(reversed(order))[:SHOWN]
    assert sum(c.count for c in world.cards.reads.on_board("fins").columns) == 13


def test_a_card_without_entry_date_comes_last_and_no_sort_gives_the_highest_numbers(world):
    define(world)
    order = ended(world, 11)
    world.ledger.db.execute("UPDATE cards SET state_at='' WHERE id=?", (order[-1],))
    done = at(world.cards.reads.on_board("fins"), "done")
    assert [p.card.id for p in done.cards] == [*reversed(order[:-1])][:SHOWN] and order[-1] not in [p.card.id for p in done.cards]
    define(world, sort="")
    done = at(world.cards.reads.on_board("fins"), "done")
    assert [p.card.id for p in done.cards] == sorted(order, reverse=True)[:SHOWN]


def test_a_card_that_enters_is_first_the_eleventh_leaves_and_the_total_grows(world):
    define(world)
    order = ended(world, 11)
    before = at(world.cards.reads.on_board("fins"), "done")
    assert before.total == 11 and order[0] not in [p.card.id for p in before.cards]
    late = new(world)
    world.cards.set(str(late), Change.to_state("done"))
    after = at(world.cards.reads.on_board("fins"), "done")
    assert after.total == 12 and next(p.card.id for p in after.cards) == late
    assert order[1] not in [p.card.id for p in after.cards]


def test_the_cards_in_progress_are_all_read_however_many_ended_cards_are_newer(world):
    define(world)
    world.paused = True
    old = [new(world) for _ in range(3)]
    ended(world, 13)
    doing = at(world.cards.reads.on_board("fins"), "doing")
    assert {p.card.id for p in doing.cards} == set(old) and doing.total == 3 and doing.end == ""
    assert {x.card for x in world.cards.reads.waiting("fins").cards} == set(old)


def test_a_card_archived_is_neither_counted_nor_shown(world):
    define(world)
    order = ended(world, 12)
    world.cards.set(str(order[-1]), Change.archived())
    done = at(world.cards.reads.on_board("fins"), "done")
    assert done.total == 11 and order[-1] not in [p.card.id for p in done.cards]
    assert [p.card.id for p in done.cards] == list(reversed(order[:-1]))[:SHOWN]


def test_the_search_and_the_agent_narrow_the_total_and_the_cards_shown(world):
    define(world)
    made = [new(world, f"Alpha {i}" if i % 2 else f"Beta {i}") for i in range(13)]
    for c in made:
        world.cards.set(str(c), Change.to_state("done"))
        tick(world)
    live = new(world, "Alpha vivante")
    done = at(world.cards.reads.on_board("fins", query="Alpha"), "done")
    assert done.total == 6 and len(done.cards) == 6
    done = at(world.cards.reads.on_board("fins", query="Beta"), "done")
    assert done.total == 7
    done = at(world.cards.reads.on_board("fins", agent="card-handler"), "done")  # an agent serves no card at an end
    assert done.total == 0 and done.cards == []
    on = world.cards.reads.on_board("fins", agent="card-handler")
    assert [p.card.id for p in at(on, "doing").cards] == [live]
    cut = at(world.cards.reads.on_board("fins", query="a"), "done")
    assert len(cut.cards) == SHOWN and cut.total == 13


def test_the_cards_a_caller_names_are_not_cut_and_their_activity_is_read(world):
    define(world)
    order = ended(world, 13)
    on = world.cards.reads.on_board("fins", only=order)
    done = at(on, "done")
    assert len(done.cards) == 13 and done.total == 13 and on.total == 13
    listed = world.cards.list(board="fins", state="done", limit=50, activity=True)
    assert len(listed.cards) == 13 and set(listed.activity) == set(order)


def test_the_list_of_an_end_state_follows_its_order_and_says_where_it_is(world):
    define(world)
    order = ended(world, 13)
    column = [p.card.id for p in at(world.cards.reads.on_board("fins"), "done").cards]
    page = world.cards.list(board="fins", state="done", limit=50, activity=True)
    assert [c.id for c in page.cards][:SHOWN] == column
    assert [c.id for c in page.cards] == list(reversed(order))
    assert page.total == 13 and set(page.activity) == set(order)
    assert page.board_name == "Fins" and page.state_label == "done"


def test_the_list_of_an_end_state_has_the_total_of_its_column_under_the_same_search_and_agent(world):
    define(world)
    for title in ("alpha", "beta", "alpha deux"):
        world.cards.set(str(world.cards.create(NewCard(title=title, board="fins")).id), Change.to_state("done"))
    done = at(world.cards.reads.on_board("fins", query="alpha"), "done")
    assert done.total == 2
    assert world.cards.list(board="fins", state="done", query="alpha").total == done.total
    assert world.cards.list(board="fins", state="doing").board_name == "Fins"
    assert world.cards.list(state="done").board_name == ""
