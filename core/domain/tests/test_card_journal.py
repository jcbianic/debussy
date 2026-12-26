"""A card's journal (`card/journal.py`), read at every scope through the module Journal and Card's reader (ADR 0070): a card's, a board's,
a state's, the instance's; each line as a person reads it (its card, the state the card was at, who wrote it, its role, weight and tone).
On an in-memory ledger shared with `Sessions` and `Boards`; the pure folds are tested on lines made by hand."""

from dataclasses import replace

import pytest

from conftest import seen_of, write_persona
from debussy import card as card_brick
from debussy.agent import AssignmentTell, Birth, NewAgent
from debussy.artifact import Artifact
from debussy.artifact.model import Deposit
from debussy.card import Change, Decide, NewCard, Write
from debussy.card import journal as j
from debussy.card.model import CardEntry, Choice
from debussy.journal import Entry, Journal
from debussy.kernel.caller import DIRECTOR, Caller, engine
from debussy.kernel.clock import shifted
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import Start, Tell

SHIP = """
[board]
name = "Livraison"

[[types]]
id = "work"

[[types.artifacts]]
id = "demo"
label = "La démo"

[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]

[[states]]
id = "todo"
label = "À faire"

[[states]]
id = "build"
label = "Construction"

[[states]]
id = "done"
label = "Livrée"
when = { decision = "validation" }
end = "success"
"""

DECLARED = SHIP.replace(
    '[[states]]\nid = "todo"',
    '''[[types.journal]]
id = "question"
label = "Question"
by = "session"

[[types.journal]]
id = "answer"
label = "Réponse"
by = "director"
answers = "question"

[[types.journal]]
id = "phase"
label = "Phase"

[[states]]
id = "todo"''',
    1,
)

BOB = Caller("session", "id-0001")


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def ship(world):
    world.define("ship", SHIP)
    world.sessions.tell(Tell(name="bob", text="bonjour", start=Start(cwd=".")))
    return world


@pytest.fixture
def declared(world):
    world.define("ship", DECLARED)
    world.sessions.tell(Tell(name="bob", text="bonjour", start=Start(cwd=".")))
    return world


def new(w, title, board="ship", caller=DIRECTOR):
    return str(w.cards.create(NewCard(title=title, board=board), caller).id)


def lines(page):
    return [(int(x.owner.removeprefix("card:")), x.kind, x.text, x.state) for x in page.lines if x.owner.startswith("card:")]


def card_ids(page):
    return {int(x.owner.removeprefix("card:")) for x in page.lines if x.owner.startswith("card:")}


def test_each_line_says_its_card_the_state_it_was_at_and_who_wrote_it(ship, tmp_path):
    c = new(ship, "Le tableau")
    ship.cards.set(c, Change.to_state("build"), BOB)
    f = tmp_path / "demo.gif"
    f.write_text("gif")
    ship.cards.deposits.deposit(c, "demo", [f], BOB)
    ship.cards.write(c, Decide(seen=seen_of(ship.cards, c), decision="validation", option="fix", note="Le bouton manque."), DIRECTOR)
    d = ship.cards.get(c)
    assert [(x.kind, x.state, x.state_label) for x in d.journal] == [
        ("created", "", ""),
        ("state", "todo", "À faire"),
        ("state", "build", "Construction"),
        ("artifact", "build", "Construction"),
        ("decision", "build", "Construction"),
    ]
    created, _, moved, deposited, decided = d.journal
    assert (created.card, created.card_title, created.board, created.actor, created.actor_name) == (
        1,
        "Le tableau",
        "ship",
        "director",
        "director",
    )
    assert (moved.actor, moved.actor_name) == ("id-0001", "bob")
    assert (deposited.text, deposited.artifact, deposited.label, deposited.id) == ("demo.gif", "demo", "La démo", d.artifacts[0].id)
    assert (decided.text, decided.decision, decided.option, decided.green, decided.note) == (
        "Validation : Corriger",
        "validation",
        "fix",
        False,
        "Le bouton manque.",
    )


def test_a_word_its_board_no_longer_declares_is_shown_as_it_is(ship):
    c = str(ship.cards.create(NewCard(title="Sans board", state="draft")).id)
    assert [(x.state, x.state_label) for x in ship.cards.get(c).journal] == [("", ""), ("draft", "draft")]


def test_archiving_and_unarchiving_keep_the_state_the_card_was_at(ship):
    c = new(ship, "Rangée")
    ship.cards.set(c, Change.archived(reason="en double"), DIRECTOR)
    ship.cards.set(c, Change.archived(on=False, reason="pas en double"), DIRECTOR)
    assert [(x.kind, x.text, x.state) for x in ship.cards.get(c).journal][-2:] == [
        ("archived", "en double", "todo"),
        ("unarchived", "pas en double", "todo"),
    ]


def test_a_journal_is_read_at_every_scope(ship):
    a, b = new(ship, "A"), new(ship, "B")
    ship.add_board("other", "x")
    o = new(ship, "O", board="other")
    ship.cards.set(a, Change.to_state("build"))
    ship.cards.set(b, Change.to_state("build"))
    ship.cards.set(b, Change.to_state("todo"))
    page = ship.journal.page(f"card:{a}")
    assert lines(page) == [(1, "created", "A", ""), (1, "state", "todo", "todo"), (1, "state", "build", "build")]
    assert {(x.parent, x.parent_name) for x in page.lines} == {("board:ship", ship.boards.rules("ship").name)}
    assert card_ids(ship.journal.page("board:ship")) == {1, 2}
    assert lines(ship.journal.page("board:ship", state="build")) == [(1, "state", "build", "build"), (2, "state", "build", "build")]
    assert lines(ship.journal.page("board:ship", state="todo"))[-1] == (2, "state", "todo", "todo")
    every = ship.journal.page("*")
    assert card_ids(every) == {1, 2, 3} and [x.id for x in every.lines] == sorted(x.id for x in every.lines)
    assert lines(ship.journal.page(f"card:{o}")) == [(3, "created", "O", ""), (3, "state", "x", "x")]


def test_a_board_scope_holds_the_lines_of_its_cards_and_its_own_in_the_order_of_their_places(ship):
    c = new(ship, "A")
    ship.boards.note("ship", "à noter", BOB)
    ship.cards.set(c, Change.to_state("build"))
    owners = [(x.owner, x.kind) for x in ship.journal.page("board:ship").lines]
    assert owners[1:] == [("card:1", "created"), ("card:1", "state"), ("board:ship", "note"), ("card:1", "state")]
    assert [(x.owner, x.kind) for x in ship.journal.page("board:ship", actor="id-0001").lines] == [("board:ship", "note")]
    assert ("board:ship", "note") not in [(x.owner, x.kind) for x in ship.journal.page(f"card:{c}").lines]
    assert ("board:ship", "note") in [(x.owner, x.kind) for x in ship.journal.page("*").lines]


def test_an_archived_cards_lines_stay_in_its_boards_journal(ship):
    c = new(ship, "Rangée")
    ship.cards.set(c, Change.archived(reason="en double"), DIRECTOR)
    assert lines(ship.journal.page("board:ship"))[-1] == (1, "archived", "en double", "todo")


def test_a_journal_keeps_only_the_lines_a_party_wrote(ship):
    c = new(ship, "A")
    ship.cards.set(c, Change.to_state("build"), BOB)
    ship.cards.set(c, Change.to_state("todo"), engine("sweep"))
    card = f"card:{c}"
    assert [x.kind for x in ship.journal.page(card, actor="director").lines] == ["created", "state"]
    assert [(x.actor, x.text) for x in ship.journal.page(card, actor="id-0001").lines] == [("id-0001", "build")]
    assert [(x.actor, x.text) for x in ship.journal.page(card, actor="engine:sweep").lines] == [("engine:sweep", "todo")]
    assert ship.journal.page(card, actor="engine").lines == []


def test_a_journal_is_refused_on_what_does_not_exist(ship):
    assert kind_of(lambda: ship.journal.page("card:9")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: ship.journal.page("card:douze")) == (Kind.NOT_FOUND, "UNKNOWN")
    assert kind_of(lambda: ship.journal.page("board:inconnu"))[0] == Kind.NOT_FOUND
    assert kind_of(lambda: ship.journal.page("nothing:1")) == (Kind.INVALID, "SCOPE")
    assert ship.journal.page("*").lines != [] and ship.journal.page("board:ship").lines != []


def test_a_board_whose_definition_does_not_read_still_has_its_journal_read(ship):
    c = new(ship, "A")
    ship.cards.set(c, Change.to_state("build"))
    ship.outdate("ship", "[board\n")
    page = ship.journal.page("board:ship")
    assert [(x.state, x.state_label) for x in page.lines if x.kind == "state"] == [("todo", "todo"), ("build", "build")]
    assert [x.state_label for x in ship.journal.page(f"card:{c}").lines if x.kind == "state"] == ["todo", "build"]
    assert ship.journal.page("*").lines


def test_each_kind_of_the_core_has_its_role_its_weight_and_its_tone(ship):
    c = new(ship, "A")
    at, n = "2026-11-08T11:00:00Z", {"artifact": "1", "question": "q", "option": "o", "note": ""}
    kinds = {
        "type": {},
        "renamed": {},
        "unarchived": {},
        "paused": {},
        "resumed": {},
        "recap": {"file": "r.md"},
        "pruned": {},
        "progress": {},
        "demand": {"for": "build", "required": "", "optional": ""},
        "reply": n,
        "closing": {},
        "comment": {"artifact": "1"},
        "decision": {"decision": "validation", "option": "ok", "green": "1"},
    }
    with ship.ledger.lock, ship.ledger.transaction():
        for k, data in kinds.items():
            Journal(ship.ledger).write(Entry(f"card:{c}", at, DIRECTOR, k, "x", data=data, state="build"))
        Journal(ship.ledger).write(
            Entry(f"card:{c}", at, DIRECTOR, "decision", "x", data={"decision": "validation", "option": "fix", "green": ""}, state="build")
        )
    page = ship.journal.page(f"card:{c}")
    got = {(x.kind, x.tone): (x.role, x.weight) for x in page.lines}
    assert got == {
        ("created", ""): ("opens", "fact"),
        ("state", ""): ("moves", "fact"),
        ("type", ""): ("edits", "fact"),
        ("renamed", ""): ("edits", "fact"),
        ("unarchived", ""): ("holds", "fact"),
        ("paused", ""): ("holds", "fact"),
        ("resumed", ""): ("holds", "fact"),
        ("recap", ""): ("keeps", "fact"),
        ("pruned", ""): ("keeps", "fact"),
        ("progress", ""): ("reports", "trace"),
        ("demand", ""): ("asks", "fact"),
        ("reply", ""): ("answers", "fact"),
        ("closing", ""): ("closes", "fact"),
        ("comment", ""): ("says", "fact"),
        ("decision", "green"): ("judges", "fact"),
        ("decision", "not_green"): ("judges", "fact"),
    }


def test_a_deposit_is_a_trace_and_an_archive_holds(ship, tmp_path):
    c = new(ship, "A")
    f = tmp_path / "demo.gif"
    f.write_text("gif")
    ship.cards.deposits.deposit(c, "demo", [f], BOB)
    ship.cards.set(c, Change.archived(reason="x"), DIRECTOR)
    got = {x.kind: (x.role, x.weight) for x in ship.journal.page(f"card:{c}").lines}
    assert (got["artifact"], got["archived"]) == (("attaches", "trace"), ("holds", "fact"))


def test_a_kind_its_type_declares_asks_answers_or_says(declared):
    c = new(declared, "A")
    declared.cards.write(c, Write(kind="question", text="Pourquoi ?"), BOB)
    asked = declared.journal.page(f"card:{c}").lines[-1]
    declared.cards.write(c, Write(kind="answer", text="Parce que.", to=asked.id), DIRECTOR)
    declared.cards.write(c, Write(kind="phase", text="On code."), BOB)
    asked, answered, said = declared.journal.page(f"card:{c}").lines[-3:]
    assert [(x.kind, x.role, x.label, x.to) for x in (asked, answered, said)] == [
        ("question", "asks", "Question", 0),
        ("answer", "answers", "Réponse", asked.id),
        ("phase", "says", "Phase", 0),
    ]


def test_a_line_says_the_rank_of_its_state_among_its_boards_and_the_end_it_leads_to(ship):
    c = new(ship, "A")
    ship.cards.set(c, Change.to_state("build"))
    created, todo, build = ship.journal.page(f"card:{c}").lines
    assert [(x.state, x.state_rank, x.state_ranks, x.state_end) for x in (created, todo, build)] == [
        ("", -1, 3, ""),
        ("todo", 0, 3, ""),
        ("build", 1, 3, ""),
    ]
    ship.outdate("ship", "[board\n")
    assert [(x.state_rank, x.state_ranks, x.state_end) for x in ship.journal.page(f"card:{c}").lines] == [(-1, 0, "")] * 3


def test_the_state_of_a_final_state_says_how_the_card_ended(ship):
    c = new(ship, "A")
    ship.cards.set(c, Change.to_state("build"))
    with ship.ledger.lock, ship.ledger.transaction():
        Journal(ship.ledger).write(
            Entry(f"card:{c}", "2026-11-08T11:00:00Z", DIRECTOR, "comment", "ok", data={"artifact": "1"}, state="done")
        )
    assert ship.journal.page(f"card:{c}").lines[-1].state_end == "success"


@pytest.mark.proves("507:C6")
def test_a_deposit_says_its_file_and_whether_it_is_an_image(ship, tmp_path):
    c = new(ship, "A")
    for name in ("demo.gif", "demo.md"):
        f = tmp_path / name
        f.write_text("x")
        ship.cards.deposits.deposit(c, "demo", [f], BOB)
    gif, md = [x for x in ship.journal.page(f"card:{c}").lines if x.kind == "artifact"]
    assert (gif.file.name, gif.file.label, gif.file.image, gif.label) == ("demo.gif", "La démo", True, "La démo")
    assert (md.file.name, md.file.image) == ("demo.md", False)
    assert ship.journal.page(f"card:{c}").lines[0].file is None


@pytest.mark.proves("507:C6")
def test_a_clip_is_not_an_image_and_a_gif_still_is(world, tmp_path):
    world.define(
        "ship",
        SHIP.replace(
            'label = "La démo"\n', 'label = "La démo"\n\n[[types.artifacts]]\nid = "proof"\nlabel = "Preuve"\nform = "captures"\n', 1
        ),
    )
    world.sessions.tell(Tell(name="bob", text="bonjour", start=Start(cwd=".")))
    c = new(world, "A")
    webm, gif = tmp_path / "a.webm", tmp_path / "a.gif"
    webm.write_bytes(b"\x1a\x45\xdf\xa3" + b"\0" * 8)
    gif.write_bytes(b"GIF89a" + b"\0" * 8)
    m = tmp_path / "m.toml"
    m.write_text("".join(f'[[shots]]\nfile = "{f}"\nkey = "k"\ndescription = "d"\nside = "after"\n' for f in ("a.webm", "a.gif")))
    world.cards.deposits.deposit(c, "proof", [m, webm, gif], BOB)
    files = [x.file for x in world.journal.page(f"card:{c}").lines if x.kind == "artifact"]
    assert [(f.name, f.image) for f in files] == [("a.webm", False), ("a.gif", True)]


def test_a_lines_data_is_written_and_read_in_one_place():
    at, card = "2026-11-08T10:00:00Z", 1
    e = j.deposit(card, at, BOB, "demo.gif", "demo", "build")
    assert (e.kind, e.text, e.state, e.data) == ("artifact", "demo.gif", "build", {"type": "demo"})  # the event; the thing is its row
    held = Artifact(7, at, BOB, "demo.gif", Deposit("demo", "abc-demo.gif", set="t1", interactive=True))
    f = j.facts("build", [replace(e, id=7)], {7: held})
    assert (f.deposits, f.interactive_at, f.unresolved) == ({"demo": 7}, 7, ("demo",))  # what it holds is read from its row
    assert j.facts("build", [replace(e, id=7)], {}).interactive_at == 0  # a line alone says nothing of what the deposit holds
    x = j.decision(card, at, DIRECTOR, "Validation : Validé", Choice("validation", "ok", "", True), "build", 5)
    assert (x.kind, j.chosen(x)) == ("decision", Choice("validation", "ok", "", True))
    assert j.chosen(Entry(f"card:{card}", at, DIRECTOR, "decision", "", data={"decision": "d", "option": "o"})) == Choice("d", "o")


def test_what_a_board_reads_is_the_last_deposit_of_each_type_and_the_last_decision_of_each():
    at = "t"
    found = [
        Entry("card:1", at, DIRECTOR, "created", "A", id=1),
        j.deposit(1, at, BOB, "a.gif", "demo", "build"),
        j.deposit(1, at, BOB, "b.gif", "demo", "build"),
        j.decision(1, at, DIRECTOR, "V : Corriger", Choice("validation", "fix", "non"), "build", 5),
    ]
    found = [found[0], *(e.__class__(**{**e.__dict__, "id": n}) for n, e in enumerate(found[1:], start=2))]
    f = j.facts("build", found, {})
    assert (f.state, f.deposits, f.decisions) == ("build", {"demo": 3}, {"validation": ("fix", 4)})
    assert j.facts("x", [j.deposit(1, at, BOB, "c", "demo", "x")], {}).deposits == {}


def test_a_board_reads_each_line_too_with_its_kind_and_the_place_of_the_line_it_answers():
    at = "t"
    lines = [
        j.written(1, at, BOB, "question", "Pourquoi ?", 0, "build"),
        j.written(1, at, DIRECTOR, "answer", "Parce que.", 2, "build"),
        j.written(1, at, BOB, "phase", "On code.", 0, "build"),
    ]
    placed = [replace(e, id=n) for n, e in enumerate(lines, start=2)]
    f = j.facts("build", [Entry("card:1", at, DIRECTOR, "created", "A", id=1), *placed, lines[0]], {}, "idea")
    assert (f.type, [(x.id, x.kind, x.to) for x in f.lines]) == (
        "idea",
        [(1, "created", 0), (2, "question", 0), (3, "answer", 2), (4, "phase", 0)],
    )


def test_a_line_read_names_its_card_and_its_words():
    card = CardEntry("Le tableau", "t", id=1, board="ship", state="build", type="idea")
    e = Entry("card:1", "t", BOB, "state", "build", id=7, state="build")
    phase = Entry("card:1", "t", BOB, "phase", "On code.", id=8, state="build")
    words = {("ship", "idea"): j.Words(states={"build": "Construction"}, kinds={"phase": "Phase"})}
    line, said = j.read([e, phase], {1: card}, {"id-0001": "bob"}, words)
    assert (line.card_title, line.actor_name, line.state_label) == ("Le tableau", "bob", "Construction")
    assert (said.kind, said.label, said.text) == ("phase", "Phase", "On code.")
    [line] = j.read([e], {1: card}, {}, {})
    assert (line.actor_name, line.state_label) == ("id-0001", "build")


def test_the_migration_gives_each_line_already_written_the_state_the_card_was_at(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V4)], migrate=True)
    old.db.execute("INSERT INTO cards (title, created_at, updated_at, requester_kind, state) VALUES ('A', 't', 't', 'director', 'b')")
    for kind, text in [("created", "A"), ("state", "a"), ("artifact", "x.gif"), ("state", "b"), ("archived", "")]:
        old.db.execute("INSERT INTO card_journal (card_id, at, actor_kind, kind, text) VALUES (1, 't', 'director', ?, ?)", (kind, text))
    del old
    assert [(e.kind, e.state) for e in Journal(open_ledger(path, migrate=True)).of("card:1")] == [
        ("created", ""),
        ("state", "a"),
        ("artifact", "a"),
        ("state", "b"),
        ("archived", "b"),
    ]


def test_the_migration_hands_every_line_to_the_module_journal_at_its_place(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V14)], migrate=True)
    db = old.db
    for n in (1, 2):
        db.execute("INSERT INTO cards (id, title, created_at, updated_at, requester_kind) VALUES (?, 'A', 't', 't', 'director')", (n,))
    lines = [
        (3, 1, "director", "", "created", "A", "{}", ""),
        (5, 2, "session", "id-0001", "state", "build", "{}", "build"),
        (8, 1, "session", "id-0001", "artifact", "a.md", '{"type": "demo"}', "build"),
        (9, 1, "director", "", "comment", "Non.", '{"artifact": "8"}', "build"),
    ]
    db.executemany(
        "INSERT INTO card_journal (id, card_id, actor_kind, actor_ref, kind, text, data, state, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 't')",
        lines,
    )
    db.execute(
        "INSERT INTO artifacts (owner_kind, owner_ref, place, at, actor_kind, type, name) VALUES ('card', '1', 8, 't', 'session', 'demo', 'a.md')"
    )
    db.execute("UPDATE sqlite_sequence SET seq = 12 WHERE name = 'card_journal'")  # places up to 12 were given, the last ones lost
    del old, db
    ledger = open_ledger(path, migrate=True)
    journal = Journal(ledger)
    one, two = journal.of("card:1"), journal.of("card:2")
    assert [(e.id, e.actor, e.kind, e.text, e.data, e.state) for e in one] == [
        (3, DIRECTOR, "created", "A", {}, ""),
        (8, Caller("session", "id-0001"), "artifact", "a.md", {"type": "demo"}, "build"),
        (9, DIRECTOR, "comment", "Non.", {"artifact": "8"}, "build"),
    ]
    assert [(e.id, e.state) for e in two] == [(5, "build")]
    assert ledger.db.execute("SELECT place FROM artifacts").fetchall()[0][0] == one[1].id
    assert ledger.db.execute("SELECT name FROM sqlite_master WHERE name = 'card_journal'").fetchone() is None
    with ledger.lock, ledger.transaction():
        nxt = journal.write(Entry("card:2", "t", DIRECTOR, "state", "done", state="done"))
    assert nxt.id == 13  # the next place follows the last one ever given: none is given twice


def test_the_lines_of_a_card_whose_board_is_gone_show_its_words_as_they_are(ship):
    store = ship.cards._store
    with store.transaction():
        c = store.add_card(CardEntry("Orpheline", "t", board="disparu", state="x", updated_at="t"))
        Journal(ship.ledger).write(Entry(f"card:{c.id}", "2026-11-08T10:00:00Z", DIRECTOR, "state", "x", state="x"))
    [line] = ship.journal.page(f"card:{c.id}").lines
    assert (line.parent, line.state, line.state_label) == ("board:disparu", "x", "x")


ASKED = """
[board]
name = "Ask"

[[types]]
id = "idea"
label = "Idée"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"

[[types.journal]]
id = "answer"
label = "Réponse du Directeur"
by = "director"
answers = "question"

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }
"""
FIRST = Caller("session", "id-0001")  # the first session of the world: the handler of the first card
DAY = "2026-11-14"


@pytest.fixture
def asked(world):
    world.define("ask", ASKED)
    world.define("advice", ASKED.replace('label = "Réponse du Directeur"\nby = "director"', 'label = "Avis"\nby = "session"'))
    return world


def at(w, hm, day=DAY):
    w.at = f"{day}T{hm}:00Z"


def frame(w, c, tmp_path, hm, day=DAY):
    at(w, hm, day)
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    w.cards.deposits.deposit(c, "framing", [f], FIRST)


def waits(digest, owner):
    return [(w.start, w.end, w.open, w.what) for x in digest.owners if x.owner == owner for w in x.waits]


def test_the_digests_decision_waits_are_the_timelines_framing_included(asked, tmp_path):
    at(asked, "10:00")
    c = new(asked, "A", "ask")
    frame(asked, c, tmp_path, "10:10")
    at(asked, "10:40")
    asked.cards.write(c, Decide(seen=seen_of(asked.cards, c), decision="framing", option="go"))
    at(asked, "11:00")
    said = waits(asked.journal.digest(f"card:{c}", days=1), f"card:{c}")
    rows = [r for p in asked.cards.trace.timeline(c).phases for r in p.rows if r.kind == "wait"]
    assert (
        said
        == [(r.at, shifted(r.at, r.seconds), r.open, [r.text]) for r in rows]
        == [(f"{DAY}T10:10:00Z", f"{DAY}T10:40:00Z", False, ["Verdict de cadrage"])]
    )
    today = asked.journal.digest("*", days=1).days[0]
    assert (today.waits, today.longest) == (1, 1800)


def test_a_question_waits_from_its_line_to_its_answer_and_is_open_until_then(asked):
    at(asked, "10:00")
    c = new(asked, "A", "ask")
    at(asked, "12:00")
    asked.cards.write(c, Write(kind="question", text="Une page ou deux ?"), FIRST)
    at(asked, "12:20")
    now = asked.journal.digest("*", days=1)
    assert waits(now, f"card:{c}") == [(f"{DAY}T12:00:00Z", f"{DAY}T12:20:00Z", True, ["Une page ou deux ?"])]
    assert [(w.owner, w.owner_name, w.since, w.what) for w in now.waiting_now] == [
        (f"card:{c}", "A", f"{DAY}T12:00:00Z", ["Une page ou deux ?"])
    ]
    assert (now.days[0].waits, now.days[0].longest) == (1, 1200)
    asked_line = asked.journal.page(f"card:{c}").lines[-1]
    at(asked, "12:30")
    asked.cards.write(c, Write(kind="answer", text="Une.", to=asked_line.id), DIRECTOR)
    at(asked, "13:00")
    done = asked.journal.digest("*", days=1)
    assert waits(done, f"card:{c}") == [(f"{DAY}T12:00:00Z", f"{DAY}T12:30:00Z", False, ["Une page ou deux ?"])]
    assert done.waiting_now == []


def test_a_question_only_a_session_may_answer_does_not_wait_on_the_director(asked):
    at(asked, "10:00")
    c = new(asked, "A", "advice")
    asked.cards.write(c, Write(kind="question", text="Une page ou deux ?"), FIRST)
    at(asked, "11:00")
    digest = asked.journal.digest("*", days=1)
    assert (waits(digest, f"card:{c}"), digest.waiting_now) == ([], [])


def test_an_archived_card_has_no_open_wait_and_its_last_one_ends_when_it_was_archived(asked, tmp_path):
    at(asked, "10:00")
    c = new(asked, "A", "ask")
    frame(asked, c, tmp_path, "10:10")
    at(asked, "10:30")
    asked.cards.set(c, Change.archived())
    at(asked, "11:00")
    digest = asked.journal.digest("*", days=1)
    assert waits(digest, f"card:{c}") == [(f"{DAY}T10:10:00Z", f"{DAY}T10:30:00Z", False, ["Verdict de cadrage"])]
    assert digest.waiting_now == []


def test_only_the_cards_with_a_line_in_the_window_or_waiting_now_are_read_for_waits(asked, tmp_path):
    at(asked, "10:00", "2026-10-01")
    quiet = new(asked, "Quiet", "ask")
    long = new(asked, "Long", "ask")
    frame(asked, long, tmp_path, "10:10", "2026-10-02")
    at(asked, "11:00")
    digest = asked.journal.digest("*", days=1)
    assert [o.owner for o in digest.owners] == [f"card:{long}"] and f"card:{quiet}" not in {o.owner for o in digest.owners}
    assert [(w.owner, w.owner_name, w.since, w.what) for w in digest.waiting_now] == [
        (f"card:{long}", "Long", "2026-10-02T10:10:00Z", ["Verdict de cadrage"])
    ]
    assert digest.days[0].waits == 0


class _Session:
    def __init__(self, status="done", pending=0, ended_at=None):
        self.status, self.pending, self.ended_at = status, pending, ended_at


def _told(at="2026-12-01T10:00:00Z"):
    return [Entry("card:1", at, DIRECTOR, "told", "Un mot.")]


@pytest.mark.proves("544:C9")
@pytest.mark.parametrize(
    ("lines", "handler", "below", "talking"),
    [
        ([], _Session("running"), [], False),  # no message told: no discussion
        (_told(), None, [], False),
        (_told(), _Session("running"), [], True),  # a run goes
        (_told(), _Session("starting"), [], True),
        (_told(), _Session("done", 1, "2026-12-01T11:00:00Z"), [], True),  # a message waits: the next run reads it
        (_told(), _Session("done", 0, "2026-12-01T11:00:00Z"), [], False),  # the run ended after
        (
            _told(),
            _Session("failed", 0, "2026-12-01T10:00:00Z"),
            [],
            False,
        ),  # a run that fails at once: it ends at the time told, not before
        (_told(), _Session("stopped", 0, "2026-12-01T11:00:00Z"), [], False),
        (_told(), _Session("lost", 0, "2026-12-01T11:00:00Z"), [], False),
        (_told(), _Session("done", 0, "2026-12-01T11:00:00Z"), [_Session("running")], True),  # a delegation at work
        (_told(), _Session("done", 0, "2026-12-01T09:00:00Z"), [], True),  # a card put aside: the message is kept, no run since
        (_told(), _Session("done", 0, None), [], True),
    ],
)
def test_the_discussion_holds_until_the_handler_and_its_delegations_have_taken_the_message_in(lines, handler, below, talking):
    assert j.talking(lines, handler, below) is talking


def test_the_digest_reads_the_lines_of_its_window_once(asked, tmp_path):
    at(asked, "10:00")
    for title in ("A", "B", "C"):
        frame(asked, new(asked, title, "ask"), tmp_path, "10:10")
    at(asked, "11:00")
    sent: list[str] = []
    asked.ledger.db.set_trace_callback(sent.append)
    try:
        asked.journal.digest("*", days=1)
    finally:
        asked.ledger.db.set_trace_callback(None)
    # the card reader's waits are told the cards with a line in the window, which the digest has just read (before: it read every
    # line of the window again for their owners alone, ~150 ms of the 1 s the digest took at five times the bench)
    assert len([x for x in sent if f"at>='{DAY}T00:00:00Z'" in x]) == 1


def played_session(world, name="n-1"):
    """A session a new agent, played by Farrenc, holds: its id and the agent's."""
    agent = world.assignments.create(NewAgent(name=name), DIRECTOR).id
    write_persona(world.folder.parent, "farrenc", 'name = "Farrenc"\n')
    (world.folder.parent / "cast.toml").write_text(f'{agent} = "farrenc"\n')
    world.assignments.tell(AssignmentTell(name=name, text="Go.", birth=Birth(role=agent, owner="ticket:1", cwd="/w")))
    return Caller("session", world.sessions.get(name).session.id), agent


def test_a_line_says_which_agent_plays_its_session_and_the_director_and_the_engine_have_none(ship):
    played, agent = played_session(ship)
    c = new(ship, "A")
    ship.cards.set(c, Change.to_state("build"), played)
    ship.cards.set(c, Change.to_state("todo"), engine("sweep"))
    got = [(x.actor, x.player, x.player_name, x.has_face) for x in ship.journal.page(f"card:{c}").lines]
    assert got[-2:] == [(played.ref, agent, "Farrenc", False), ("engine:sweep", "", "", False)]
    assert got[0] == ("director", "", "", False)


def test_a_deposits_file_says_its_form_and_the_address_of_a_link(ship, tmp_path):
    c = new(ship, "A")
    f = tmp_path / "demo.gif"
    f.write_text("gif")
    ship.cards.deposits.deposit(c, "demo", [f], BOB)
    url = "https://github.com/acme/produit/pull/12"
    ship.cards.deposits.deposit(c, "free:lien", caller=BOB, url=url)
    got = [(x.file.url, x.file.form) for x in ship.journal.page(f"card:{c}").lines if x.kind == "artifact"]
    assert got == [("", "file"), (url, "link")]
    ship.written("ship", SHIP.replace('id = "demo"', 'id = "other"').replace('on = ["demo"]', 'on = ["other"]'))
    assert [x.file.form for x in ship.journal.page(f"card:{c}").lines if x.kind == "artifact"] == ["file", "link"]


def test_a_boards_own_line_says_which_agent_plays_its_session(ship):
    played, agent = played_session(ship)
    ship.boards.note("ship", "à noter", played)
    first, *_, note = ship.journal.page("board:ship").lines
    assert (note.kind, note.player, note.player_name, note.has_face) == ("note", agent, "Farrenc", False)
    assert (first.player, first.player_name) == ("", "")  # the pass that registered it: nobody plays it
