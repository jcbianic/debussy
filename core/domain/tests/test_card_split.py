"""The split (ADR 0069): a card still in its birth state is cut into two to twenty sub-cards, in one transaction, on its board. A sub-card keeps
its parent's number from its birth. Through the interface, on an in-memory ledger."""

import pytest

from conftest import seen_of
from debussy.card import SCHEMA_V17, Change, Decide, NewCard, Split, SubCard
from debussy.card.store import CardStore
from debussy.kernel.caller import DIRECTOR, Caller, engine
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import Start, Tell

BOARD = """
[board]
name = "Découpage"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types]]
id = "spike"
label = "Essai"

[[states]]
id = "framing"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"

[[states]]
id = "closed"
end = "failure"
"""


@pytest.fixture
def cut(world):
    world.define("cut", SEALED)
    world.mother = world.cards.create(NewCard(title="Regrouper", board="cut")).id
    return world


def pieces(*titles):
    return Split(cards=[SubCard(title=t) for t in titles])


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


def kinds(w, card):
    return [x.kind for x in w.journal.page(f"card:{card}").lines]


def bodies(w, name):
    return [m.body for m in w.sessions.get(name).messages]


def test_a_card_is_cut_into_consecutive_sub_cards_that_know_their_parent(cut):
    made = cut.cards.split(
        "1", Split(cards=[SubCard(title="Lien", brief="Le moteur."), SubCard(title="Rendu", type="spike"), SubCard(title="Cycle")])
    )
    assert [c.id for c in made] == [2, 3, 4]
    assert [c.parent for c in made] == [1, 1, 1]
    assert [cut.cards.get(str(n)).card.parent for n in (1, 2, 3, 4)] == [0, 1, 1, 1]
    assert CardStore(cut.ledger).sub_cards(1) == [2, 3, 4]
    assert [(c.title, c.brief, c.type, c.state, c.board) for c in made] == [
        ("Lien", "Le moteur.", "work", "framing", "cut"),
        ("Rendu", "", "spike", "framing", "cut"),
        ("Cycle", "", "work", "framing", "cut"),
    ]


def test_the_journal_says_the_split_on_the_mother_and_the_birth_on_each_sub_card(cut):
    cut.cards.split("1", pieces("A", "B"))
    split = next(x for x in cut.journal.page("card:1").lines if x.kind == "split")
    assert "2" in split.text and "3" in split.text and split.actor == "director"
    for n in (2, 3):
        created = cut.journal.page(f"card:{n}").lines[0]
        assert (created.kind, created.text) == ("created", "née du découpage de la carte 1")


def test_the_sub_cards_handlers_start_in_order_and_the_mother_s_is_told(cut):
    cut.cards.split("1", pieces("A", "B", "C"))
    assert [bool(cut.cards.get(str(n)).handler) for n in (2, 3, 4)] == [True, True, True]
    assert any("découpée" in b and "2" in b and "4" in b for b in bodies(cut, "card-1"))


def test_the_mother_s_own_handler_is_not_told_of_what_it_did_itself(cut):
    mine = Caller("session", cut.cards.get("1").handler.id)
    before = len(bodies(cut, "card-1"))
    cut.cards.split("1", pieces("A", "B"), mine)
    assert len(bodies(cut, "card-1")) == before
    assert next(x for x in cut.journal.page("card:1").lines if x.kind == "split").actor == mine.ref


def test_all_or_nothing(cut):
    e = refusal(lambda: cut.cards.split("1", Split(cards=[SubCard(title="A"), SubCard(title="B", type="inconnu")])))
    assert e.kind == Kind.INVALID
    assert cut.cards.list().total == 1 and "split" not in kinds(cut, 1)
    assert cut.cards.split("1", pieces("A", "B"))[0].id == 2  # the failed attempt consumed no number


@pytest.mark.parametrize("n", [0, 1, 21])
def test_two_to_twenty_sub_cards_are_asked_for(cut, n):
    e = refusal(lambda: cut.cards.split("1", pieces(*[f"S{i}" for i in range(n)])))
    assert (e.kind, e.code) == (Kind.INVALID, "SPLIT_COUNT") and "2 à 20" in e.why
    assert cut.cards.list().total == 1


def test_twenty_sub_cards_are_the_most(cut):
    assert len(cut.cards.split("1", pieces(*[f"S{i}" for i in range(20)]))) == 20


def test_a_sub_card_needs_a_title(cut):
    assert refusal(lambda: cut.cards.split("1", pieces("A", " "))).kind == Kind.INVALID


def test_a_sub_card_is_not_cut_again(cut):
    cut.cards.split("1", pieces("A", "B"))
    e = refusal(lambda: cut.cards.split("2", pieces("x", "y")))
    assert (e.kind, e.code) == (Kind.REFUSED, "HAS_PARENT") and "carte 1" in e.why


def test_a_card_is_cut_once(cut):
    cut.cards.split("1", pieces("A", "B"))
    e = refusal(lambda: cut.cards.split("1", pieces("x", "y")))
    assert (e.kind, e.code) == (Kind.REFUSED, "ALREADY_SPLIT")


def test_a_card_whose_sub_cards_are_archived_is_still_cut(cut):
    cut.cards.split("1", pieces("A", "B"))
    cut.cards.set("2", Change.archived())
    cut.cards.set("3", Change.archived())
    assert refusal(lambda: cut.cards.split("1", pieces("x", "y"))).code == "ALREADY_SPLIT"


def test_a_card_past_its_birth_state_is_not_cut(cut):
    cut.cards.set("1", Change.to_state("build"))
    e = refusal(lambda: cut.cards.split("1", pieces("A", "B")))
    assert (e.kind, e.code) == (Kind.REFUSED, "NOT_AT_BIRTH") and "build" in e.why and "framing" in e.why


def test_an_archived_card_is_not_cut(cut):
    cut.cards.set("1", Change.archived())
    assert refusal(lambda: cut.cards.split("1", pieces("A", "B"))).kind == Kind.REFUSED


def test_a_card_on_no_board_is_not_cut(world):
    world.cards.create(NewCard(title="Seule"))
    e = refusal(lambda: world.cards.split("1", pieces("A", "B")))
    assert (e.kind, e.code) == (Kind.REFUSED, "NO_BOARD")


def test_the_handler_of_another_card_is_refused(cut):
    cut.cards.create(NewCard(title="Autre", board="cut"))
    other = Caller("session", cut.cards.get("2").handler.id)
    e = refusal(lambda: cut.cards.split("1", pieces("A", "B"), other))
    assert (e.kind, e.code) == (Kind.REFUSED, "NOT_YOURS")
    assert cut.cards.list().total == 2


def test_a_steward_or_a_session_of_no_card_or_the_engine_is_refused(cut):
    steward = cut.sessions.tell(Tell(name="maitre", text="x", start=Start(owner="board:cut", cwd="/w")))
    free = cut.sessions.tell(Tell(name="libre", text="x", start=Start(cwd="/w")))
    for caller in (Caller("session", steward.session), Caller("session", free.session), engine("sweep")):
        e = refusal(lambda caller=caller: cut.cards.split("1", pieces("A", "B"), caller))
        assert e.kind == Kind.REFUSED and e.code in ("NOT_YOURS", "DIRECTOR_ONLY")
    assert cut.cards.list().total == 1


def test_the_director_cuts_any_card(cut):
    assert len(cut.cards.split("1", pieces("A", "B"), DIRECTOR)) == 2


def test_the_migration_gives_the_cards_of_before_no_parent_and_an_index_for_the_others(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(SCHEMA_V17)], migrate=True)
    old.db.execute("INSERT INTO cards (title, created_at, updated_at, requester_kind) VALUES ('Avant', 't', 't', 'director')")
    del old
    ledger = open_ledger(path, migrate=True)
    store = CardStore(ledger)
    assert (c := store.card(1)) and c.parent == 0 and store.sub_cards(1) == []
    sql = ledger.db.execute("SELECT sql FROM sqlite_master WHERE name = 'cards_parent'").fetchone()[0]
    assert "WHERE parent != 0" in sql


# ----------------------------------------------------------------------------------------------------- reading the split (T1.3)


def test_a_card_that_was_not_cut_has_no_split(cut):
    assert cut.cards.get("1").split is None


def test_the_mother_and_each_sub_card_read_the_same_split(cut):
    cut.cards.split("1", Split(cards=[SubCard(title="Lien"), SubCard(title="Rendu", type="spike"), SubCard(title="Cycle")]))
    cut.cards.set("3", Change.to_state("build"))
    for n in (1, 2, 4):
        s = cut.cards.get(str(n)).split
        assert (s.parent, s.title) == (1, "Regrouper")
        assert [(x.id, x.title, x.state, x.column, x.outcome) for x in s.cards] == [
            (2, "Lien", "framing", "framing", ""),  # a board that names no column has one per state
            (3, "Rendu", "build", "build", ""),
            (4, "Cycle", "framing", "framing", ""),
        ]
        assert (s.done, s.total, s.waiting) == (0, 3, 0)
    assert {x.word for x in cut.cards.get("1").split.cards} <= {"running", "queued", "unstarted", "idle", "manual", "failed", "paused"}


def test_a_sub_card_at_any_end_state_is_done_whatever_its_outcome(cut):
    cut.cards.split("1", pieces("A", "B", "C"))
    cut.cards.set("2", Change.to_state("done"))
    cut.cards.set("3", Change.to_state("closed"))
    s = cut.cards.get("1").split
    assert [x.outcome for x in s.cards] == ["success", "failure", ""]
    assert (s.done, s.total) == (2, 3)


def test_an_archived_sub_card_leaves_the_counts_and_keeps_its_parent(cut):
    cut.cards.split("1", pieces("A", "B", "C"))
    cut.cards.set("2", Change.to_state("done"))
    cut.cards.set("2", Change.archived())
    s = cut.cards.get("1").split
    assert [x.id for x in s.cards] == [3, 4] and (s.done, s.total) == (0, 2)
    assert cut.cards.get("2").card.parent == 1


def test_a_sub_card_is_waiting_when_its_activity_asks_or_awaits():
    from debussy.card.model import split_counts

    assert split_counts([("", "running"), ("", "asks"), ("", "awaits"), ("success", "done"), ("failure", "done")]) == (2, 5, 2)
    assert split_counts([]) == (0, 0, 0)


def test_a_sub_card_s_opening_message_names_its_mother_and_where_to_read_her(cut):
    cut.cards.split("1", Split(cards=[SubCard(title="Lien"), SubCard(title="Rendu")]))
    brief = bodies(cut, "card-2")[0]
    assert "carte mère" in brief and "1 « Regrouper »" in brief and "debussy card show --id 1" in brief
    assert "carte mère" not in " ".join(bodies(cut, "card-1"))


# ----------------------------------------------------------------------------------------------------- drawing the split on the board (T2.1)

COLUMNS = (
    BOARD.replace('[[states]]\nid = "build"', '[[states]]\nid = "build"\n\n[[states]]\nid = "review"\nwhen = { children = "ended" }')
    + """
[[types]]
id = "short"
label = "Court"
states = ["framing", "done"]

[[columns]]
id = "before"
label = "Avant"
states = ["framing"]

[[columns]]
id = "during"
label = "Pendant"
states = ["build", "review"]

[[columns]]
id = "after"
label = "Après"
states = ["done", "closed"]
"""
)


@pytest.fixture
def drawn(world):
    """Card 1 cut into 2, 3 and 4, on a board of three columns; card 5 is no one's."""
    world.define("cut", COLUMNS)
    world.cards.create(NewCard(title="Regrouper", board="cut"))
    world.cards.split("1", pieces("Lien", "Rendu", "Cycle"))
    world.cards.create(NewCard(title="Seule", board="cut"))
    return world


def placed(on):
    """Every card the board shows, by number, each with where: (column, state, "at" for a state's own list, "group" for a halo)."""
    seen = []
    for col in on.columns:
        for s in col.states:
            seen += [(p.card.id, col.id, s.state, "at") for p in s.cards]
        for g in col.groups:
            seen += [(p.card.id, col.id, p.card.state, "group") for p in g.cards]
    return seen + [(p.card.id, "", p.card.state, "stray") for p in on.strays]


def test_a_board_with_no_split_is_drawn_as_before(world):
    world.define("cut", COLUMNS)
    for t in ("A", "B"):
        world.cards.create(NewCard(title=t, board="cut"))
    world.cards.set("2", Change.to_state("build"))
    on = world.cards.reads.on_board("cut")
    assert on.splits == [] and all(c.groups == [] and all(s.grouped == 0 for s in c.states) for c in on.columns)
    assert sorted(placed(on)) == [(1, "before", "framing", "at"), (2, "during", "build", "at")]
    assert [c.count for c in on.columns] == [1, 1, 0]


def test_the_mother_opens_her_group_in_her_column_and_the_sub_cards_follow_where_they_stand(drawn):
    drawn.cards.set("3", Change.to_state("build"))
    drawn.cards.set("4", Change.to_state("review"))
    on = drawn.cards.reads.on_board("cut")
    assert sorted(placed(on)) == [
        (1, "before", "framing", "group"),
        (2, "before", "framing", "group"),
        (3, "during", "build", "group"),
        (4, "during", "review", "group"),
        (5, "before", "framing", "at"),
    ]
    before, during, after = on.columns
    assert [(g.parent, g.here, [p.card.id for p in g.cards]) for g in before.groups] == [
        (1, 1, [1, 2])
    ]  # the mother first: she is not counted in `here`
    assert [(g.parent, g.here, [p.card.id for p in g.cards]) for g in during.groups] == [(1, 2, [3, 4])]  # by number, not by recency
    assert after.groups == []
    assert [[s.grouped for s in c.states] for c in on.columns] == [[1], [1, 1], [0, 0]]
    assert [c.count for c in on.columns] == [3, 2, 0]  # a column counts the cards at its states, grouped or not, the mother's among them
    assert [[len(s.cards) for s in c.states] for c in on.columns] == [
        [1],
        [0, 0],
        [0, 0],
    ]  # only card 5 is left to its state; the mother is in her group


def test_the_split_says_its_counts_and_the_columns_it_spans(drawn):
    drawn.cards.set("3", Change.to_state("review"))
    drawn.cards.set("4", Change.to_state("done"))
    (s,) = drawn.cards.reads.on_board("cut").splits
    assert (s.parent, s.title, s.done, s.total, s.waiting) == (1, "Regrouper", 1, 3, 0)
    assert [x.id for x in s.cards] == [2, 3, 4]
    assert s.columns == ["before", "during"]  # her own column and her grouped members', in the board's order, not the end state's
    assert drawn.cards.get("1").split.columns == []  # a card's own page has no use of them


def test_a_sub_card_at_an_end_state_is_not_grouped_but_is_counted(drawn):
    drawn.cards.set("3", Change.to_state("done"))
    drawn.cards.set("4", Change.to_state("closed"))
    on = drawn.cards.reads.on_board("cut")
    assert sorted(placed(on)) == [
        (1, "before", "framing", "group"),
        (2, "before", "framing", "group"),
        (3, "after", "done", "at"),
        (4, "after", "closed", "at"),
        (5, "before", "framing", "at"),
    ]
    assert [s.grouped for s in on.columns[2].states] == [0, 0]
    assert (on.splits[0].done, on.splits[0].total, on.splits[0].columns) == (2, 3, ["before"])


def test_a_split_whose_mother_ended_or_was_archived_is_not_drawn(drawn):
    drawn.cards.set("3", Change.to_state("build"))
    drawn.cards.set("1", Change.to_state("done"))
    on = drawn.cards.reads.on_board("cut")
    assert on.splits == [] and {k for *_, k in placed(on)} == {"at"} and all(c.groups == [] for c in on.columns)
    drawn.cards.set("1", Change.to_state("framing"))
    drawn.cards.set("1", Change.archived())
    on = drawn.cards.reads.on_board("cut")
    assert on.splits == [] and all(c.groups == [] for c in on.columns) and 1 not in [p[0] for p in placed(on)]


def test_an_archived_sub_card_is_neither_drawn_nor_counted(drawn):
    drawn.cards.set("2", Change.archived())
    on = drawn.cards.reads.on_board("cut")
    assert 2 not in [p[0] for p in placed(on)]
    assert (on.splits[0].total, [x.id for x in on.splits[0].cards]) == (2, [3, 4])


def test_a_split_none_of_whose_members_is_read_is_not_drawn(drawn):
    on = drawn.cards.reads.on_board("cut", query="Seule")
    assert on.splits == [] and placed(on) == [(5, "before", "framing", "at")]
    assert drawn.cards.reads.on_board("cut", only=[5]).splits == []


def test_the_counts_are_the_split_s_whatever_is_searched_or_asked_for(drawn):
    drawn.cards.set("3", Change.to_state("build"))
    drawn.cards.set("4", Change.to_state("build"))
    for on in (drawn.cards.reads.on_board("cut", query="Cycle"), drawn.cards.reads.on_board("cut", only=[4])):
        assert [p[0] for p in placed(on)] == [4]
        (s,) = on.splits
        assert (s.total, s.done, [x.id for x in s.cards], s.columns) == (3, 0, [2, 3, 4], ["before", "during"])
        (g,) = on.columns[1].groups
        assert (g.here, [p.card.id for p in g.cards]) == (2, [4])  # k of M here: k counts the members at the column, read or not
        assert on.columns[1].states[0].grouped == 2
        assert on.columns[0].groups == [] and on.columns[0].states[0].grouped == 1  # one member there, none read: no group to draw


def test_a_member_the_board_no_longer_declares_a_state_of_is_a_stray_and_is_not_grouped(drawn):
    drawn.cards.set("3", Change.to_state("review"))
    drawn.define("cut", COLUMNS.replace('"build", "review"', '"build"').replace('[[states]]\nid = "review"\n', ""))
    on = drawn.cards.reads.on_board("cut")
    assert [p for p in placed(on) if p[3] == "stray"] == [(3, "", "review", "stray")]
    assert on.columns[1].groups == [] and on.splits[0].total == 3
    assert 3 not in [p.card.id for c in on.columns for g in c.groups for p in g.cards]


def test_two_splits_are_drawn_each_with_its_own_group_and_no_card_twice(drawn):
    drawn.cards.split("5", pieces("Un", "Deux"))
    on = drawn.cards.reads.on_board("cut")
    assert [s.parent for s in on.splits] == [1, 5]
    assert [(g.parent, g.here, [p.card.id for p in g.cards]) for g in on.columns[0].groups] == [(1, 3, [1, 2, 3, 4]), (5, 2, [5, 6, 7])]
    ids = [p[0] for p in placed(on)]
    assert sorted(ids) == [1, 2, 3, 4, 5, 6, 7] and len(ids) == len(set(ids))


def test_the_mother_alone_read_opens_a_group_of_her_own_and_is_counted(drawn):
    drawn.cards.set("3", Change.to_state("build"))
    on = drawn.cards.reads.on_board("cut", only=[1, 3])  # a sub-card is read elsewhere: the split is drawn
    assert [(g.parent, g.here, [p.card.id for p in g.cards]) for g in on.columns[0].groups] == [(1, 2, [1])]
    assert on.columns[0].states[0].cards == [] and on.columns[0].count == 3 and [p.card.id for p in on.columns[1].groups[0].cards] == [3]
    assert [s.parent for s in on.splits] == [1] and on.splits[0].columns == ["before", "during"]
    assert drawn.cards.reads.on_board("cut", only=[1]).splits == []  # the mother alone read draws nothing: no member is read


def test_the_mother_is_where_she_stands_and_not_with_her_sub_cards(drawn):
    drawn.cards.set("3", Change.to_state("build"))
    drawn.cards.set("1", Change.to_state("build"))
    on = drawn.cards.reads.on_board("cut")
    assert [(g.here, [p.card.id for p in g.cards]) for g in on.columns[0].groups] == [(2, [2, 4])]
    assert [(g.here, [p.card.id for p in g.cards]) for g in on.columns[1].groups] == [(1, [1, 3])]
    assert on.columns[1].count == 2 and on.splits[0].columns == ["before", "during"]


def test_a_mother_off_her_path_stays_an_ordinary_card(drawn):
    drawn.ledger.db.execute("UPDATE cards SET state='build' WHERE id=1")  # a mother left there by a board of before card 573
    drawn.define("cut", COLUMNS.replace('"build", "review"', '"review"').replace('[[states]]\nid = "build"\n\n', ""))
    on = drawn.cards.reads.on_board("cut")
    assert [p for p in placed(on) if p[0] == 1] == [(1, "", "build", "stray")]
    assert [g.parent for g in on.columns[0].groups] == [1] and [p.card.id for p in on.columns[0].groups[0].cards] == [2, 3, 4]


# ---------------------------------------------------------------------------------------- { children = "ended" } (ADR 0069, D7)

SEALED = BOARD.replace('[[states]]\nid = "done"', '[[states]]\nid = "validation"\nwhen = { children = "ended" }\n\n[[states]]\nid = "done"')


@pytest.fixture
def sealed(world):
    world.define("cut", SEALED)
    world.mother = world.cards.create(NewCard(title="Regrouper", board="cut")).id
    return world


def test_a_parent_card_enters_a_state_that_asks_its_sub_cards_ended_only_when_each_is_at_an_end_state(sealed):
    sealed.cards.split("1", pieces("A", "B", "C", "D"))
    sealed.cards.set("2", Change.to_state("done"))
    sealed.cards.set("3", Change.to_state("closed"))  # an end state of failure counts as ended
    sealed.cards.set("4", Change.to_state("validation"))  # 5 stays behind: the mother is between them, not yet brought to this gate
    err = refusal(lambda: sealed.cards.set("1", Change.to_state("validation")))
    assert (err.kind, err.code) == (Kind.REFUSED, "CONDITION")
    assert err.why.startswith("pour entrer dans validation, il faut que toutes ses sous-cartes soient terminées : ")
    sealed.cards.set("4", Change.to_state("done"))
    sealed.cards.set("5", Change.to_state("done"))
    assert sealed.cards.set("1", Change.to_state("validation")).state == "validation"


def test_the_parent_card_is_shown_why_it_may_not_enter_that_state_yet(sealed):
    sealed.cards.split("1", pieces("A", "B"))
    sealed.cards.set("3", Change.to_state("validation"))  # 2 stays behind: the mother is not brought to the gate
    moves = {m.state: m.refused for m in sealed.cards.get("1").moves}
    assert "toutes ses sous-cartes" in moves["validation"]
    sealed.cards.set("2", Change.to_state("done"))  # the last one at work is at the gate: the mother is brought to it
    assert stands(sealed) == "validation"


def test_a_card_with_no_sub_card_enters_that_state_and_an_archived_sub_card_is_not_waited_for(sealed):
    sealed.cards.create(NewCard(title="Seule", board="cut"))
    assert sealed.cards.set("2", Change.to_state("validation")).state == "validation"
    sealed.cards.split("1", pieces("A", "B"))
    sealed.cards.set("3", Change.to_state("done"))
    sealed.cards.set("4", Change.to_state("done"))
    sealed.cards.set("4", Change.archived())
    sealed.cards.set("3", Change.archived())
    assert sealed.cards.set("1", Change.to_state("validation")).state == "validation"


def woke(w, card="card-1"):
    return [b for b in bodies(w, card) if "est ouverte" in b and "sous-cartes" in b]


def test_the_handler_of_the_parent_card_is_woken_once_when_the_last_sub_card_ends(sealed):
    sealed.cards.split("1", pieces("A", "B", "C"))
    sealed.cards.set("2", Change.to_state("done"))
    sealed.cards.set("3", Change.to_state("closed"))
    assert woke(sealed) == []
    sealed.cards.set("4", Change.to_state("done"))  # the move itself tells it: no pass needed
    assert len(woke(sealed)) == 1 and "debussy card show --id 1" in woke(sealed)[0]
    sealed.cards.sweep()
    sealed.cards.set("4", Change.to_state("done"))
    assert len(woke(sealed)) == 1  # once


def test_a_parent_card_put_aside_is_woken_by_the_pass_once_it_resumes(sealed):
    sealed.cards.split("1", pieces("A", "B"))
    sealed.cards.set("1", Change.aside())
    sealed.cards.set("2", Change.to_state("done"))
    sealed.cards.set("3", Change.to_state("done"))
    sealed.cards.sweep()
    assert woke(sealed) == []
    sealed.cards.set("1", Change.aside(on=False))
    sealed.cards.sweep()
    assert len(woke(sealed)) == 1
    sealed.cards.sweep()
    assert len(woke(sealed)) == 1


def test_a_parent_card_that_ended_or_has_no_sub_card_is_never_woken(sealed):
    sealed.cards.split("1", pieces("A", "B"))
    sealed.cards.create(NewCard(title="Seule", board="cut"))
    sealed.cards.set("1", Change.to_state("done"))
    sealed.cards.set("2", Change.to_state("done"))
    sealed.cards.set("3", Change.to_state("done"))
    sealed.cards.set("4", Change.to_state("done"))
    sealed.cards.sweep()
    assert woke(sealed) == [] and woke(sealed, "card-4") == []


def finish(w, ids):
    for n in ids:
        w.cards.set(str(n), Change.to_state("done"))
        w.clock()


def test_a_sub_card_at_an_end_is_counted_and_grouped_never_but_among_the_ten_shown_once(drawn):
    from debussy.card import Cards

    finish(drawn, [2, 3])  # two of the three sub-cards end first (the oldest of the end state)
    others = [drawn.cards.create(NewCard(title=f"X{i}", board="cut")).id for i in range(Cards.ENDED_SHOWN + 1)]
    finish(drawn, others)  # 11 newer cards ended: the board cuts at ten, in the default order (the highest numbers first)
    on = drawn.cards.reads.on_board("cut")
    done = next(s for c in on.columns for s in c.states if s.state == "done")
    assert done.total == Cards.ENDED_SHOWN + 3 and [p.card.id for p in done.cards] == sorted(others, reverse=True)[: Cards.ENDED_SHOWN]
    assert on.splits and on.splits[0].total == 3 and on.splits[0].done == 2  # the cut cards still count for the split
    assert [p for p in placed(on) if p[0] in (2, 3)] == []  # past the ten: not drawn, in no group either
    kept = drawn.cards.create(NewCard(title="Z", board="cut")).id
    drawn.cards.set("1", Change.to_state("framing"))
    for n in (2, 3):
        drawn.cards.set(str(n), Change.to_state("framing"))  # back in progress, they are grouped as before
    assert {p[0] for p in placed(drawn.cards.reads.on_board("cut")) if p[0] in (2, 3)} == {2, 3} and kept


def test_a_split_all_of_whose_sub_cards_ended_beyond_the_cut_is_still_drawn_while_its_mother_works(drawn):
    from debussy.card import Cards

    finish(drawn, [2, 3, 4])
    others = [drawn.cards.create(NewCard(title=f"Y{i}", board="cut")).id for i in range(Cards.ENDED_SHOWN + 1)]
    finish(drawn, others)
    on = drawn.cards.reads.on_board("cut")
    assert not {2, 3, 4} & {p[0] for p in placed(on)}
    assert [s.parent for s in on.splits] == [1]
    assert [s.parent for s in drawn.cards.reads.on_board("cut", query="Y1").splits] == []  # a search that finds none of them: no banner
    assert [s.parent for s in drawn.cards.reads.on_board("cut", query="Lien").splits] == [1]


# ---------------------------------------------------------------------------------------- [split] parent (ADR 0069, card 163)

MOTHERS = """
[board]
name = "Mères"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types]]
id = "large"
label = "Large"
handler = "card-handler"
states = ["framing", "go", "delivered"]
from = { delivered = ["framing", "go"] }

[[states]]
id = "framing"

[[states]]
id = "go"

[[states]]
id = "build"

[[states]]
id = "delivered"
when = { children = "ended" }

[[states]]
id = "closed"
end = "success"

[split]
parent = "large"
"""


@pytest.fixture
def mothers(world):
    world.define("cut", MOTHERS)
    world.mother = world.cards.create(NewCard(title="Regrouper", board="cut")).id
    return world


def lines(w, card, kind):
    return [x for x in w.journal.page(f"card:{card}").lines if x.kind == kind]


def test_a_board_that_declares_a_parent_type_gives_it_to_the_card_it_splits(mothers):
    mothers.cards.split("1", pieces("A", "B"))
    assert mothers.cards.get("1").type.id == "large"
    assert [x.text for x in lines(mothers, 1, "type")] == ["large"]
    assert kinds(mothers, 1).index("type") < kinds(mothers, 1).index("split")


def test_the_mother_s_handler_is_told_its_new_type_in_the_split_message(mothers):
    before = len(bodies(mothers, "card-1"))
    mothers.cards.split("1", pieces("A", "B"))
    told = bodies(mothers, "card-1")[before:]
    assert len(told) == 1 and "découpée en 2 sous-cartes" in told[0] and "« Large » (`large`)" in told[0]


def test_a_split_that_fails_leaves_the_mother_s_type(mothers):
    e = refusal(lambda: mothers.cards.split("1", Split(cards=[SubCard(title="A"), SubCard(title="B", type="inconnu")])))
    assert e.kind == Kind.INVALID
    assert mothers.cards.list().total == 1 and mothers.cards.get("1").type.id == "work"
    assert "type" not in kinds(mothers, 1) and "split" not in kinds(mothers, 1)


def test_a_parent_type_whose_path_misses_the_mother_s_state_refuses_the_split(world):
    world.define(
        "cut",
        MOTHERS.replace(
            'states = ["framing", "go", "delivered"]\nfrom = { delivered = ["framing", "go"] }', 'states = ["go", "delivered"]'
        ),
    )
    world.cards.create(NewCard(title="Regrouper", board="cut"))
    before = kinds(world, 1)
    e = refusal(lambda: world.cards.split("1", pieces("A", "B")))
    assert (e.kind, e.code) == (Kind.REFUSED, "PATH") and "ne se découpe pas à cet état" in e.why
    assert kinds(world, 1) == before and world.cards.get("1").type.id == "work" and world.cards.list().total == 1


def test_a_mother_already_of_the_parent_type_is_not_retyped(mothers):
    mothers.cards.set("1", Change.to_type("large"))
    mothers.cards.split("1", pieces("A", "B"))
    assert [x.text for x in lines(mothers, 1, "type")] == ["large"]  # the one of a change of type
    assert not any("désormais" in b and "découpée" in b for b in bodies(mothers, "card-1"))


def test_a_board_without_split_cuts_as_before(cut):
    cut.cards.split("1", pieces("A", "B"))
    assert cut.cards.get("1").type.id == "work" and lines(cut, 1, "type") == []


def test_the_last_sub_card_to_end_wakes_the_mother_for_delivered_once(mothers):
    mothers.cards.split("1", pieces("A", "B"))
    mothers.cards.set("2", Change.to_state("closed"))
    assert woke(mothers) == []
    mothers.cards.set("3", Change.to_state("closed"))
    assert len(woke(mothers)) == 1 and "« delivered »" in woke(mothers)[0]
    mothers.cards.sweep()
    assert len(woke(mothers)) == 1
    mothers.cards.set("1", Change.to_state("go"))
    assert mothers.cards.set("1", Change.to_state("delivered")).state == "delivered"


# ---------------------------------------------------------------------------------- { children = { decision } } (card 274)

ONGOING = """
[board]
name = "En cours"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[types]]
id = "large"
label = "Large"
handler = "card-handler"
states = ["framing", "go", "ongoing", "done"]
from = { ongoing = ["framing", "go"], done = ["ongoing"] }
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[states]]
id = "framing"

[[states]]
id = "go"
from = ["framing"]
when = { decision = "framing" }

[[states]]
id = "ongoing"
from = ["go"]
when = [{ decision = "framing" }, { children = { decision = "framing" } }]

[[states]]
id = "done"
end = "success"

[split]
parent = "large"
"""


@pytest.fixture
def framed(world, tmp_path):
    world.define("cut", ONGOING)
    world.mother = world.cards.create(NewCard(title="Regrouper", board="cut")).id
    world.tmp = tmp_path
    return world


def frame(w, card):
    """The card's framing deposited and the Director's Go on it."""
    f = w.tmp / f"framing-{card}.md"
    f.write_text("cadrage")
    w.cards.deposits.deposit(str(card), "framing", [f], DIRECTOR)
    w.cards.write(str(card), Decide(decision="framing", option="go", note="", seen=seen_of(w.cards, card)), DIRECTOR)


def mother_in_go(w, *titles):
    w.cards.split("1", pieces(*titles))
    frame(w, 1)
    frame(w, 2)
    w.cards.set("2", Change.to_state("go"))  # a mother does not go ahead of her sub-cards (card 573)
    w.cards.set("1", Change.to_state("go"))


def test_a_mother_enters_ongoing_only_once_her_go_is_green_and_each_sub_card_is_framed(framed):
    mother_in_go(framed, "A", "B")
    err = refusal(lambda: framed.cards.set("1", Change.to_state("ongoing")))
    assert (err.kind, err.code) == (Kind.REFUSED, "BOUNDS")  # 3 is not even framed, so not past `framing`
    frame(framed, 3)
    framed.cards.set("3", Change.to_state("go"))
    for n in ("2", "3"):
        framed.cards.set(n, Change.to_state("ongoing"))
    assert framed.cards.set("1", Change.to_state("ongoing")).state == "ongoing"


def test_a_sub_card_that_redeposits_its_framing_after_its_go_no_longer_counts(framed):
    mother_in_go(framed, "A", "B")
    frame(framed, 3)
    framed.cards.set("3", Change.to_state("go"))
    framed.cards.set("2", Change.to_state("ongoing"))  # 3 stays at its go: the mother is between them, not yet brought to ongoing
    f = framed.tmp / "again.md"
    f.write_text("cadrage revu")
    framed.cards.deposits.deposit("3", "framing", [f], DIRECTOR)
    err = refusal(lambda: framed.cards.set("1", Change.to_state("ongoing")))
    assert (err.kind, err.code) == (Kind.REFUSED, "CONDITION")
    assert "3 ne l'a pas" in err.why
    frame(framed, 3)  # a new verdict: it counts again
    assert framed.cards.set("1", Change.to_state("ongoing")).state == "ongoing"


def test_an_archived_sub_card_leaves_the_count(framed):
    mother_in_go(framed, "A", "B")
    framed.cards.set("3", Change.archived())
    framed.cards.set("2", Change.to_state("ongoing"))
    assert framed.cards.set("1", Change.to_state("ongoing")).state == "ongoing"


def test_a_go_on_a_mother_does_not_tell_her_that_the_gate_of_her_sub_cards_opened(framed):
    framed.cards.split("1", pieces("A", "B"))
    f = framed.tmp / "m.md"
    f.write_text("cadrage")
    framed.cards.deposits.deposit("1", "framing", [f], DIRECTOR)
    framed.cards.write("1", Decide(decision="framing", option="go", note="", seen=seen_of(framed.cards, 1)), DIRECTOR)
    told = [b for b in bodies(framed, "card-1") if b.startswith("Décision")]
    assert told and all("ongoing" not in b for b in told)


def test_the_board_page_reads_the_journals_of_the_sub_cards_at_once(framed, monkeypatch):
    from debussy.journal import Journal

    calls = []
    real = Journal.of_each

    def spy(self, owners, kinds=None, actor=None):
        calls.append(list(owners))
        return real(self, owners, kinds, actor)

    monkeypatch.setattr(Journal, "of_each", spy)

    def reads(kids):
        calls.clear()
        framed.cards.reads.on_board("cut")
        return len([o for o in calls if any(k in o for k in kids)]), len(calls)

    framed.cards.split("1", pieces("A", "B"))
    few = reads(["card:2", "card:3"])
    framed.cards.create(NewCard(title="Autre", board="cut"))
    made = framed.cards.split("4", pieces(*[f"S{i}" for i in range(20)]))
    for k in made:
        frame(framed, k.id)
    many = reads([f"card:{k.id}" for k in made])
    assert few[0] >= 1 and many == (few[0], few[1])


def reunited_by(w, state):
    return [b for b in woke(w) if f"« {state} »" in b]


def test_the_go_of_the_last_sub_card_wakes_the_mother_who_stays_in_go(framed):
    mother_in_go(framed, "A", "B")
    frame(framed, 2)
    assert reunited_by(framed, "ongoing") == []
    frame(framed, 3)  # a Go moves no card: the decision itself tells the mother
    assert len(reunited_by(framed, "ongoing")) == 1 and framed.cards.get("1").card.state == "go"
    framed.cards.sweep()
    assert len(reunited_by(framed, "ongoing")) == 1  # once


# ---------------------------------------------------------------------------------------- a mother has a gate to be reunited at (card 418)
# A board whose `[split] parent` has none is refused by its grammar (test_board_model): the split meets the rule on a board with no `[split]`.


@pytest.mark.proves("418:C5")
def test_a_card_is_not_cut_when_its_mother_would_have_no_gate_reading_her_sub_cards_ahead(world):
    world.define("cut", BOARD)
    world.cards.create(NewCard(title="Regrouper", board="cut"))
    err = refusal(lambda: world.cards.split("1", pieces("A", "B")))
    assert (err.kind, err.code) == (Kind.REFUSED, "NO_REUNION")
    assert "Découpage" in err.why and "work" in err.why and "framing" in err.why
    assert CardStore(world.ledger).sub_cards(1) == []
    assert world.cards.list(board="cut").total == 1
    assert world.cards.get("1").type.id == "work"
    assert not {"type", "split"} & set(kinds(world, 1))


# ---------------------------------------------------------------------------------------- the bounds of a mother (card 573)


@pytest.fixture
def bounded(sealed):
    """Card 1 cut into 2 and 3, both at `build`, and the mother with them."""
    sealed.cards.split("1", pieces("A", "B"))
    for n in ("2", "3"):
        sealed.cards.set(n, Change.to_state("build"))
    sealed.cards.set("1", Change.to_state("build"))
    return sealed


@pytest.mark.proves("573:C5")
@pytest.mark.parametrize("to", ["framing", "validation"])
def test_a_mother_is_refused_a_state_outside_her_sub_cards_and_nothing_is_written(bounded, to):
    before = kinds(bounded, 1)
    err = refusal(lambda: bounded.cards.set("1", Change.to_state(to)))
    assert (err.kind, err.code) == (Kind.REFUSED, "BOUNDS")
    assert "build (2, 3)" in err.why
    assert bounded.cards.get("1").card.state == "build" and kinds(bounded, 1) == before


@pytest.mark.proves("573:C6")
def test_a_mother_may_still_be_closed_and_is_still_refused_validation_by_her_condition(bounded):
    bounded.cards.set("3", Change.to_state("validation"))  # inside her bounds now: only her own condition refuses
    assert refusal(lambda: bounded.cards.set("1", Change.to_state("validation"))).code == "CONDITION"
    bounded.cards.set("1", Change.to_state("closed"))
    assert bounded.cards.get("1").card.state == "closed"


def test_a_mother_none_of_whose_sub_cards_is_at_work_is_not_bounded(bounded):
    for n in ("2", "3"):
        bounded.cards.set(n, Change.to_state("closed"))
    bounded.cards.set("1", Change.to_state("framing"))
    assert bounded.cards.get("1").card.state == "framing"


# ------------------------------------------------------------------------- the mother brought back into her bounds (card 573, T2)

CLAMPED = """
[board]
name = "Bornées"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"
states = ["framing", "go", "plan", "implement", "review", "validation", "delivered", "closed"]
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.decisions]]
id = "verdict"
label = "Verdict"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[types]]
id = "large"
label = "Large"
handler = "card-handler"
states = ["framing", "go", "plan", "implement", "review", "validation", "delivered", "closed"]
from = { delivered = ["framing", "go", "plan", "implement", "review", "validation"] }
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.decisions]]
id = "verdict"
label = "Verdict"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[states]]
id = "framing"

[[states]]
id = "go"

[[states]]
id = "plan"

[[states]]
id = "implement"

[[states]]
id = "review"

[[states]]
id = "validation"

[[states]]
id = "delivered"
when = { children = "ended" }

[[states]]
id = "closed"
end = "success"

[split]
parent = "large"
"""


@pytest.fixture
def clamped(world):
    world.define("cut", CLAMPED)
    world.cards.create(NewCard(title="Regrouper", board="cut"))
    world.cards.split("1", pieces("A", "B"))  # the mother is 1, her sub-cards 2 and 3
    return world


def put_at(w, **states):
    """Each card at its state by a direct write of the ledger: how a board stood before the bounds (card 573)."""
    for n, s in states.items():
        w.ledger.db.execute("UPDATE cards SET state=? WHERE id=?", (s, int(n[1:])))


def stands(w, card=1):
    return w.ledger.db.execute("SELECT state FROM cards WHERE id=?", (card,)).fetchone()[0]


def moves(w, card):
    return [(e.actor, e.text, dict(e.data)) for e in w.journal.of(f"card:{card}") if e.kind == "state"]


@pytest.mark.proves("573:C1")
def test_the_pass_brings_back_a_mother_that_went_ahead_of_her_sub_cards_and_says_who_is_at_the_bound(clamped):
    put_at(clamped, c1="go", c2="plan", c3="validation")
    clamped.cards.sweep()
    assert stands(clamped) == "plan"
    assert moves(clamped, 1)[-1] == (engine("clamp"), "plan", {"children": "2"})
    clamped.cards.sweep()
    assert len(moves(clamped, 1)) == 2  # idempotent: the birth and the one bringing back


@pytest.mark.proves("573:C2")
def test_a_sub_card_that_moves_brings_the_mother_with_it_with_no_pass(clamped):
    put_at(clamped, c1="plan", c2="plan", c3="validation")
    clamped.cards.set("2", Change.to_state("implement"))
    assert stands(clamped) == "implement"


@pytest.mark.proves("573:C3")
def test_a_sub_card_that_falls_back_leaves_the_mother_until_all_are_below(clamped):
    put_at(clamped, c1="review", c2="review", c3="validation")
    clamped.cards.set("2", Change.to_state("implement"))
    assert stands(clamped) == "review"  # the other is still beyond
    clamped.cards.set("3", Change.to_state("implement"))
    assert stands(clamped) == "implement"


def test_a_sub_card_at_an_end_is_no_bound(clamped):
    put_at(clamped, c1="go", c2="closed", c3="plan")
    clamped.cards.sweep()
    assert stands(clamped) == "plan"


def test_archiving_the_sub_card_furthest_behind_brings_the_mother_up_and_the_one_furthest_ahead_down(clamped):
    put_at(clamped, c1="plan", c2="plan", c3="validation")
    clamped.cards.set("2", Change.archived())
    assert stands(clamped) == "validation"
    clamped.cards.set("2", Change.archived(on=False))
    assert stands(clamped) == "validation"  # back among her bounds: she stays where she is
    clamped.cards.set("3", Change.archived())
    assert stands(clamped) == "plan"


def test_a_mother_whose_bound_is_off_her_path_stays_where_she_is(world):
    world.define(
        "cut",
        CLAMPED.replace(
            'states = ["framing", "go", "plan", "implement", "review", "validation", "delivered", "closed"]\nfrom = { delivered = ["framing", "go", "plan", "implement", "review", "validation"] }',
            'states = ["framing", "go", "delivered", "closed"]\nfrom = { delivered = ["framing", "go"] }',
        ),
    )
    world.cards.create(NewCard(title="Regrouper", board="cut"))
    world.cards.split("1", pieces("A", "B"))
    put_at(world, c1="go", c2="plan", c3="validation")
    world.cards.sweep()
    assert stands(world) == "go" and len(moves(world, 1)) == 1


@pytest.mark.proves("573:C7")
def test_the_reunion_is_told_once_and_the_mother_enters_delivered_from_where_she_was_brought_back(clamped):
    put_at(clamped, c1="go", c2="plan", c3="validation")
    clamped.cards.sweep()
    clamped.cards.set("2", Change.to_state("closed"))  # the last one at work is at validation: so is the mother now
    assert stands(clamped) == "validation"
    clamped.cards.set("3", Change.to_state("closed"))
    clamped.cards.sweep()
    assert len([b for b in bodies(clamped, "card-1") if "« delivered »" in b]) == 1
    assert stands(clamped) == "validation"
    assert clamped.cards.set("1", Change.to_state("delivered")).state == "delivered"


def test_a_mother_brought_back_to_a_state_that_wakes_is_not_woken_there(clamped):
    woken_at: list[str] = []

    def tell(text, caller):
        woken_at.append(text)
        return True

    clamped.cards._pass._wake = lambda board, state: tell if state == "plan" else None
    put_at(clamped, c1="go", c2="plan", c3="validation")
    clamped.cards.sweep()
    clamped.cards.sweep()  # the first brings her back, the next would wake her
    assert stands(clamped) == "plan"
    assert [t for t in woken_at if "La requête 1 " in t] == []  # she did not enter it: the sub-card that did is woken
    assert any("La requête 2 " in t for t in woken_at)


def test_the_bringing_back_does_not_ask_what_the_state_asks_to_enter(world):
    world.define(
        "cut", CLAMPED.replace('id = "plan"', 'id = "plan"\nwhen = { decision = "verdict" }')
    )  # `plan` asks a decision the mother never took
    world.cards.create(NewCard(title="Regrouper", board="cut"))
    world.cards.split("1", pieces("A", "B"))
    put_at(world, c1="go", c2="plan", c3="validation")
    world.cards.sweep()
    assert stands(world) == "plan"
