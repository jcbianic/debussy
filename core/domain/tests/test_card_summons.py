"""What the pass tells about a card, as data (`Summons`) and how it is told (`Pass.deliver`). The producers are pure and decide on what
they are given: no ledger, no agent. The contract of the telling, once per entry and retried by the next pass when it was refused, is
proven here once, through the interface, for the proof it keeps here (a card's place in a line; an entry told to a stage steward is Board's, `test_board_stage_notices.py`)."""

from dataclasses import dataclass

from debussy import ids
from debussy.board import SetCapacity
from debussy.card import SCHEMA_V15, SCHEMA_V16, Change, NewCard
from debussy.card import model as d
from debussy.card.store import CardStore
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger


def before_the_rekey(path):
    """The ledger as the migration under test leaves it: opened to the entry before the rekey, which rewrites the keys of what it cites."""
    return Ledger(path, MIGRATIONS[: MIGRATIONS.index(ids.SCHEMA_V2)], migrate=True)


LANDING = """
[board]
name = "Livraison"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "build"

[[states]]
id = "landing"
"""


@dataclass(frozen=True)
class Posting:
    """What a board gives a steward as its post, as Card reads it (`card.board.Posting`)."""

    role: str
    brief: str
    tunable: bool = False
    after: int = 0
    pruning: bool = False
    archiving: bool = False
    threshold: int = 0
    pool: int = 0
    stalled: int = 0
    tries: int = 2


def card(id, state="staging", at="2026-11-10T10:00:00Z", title="T"):
    return d.CardEntry(title, "", id=id, board="b", state=state, state_at=at)


# ---------------------------------------------------------------------------------------------------------- the producers, pure


def test_a_card_in_line_is_told_its_rank_once_and_one_told_already_or_put_aside_is_not():
    cards = {1: card(1, "landing"), 2: card(2, "landing"), 3: card(3, "landing"), 4: card(4, "landing")}
    lines = {"landing": d.lined(1, [(i, c.state_at) for i, c in cards.items()])}
    told = {3: ("landing", cards[3].state_at)}
    out = d.announced(cards, lines, told, aside=[4])
    assert [s.card.id for s in out] == [2]  # 1 holds the place, 3 was told, 4 is aside
    assert "n° 1" in out[0].text and "la carte 1 y a sa place" in out[0].text
    assert out[0].proof == d.Proof("line", ("landing", cards[2].state_at))


def test_a_card_told_it_waits_is_told_its_turn_once_it_has_a_place():
    c = card(1, "landing")
    lines = {"landing": d.lined(1, [(1, c.state_at)])}
    (turn,) = d.announced({1: c}, lines, {1: ("landing", c.state_at)}, aside=[])
    assert turn.text.startswith("À toi") and turn.proof == d.Proof("line", None)
    assert d.announced({1: c}, lines, {}, aside=[]) == []  # never told it waited: no turn to announce


# --------------------------------------------------------------------------------------------------------------------- deliver


def test_a_summons_is_proved_only_once_told_and_the_next_pass_tells_what_the_pause_refused(world):
    world.define("land", LANDING)
    world.boards.set_capacity("land", SetCapacity(value=1, state="landing"))
    a, b = (world.cards.create(NewCard(title="Une carte", board="land")).id for _ in range(2))
    world.cards.set(str(a), Change.to_state("landing"))
    world.paused = True
    world.cards.set(str(b), Change.to_state("landing"))  # its rank is refused by the pause
    world.sweep()

    def ranks():
        try:
            return [m for m in (m.body for m in world.sessions.get(f"card-{b}").messages) if "n°" in m]
        except Exception:  # no session yet: nothing told
            return []

    assert ranks() == []
    world.paused = False
    world.sweep()
    assert len(ranks()) == 1 and "n° 1" in ranks()[0]
    world.sweep()
    assert len(ranks()) == 1  # proved: not told again


# ------------------------------------------------------------------------------------------------ wakes and watches, as data


def test_a_card_in_a_state_that_wakes_someone_is_told_to_them_once_per_entry_in_the_order_they_entered():
    a, b = card(2, at="2026-11-10T09:00:00Z"), card(1, at="2026-11-10T10:00:00Z")
    asked: list[str] = []

    def wake(state):
        asked.append(state)
        return (lambda text, caller: True) if state == "staging" else None

    out = d.woken("b", [b, a, card(3, "build")], {}, wake)
    assert [s.card.id for s in out] == [2, 1] and out[0].proof == d.Proof("wake", ("staging", a.state_at))
    assert "La requête 2" in out[0].text and out[0].wake is not None
    assert sorted(asked) == ["build", "staging"]  # each state asked once
    assert d.woken("b", [a], {2: ("staging", a.state_at)}, wake) == []


# ----------------------------------------------------------------------------------------------------------------- one table


TEMPO = """
[board]
name = "Tempo"

[[types]]
id = "work"

[[states]]
id = "build"

[[states]]
id = "staging"
steward = "promoter"

"""


def test_a_state_that_names_a_stage_steward_and_wakes_a_post_tells_both(world):
    world.define("tempo", TEMPO)
    woken: list[str] = []

    def tell(text, caller):
        woken.append(text)
        return True

    world.cards._pass._wake = lambda board, state: tell if state == "staging" else None
    n = world.cards.create(NewCard(title="Une carte", board="tempo")).id
    world.cards.set(str(n), Change.to_state("staging"))
    world.sweep()
    world.sweep()
    promoter = [a for a in world.assignments.list(owner="board:tempo").assignments if a.role == "promoter"]
    said = [m.body for m in world.sessions.get(promoter[0].current.id).messages if f"carte {n}" in m.body]
    assert len(said) == 1 and len(woken) == 1  # each told once: neither hid the other, neither repeats


def test_the_migration_copies_what_was_told_and_a_stage_row_stands_for_a_wake_too(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(SCHEMA_V15)], migrate=True)
    for i in (1, 2, 3):
        old.db.execute("INSERT INTO cards (title, created_at, updated_at, requester_kind) VALUES (?, 't', 't', 'director')", (f"C{i}",))
    old.db.execute("INSERT INTO card_in_line (card_id, state, state_at) VALUES (1, 'landing', 'a')")
    old.db.execute("INSERT INTO card_stage_told (card_id, state, state_at) VALUES (2, 'staging', 'b')")
    old.db.execute("INSERT INTO card_watch (card_id, watcher) VALUES (3, 'task-x-1')")
    old.db.execute("INSERT INTO card_watch_told (card_id, since) VALUES (3, 'c')")
    del old
    store = CardStore(before_the_rekey(path))
    assert store.told("line", [1, 2, 3]) == {1: ("landing", "a")}
    assert store.told("stage", [1, 2, 3]) == {2: ("staging", "b")}
    assert store.told("wake", [1, 2, 3]) == {2: ("staging", "b")}
    assert store.told("watch", [1, 2, 3]) == {3: ("c",)}
    assert [tuple(r) for r in store._db.execute("SELECT card_id, watcher FROM card_watch")] == [
        (3, "task-x-1")
    ]  # its keeper is not what was told: kept as it was


def test_the_tables_card_told_replaces_are_dropped_and_what_it_holds_stays(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(SCHEMA_V16)], migrate=True)
    old.db.execute("INSERT INTO cards (title, created_at, updated_at, requester_kind) VALUES ('C', 't', 't', 'director')")
    old.db.execute("INSERT INTO card_told (card_id, kind, key) VALUES (1, 'line', '[\"landing\", \"a\"]')")
    del old
    ledger = open_ledger(path, migrate=True)
    tables = {r[0] for r in ledger.db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"card_in_line", "card_stage_told", "card_watch_told"}.isdisjoint(tables) and "card_told" in tables
    assert CardStore(ledger).told("line", [1]) == {1: ("landing", "a")}


# ------------------------------------------------------------------------------------- the parent card's wake, as data (ADR 0069)


def open_gate(id="delivered", label="Livrée", what="toutes ses sous-cartes terminées"):
    return (id, label, what)


def test_a_mother_is_told_once_when_a_gate_that_reads_her_sub_cards_opens_and_the_message_names_it():
    mother = card(1, "go", at="2026-11-10T10:00:00Z", title="Regrouper")
    gate = open_gate("ongoing", "En cours", "toutes ses sous-cartes avec une décision verte « Verdict de cadrage »")
    out = d.reunited([(mother, [gate])], {}, [])
    assert [s.card.id for s in out] == [1] and out[0].proof == d.Proof("children", ("2026-11-10T10:00:00Z", "ongoing"))
    assert out[0].wake is None
    assert out[0].text == (
        "La gate « En cours » de ta carte 1 « Regrouper » est ouverte : toutes ses sous-cartes avec une décision verte "
        "« Verdict de cadrage ». Relis-la : `debussy card show --id 1`."
    )
    assert d.reunited([(mother, [gate])], {1: out[0].proof.key or ()}, []) == []  # told already: not again


def test_a_mother_is_told_again_for_the_next_gate_once_she_has_moved():
    gate = open_gate("ongoing", "En cours", "x")
    told = {1: ("2026-11-10T10:00:00Z", "ongoing")}
    assert d.reunited([(card(1, "go", "2026-11-10T10:00:00Z"), [gate])], told, []) == []
    moved = card(1, "ongoing", "2026-11-10T15:00:00Z")  # a new entry: a new key
    assert [s.card.id for s in d.reunited([(moved, [open_gate()])], told, [])] == [1]


def test_two_gates_open_at_once_are_told_in_one_message_and_never_again():
    mother = card(1, "go", title="Regrouper")
    gates = [open_gate("ongoing", "En cours", "a"), open_gate("delivered", "Livrée", "b")]
    (one,) = d.reunited([(mother, gates)], {}, [])
    assert "« En cours »" in one.text and "« Livrée »" in one.text and one.proof.key == (mother.state_at, "delivered", "ongoing")
    assert d.reunited([(mother, gates[::-1])], {1: one.proof.key or ()}, []) == []  # whatever the order they come in


def test_a_mother_is_told_nothing_while_no_gate_is_open_or_she_is_aside():
    mother = card(1, "go")
    assert d.reunited([(mother, [])], {}, []) == []
    assert d.reunited([(mother, [open_gate()])], {}, [1]) == []  # aside: a later pass tells it once it resumes
    assert [s.card.id for s in d.reunited([(mother, [open_gate()])], {}, [])] == [1]


def test_a_gate_that_shuts_and_opens_again_in_the_same_entry_is_not_told_twice():
    mother, gate = card(1, "go", "2026-11-10T10:00:00Z"), open_gate()
    (first,) = d.reunited([(mother, [gate])], {}, [])
    assert d.reunited([(mother, [])], {1: first.proof.key or ()}, []) == []  # shut
    assert d.reunited([(mother, [gate])], {1: first.proof.key or ()}, []) == []  # open again: the same entry, the same key


# ---- a card at rest that owes a piece is told once (card 461, T2)


def test_an_idle_card_owing_pieces_is_told_once_by_its_key():
    c = card(1, "framing", "2026-11-10T10:00:00Z", title="Le tri")
    owed = [("Verdict de cadrage", "Le cadrage", 7)]
    (one,) = d.owing([(c, owed)], {}, [])
    assert one.proof == d.Proof("owed", ("2026-11-10T10:00:00Z", "7:Le cadrage")) and one.wake is None
    assert one.text == (
        "Ta carte 1 « Le tri » est au repos : « Verdict de cadrage » attend « Le cadrage » déposé après la ligne 7. "
        "Relis-la : `debussy card show --id 1`."
    )
    told = {1: one.proof.key or ()}
    assert d.owing([(c, owed)], told, []) == []  # the same key: nothing again
    assert len(d.owing([(c, [("Verdict de cadrage", "Le cadrage", 9)])], told, [])) == 1  # the journal moved
    assert len(d.owing([(card(1, "framing", "2026-11-10T11:00:00Z"), owed)], told, [])) == 1  # a new entry


def test_a_card_owing_nothing_or_put_aside_is_told_nothing():
    c = card(1)
    assert d.owing([(c, [])], {}, []) == []
    assert d.owing([(c, [("V", "P", 1)])], {}, [1]) == []


def test_the_key_is_the_same_whatever_the_order_of_its_pieces():
    c = card(1)
    a, b = ("V", "A", 1), ("V", "B", 2)
    (one,) = d.owing([(c, [a, b])], {}, [])
    assert d.owing([(c, [b, a])], {1: one.proof.key or ()}, []) == []
    assert one.text.count("attend") == 2
