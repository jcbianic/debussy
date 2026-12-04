"""What the pass tells about a card, as data (`Summons`) and how it is told (`Pass.deliver`). The producers are pure and decide on what
they are given: no ledger, no agent. The contract of the telling, once per entry and retried by the next pass when it was refused, is
proven here once, through the interface, for the two proofs it keeps (a card's place in a line, an entry told to a steward)."""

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


STAGE = Posting(role="promoter", brief="", after=0)
ARCHIVIST = Posting(role="archivist", brief="", archiving=True)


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
    assert out[0].proof == d.Proof("line", ("landing", cards[2].state_at)) and out[0].steward is None


def test_a_card_told_it_waits_is_told_its_turn_once_it_has_a_place():
    c = card(1, "landing")
    lines = {"landing": d.lined(1, [(1, c.state_at)])}
    (turn,) = d.announced({1: c}, lines, {1: ("landing", c.state_at)}, aside=[])
    assert turn.text.startswith("À toi") and turn.proof == d.Proof("line", None)
    assert d.announced({1: c}, lines, {}, aside=[]) == []  # never told it waited: no turn to announce


def stage_of(by_state):
    return lambda state: by_state.get(state)


def test_what_a_steward_reads_of_its_board_is_the_name_never_the_id():
    a = card(1, "staging", at="2026-11-10T09:00:00Z")
    (stage,) = d.staged(
        "ebkzx9", [a], {}, stage_of({"staging": STAGE}), "2026-11-10T11:00:00Z", lambda s: "", lambda n: ["staging"], "Debussy"
    )
    assert stage.steward is not None and stage.steward.title == "Stage Steward de l'état staging du board Debussy"
    assert stage.steward.board == "ebkzx9"  # the address stays the id
    o = Posting(role="watcher", brief="", pool=2)
    (task,) = d.watched("ebkzx9", [(a, "2026-11-10T09:01:00Z", False, "", "")], {}, {}, o, "2026-11-10T10:00:00Z", {}, "Debussy")
    assert task.steward is not None and task.steward.title == "Task Steward 1 du board Debussy"
    assert "ebkzx9" not in d.relief_text("ebkzx9", "task-1", [(1, "T", "staging", "", 0, 0)], "Debussy")


def test_the_stage_steward_is_told_in_the_order_the_cards_entered_what_is_there_and_whence_each_came():
    a, b = card(2, at="2026-11-10T09:00:00Z"), card(1, at="2026-11-10T10:00:00Z")
    out = d.staged("b", [b, a], {}, stage_of({"staging": STAGE}), "2026-11-10T11:00:00Z", lambda s: "", lambda n: ["build", "staging"])
    assert [s.card.id for s in out] == [2, 1]  # by the time they entered, then their number
    assert "venue de `build`" in out[0].text and "Les cartes déjà là : 1." in out[0].text
    assert out[0].steward == d.Steward("b", "stage-b-staging", "Stage Steward de l'état staging du board b", STAGE, "stage:staging")
    assert out[0].proof == d.Proof("stage", ("staging", a.state_at)) and not out[0].archiving


def test_a_card_told_its_entry_is_not_told_again_and_a_state_that_names_no_steward_tells_nothing():
    a = card(1)
    stage = stage_of({"staging": STAGE})
    assert d.staged("b", [a], {1: ("staging", a.state_at)}, stage, "2026-11-10T11:00:00Z", lambda s: "", lambda n: []) == []
    assert d.staged("b", [card(2, "build")], {}, stage, "2026-11-10T11:00:00Z", lambda s: "", lambda n: []) == []
    # entering again is another entry
    again = card(1, at="2026-11-10T10:30:00Z")
    assert len(d.staged("b", [again], {1: ("staging", a.state_at)}, stage, "2026-11-10T11:00:00Z", lambda s: "", lambda n: [])) == 1


def test_a_stage_steward_that_waits_is_told_once_the_card_stayed_long_enough():
    slow = Posting(role="promoter", brief="", after=30)
    c = card(1, at="2026-11-10T10:00:00Z")
    stage = stage_of({"staging": slow})
    assert d.staged("b", [c], {}, stage, "2026-11-10T10:29:00Z", lambda s: "", lambda n: []) == []
    (s,) = d.staged("b", [c], {}, stage, "2026-11-10T10:30:00Z", lambda s: "", lambda n: [])
    assert "depuis 2026-11-10T10:00:00Z" in s.text


def test_the_archivist_is_told_the_data_of_a_finished_card_and_those_summons_count_on_its_budget():
    done = card(1, "prod")
    (s,) = d.staged("b", [done], {}, stage_of({"prod": ARCHIVIST}), "2026-11-10T11:00:00Z", lambda st: "success", lambda n: [])
    assert s.archiving and "livrée" in s.text and s.steward is not None and s.steward.title.startswith("Archiviste")


# --------------------------------------------------------------------------------------------------------------------- deliver


def test_a_summons_is_proved_only_once_told_and_the_next_pass_tells_what_the_pause_refused(world):
    world.define("land", LANDING)
    world.boards.set_capacity("land", SetCapacity(value=1, state="landing"))
    a, b = (world.cards.create(NewCard(title="Une carte", board="land")).id for _ in range(2))
    world.cards.set(str(a), Change.to_state("landing"))
    world.paused = True
    world.cards.set(str(b), Change.to_state("landing"))  # its rank is refused by the pause
    world.cards.sweep()

    def ranks():
        try:
            return [m for m in (m.body for m in world.sessions.get(f"card-{b}").messages) if "n°" in m]
        except Exception:  # no session yet: nothing told
            return []

    assert ranks() == []
    world.paused = False
    world.cards.sweep()
    assert len(ranks()) == 1 and "n° 1" in ranks()[0]
    world.cards.sweep()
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
    assert "La requête 2" in out[0].text and out[0].wake is not None and out[0].steward is None
    assert sorted(asked) == ["build", "staging"]  # each state asked once
    assert d.woken("b", [a], {2: ("staging", a.state_at)}, wake) == []


def test_a_stalled_card_goes_to_its_keeper_else_the_first_task_steward_with_a_place_else_a_new_one():
    o = Posting(role="watcher", brief="", pool=2)
    cards = [(card(i), f"2026-11-10T09:0{i}:00Z", False, "", "") for i in (1, 2, 3, 4, 5)]
    kept = {4: "task-b-1", 5: "task-b-2"}
    out = d.watched("b", cards, {3: ("2026-11-10T09:03:00Z",)}, kept, o, "2026-11-10T10:00:00Z")
    assert [(s.card.id, s.steward.name) for s in out if s.steward] == [(1, "task-b-1"), (2, "task-b-2"), (4, "task-b-1"), (5, "task-b-2")]
    assert [s.card.id for s in out] == [1, 2, 4, 5]  # 3 was told this stop
    assert out[0].proof == d.Proof("watch", (card(1).state_at, "1", "2026-11-10T09:01:00Z"), "task-b-1")
    assert "il y a 59 min" in out[0].text and "Essai 1/2" in out[0].text
    assert out[0].steward is not None and out[0].steward.title == "Task Steward 1 du board b"
    assert [(s.steward.name, s.steward.thread) for s in out if s.steward] == [
        ("task-b-1", "task:1"),
        ("task-b-2", "task:2"),
        ("task-b-1", "task:1"),
        ("task-b-2", "task:2"),
    ]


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
    world.cards.sweep()
    world.cards.sweep()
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
    assert store.watched("") == {3: "task-x-1"}  # its keeper is not what was told: kept as it was


def test_a_stalled_card_with_every_pool_full_gets_a_new_task_steward():
    o = Posting(role="watcher", brief="", pool=1)
    out = d.watched(
        "b",
        [(card(1), "2026-11-10T09:01:00Z", False, "", ""), (card(2), "2026-11-10T09:02:00Z", False, "", "")],
        {},
        {},
        o,
        "2026-11-10T10:00:00Z",
    )
    assert [s.steward.name for s in out if s.steward] == ["task-b-1", "task-b-2"]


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
    assert out[0].steward is None and out[0].wake is None and not out[0].archiving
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
