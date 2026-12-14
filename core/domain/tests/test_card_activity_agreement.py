"""A card's activity is one reading, whoever asks (card 234): a card in line says the same rank on its page, on its board (whole or
filtered by a search or by an agent) and in a listing, and a filtered board's header counts the whole board. Through the interface,
on an in-memory ledger."""

import pytest

from debussy.board import SetCapacity
from debussy.card import Ask, Change, NewCard, Split, SubCard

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
    agree.boards.set_capacity("agree", SetCapacity(value=1))
    new(agree, "Alpha")
    new(agree, "Beta")
    gamma = new(agree, "Gamma")
    on_page = said(agree.cards.get(str(gamma)).activity)
    assert on_page == ("queued", 2)
    assert said(placed(agree.cards.reads.on_board("agree", query="Gamma"))[gamma].activity) == on_page


def test_a_card_in_line_at_its_state_says_the_same_rank_on_its_page_and_on_its_board_by_agent(agree):
    agree.boards.set_capacity("agree", SetCapacity(value=1, state="landing"))
    a = new(agree, "A", "work")
    b, c = new(agree, "B", "other"), new(agree, "C", "other")
    for x in (a, b, c):
        agree.cards.set(str(x), Change.to_state("landing"))
    on_page = said(agree.cards.get(str(c)).activity)
    assert on_page == ("queued", 2)
    assert said(placed(agree.cards.reads.on_board("agree", agent="other-handler"))[c].activity) == on_page


def test_the_capacity_header_of_a_filtered_board_counts_the_whole_board(agree):
    agree.boards.set_capacity("agree", SetCapacity(value=2))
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
    world.boards.set_capacity("mixed", SetCapacity(value=4))
    world.boards.set_capacity("mixed", SetCapacity(value=1, state="landing"))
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
    assert {"awaits", "queued", "paused"} <= set(words.values()), words  # the situations are there to be read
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
    )  # as on next
    agree.boards.set_capacity("agree", SetCapacity(value=1))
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
    world.boards.set_capacity("cut", SetCapacity(value=1))
    mother = world.cards.create(NewCard(title="Mère", board="cut")).id
    made = world.cards.split(str(mother), Split(cards=[SubCard(title="Un"), SubCard(title="Deux")]))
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
