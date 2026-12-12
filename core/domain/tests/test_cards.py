"""`Cards` through its interface, on an in-memory ledger shared with `Sessions`: create, get, list, set (its state, archived and back)."""

import pytest

from conftest import touching
from debussy import card as card_brick
from debussy.board import BoardFiles, Boards, post_of
from debussy.card import Cards, Change, NewCard
from debussy.card.store import CardStore
from debussy.journal import Journal
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import Start, Tell


def card(w, title="Le tableau des sessions", caller=DIRECTOR, **kw):
    return w.cards.create(NewCard(title=title, **kw), caller)


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


# ---- create


def test_a_new_card_has_a_number_and_no_state_and_the_journal_says_who_created_it(world):
    c = card(world, brief="Une page qui liste les sessions.")
    assert (c.id, c.title, c.board, c.state, c.requester) == (1, "Le tableau des sessions", "", "", "director")
    d = world.cards.get("1")
    assert d.card.brief == "Une page qui liste les sessions." and d.sessions == []
    assert [(e.kind, e.actor, e.text) for e in d.journal] == [("created", "director", "Le tableau des sessions")]


def test_a_card_on_a_board_is_born_in_its_first_state(world):
    world.add_board("self", "draft", "shipped")
    c = card(world, board="self")
    assert (c.board, c.state) == ("self", "draft")
    assert [(e.kind, e.text) for e in world.cards.get(str(c.id)).journal] == [("created", c.title), ("state", "draft")]
    assert card(world, board="self", state="draft").state == "draft"
    assert kind_of(lambda: card(world, board="self", state="shipped")) == (Kind.INVALID, "STATE")
    assert kind_of(lambda: card(world, board="inconnu")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert world.cards.list().total == 2


def test_a_card_may_be_created_in_a_state_the_core_does_not_interpret(world):
    c = card(world, state="draft", caller=Caller("session", "id-0001"))
    assert c.state == "draft" and c.requester == "id-0001"
    assert [(e.kind, e.text, e.actor) for e in world.cards.get(str(c.id)).journal][1] == ("state", "draft", "id-0001")


def test_a_session_that_creates_and_moves_a_card_is_keyed_by_its_id_and_read_by_its_name(world):
    world.add_board("self", "draft", "shipped")
    lead = Caller("session", world.sessions.tell(Tell(name="lead", text="x", start=Start())).session)
    c = card(world, board="self", caller=lead)
    assert (c.requester, c.requester_name) == (lead.ref, "lead")
    assert world.cards.set(str(c.id), Change.to_state("shipped"), lead).requester_name == "lead"
    assert {(e.actor, e.actor_name) for e in world.cards.get(str(c.id)).journal} == {(lead.ref, "lead")}
    assert [x.requester_name for x in world.cards.list().cards] == ["lead"]
    assert world.cards.reads.on_board("self").columns[1].states[0].cards[0].card.requester_name == "lead"
    assert card(world, caller=Caller("session", "id-gone")).requester_name == "id-gone"  # no such session: shown as it is
    assert card(world).requester_name == "director"


def test_cards_are_numbered_in_order(world):
    assert [card(world, f"carte {i}").id for i in range(3)] == [1, 2, 3]


def test_the_title_is_one_line_trimmed(world):
    assert card(world, "  Un titre  ").title == "Un titre"
    assert kind_of(lambda: card(world, "deux\nlignes")) == (Kind.INVALID, "TITLE")
    assert kind_of(lambda: card(world, "x" * 121)) == (Kind.INVALID, "TITLE")
    assert kind_of(lambda: card(world, "   ", brief="")) == (Kind.INVALID, "TITLE")
    assert kind_of(lambda: card(world, "", brief="  ")) == (Kind.INVALID, "TITLE")


def test_a_card_made_of_a_brief_alone_is_titled_with_its_first_line_and_says_it_is_provisional(world):
    c = card(world, "", brief="\n  Une page  qui liste\nles sessions.")
    assert c.title == "Une page qui liste"
    assert world.cards.get(str(c.id)).card.title == "Une page qui liste" and world.cards.get(str(c.id)).title_provisional
    long = card(world, "", brief="x" * 100)
    assert long.title == "x" * 59 + "…"


def test_a_card_given_a_title_is_not_provisional_and_a_title_wins_over_the_brief(world):
    c = card(world, "Mon titre", brief="Autre chose")
    assert (c.title, world.cards.get(str(c.id)).title_provisional) == ("Mon titre", False)


def test_a_card_with_neither_title_nor_brief_is_refused(world):
    assert kind_of(lambda: world.cards.create(NewCard())) == (Kind.INVALID, "TITLE")


def test_a_title_is_the_same_rule_for_a_card_as_for_a_session(world):
    world.sessions.tell(Tell(name="alpha", text="x", start=Start()))
    for bad in ("deux\nlignes", "x" * 121):
        mine, sessions = refusal(lambda b=bad: card(world, b)), refusal(lambda b=bad: world.sessions.annotate("alpha", b))
        assert (mine.kind, mine.code, mine.why) == (sessions.kind, sessions.code, sessions.why) == (mine.kind, "TITLE", mine.why)
    assert refusal(lambda: card(world, "   ")).why != refusal(lambda: card(world, "x" * 121)).why  # empty is another mistake


def test_a_card_names_its_board_by_the_form_of_an_id(world):
    too_long = "b" * 41  # longer than the form of an id allows: no board can ever bear it
    mine = refusal(lambda: card(world, board=too_long))
    assert (mine.kind, mine.code) == (Kind.INVALID, "ID")
    assert kind_of(lambda: card(world, board="Mon Board")) == (Kind.INVALID, "ID")
    assert world.cards.list().total == 0  # nothing was written


def test_a_state_is_a_boards_word_on_no_board_too(world):
    c = card(world)
    for bad in ("en cours", "x" * 41, "a.b"):  # a board's id may hold a dot, a state may not
        assert kind_of(lambda b=bad: card(world, state=b)) == (Kind.INVALID, "STATE")
        assert refusal(lambda b=bad: card(world, state=b)).why == refusal(lambda b=bad: world.cards.set(str(c.id), Change.to_state(b))).why
    assert card(world, state="x" * 40).state == "x" * 40
    assert world.cards.list().total == 2


# ---- get


def test_a_card_is_found_by_its_number_only(world):
    card(world)
    for key in ("2", "x", "01", "", "-1"):
        assert kind_of(lambda k=key: world.cards.get(k))[0] == Kind.NOT_FOUND


def test_a_card_shows_the_sessions_it_owns_archived_ones_too(world):
    c = card(world)
    world.sessions.tell(Tell(name="orch", text="x", start=Start(owner=f"card:{c.id}")))
    world.sessions.tell(Tell(name="other", text="x", start=Start()))
    world.sessions.tell(Tell(name="old", text="x", start=Start(owner=f"card:{c.id}")))
    world.sessions.archive("old")
    assert {s.name for s in world.cards.get(str(c.id)).sessions} == {"orch", "old"}


# ---- list


def test_every_board_s_cards_are_counted_by_state_from_the_ledger_alone(world):
    world.add_board("self", "draft", "shipped")
    world.add_board("garden", "draft")
    card(world, "Première", board="self")
    world.cards.set(str(card(world, "Deuxième", board="self").id), Change.to_state("shipped"))
    card(world, "Troisième", board="garden")
    world.cards.set(str(card(world, "Archivée", board="garden").id), Change.archived())
    card(world, "Sans board")
    with touching() as touched:
        counted = world.cards.reads.counts()
    assert counted.boards == {"self": {"draft": 1, "shipped": 1}, "garden": {"draft": 1}} and touched == []


def test_the_list_is_newest_first_narrowed_and_paged(world):
    world.add_board("self", "draft", "shipped")
    world.add_board("garden", "draft")
    card(world, "Première", board="self")
    card(world, "Deuxième", board="garden", brief="un tableau")
    world.cards.set(str(card(world, "Troisième", board="self").id), Change.to_state("shipped"))
    assert [c.title for c in world.cards.list().cards] == ["Troisième", "Deuxième", "Première"]
    assert [c.title for c in world.cards.list(board="self").cards] == ["Troisième", "Première"]
    assert [c.title for c in world.cards.list(state="draft").cards] == ["Deuxième", "Première"]
    assert [c.title for c in world.cards.list(query="TABLEAU").cards] == ["Deuxième"]  # the brief too, whatever the case
    page = world.cards.list(limit=1, offset=1)
    assert [c.title for c in page.cards] == ["Deuxième"] and page.total == 3
    assert [c.title for c in world.cards.list(offset=2).cards] == ["Première"]
    assert kind_of(lambda: world.cards.list(limit=-1)) == (Kind.INVALID, "PAGE")


def test_a_board_search_keeps_the_cards_whose_title_brief_or_number_match(world):
    world.add_board("self", "draft")
    first = card(world, "Première", board="self")
    card(world, "Deuxième", board="self", brief="un tableau")

    def titles(**kw: str) -> list[str]:
        on = world.cards.reads.on_board("self", **kw)
        return sorted(c.card.title for col in on.columns for s in col.states for c in s.cards)

    assert titles() == ["Deuxième", "Première"]
    assert titles(query="TABLEAU") == ["Deuxième"]  # the brief, whatever the case
    assert titles(query="prem") == ["Première"]
    assert titles(query=f"#{first.id}") == ["Première"] and titles(query=str(first.id)) == ["Première"]  # its number
    assert world.cards.reads.on_board("self", query="tableau").total == 1
    assert titles(query="rien") == [] and world.cards.reads.on_board("self", query="rien").total == 0


def test_the_list_may_be_narrowed_to_the_cards_named(world):
    world.add_board("self", "draft")
    a, b, c = (card(world, t, board="self") for t in ("A", "B", "C"))
    assert [x.title for x in world.cards.list(ids=[a.id, c.id]).cards] == ["C", "A"]
    assert world.cards.list(ids=[a.id, c.id]).total == 2
    assert world.cards.list(ids=[a.id, 999]).total == 1  # a number that is no card is left out
    assert world.cards.list(ids=[]).cards == [] and world.cards.list(ids=[]).total == 0  # none named: none
    world.cards.set(str(b.id), Change.archived())
    assert [x.title for x in world.cards.list(ids=[a.id, b.id]).cards] == ["A"]  # the archived ones stay out, as by default
    assert world.cards.list(ids=[a.id, b.id], archived=None).total == 2
    assert [x.title for x in world.cards.list(ids=[a.id, c.id], limit=1).cards] == ["C"]


def test_a_board_shows_only_the_cards_named_and_past_the_default_cap(world):
    world.add_board("self", "draft")
    world.add_board("garden", "draft")
    a, b = card(world, "A", board="self"), card(world, "B", board="self")
    other = card(world, "Ailleurs", board="garden")

    def titles(**kw):
        on = world.cards.reads.on_board("self", **kw)
        return sorted(c.card.title for col in on.columns for s in col.states for c in s.cards), on.total

    assert titles(only=[b.id]) == (["B"], 1)
    assert titles(only=[a.id, b.id, other.id]) == (["A", "B"], 2)  # a card of another board is not on this one
    assert titles(only=[]) == ([], 0)
    assert titles(only=[a.id], query="B") == ([], 0)  # the search narrows it further
    assert titles() == (["A", "B"], 2)


def test_a_board_page_of_named_cards_has_no_cap(world):
    world.add_board("self", "draft")
    made = [card(world, f"C{i}", board="self").id for i in range(503)]
    on = world.cards.reads.on_board("self", only=made)
    assert sum(col.count for col in on.columns) == 503 and on.total == 503
    assert sum(col.count for col in world.cards.reads.on_board("self").columns) == 503  # all in progress: none is cut


# ---- set: its state


def test_the_state_becomes_any_word_and_the_journal_says_who_and_when(world):
    c = card(world)
    moved = world.cards.set(str(c.id), Change.to_state("on-hold"), Caller("session", "id-0009"))
    assert moved.state == "on-hold" and moved.updated_at > c.updated_at
    last = world.cards.get(str(c.id)).journal[-1]
    assert (last.kind, last.text, last.actor) == ("state", "on-hold", "id-0009")


def test_a_card_keeps_when_it_entered_its_state_and_archiving_does_not_move_it(world):
    world.add_board("self", "draft", "shipped")
    c = card(world, board="self")
    assert c.state_at == c.created_at and card(world).state_at == ""  # on no board, no state: no moment
    moved = world.cards.set(str(c.id), Change.to_state("shipped"))
    assert moved.state_at == moved.updated_at and moved.state_at > c.state_at
    assert world.cards.set(str(c.id), Change.archived()).state_at == moved.state_at
    assert world.cards.set(str(c.id), Change.archived(on=False)).state_at == moved.state_at


def test_the_same_state_again_writes_nothing(world):
    c = card(world, state="draft")
    world.cards.set(str(c.id), Change.to_state("draft"))
    assert len(world.cards.get(str(c.id)).journal) == 2


def test_a_card_on_a_board_enters_only_what_its_board_admits(world):
    world.define(
        "flux",
        """
[board]
name = "Flux"
[[states]]
id = "todo"
[[states]]
id = "doing"
from = ["todo"]
[[states]]
id = "done"
from = ["doing"]
[[types]]
id = "card"
""",
    )
    c = str(card(world, board="flux").id)
    assert [(m.state, m.refused) for m in world.cards.get(c).moves] == [
        ("doing", ""),
        ("done", "on n'entre dans done que depuis doing, pas depuis todo"),
    ]
    assert kind_of(lambda: world.cards.set(c, Change.to_state("nowhere"))) == (Kind.INVALID, "STATE")
    assert kind_of(lambda: world.cards.set(c, Change.to_state("done"))) == (Kind.REFUSED, "FROM")
    assert world.cards.set(c, Change.to_state("doing")).state == "doing"
    assert world.cards.set(c, Change.to_state("done")).state == "done"
    assert [e.text for e in world.cards.get(c).journal if e.kind == "state"] == ["todo", "doing", "done"]
    assert world.cards.get(str(card(world, "ailleurs").id)).moves == []  # on no board, any word is a state


def test_a_boards_cards_are_placed_in_its_columns_with_the_states_they_may_be_moved_to(world):
    world.define(
        "flux",
        '[board]\nname = "Flux"\n[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "doing"\nfrom = ["todo"]\n'
        '[[states]]\nid = "done"\nfrom = ["doing"]\n[[columns]]\nid = "all"\nlabel = "Tout"\nstates = ["todo", "doing"]\n'
        '[[columns]]\nid = "end"\nlabel = "Fin"\nstates = ["done"]\n[[types]]\nid = "card"\n',
    )
    a, b = card(world, "A", board="flux"), card(world, "B", board="flux")
    world.cards.set(str(b.id), Change.to_state("doing"))
    card(world, "ailleurs")
    on = world.cards.reads.on_board("flux")
    assert on.board == "flux" and on.total == 2 and on.strays == []
    assert [
        (c.id, c.label, c.count, [(s.state, s.label, s.start, [p.card.title for p in s.cards]) for s in c.states]) for c in on.columns
    ] == [
        ("all", "Tout", 2, [("todo", "À faire", True, ["A"]), ("doing", "doing", False, ["B"])]),
        ("end", "Fin", 0, [("done", "done", False, [])]),
    ]

    def offered(p):  # the moves a card's page shows: those its board admits, and those it refuses (the board's tiles carry none)
        moves = world.cards.get(str(p.card.id)).moves
        return [m.state for m in moves if not m.refused], [m.state for m in moves if m.refused]

    assert offered(on.columns[0].states[0].cards[0]) == (["doing"], ["done"]) and offered(on.columns[0].states[1].cards[0]) == (
        ["todo", "done"],
        [],
    )
    # `doing` is gone: B is a stray, which may move to any state of the board, whatever its `from`
    world.define(
        "flux",
        '[board]\nname = "Flux"\n[[states]]\nid = "todo"\nfrom = ["done"]\n[[states]]\nid = "review"\nfrom = ["todo"]\n'
        '[[states]]\nid = "done"\nfrom = ["review"]\n[[types]]\nid = "card"\n',
    )
    on = world.cards.reads.on_board("flux")
    assert [(p.card.title, offered(p)) for p in on.strays] == [("B", (["todo", "review", "done"], []))] and a.id in [
        p.card.id for p in on.columns[0].states[0].cards
    ]
    assert world.cards.set(str(b.id), Change.to_state("done")).state == "done"
    on = world.cards.reads.on_board("flux")  # back on a state of the board: its `from` holds again
    assert on.strays == [] and offered(on.columns[2].states[0].cards[0]) == (["todo"], ["review"])
    assert kind_of(lambda: world.cards.reads.on_board("absent")) == (Kind.NOT_FOUND, "UNKNOWN")


class Unread(BoardFiles):
    """The boards' folder, which no read may touch once the wiring is done (`armed`)."""

    armed = False

    def read(self, id):
        raise AssertionError(f"{id}: the file was read")

    def ids(self):
        if self.armed:
            raise AssertionError("the folder was listed")
        return super().ids()


def test_a_boards_cards_and_a_cards_moves_are_read_from_the_ledger_alone(world):
    world.add_board("self", "todo", "done")
    c = card(world, board="self")
    unread = Unread(world.folder)
    boards = Boards(world.store._ledger, world.assignments, unread)
    unread.armed = True  # wired: from now on a read lists nothing
    cards = Cards(
        world.store._ledger,
        world.sessions,
        world.assignments,
        boards,
        cycle_for=boards.cycles,
        post_of=post_of,
        media=world.media,
        gh=world.cards._gh,
        clock=world.clock,
    )
    on = cards.reads.on_board("self")  # what the board's page polls: its file is no part of it
    assert [p.card.id for p in on.columns[0].states[0].cards] == [c.id] and [m.state for m in cards.get(str(c.id)).moves] == ["done"]
    assert cards.create(NewCard(title="Une autre", board="self")).state == "todo"
    assert cards.set(str(c.id), Change.to_state("done")).state == "done"


class Asked(Boards):
    """The Board brick, counting the times a card asks for a board's cycles: each reads the board's active definition."""

    def __init__(self, world):
        super().__init__(world.store._ledger, world.assignments, None)
        self.asked = 0

    def cycles(self, board):
        self.asked += 1
        return super().cycles(board)


def test_a_boards_cards_are_placed_on_its_definition_read_once_whatever_their_number(world):
    world.add_board("self", "todo", "done")
    for title in ("A", "B", "C"):
        card(world, title, board="self")
    boards = Asked(world)
    cards = Cards(
        world.store._ledger,
        world.sessions,
        world.assignments,
        boards,
        cycle_for=boards.cycles,
        post_of=post_of,
        media=world.media,
        gh=world.cards._gh,
        clock=world.clock,
    )
    on = cards.reads.on_board("self")
    assert (on.total, on.columns[0].count, boards.asked) == (3, 3, 1)  # each card placed and given its moves: one read


def test_a_state_is_a_word_and_a_card_must_exist(world):
    c = card(world)
    assert kind_of(lambda: world.cards.set(str(c.id), Change.to_state(""))) == (Kind.INVALID, "STATE")
    assert kind_of(lambda: world.cards.set("9", Change.to_state("x"))) == (Kind.NOT_FOUND, "UNKNOWN")


# ---- archive


def test_an_archived_card_keeps_its_journal_which_says_who_archived_it_and_why(world):
    c = card(world, state="draft")
    a = world.cards.set(str(c.id), Change.archived(reason="  en double  "), Caller("session", "id-0007"))
    assert (a.id, a.title, a.state, a.archived_at) == (c.id, c.title, "draft", a.updated_at) and a.archived_at
    d = world.cards.get(str(c.id))
    assert d.card.archived_at == a.archived_at
    assert [(e.kind, e.actor, e.text) for e in d.journal] == [
        ("created", "director", c.title),
        ("state", "director", "draft"),
        ("archived", "id-0007", "en double"),
    ]
    assert card(world).id == 2  # a number is never given twice


def test_an_archived_card_leaves_the_default_lists_and_its_board(world):
    world.add_board("self", "draft")
    kept, gone = card(world, "Gardée", board="self"), card(world, "Rangée", board="self")
    world.cards.set(str(gone.id), Change.archived())
    listing = world.cards.list()
    assert [c.title for c in listing.cards] == ["Gardée"] and listing.total == 1
    assert [c.title for c in world.cards.list(archived=True).cards] == ["Rangée"]
    assert [c.title for c in world.cards.list(archived=None).cards] == ["Rangée", "Gardée"]
    on = world.cards.reads.on_board("self")
    assert on.total == 1 and [p.card.id for p in on.columns[0].states[0].cards] == [kept.id]


def test_archiving_is_idempotent_and_keeps_the_first_archiving(world):
    c = str(card(world).id)
    first = world.cards.set(c, Change.archived(reason="premier"))
    again = world.cards.set(c, Change.archived(reason="second"), Caller("session", "id-0002"))
    assert again.archived_at == first.archived_at
    assert [(e.kind, e.text) for e in world.cards.get(c).journal if e.kind == "archived"] == [("archived", "premier")]


def test_an_archived_card_no_longer_changes_state(world):
    c = str(card(world, state="draft").id)
    world.cards.set(c, Change.archived())
    assert kind_of(lambda: world.cards.set(c, Change.to_state("shipped"))) == (Kind.REFUSED, "ARCHIVED")
    assert kind_of(lambda: world.cards.set(c, Change.to_state("draft"))) == (Kind.REFUSED, "ARCHIVED")  # the same word too: nothing moves
    assert world.cards.get(c).card.state == "draft" and len(world.cards.get(c).journal) == 3


def test_a_card_that_owns_sessions_is_archived_and_still_shows_them(world):
    c = card(world)
    world.sessions.tell(Tell(name="orch", text="x", start=Start(owner=f"card:{c.id}")))
    world.cards.set(str(c.id), Change.archived())  # nothing is destroyed: `card:1` still answers, and nothing is stopped
    assert [s.name for s in world.cards.get(str(c.id)).sessions] == ["orch"] and not world.agent.stopped
    assert kind_of(lambda: world.cards.set("9", Change.archived())) == (Kind.NOT_FOUND, "UNKNOWN")


# ---- set: archived, back


def test_an_unarchived_card_is_back_and_its_journal_says_who_brought_it_back_and_why(world):
    c = str(card(world, state="cadrage").id)
    world.cards.set(c, Change.archived(reason="en double"))
    u = world.cards.set(c, Change.archived(on=False, reason="  pas en double  "), Caller("session", "id-0007"))
    assert u.archived_at is None and u.state == "cadrage"
    assert [(e.kind, e.actor, e.text) for e in world.cards.get(c).journal][-2:] == [
        ("archived", "director", "en double"),
        ("unarchived", "id-0007", "pas en double"),
    ]
    assert [x.id for x in world.cards.list().cards] == [int(c)] and world.cards.list(archived=True).total == 0


def test_an_unarchived_card_is_back_on_its_board_at_its_state_and_moves_again(world):
    world.add_board("self", "cadrage", "livree")
    c = str(card(world, board="self").id)
    world.cards.set(c, Change.archived())
    assert world.cards.get(c).moves == []
    world.cards.set(c, Change.archived(on=False))
    on = world.cards.reads.on_board("self")
    assert on.total == 1 and [p.card.id for p in on.columns[0].states[0].cards] == [int(c)]
    assert [m.state for m in world.cards.get(c).moves] == ["livree"]
    assert world.cards.set(c, Change.to_state("livree")).state == "livree"


def test_an_unarchived_card_whose_state_its_board_no_longer_declares_is_a_stray(world):
    world.add_board("self", "cadrage", "livree")
    c = str(card(world, board="self").id)
    world.cards.set(c, Change.to_state("livree"))
    world.cards.set(c, Change.archived())
    world.add_board("self", "cadrage")  # the instance drops the state while the card is archived
    world.cards.set(c, Change.archived(on=False))
    on = world.cards.reads.on_board("self")
    assert [p.card.id for p in on.strays] == [int(c)] and on.columns[0].count == 0


def test_unarchiving_a_card_that_is_not_archived_changes_nothing(world):
    c = str(card(world).id)
    before = world.cards.get(c)
    assert world.cards.set(c, Change.archived(on=False, reason="rien")) == before.card
    assert world.cards.get(c).journal == before.journal
    assert kind_of(lambda: world.cards.set("9", Change.archived(on=False))) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_card_may_be_archived_again_once_unarchived(world):
    c = str(card(world).id)
    world.cards.set(c, Change.archived(reason="un"))
    world.cards.set(c, Change.archived(on=False))
    world.cards.set(c, Change.archived(reason="deux"))
    assert [(e.kind, e.text) for e in world.cards.get(c).journal][1:] == [("archived", "un"), ("unarchived", ""), ("archived", "deux")]
    assert world.cards.get(c).card.archived_at


def test_the_migration_that_brings_archiving_keeps_every_card_and_archives_none(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V2)], migrate=True)
    old.db.execute("INSERT INTO cards (title, created_at, updated_at, requester_kind) VALUES ('Ancienne', 't', 't', 'director')")
    del old
    [c] = CardStore(open_ledger(path, migrate=True)).listed()
    assert (c.title, c.archived_at) == ("Ancienne", None)


def test_the_migration_that_brings_state_at_reads_it_from_the_journal(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V5)], migrate=True)
    for title in ("Avec", "Sans"):
        old.db.execute("INSERT INTO cards (title, created_at, updated_at, requester_kind) VALUES (?, 't0', 't0', 'director')", (title,))
    for at, kind, text in (("t1", "state", "draft"), ("t2", "state", "doing"), ("t3", "archived", "")):
        old.db.execute("INSERT INTO card_journal (card_id, at, actor_kind, kind, text) VALUES (1, ?, 'director', ?, ?)", (at, kind, text))
    del old
    assert {c.title: c.state_at for c in CardStore(open_ledger(path, migrate=True)).listed(archived=None)} == {"Avec": "t2", "Sans": ""}


# ---- its type, which framing may change (ADR 0030)

TYPED = (
    '[board]\nname = "Flux"\n[[states]]\nid = "todo"\n[[states]]\nid = "doing"\nfrom = ["todo"]\n[[states]]\nid = "done"\n'
    'end = "success"\n[[states]]\nid = "dropped"\nend = "failure"\n'
    '[[types]]\nid = "evolution"\nfrom = { done = ["doing"] }\n'
    '[[types]]\nid = "vite"\nlabel = "Vite"\nstates = ["todo", "done", "dropped"]\n'
)


def test_a_card_is_born_where_its_type_is_and_moves_along_its_path(world):
    world.define("flux", TYPED + '[[types]]\nid = "suite"\nstates = ["doing", "done"]\n')
    assert card(world, board="flux", type="suite").state == "doing"  # todo is off its path: its path's first
    e, v = str(card(world, board="flux").id), str(card(world, board="flux", type="vite").id)
    assert kind_of(lambda: world.cards.set(e, Change.to_state("done"))) == (Kind.REFUSED, "FROM")  # an evolution goes through doing
    assert world.cards.set(v, Change.to_state("done")).state == "done"  # a vite does not
    assert kind_of(lambda: world.cards.set(v, Change.to_state("doing"))) == (Kind.REFUSED, "PATH")
    world.define("nu", '[board]\nname = "Nu"\n[[states]]\nid = "todo"\n')
    assert kind_of(lambda: card(world, board="nu")) == (Kind.REFUSED, "NO_TYPE")


def test_a_cards_type_changes_while_its_state_is_on_the_new_path_and_the_journal_says_so(world):
    world.define("flux", TYPED)
    c = str(card(world, board="flux").id)
    assert [(t.type, t.refused) for t in world.cards.get(c).retypes] == [("vite", "")]
    assert world.cards.set(c, Change.to_type("vite"), Caller("session", "id-0001")).type == "vite"
    assert world.cards.set(c, Change.to_type("vite")).type == "vite"  # the same again changes nothing
    assert [(e.kind, e.text, e.actor) for e in world.cards.get(c).journal if e.kind == "type"] == [("type", "vite", "id-0001")]
    world.cards.set(c, Change.to_type("evolution"))
    world.cards.set(c, Change.to_state("doing"))
    why = world.cards.get(c).retypes[0].refused
    assert why == "une carte « Vite » ne passe pas par doing : depuis doing, une carte peut devenir aucun autre type"
    assert kind_of(lambda: world.cards.set(c, Change.to_type("vite"))) == (Kind.REFUSED, "PATH")
    assert kind_of(lambda: world.cards.set(c, Change.to_type("bug"))) == (Kind.INVALID, "TYPE")
    assert kind_of(lambda: world.cards.set(c, Change.to_type("Deux mots"))) == (Kind.INVALID, "STATE")
    assert kind_of(lambda: world.cards.set(str(card(world).id), Change.to_type("vite"))) == (Kind.INVALID, "NO_BOARD")
    world.cards.set(c, Change.archived())
    assert kind_of(lambda: world.cards.set(c, Change.to_type("evolution"))) == (Kind.REFUSED, "ARCHIVED")
    assert world.cards.get(c).retypes == []


def test_a_card_is_renamed_and_the_journal_says_who_from_what_and_to_what(world):
    c = str(card(world, "Idée vague", caller=Caller("session", "id-0001")).id)  # a title the Director did not give
    before = world.cards.get(c).card.updated_at
    assert world.cards.set(c, Change.titled("  Un titre précis "), Caller("session", "id-0001")).title == "Un titre précis"
    d = world.cards.get(c)
    assert d.card.title == "Un titre précis" and d.card.updated_at >= before
    assert [e.title for e in world.cards.list(query="précis").cards] == ["Un titre précis"]
    assert world.cards.list(query="vague").total == 0
    assert [(e.kind, e.actor, e.text) for e in d.journal] == [
        ("created", "id-0001", "Idée vague"),
        ("renamed", "id-0001", "Un titre précis"),
    ]
    renamed = Journal(world.ledger).of(f"card:{c}")[-1]  # the old title is kept in its data, for whoever reads it
    assert (renamed.kind, renamed.data, renamed.state) == ("renamed", {"from": "Idée vague"}, "")


def test_renaming_to_the_same_title_writes_nothing(world):
    c = str(card(world, "Un titre").id)
    world.cards.set(c, Change.titled("Autre"))
    n = len(world.cards.get(c).journal)
    assert world.cards.set(c, Change.titled(" Autre ")).title == "Autre"
    assert len(world.cards.get(c).journal) == n


def test_a_title_is_refused_as_at_creation_and_an_archived_or_unknown_card_is_not_renamed(world):
    c = str(card(world).id)
    for bad in ("", "  ", "x" * 121, "deux\nlignes"):
        assert kind_of(lambda bad=bad: world.cards.set(c, Change.titled(bad))) == (Kind.INVALID, "TITLE")
    assert kind_of(lambda: world.cards.set("99", Change.titled("Autre"))) == (Kind.NOT_FOUND, "UNKNOWN")
    world.cards.set(c, Change.archived())
    assert kind_of(lambda: world.cards.set(c, Change.titled("Autre"))) == (Kind.REFUSED, "ARCHIVED")


def test_a_card_at_an_end_state_or_off_its_board_is_renamed(world):
    world.add_board("self", "draft", "shipped")
    c = str(card(world, board="self").id)
    world.cards.set(c, Change.to_state("shipped"))
    assert world.cards.set(c, Change.titled("Livrée")).title == "Livrée"
    loose = str(card(world).id)
    assert world.cards.set(loose, Change.titled("Libre")).title == "Libre"


def test_a_card_at_an_end_state_says_how_it_finished(world):
    world.define("flux", TYPED)
    c = str(card(world, board="flux", type="vite").id)
    assert world.cards.get(c).outcome == ""
    world.cards.set(c, Change.to_state("dropped"))
    assert world.cards.get(c).outcome == "failure"
    [placed] = [p for col in world.cards.reads.on_board("flux").columns for s in col.states for p in s.cards]
    assert (placed.card.id, placed.outcome) == (int(c), "failure")


def test_a_card_off_its_path_or_its_type_is_a_stray_which_the_steward_puts_back(world):
    world.define("flux", TYPED)
    c = card(world, board="flux")
    world.cards.set(str(c.id), Change.to_state("doing"))
    world.define("flux", TYPED.replace('id = "evolution"', 'id = "evo"'))  # its type renamed: the card is off its type
    on = world.cards.reads.on_board("flux")
    assert [p.card.id for p in on.strays] == [c.id] and world.cards.get(str(c.id)).stray
    assert world.cards.set(str(c.id), Change.to_type("vite")).type == "vite"  # off its type: any, though doing is off the path of a vite
    assert [p.card.id for p in world.cards.reads.on_board("flux").strays] == [c.id]  # a vite at doing: off its path
    assert world.cards.set(str(c.id), Change.to_state("dropped")).state == "dropped"  # a stray goes anywhere on its path
    assert world.cards.reads.on_board("flux").strays == [] and not world.cards.get(str(c.id)).stray


# ---- its handler changes session at its post's threshold (ADR 0042, D5, D6)


def test_a_card_s_handler_is_born_with_its_post_s_threshold_and_changes_session_at_it_staying_one_agent(world):
    world.define(
        "self",
        '[board]\nname = "Self"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\nlabel = "Carte"\n'
        'handler = { agents = "card-handler", threshold = 50 }\n',
    )
    c = card(world, board="self")
    first = world.cards.get(str(c.id)).handler
    world.agent.usage(world.sessions.get(first.id).runs[-1].id, used=110_000, window=200_000)  # 55 %: under 70, past its post's 50
    world.agent.finish(world.sessions.get(first.id).runs[-1].id, result="Cadrage écrit.")
    world.sessions.sweep()
    world.cards.tell(str(c.id), "Et la suite ?")
    d = world.cards.get(str(c.id))
    assert d.handler.id != first.id and d.handler.name == first.name
    assert len(world.assignments.owned_by([f"card:{c.id}"])[f"card:{c.id}"].assignments) == 1  # the card stays one agent's
    assert world.assignments.terms(d.handler.owner, d.handler.role).at == 0.5
    assert "Cadrage écrit." in world.agent.launches[-1][0].prompt
