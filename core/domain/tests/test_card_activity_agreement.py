"""A card's activity is one reading, whoever asks (card 234): a card in line says the same rank on its page, on its board (whole or
filtered by a search or by an agent) and in a listing, and a filtered board's header counts the whole board. Through the interface,
on an in-memory ledger."""

import pytest

from conftest import sub_cards
from debussy.board import SetCapacity
from debussy.card import Ask, Change, NewCard
from debussy.kernel.errors import not_found

BOARD = """
[board]
name = "Accord"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types]]
id = "other"
label = "Autre"
handler = "other-handler"

[[states]]
id = "build"

[[states]]
id = "landing"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
"""


@pytest.fixture
def agree(world):
    world.define("agree", BOARD)
    return world


def new(w, title, type="work"):
    return w.cards.create(NewCard(title=title, board="agree", type=type)).id


def placed(on):
    return {p.card.id: p for col in on.columns for s in col.states for p in s.cards}


def said(activity):
    return activity.word, activity.turn


def test_a_queued_card_says_the_same_rank_on_its_page_and_on_its_board_searched(agree):
    agree.boards.pace.set_capacity("agree", SetCapacity(value=1))
    new(agree, "Alpha")
    new(agree, "Beta")
    gamma = new(agree, "Gamma")
    on_page = said(agree.cards.get(str(gamma)).activity)
    assert on_page == ("queued", 2)
    assert said(placed(agree.cards.reads.on_board("agree", query="Gamma"))[gamma].activity) == on_page


def test_a_capacity_set_while_a_card_in_line_is_read_is_the_next_read_s(agree, monkeypatch):
    """What limits a board is asked once a read: its line would else be counted on cards whose work was not read."""
    agree.boards.pace.set_capacity("agree", SetCapacity(value=1))
    gamma = [new(agree, title) for title in ("Alpha", "Beta", "Gamma")][-1]
    agree.boards.pace.set_capacity("agree", SetCapacity(value=0))
    activity = agree.cards._activity
    clock = activity._clock

    def meanwhile():
        agree.boards.pace.set_capacity("agree", SetCapacity(value=1))
        return clock()

    with monkeypatch.context() as at:
        at.setattr(activity, "_clock", meanwhile)
        assert agree.cards.get(str(gamma)).activity.word == "unstarted"
    assert said(agree.cards.get(str(gamma)).activity) == ("queued", 2)


def test_a_card_in_line_at_its_state_says_the_same_rank_on_its_page_and_on_its_board_by_agent(agree):
    agree.boards.pace.set_capacity("agree", SetCapacity(value=1, state="landing"))
    a = new(agree, "A", "work")
    b, c = new(agree, "B", "other"), new(agree, "C", "other")
    for x in (a, b, c):
        agree.cards.set(str(x), Change.to_state("landing"))
    on_page = said(agree.cards.get(str(c)).activity)
    assert on_page == ("queued", 2)
    assert said(placed(agree.cards.reads.on_board("agree", agent="other-handler"))[c].activity) == on_page


def test_the_capacity_header_of_a_filtered_board_counts_the_whole_board(agree):
    agree.boards.pace.set_capacity("agree", SetCapacity(value=2))
    new(agree, "Alpha")
    new(agree, "Beta", "other")
    new(agree, "Gamma")
    whole = agree.cards.reads.on_board("agree")
    assert (whole.turns.active, whole.turns.queue) != ([], [])
    for narrowed in (agree.cards.reads.on_board("agree", query="Gamma"), agree.cards.reads.on_board("agree", agent="other-handler")):
        assert narrowed.turns == whole.turns
        assert narrowed.state_lines == whole.state_lines


MIXED = """
[board]
name = "Mêlé"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Verdict"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }

[[states]]
id = "landing"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
"""


@pytest.fixture
def mixed(world, tmp_path):
    """A board of five situations: a card at work, one that awaits the Director, two in line at a state, one put aside, one in line for the board."""
    world.define("mixed", MIXED)
    world.boards.pace.set_capacity("mixed", SetCapacity(value=4))
    world.boards.pace.set_capacity("mixed", SetCapacity(value=1, state="landing"))
    n = lambda title: world.cards.create(NewCard(title=title, board="mixed")).id  # noqa: E731
    cards = {"works": n("Travaille"), "awaits": n("Attend"), "placed": n("Placée"), "lined": n("Alignée"), "aside": n("Écartée")}
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    world.cards.deposits.deposit(str(cards["awaits"]), "framing", [f])
    for name in ("placed", "lined"):
        world.cards.set(str(cards[name]), Change.to_state("landing"))
    world.cards.set(str(cards["aside"]), Change.aside())
    cards["queued"] = n("En file")
    world.cards_by = cards
    return world


def test_a_card_s_activity_is_one_on_its_page_its_board_and_its_listing(mixed):
    words = {name: mixed.cards.get(str(c)).activity.word for name, c in mixed.cards_by.items()}
    assert {"awaits", "queued", "paused"} <= set(words.values()), words
    whole = placed(mixed.cards.reads.on_board("mixed"))
    for name, c in mixed.cards_by.items():
        on_page = mixed.cards.get(str(c)).activity
        title = mixed.cards.get(str(c)).card.title
        searched = placed(mixed.cards.reads.on_board("mixed", query=title))
        listed = mixed.cards.list(board="mixed", ids=[c], activity=True).activity[c]
        assert whole[c].activity == on_page, name
        assert searched[c].activity == on_page, name
        assert listed == on_page, name


SPLIT = """
[board]
name = "Découpe"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
"""


def test_an_archived_card_and_a_card_on_no_board_show_their_activity_as_before(agree):
    off = agree.cards.create(NewCard(title="Hors board")).id
    on_none = agree.cards.get(str(off)).activity
    assert (on_none.word, on_none.turn, on_none.paused, on_none.deposited, on_none.handler_name) == (
        "manual",
        0,
        False,
        [],
        "",
    )
    agree.boards.pace.set_capacity("agree", SetCapacity(value=1))
    first, second, third = new(agree, "Alpha"), new(agree, "Beta"), new(agree, "Gamma")
    assert said(agree.cards.get(str(third)).activity) == ("queued", 2)
    agree.cards.set(str(second), Change.archived())  # an archived card is in no line: the ones behind it move up
    gone = agree.cards.get(str(second)).activity
    assert (gone.turn, gone.paused) == (0, False)
    assert said(agree.cards.get(str(third)).activity) == ("queued", 1)
    assert said(placed(agree.cards.reads.on_board("agree", query="Gamma"))[third].activity) == ("queued", 1)
    assert agree.cards.get(str(first)).activity.turn == 0


def test_a_sub_card_in_line_says_its_board_rank_in_its_split(world):
    world.define("cut", SPLIT)
    world.boards.pace.set_capacity("cut", SetCapacity(value=1))
    mother = world.cards.create(NewCard(title="Mère", board="cut")).id
    made = sub_cards(world.cards, str(mother), "Un", "Deux")
    last = made[-1].id
    on_page = world.cards.get(str(last)).activity.word
    assert on_page == "queued"
    for split in (
        world.cards.get(str(mother)).split,
        world.cards.get(str(last)).split,
        world.cards.reads.on_board("cut").splits[0],
        world.cards.reads.on_board("cut", query="Deux").splits[0],
    ):
        assert next(x.word for x in split.cards if x.id == last) == on_page


ASKED = """
[board]
name = "Demandé"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "demo"
label = "La démo"

[[states]]
id = "build"

[[states]]
id = "review"
from = ["build"]
when = { demanded = true }
demandable = ["demo"]
"""


def test_a_card_with_a_demand_pending_shows_it_the_same_on_its_page_its_board_and_its_listing(world):
    world.define("asked", ASKED)
    c = world.cards.create(NewCard(title="Attend la démo", board="asked", ask=Ask(required=["demo"]))).id
    on_page = world.cards.get(str(c)).activity
    assert [(x.id, x.count, x.asked) for x in on_page.deposited] == [("demo", 0, "required")]
    assert placed(world.cards.reads.on_board("asked"))[c].activity == on_page
    assert placed(world.cards.reads.on_board("asked", query="Attend"))[c].activity == on_page
    assert world.cards.list(board="asked", ids=[c], activity=True).activity[c] == on_page


def works_read(w, monkeypatch):
    """The owners whose work is read from now on, as they are asked."""
    asked: list[str] = []
    reach = w.assignments.chains.reach

    def reached(owners, *args, **kwargs):
        owners = list(owners)
        asked.extend(owners)
        return reach(owners, *args, **kwargs)

    monkeypatch.setattr(w.assignments.chains, "reach", reached)
    return asked


def test_a_listing_reads_the_work_of_its_page_alone_on_a_board_that_tracks_no_figure(agree, monkeypatch):
    for title in ("Alpha", "Beta", "Gamma", "Delta"):
        new(agree, title)
    asked = works_read(agree, monkeypatch)
    [page] = agree.cards.list(board="agree", limit=1, activity=True).cards
    # the page's activity is its own card's (the line counted on the board's cards, whose work is read only when a capacity or a pause
    # may hold the card), and a board without targets has no figure out: the work of the other cards is not read (before: all of it,
    # for the board's header and for the figures out of range, ~130 ms of /cards at five times the bench)
    assert set(asked) == {f"card:{page.id}"}


def test_the_open_cards_are_listed_on_as_many_statements_for_ten_cards_as_for_one(world):
    def statements(n: int) -> int:
        w = type(world)()
        w.define("agree", BOARD)
        for i in range(n):
            new(w, f"Carte {i}")
        with w.ledger.metered() as took:
            assert w.cards.list(open=True, activity=True).total == n
        w.close()
        return int(took.statements)

    # each board's cycles read once, not each card's (before: 4756 statements at five times the bench)
    assert statements(1) == statements(10)


def test_the_home_reads_the_open_cards_and_those_that_ended_these_last_days_and_not_the_others(agree, monkeypatch):
    agree.at = "2026-11-01T12:00:00Z"
    kept, old, late = new(agree, "Ouverte"), new(agree, "Finie"), new(agree, "Finie hier")
    agree.cards.set(str(old), Change.to_state("done"))
    agree.at = "2026-11-07T12:00:00Z"
    agree.cards.set(str(late), Change.to_state("done"))
    agree.at = "2026-11-08T12:00:00Z"

    def doing(days):
        [on] = agree.cards.reads.doing(["agree"], days)
        return [c.id for c in on.cards]

    assert (doing(0), doing(6), doing(7)) == ([kept], [late, kept], [late, old, kept])
    asked = works_read(agree, monkeypatch)
    doing(6)
    assert set(asked) == {f"card:{late}"}, "the open one is read with what awaits and the boards' lines: at this mark it is known"


def test_the_home_says_of_each_card_what_its_page_says_and_of_a_board_that_does_not_read_its_cards_alone(agree, monkeypatch):
    agree.boards.pace.set_capacity("agree", SetCapacity(value=1))
    running, ended, queued = new(agree, "Alpha"), new(agree, "Beta", "other"), new(agree, "Gamma")
    agree.cards.set(str(ended), Change.to_state("done"))
    [on, none] = agree.cards.reads.doing(["agree", "nowhere"], 7)
    assert [(c.id, c.word) for c in on.cards] == [(queued, "queued"), (ended, "done"), (running, "running")] and none.cards == []
    for c in on.cards:
        page = agree.cards.get(str(c.id))
        assert (c.title, c.state, c.state_at) == (page.card.title, page.card.state, page.card.state_at)
        assert (c.word, c.since, c.handler_name) == (page.activity.word, page.activity.since, page.activity.handler_name)

    def gone(*args, **kwargs):
        raise not_found("UNKNOWN", "le fichier du board ne se lit pas")

    agree.at = "2026-12-24T12:00:00Z"
    monkeypatch.setattr(agree.boards, "holding", gone)
    assert [(c.id, c.word) for c in agree.cards.reads.doing(["agree"], 7)[0].cards] == [(queued, ""), (ended, ""), (running, "")]
    assert agree.cards.reads.doing([], 7) == []


def test_a_page_that_holds_the_whole_list_reads_it_once(world):
    world.define("agree", BOARD)
    for title in ("Une", "Deux"):
        new(world, title)

    def statements(limit: int) -> int:
        world.cards.list(limit=limit, activity=True)
        with world.ledger.metered() as took:
            assert world.cards.list(limit=limit, activity=True).total == 2
        return int(took.statements)

    assert statements(0) == statements(2) == statements(1) - 1  # a page of one reads the others, for their figures


def test_a_listing_of_many_boards_says_what_each_board_says_on_as_many_statements_as_of_two(world):
    def statements(n: int) -> int:
        w = type(world)()
        boards = [f"b{i}" for i in range(n)]
        for b in boards:
            w.define(b, BOARD.replace("Accord", f"Accord {b}"))
            w.boards.pace.set_capacity(b, SetCapacity(value=1))  # a card waits its place: the rest of its board's line counts, and is read
            w.boards.pace.set_capacity(b, SetCapacity(value=1, state="landing"))
        cards = [w.cards.create(NewCard(title=t, board=b, type="work")).id for t in ("Une", "Deux", "Trois") for b in boards]
        for c in cards[n:]:
            w.cards.set(str(c), Change.to_state("landing"))
        with w.ledger.metered() as took:
            page = w.cards.list(limit=n, activity=True)  # the last card of each board, the rest of its line on the next page
        assert [c.id for c in page.cards] == cards[: -n - 1 : -1]
        for c in page.cards:
            assert said(page.activity[c.id]) == ("queued", 2)
            assert page.activity[c.id] == placed(w.cards.reads.on_board(c.board))[c.id].activity
        w.close()
        return int(took.statements)

    # one reading of activity for every board of the page (before: each board's own, 434 statements for the 13 boards of a page of 200)
    assert statements(2) == statements(6)


def test_a_listing_gives_a_drawn_split_s_mother_and_sub_cards_the_activity_of_their_page(world):
    world.define("cut", SPLIT)
    world.boards.pace.set_capacity("cut", SetCapacity(value=1))
    mother = world.cards.create(NewCard(title="Mère", board="cut")).id
    made = [m.id for m in sub_cards(world.cards, str(mother), "Un", "Deux")]
    other = world.cards.create(NewCard(title="Autre", board="cut")).id
    listed = world.cards.list(board="cut", activity=True).activity
    # the board places a drawn split's cards in its groups, not at their states: a listing that kept the board's placed cards gave them
    # no activity; it reads theirs as it reads any other's
    assert sorted(listed) == sorted([mother, *made, other])
    for c in (mother, *made, other):
        assert listed[c] == world.cards.get(str(c)).activity


def test_a_board_that_goes_while_a_listing_reads_it_leaves_the_activity_of_the_other_boards_cards(agree, monkeypatch):
    agree.define("gone", BOARD.replace("Accord", "Parti"))
    kept = new(agree, "Gardée")
    lost = agree.cards.create(NewCard(title="Perdue", board="gone", type="work")).id
    holding = agree.boards.holding

    def deleted(board):
        if board == "gone":  # deleted between the read of its cycles and the rest of its reading
            raise not_found("UNKNOWN", f"pas de board {board!r}")
        return holding(board)

    monkeypatch.setattr(agree.boards, "holding", deleted)
    listed = agree.cards.list(activity=True)
    assert {c.id for c in listed.cards} >= {kept, lost}
    assert kept in listed.activity and lost not in listed.activity


def test_a_board_that_goes_once_its_cards_are_read_leaves_the_home_what_it_read(agree, monkeypatch):
    agree.define("gone", BOARD.replace("Accord", "Parti"))
    kept, lost = new(agree, "Gardée"), agree.cards.create(NewCard(title="Perdue", board="gone", type="work")).id
    ended = new(agree, "Finie")
    agree.cards.set(str(ended), Change.to_state("done"))
    reads, cycles = agree.cards.reads, agree.boards.cycles
    first = reads.doing(["agree", "gone"], ended_days=7), reads.lines()
    assert [[c.id for c in b.cards] for b in first[0]] == [[ended, kept], [lost]]

    def deleted(board):
        if board == "gone":  # deleted between the read of its cards and what is made of them
            raise not_found("UNKNOWN", f"pas de board {board!r}")
        return cycles(board)

    monkeypatch.setattr(agree.boards, "cycles", deleted)
    assert (reads.doing(["agree", "gone"], ended_days=7), reads.lines()) == first


def test_the_cards_of_a_board_that_no_longer_reads_are_listed_open(agree):
    a, b = new(agree, "Alpha"), new(agree, "Beta")
    agree.ledger.db.execute("UPDATE boards SET definition = '[board' WHERE id = 'agree'")  # its file broken, as the ledger kept it
    agree.ledger.db.commit()
    listed = agree.cards.list(open=True, activity=True)
    assert {c.id for c in listed.cards} == {a, b} and listed.activity == {}
