"""`Cards` through its interface, on an in-memory ledger shared with `Sessions`: create, get, list, set_state, set_type, archive."""

import pytest
from pydantic import ValidationError

from debussy import card as card_brick
from debussy.board import NewBoard
from debussy.card import NewCard
from debussy.card.store import CardStore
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
    world.add_board("self", "cadrage", "livree")
    c = card(world, board="self")
    assert (c.board, c.type, c.state) == ("self", "carte", "cadrage")
    assert [(e.kind, e.text) for e in world.cards.get(str(c.id)).journal] == [("created", c.title), ("type", "carte"), ("state", "cadrage")]
    assert card(world, board="self", state="cadrage").state == "cadrage"
    assert kind_of(lambda: card(world, board="self", state="livree")) == (Kind.INVALID, "STATE")
    assert kind_of(lambda: card(world, board="inconnu")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert world.cards.list().total == 2


def test_a_card_may_be_created_in_a_state_the_core_does_not_interpret(world):
    c = card(world, state="cadrage", caller=Caller("session", "id-0001"))
    assert c.state == "cadrage" and c.requester == "id-0001"
    assert [(e.kind, e.text, e.actor) for e in world.cards.get(str(c.id)).journal][1] == ("state", "cadrage", "id-0001")


def test_cards_are_numbered_in_order(world):
    assert [card(world, f"carte {i}").id for i in range(3)] == [1, 2, 3]


def test_the_title_is_one_line_trimmed(world):
    assert card(world, "  Un titre  ").title == "Un titre"
    assert kind_of(lambda: card(world, "deux\nlignes")) == (Kind.INVALID, "TITLE")
    assert kind_of(lambda: card(world, "x" * 121)) == (Kind.INVALID, "TITLE")
    assert kind_of(lambda: card(world, "   ")) == (Kind.INVALID, "TITLE")
    with pytest.raises(ValidationError):
        NewCard(title="")


def test_a_title_is_the_same_rule_for_a_card_as_for_a_session(world):
    world.sessions.tell(Tell(name="alpha", text="x", start=Start()))
    for bad in ("deux\nlignes", "x" * 121):
        mine, sessions = refusal(lambda b=bad: card(world, b)), refusal(lambda b=bad: world.sessions.annotate("alpha", b))
        assert (mine.kind, mine.code, mine.why) == (sessions.kind, sessions.code, sessions.why) == (mine.kind, "TITLE", mine.why)
    assert refusal(lambda: card(world, "   ")).why != refusal(lambda: card(world, "x" * 121)).why  # empty is another mistake


def test_a_card_names_its_board_in_the_boards_words(world):
    too_long = "b" * 41  # longer than a board's id may be: no board can ever bear it
    board_says = refusal(lambda: world.boards.create(NewBoard(id=too_long, name="B")))
    mine = refusal(lambda: card(world, board=too_long))
    assert (mine.kind, mine.code, mine.why) == (board_says.kind, board_says.code, board_says.why) == (Kind.INVALID, "ID", board_says.why)
    assert kind_of(lambda: card(world, board="Mon Board")) == (Kind.INVALID, "ID")
    assert world.cards.list().total == 0  # nothing was written


def test_a_state_is_a_boards_word_on_no_board_too(world):
    c = card(world)
    for bad in ("en cours", "x" * 41, "a.b"):  # a board's id may hold a dot, a state may not
        assert kind_of(lambda b=bad: card(world, state=b)) == (Kind.INVALID, "STATE")
        assert refusal(lambda b=bad: card(world, state=b)).why == refusal(lambda b=bad: world.cards.set_state(str(c.id), b)).why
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


def test_the_list_is_newest_first_narrowed_and_paged(world):
    world.add_board("self", "cadrage", "livree")
    world.add_board("inklyne", "cadrage")
    card(world, "Première", board="self")
    card(world, "Deuxième", board="inklyne", brief="un tableau")
    world.cards.set_state(str(card(world, "Troisième", board="self").id), "livree")
    assert [c.title for c in world.cards.list().cards] == ["Troisième", "Deuxième", "Première"]
    assert [c.title for c in world.cards.list(board="self").cards] == ["Troisième", "Première"]
    assert [c.title for c in world.cards.list(state="cadrage").cards] == ["Deuxième", "Première"]
    assert [c.title for c in world.cards.list(query="TABLEAU").cards] == ["Deuxième"]  # the brief too, whatever the case
    page = world.cards.list(limit=1, offset=1)
    assert [c.title for c in page.cards] == ["Deuxième"] and page.total == 3
    assert [c.title for c in world.cards.list(offset=2).cards] == ["Première"]
    assert kind_of(lambda: world.cards.list(limit=-1)) == (Kind.INVALID, "PAGE")


# ---- set_state


def test_the_state_becomes_any_word_and_the_journal_says_who_and_when(world):
    c = card(world)
    moved = world.cards.set_state(str(c.id), "en-revue", Caller("session", "id-0009"))
    assert moved.state == "en-revue" and moved.updated_at > c.updated_at
    last = world.cards.get(str(c.id)).journal[-1]
    assert (last.kind, last.text, last.actor) == ("state", "en-revue", "id-0009")


def test_the_same_state_again_writes_nothing(world):
    c = card(world, state="cadrage")
    world.cards.set_state(str(c.id), "cadrage")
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
outcome = "success"
[[types]]
id = "carte"
states = ["todo", "doing", "done"]
""",
    )
    c = str(card(world, board="flux").id)
    assert [(m.state, m.refused) for m in world.cards.get(c).moves] == [
        ("doing", ""),
        ("done", "on n'entre dans done que depuis doing, pas depuis todo"),
    ]
    assert kind_of(lambda: world.cards.set_state(c, "nowhere")) == (Kind.INVALID, "STATE")
    assert kind_of(lambda: world.cards.set_state(c, "done")) == (Kind.REFUSED, "FROM")
    assert world.cards.set_state(c, "doing").state == "doing"
    assert world.cards.set_state(c, "done").state == "done"
    assert [e.text for e in world.cards.get(c).journal if e.kind == "state"] == ["todo", "doing", "done"]
    assert world.cards.get(str(card(world, "ailleurs").id)).moves == []  # on no board, any word is a state


def test_a_boards_cards_are_placed_in_its_columns_with_the_states_they_may_be_moved_to(world):
    world.define(
        "flux",
        '[board]\nname = "Flux"\n[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "doing"\nfrom = ["todo"]\n'
        '[[states]]\nid = "done"\nfrom = ["doing"]\noutcome = "success"\n[[columns]]\nid = "all"\nlabel = "Tout"\n'
        'states = ["todo", "doing"]\n[[columns]]\nid = "end"\nlabel = "Fin"\nstates = ["done"]\n'
        '[[types]]\nid = "carte"\nstates = ["todo", "doing", "done"]\n',
    )
    a, b = card(world, "A", board="flux"), card(world, "B", board="flux")
    world.cards.set_state(str(b.id), "doing")
    card(world, "ailleurs")
    on = world.cards.on_board("flux")
    assert on.board == "flux" and on.total == 2 and on.strays == []
    assert [
        (c.id, c.label, c.count, [(ln.state, ln.label, ln.start, [p.card.title for p in ln.cards]) for ln in c.lanes]) for c in on.columns
    ] == [
        ("all", "Tout", 2, [("todo", "À faire", True, ["A"]), ("doing", "doing", False, ["B"])]),
        ("end", "Fin", 0, [("done", "done", False, [])]),
    ]

    def offered(p):  # the moves a card is shown: those its board admits, and those it refuses
        return [m.state for m in p.moves if not m.refused], [m.state for m in p.moves if m.refused]

    assert offered(on.columns[0].lanes[0].cards[0]) == (["doing"], ["done"]) and offered(on.columns[0].lanes[1].cards[0]) == (
        ["todo", "done"],
        [],
    )
    # `doing` is gone, and `todo` is entered only from `done`: B is a stray, which may still go back to where its type is born
    world.define(
        "flux",
        '[board]\nname = "Flux"\n[[states]]\nid = "todo"\nfrom = ["done"]\n[[states]]\nid = "done"\nfrom = ["todo"]\n'
        'outcome = "success"\n[[types]]\nid = "carte"\nstates = ["todo", "done"]\n',
    )
    on = world.cards.on_board("flux")
    assert [(p.card.title, offered(p)) for p in on.strays] == [("B", (["todo"], ["done"]))] and a.id in [
        p.card.id for p in on.columns[0].lanes[0].cards
    ]
    assert world.cards.set_state(str(b.id), "todo").state == "todo"
    assert kind_of(lambda: world.cards.on_board("absent")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_a_state_is_a_word_and_a_card_must_exist(world):
    c = card(world)
    assert kind_of(lambda: world.cards.set_state(str(c.id), "")) == (Kind.INVALID, "STATE")
    assert kind_of(lambda: world.cards.set_state("9", "x")) == (Kind.NOT_FOUND, "UNKNOWN")


# ---- archive


def test_an_archived_card_keeps_its_journal_which_says_who_archived_it_and_why(world):
    c = card(world, state="cadrage")
    a = world.cards.archive(str(c.id), Caller("session", "id-0007"), reason="  en double  ")
    assert (a.id, a.title, a.state, a.archived_at) == (c.id, c.title, "cadrage", a.updated_at) and a.archived_at
    d = world.cards.get(str(c.id))
    assert d.card.archived_at == a.archived_at
    assert [(e.kind, e.actor, e.text) for e in d.journal] == [
        ("created", "director", c.title),
        ("state", "director", "cadrage"),
        ("archived", "id-0007", "en double"),
    ]
    assert card(world).id == 2  # a number is never given twice


def test_an_archived_card_leaves_the_default_lists_and_its_board(world):
    world.add_board("self", "cadrage")
    kept, gone = card(world, "Gardée", board="self"), card(world, "Rangée", board="self")
    world.cards.archive(str(gone.id))
    listing = world.cards.list()
    assert [c.title for c in listing.cards] == ["Gardée"] and listing.total == 1
    assert [c.title for c in world.cards.list(archived=True).cards] == ["Rangée"]
    assert [c.title for c in world.cards.list(archived=None).cards] == ["Rangée", "Gardée"]
    on = world.cards.on_board("self")
    assert on.total == 1 and [p.card.id for p in on.columns[0].lanes[0].cards] == [kept.id]


def test_archiving_is_idempotent_and_keeps_the_first_archiving(world):
    c = str(card(world).id)
    first = world.cards.archive(c, reason="premier")
    again = world.cards.archive(c, Caller("session", "id-0002"), reason="second")
    assert again.archived_at == first.archived_at
    assert [(e.kind, e.text) for e in world.cards.get(c).journal if e.kind == "archived"] == [("archived", "premier")]


def test_an_archived_card_no_longer_changes_state(world):
    c = str(card(world, state="cadrage").id)
    world.cards.archive(c)
    assert kind_of(lambda: world.cards.set_state(c, "livree")) == (Kind.REFUSED, "ARCHIVED")
    assert kind_of(lambda: world.cards.set_state(c, "cadrage")) == (Kind.REFUSED, "ARCHIVED")  # the same word too: nothing moves
    assert world.cards.get(c).card.state == "cadrage" and len(world.cards.get(c).journal) == 3


def test_a_card_that_owns_sessions_is_archived_and_still_shows_them(world):
    c = card(world)
    world.sessions.tell(Tell(name="orch", text="x", start=Start(owner=f"card:{c.id}")))
    world.cards.archive(str(c.id))  # nothing is destroyed: `card:1` still answers, and nothing is stopped
    assert [s.name for s in world.cards.get(str(c.id)).sessions] == ["orch"] and not world.agent.stopped
    assert kind_of(lambda: world.cards.archive("9")) == (Kind.NOT_FOUND, "UNKNOWN")


def test_the_migration_that_brings_archiving_keeps_every_card_and_archives_none(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V2)])
    old.db.execute("INSERT INTO cards (title, created_at, updated_at, requester_kind) VALUES ('Ancienne', 't', 't', 'director')")
    del old
    [c] = CardStore(open_ledger(path)).listed()
    assert (c.title, c.archived_at) == ("Ancienne", None)


# ---- its type

TYPED = (
    '[board]\nname = "Flux"\n[[states]]\nid = "todo"\n[[states]]\nid = "doing"\nfrom = ["todo"]\n[[states]]\nid = "done"\n'
    'outcome = "success"\n[[states]]\nid = "dropped"\noutcome = "failure"\n'
    '[[types]]\nid = "evolution"\nstates = ["todo", "doing", "done", "dropped"]\nfrom = { done = ["doing"] }\n'
    '[[types]]\nid = "vite"\nlabel = "Vite"\nstates = ["todo", "done", "dropped"]\n'
)


def test_a_card_is_of_the_type_named_born_at_its_paths_first_state(world):
    world.define("flux", TYPED)
    assert (card(world, board="flux").type, card(world, board="flux", type="vite").type) == ("evolution", "vite")
    assert kind_of(lambda: card(world, board="flux", type="bug")) == (Kind.INVALID, "TYPE")
    assert kind_of(lambda: card(world, type="vite")) == (Kind.INVALID, "TYPE")  # a card with no board has no type
    world.define("nu", '[board]\nname = "Nu"\n[[states]]\nid = "todo"\n')
    assert kind_of(lambda: card(world, board="nu")) == (Kind.REFUSED, "NO_TYPE")


def test_a_card_moves_along_its_types_path(world):
    world.define("flux", TYPED)
    e, v = str(card(world, board="flux").id), str(card(world, board="flux", type="vite").id)
    assert kind_of(lambda: world.cards.set_state(e, "done")) == (Kind.REFUSED, "FROM")  # an evolution goes through doing
    assert world.cards.set_state(v, "done").state == "done"  # a vite does not
    assert kind_of(lambda: world.cards.set_state(v, "doing")) == (Kind.REFUSED, "PATH")


def test_a_cards_type_changes_while_its_state_is_on_the_new_path_and_the_journal_says_so(world):
    world.define("flux", TYPED)
    c = str(card(world, board="flux").id)
    assert [(t.type, t.refused) for t in world.cards.get(c).retypes] == [("vite", "")]
    assert world.cards.set_type(c, "vite", Caller("session", "id-0001")).type == "vite"
    assert world.cards.set_type(c, "vite").type == "vite"  # the same again changes nothing
    journal = world.cards.get(c).journal
    assert [(e.kind, e.text, e.actor) for e in journal if e.kind == "type"] == [
        ("type", "evolution", "director"),
        ("type", "vite", "id-0001"),
    ]
    world.cards.set_type(c, "evolution")
    world.cards.set_state(c, "doing")
    refusal_ = refusal(lambda: world.cards.set_type(c, "vite"))
    assert (refusal_.code, refusal_.why) == (
        "PATH",
        "une carte Vite ne passe pas par doing : depuis doing, une carte peut devenir aucun autre type",
    )
    assert kind_of(lambda: world.cards.set_type(c, "bug")) == (Kind.INVALID, "TYPE")
    assert kind_of(lambda: world.cards.set_type(c, "Deux mots")) == (Kind.INVALID, "TYPE")
    assert kind_of(lambda: world.cards.set_type(str(card(world).id), "vite")) == (Kind.INVALID, "TYPE")  # no board, no type
    world.cards.archive(c)
    assert kind_of(lambda: world.cards.set_type(c, "evolution")) == (Kind.REFUSED, "ARCHIVED")
    assert world.cards.get(c).retypes == [] and world.cards.get(c).moves == []


def test_a_card_at_a_state_of_success_or_failure_has_finished(world):
    world.define("flux", TYPED)
    c = str(card(world, board="flux", type="vite").id)
    assert world.cards.get(c).outcome == ""
    world.cards.set_state(c, "dropped")
    assert world.cards.get(c).outcome == "failure"
    placed = world.cards.on_board("flux").columns[3].lanes[0].cards[0]
    assert (placed.card.id, placed.outcome) == (int(c), "failure")
    assert world.cards.get(str(card(world).id)).outcome == ""  # no board: in progress, whatever its word


def test_a_card_off_its_type_is_a_stray_moved_by_the_board_alone_and_may_take_any_type(world):
    world.define("flux", TYPED)
    c = card(world, board="flux")
    world.cards.set_state(str(c.id), "doing")
    world.define("flux", TYPED.replace('id = "evolution"', 'id = "evo"'))  # its type renamed: the card is off its type
    on = world.cards.on_board("flux")
    assert [p.card.id for p in on.strays] == [c.id] and all(not ln.cards for col in on.columns for ln in col.lanes)
    assert [m.state for m in world.cards.get(str(c.id)).moves if not m.refused] == ["todo", "done", "dropped"]  # the board's `from`
    assert world.cards.set_type(str(c.id), "vite").type == "vite"  # though doing is off its path: any type, once off its type
    assert [p.card.id for p in world.cards.on_board("flux").strays] == [c.id]  # a vite at doing: off its path, still a stray
    assert world.cards.set_state(str(c.id), "todo").state == "todo"  # back where a vite is born
    assert [p.card.id for p in world.cards.on_board("flux").columns[0].lanes[0].cards] == [c.id]


# ---- the exploration by type


def test_every_boards_types_count_their_cards_by_outcome(world):
    world.define("flux", TYPED)
    world.add_board("self", "todo", "done")
    _, v, w = (str(card(world, board="flux", type=t).id) for t in ("evolution", "vite", "vite"))
    world.cards.set_state(v, "done")
    world.cards.set_state(w, "dropped")
    gone = card(world, board="flux")
    world.cards.archive(str(gone.id))  # archived: not counted
    card(world)  # on no board
    flux, self_ = world.cards.types().boards
    assert (flux.board, flux.name, self_.board) == ("flux", "Flux", "self")
    assert [(c.type.id, c.in_progress, c.success, c.failure) for c in flux.types] == [("evolution", 1, 0, 0), ("vite", 0, 1, 1)]
    assert flux.off_type == 0 and world.cards.types().unboarded == 1
    world.define("flux", TYPED.replace('id = "evolution"', 'id = "evo"'))  # its type renamed: e is off its type
    assert world.cards.types().boards[0].off_type == 1  # e, an evolution
    assert [c.id for c in world.cards.list(board="flux", type="vite").cards] == [int(w), int(v)]
    assert world.cards.list(board="flux", type="vite").total == 2
