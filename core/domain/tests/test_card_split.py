"""The split (ADR 0068): a card still in its birth state is cut into two to five sub-cards, in one transaction, on its board. A sub-card keeps
its parent's number from its birth. Through the interface, on an in-memory ledger."""

import pytest

from debussy.card import SCHEMA_V17, NewCard, Split, SubCard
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
orchestrator = "card-orchestrator"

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
    world.define("cut", BOARD)
    world.mother = world.cards.create(NewCard(title="Regrouper", board="cut")).id
    return world


def pieces(*titles):
    return Split(cards=[SubCard(title=t) for t in titles])


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


def kinds(w, card):
    return [x.kind for x in w.cards.journal(card=str(card)).lines]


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
    split = next(x for x in cut.cards.journal(card="1").lines if x.kind == "split")
    assert "2" in split.text and "3" in split.text and split.actor == "director"
    for n in (2, 3):
        created = cut.cards.journal(card=str(n)).lines[0]
        assert (created.kind, created.text) == ("created", "née du découpage de la carte 1")


def test_the_sub_cards_orchestrators_start_in_order_and_the_mother_s_is_told(cut):
    cut.cards.split("1", pieces("A", "B", "C"))
    assert [bool(cut.cards.get(str(n)).orchestrator) for n in (2, 3, 4)] == [True, True, True]
    assert any("découpée" in b and "2" in b and "4" in b for b in bodies(cut, "card-1"))


def test_the_mother_s_own_orchestrator_is_not_told_of_what_it_did_itself(cut):
    mine = Caller("session", cut.cards.get("1").orchestrator.id)
    before = len(bodies(cut, "card-1"))
    cut.cards.split("1", pieces("A", "B"), mine)
    assert len(bodies(cut, "card-1")) == before
    assert next(x for x in cut.cards.journal(card="1").lines if x.kind == "split").actor == mine.ref


def test_all_or_nothing(cut):
    e = refusal(lambda: cut.cards.split("1", Split(cards=[SubCard(title="A"), SubCard(title="B", type="inconnu")])))
    assert e.kind == Kind.INVALID
    assert cut.cards.list().total == 1 and "split" not in kinds(cut, 1)
    assert cut.cards.split("1", pieces("A", "B"))[0].id == 2  # the failed attempt consumed no number


@pytest.mark.parametrize("n", [0, 1, 6])
def test_two_to_five_sub_cards_are_asked_for(cut, n):
    e = refusal(lambda: cut.cards.split("1", pieces(*[f"S{i}" for i in range(n)])))
    assert (e.kind, e.code) == (Kind.INVALID, "SPLIT_COUNT") and "2 à 5" in e.why
    assert cut.cards.list().total == 1


def test_five_sub_cards_are_the_most(cut):
    assert len(cut.cards.split("1", pieces(*"abcde"))) == 5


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
    cut.cards.archive("2")
    cut.cards.archive("3")
    assert refusal(lambda: cut.cards.split("1", pieces("x", "y"))).code == "ALREADY_SPLIT"


def test_a_card_past_its_birth_state_is_not_cut(cut):
    cut.cards.set_state("1", "build")
    e = refusal(lambda: cut.cards.split("1", pieces("A", "B")))
    assert (e.kind, e.code) == (Kind.REFUSED, "NOT_AT_BIRTH") and "build" in e.why and "framing" in e.why


def test_an_archived_card_is_not_cut(cut):
    cut.cards.archive("1")
    assert refusal(lambda: cut.cards.split("1", pieces("A", "B"))).kind == Kind.REFUSED


def test_a_card_on_no_board_is_not_cut(world):
    world.cards.create(NewCard(title="Seule"))
    e = refusal(lambda: world.cards.split("1", pieces("A", "B")))
    assert (e.kind, e.code) == (Kind.REFUSED, "NO_BOARD")


def test_the_orchestrator_of_another_card_is_refused(cut):
    cut.cards.create(NewCard(title="Autre", board="cut"))
    other = Caller("session", cut.cards.get("2").orchestrator.id)
    e = refusal(lambda: cut.cards.split("1", pieces("A", "B"), other))
    assert (e.kind, e.code) == (Kind.REFUSED, "NOT_YOURS")
    assert cut.cards.list().total == 2


def test_a_master_or_a_session_of_no_card_or_the_engine_is_refused(cut):
    master = cut.sessions.tell(Tell(name="maitre", text="x", start=Start(owner="board:cut", cwd="/w")))
    free = cut.sessions.tell(Tell(name="libre", text="x", start=Start(cwd="/w")))
    for caller in (Caller("session", master.session), Caller("session", free.session), engine("sweep")):
        e = refusal(lambda caller=caller: cut.cards.split("1", pieces("A", "B"), caller))
        assert e.kind == Kind.REFUSED and e.code in ("NOT_YOURS", "DIRECTOR_ONLY")
    assert cut.cards.list().total == 1


def test_the_director_cuts_any_card(cut):
    assert len(cut.cards.split("1", pieces("A", "B"), DIRECTOR)) == 2


def test_the_migration_gives_the_cards_of_before_no_parent_and_an_index_for_the_others(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(SCHEMA_V17)])
    old.db.execute("INSERT INTO cards (title, created_at, updated_at, requester_kind) VALUES ('Avant', 't', 't', 'director')")
    del old
    ledger = open_ledger(path)
    store = CardStore(ledger)
    assert (c := store.card(1)) and c.parent == 0 and store.sub_cards(1) == []
    sql = ledger.db.execute("SELECT sql FROM sqlite_master WHERE name = 'cards_parent'").fetchone()[0]
    assert "WHERE parent != 0" in sql


# ----------------------------------------------------------------------------------------------------- reading the split (T1.3)


def test_a_card_that_was_not_cut_has_no_split(cut):
    assert cut.cards.get("1").split is None


def test_the_mother_and_each_sub_card_read_the_same_split(cut):
    cut.cards.split("1", Split(cards=[SubCard(title="Lien"), SubCard(title="Rendu", type="spike"), SubCard(title="Cycle")]))
    cut.cards.set_state("3", "build")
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
    cut.cards.set_state("2", "done")
    cut.cards.set_state("3", "closed")
    s = cut.cards.get("1").split
    assert [x.outcome for x in s.cards] == ["success", "failure", ""]
    assert (s.done, s.total) == (2, 3)


def test_an_archived_sub_card_leaves_the_counts_and_keeps_its_parent(cut):
    cut.cards.split("1", pieces("A", "B", "C"))
    cut.cards.set_state("2", "done")
    cut.cards.archive("2")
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


# ---------------------------------------------------------------------------------------- { children = "ended" } (ADR 0068, D7)

SEALED = BOARD.replace('[[states]]\nid = "done"', '[[states]]\nid = "validation"\nwhen = { children = "ended" }\n\n[[states]]\nid = "done"')


@pytest.fixture
def sealed(world):
    world.define("cut", SEALED)
    world.mother = world.cards.create(NewCard(title="Regrouper", board="cut")).id
    return world


def test_a_parent_card_enters_a_state_that_asks_its_sub_cards_ended_only_when_each_is_at_an_end_state(sealed):
    sealed.cards.split("1", pieces("A", "B", "C"))
    sealed.cards.set_state("2", "done")
    sealed.cards.set_state("3", "closed")  # an end state of failure counts as ended
    err = refusal(lambda: sealed.cards.set_state("1", "validation"))
    assert (err.kind, err.code) == (Kind.REFUSED, "CONDITION")
    assert err.why == "pour entrer dans validation, il faut que toutes ses sous-cartes soient terminées : 4 est en cours"
    sealed.cards.set_state("4", "done")
    assert sealed.cards.set_state("1", "validation").state == "validation"


def test_the_parent_card_is_shown_why_it_may_not_enter_that_state_yet(sealed):
    sealed.cards.split("1", pieces("A", "B"))
    moves = {m.state: m.refused for m in sealed.cards.get("1").moves}
    assert "toutes ses sous-cartes" in moves["validation"]
    sealed.cards.set_state("2", "done")
    sealed.cards.set_state("3", "done")
    assert {m.state: m.refused for m in sealed.cards.get("1").moves}["validation"] == ""


def test_a_card_with_no_sub_card_enters_that_state_and_an_archived_sub_card_is_not_waited_for(sealed):
    sealed.cards.create(NewCard(title="Seule", board="cut"))
    assert sealed.cards.set_state("2", "validation").state == "validation"
    sealed.cards.split("1", pieces("A", "B"))
    sealed.cards.set_state("3", "done")
    sealed.cards.set_state("4", "done")
    sealed.cards.archive("4")
    sealed.cards.archive("3")
    assert sealed.cards.set_state("1", "validation").state == "validation"


def woke(w, card="card-1"):
    return [b for b in bodies(w, card) if "terminées" in b and "sous-cartes" in b]


def test_the_orchestrator_of_the_parent_card_is_woken_once_when_the_last_sub_card_ends(cut):
    cut.cards.split("1", pieces("A", "B", "C"))
    cut.cards.set_state("2", "done")
    cut.cards.set_state("3", "closed")
    assert woke(cut) == []
    cut.cards.set_state("4", "done")  # the move itself tells it: no pass needed
    assert len(woke(cut)) == 1 and "debussy card show --id 1" in woke(cut)[0]
    cut.cards.sweep()
    cut.cards.set_state("4", "done")
    assert len(woke(cut)) == 1  # once


def test_a_parent_card_put_aside_is_woken_by_the_pass_once_it_resumes(cut):
    cut.cards.split("1", pieces("A", "B"))
    cut.cards.pause("1")
    cut.cards.set_state("2", "done")
    cut.cards.set_state("3", "done")
    cut.cards.sweep()
    assert woke(cut) == []
    cut.cards.resume("1")
    cut.cards.sweep()
    assert len(woke(cut)) == 1
    cut.cards.sweep()
    assert len(woke(cut)) == 1


def test_a_parent_card_that_ended_or_has_no_sub_card_is_never_woken(cut):
    cut.cards.split("1", pieces("A", "B"))
    cut.cards.create(NewCard(title="Seule", board="cut"))
    cut.cards.set_state("1", "done")
    cut.cards.set_state("2", "done")
    cut.cards.set_state("3", "done")
    cut.cards.set_state("4", "done")
    cut.cards.sweep()
    assert woke(cut) == [] and woke(cut, "card-4") == []
