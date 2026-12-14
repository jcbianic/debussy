"""A card's deposit is two lines written at once (ADR 0060, D1): its line in the card's journal, the event, which the board judges on, and
its row in the module Artefact's table, the thing, owned by `card:<id>` at that line's place; or neither. And the cards' deposits
written before the table are copied into it by Card's migration (D9), their lines kept as they are."""

import json

import pytest

from debussy import card as card_brick
from debussy.artifact import Artifacts
from debussy.artifact.model import Deposit, Plan, Proof, Question, Shot
from debussy.card import NewCard
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "questions"
label = "Questions"
form = "questionnaire"

[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"

[[states]]
id = "framing"
label = "Cadrage"
"""

QUESTIONS = """
[[questions]]
id = "mobile"
text = "Garder la colonne ?"
context = "Ce qui est demandé, et ce qui change selon l option."
options = [{ id = "keep", label = "Garder" }, { id = "drop", label = "Retirer" }]
"""

HANDLER = Caller("session", "id-0001")


@pytest.fixture
def auto(world):
    world.define("auto", BOARD)
    world.cards.create(NewCard(title="Le tri", board="auto"))
    return world


def rows(w, card="1"):
    return Artifacts(w.ledger, media=w.media).of(f"card:{card}")


def test_each_file_of_a_deposit_is_a_line_and_a_row_at_the_same_place(auto, tmp_path):
    files = [tmp_path / "a.md", tmp_path / "b.md"]
    for f in files:
        f.write_text("x")
    a, b = auto.cards.deposits.deposit("1", "framing", files, HANDLER)
    journal = {e.id: e for e in auto.cards.get("1").journal if e.kind == "artifact"}
    found = rows(auto)
    assert list(found) == [a.id, b.id] == list(journal)
    for n, row in found.items():
        assert (row.deposit.type, row.actor, row.at) == ("framing", HANDLER, journal[n].at)
    assert [r.name for r in found.values()] == ["a.md", "b.md"]
    assert found[a.id].deposit.set == found[b.id].deposit.set != "" and found[a.id].deposit.file != found[b.id].deposit.file


def test_a_questionnaire_and_a_link_keep_what_their_form_carries(auto, tmp_path):
    (tmp_path / "q.toml").write_text(QUESTIONS)
    q = auto.cards.deposits.deposit("1", "questions", [tmp_path / "q.toml"], HANDLER)[0]
    [pr] = auto.cards.deposits.deposit("1", "pr", [], HANDLER, url="https://github.com/o/r/pull/7", title="La PR 7")
    found = rows(auto)
    assert [x.id for x in found[q.id].deposit.questions] == ["mobile"]
    assert (found[pr.id].name, found[pr.id].deposit.url, found[pr.id].deposit.file) == ("La PR 7", "https://github.com/o/r/pull/7", "")


def test_a_refused_deposit_leaves_no_line_no_row_and_no_file(auto, tmp_path):
    (tmp_path / "q.toml").write_text("pas = du toml = du tout")
    with pytest.raises(DomainError):
        auto.cards.deposits.deposit("1", "questions", [tmp_path / "q.toml"], HANDLER)
    assert rows(auto) == {} and auto.cards.get("1").artifacts == [] and not auto.media.exists()


def test_a_deposit_whose_row_cannot_be_written_leaves_no_line_and_no_file(auto, tmp_path, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("the row is refused")

    monkeypatch.setattr(Artifacts, "add", broken)
    (tmp_path / "a.md").write_text("x")
    with pytest.raises(RuntimeError, match="refused"):
        auto.cards.deposits.deposit("1", "framing", [tmp_path / "a.md"], HANDLER)
    assert auto.cards.get("1").artifacts == [] and list(auto.media.rglob("*.*")) == []


# ---- the deposits written before the table (D9)


def line(db, id, card, kind, text, data, actor=("session", "id-0001")):
    db.execute(
        "INSERT INTO card_journal (id, card_id, at, actor_kind, actor_ref, kind, text, data) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (id, card, f"2026-11-01T10:00:{id:02d}Z", *actor, kind, text, json.dumps(data)),
    )


def test_the_migration_copies_every_deposit_written_before_with_what_its_form_carried(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V13)], migrate=True)
    db = old.db
    for card in (1, 2):
        db.execute("INSERT INTO cards (id, title, created_at, updated_at, requester_kind) VALUES (?, 't', 'x', 'x', 'director')", (card,))
    question = {"id": "mobile", "text": "Garder ?", "options": [["keep", "Garder"], ["drop", "Retirer"]], "context": "",
                "recommend": "keep", "why": "", "after": None}  # fmt: skip
    plan = {"axes": {"theme": ["dark"]}, "keys": [{"id": "home", "label": "Accueil", "expect": "", "configs": ["theme=dark"]}]}
    line(db, 1, 1, "created", "Le tri", {})
    line(db, 2, 1, "artifact", "a.md", {"type": "framing", "file": "abc-a.md"})  # from before the tokens
    line(db, 3, 1, "artifact", "q.toml", {"type": "questions", "file": "abc-q.toml", "set": "t1", "interactive": "1",
                                          "questions": json.dumps([question])})  # fmt: skip
    line(db, 4, 1, "artifact", "a.png", {"type": "screens", "file": "abc-a.png", "set": "t2", "plan": json.dumps(plan), "key": "home",
                                         "config": "theme=dark", "side": "after", "ref": "", "description": "Accueil",
                                         "expect": "", "commit": "abc123", "commit_at": "2026-11-01T09:00:00Z"})  # fmt: skip
    line(db, 5, 2, "artifact", "La PR", {"type": "pr", "file": "", "url": "https://x.org/pull/1", "set": "t3"}, ("director", ""))
    line(db, 6, 1, "decision", "Go", {"decision": "framing", "option": "go"})
    line(db, 7, 1, "pruned", "élagué", {"lines": "2,4", "kept": ""})
    db.commit()
    del old, db
    ledger = open_ledger(path, migrate=True)
    one, two = Artifacts(ledger, media=tmp_path).of("card:1"), Artifacts(ledger, media=tmp_path).of("card:2")
    assert list(one) == [2, 3, 4] and list(two) == [5]
    assert one[2].deposit == Deposit("framing", "abc-a.md") and (one[2].name, one[2].pruned) == ("a.md", 7)
    assert one[3].deposit == Deposit(
        "questions", "abc-q.toml", (Question("mobile", "Garder ?", (("keep", "Garder"), ("drop", "Retirer")), recommend="keep"),),
        set="t1", interactive=True,
    )  # fmt: skip
    assert one[4].deposit == Deposit(
        "screens", "abc-a.png", set="t2", plan=Plan((("theme", ("dark",)),), (Proof("home", "Accueil", "", ("theme=dark",)),)),
        shot=Shot("home", "Accueil", "after", "theme=dark"), commit="abc123", commit_at="2026-11-01T09:00:00Z",
    )  # fmt: skip
    assert one[4].pruned == 7 and one[3].pruned == 0
    assert (two[5].deposit.url, two[5].actor, two[5].at) == ("https://x.org/pull/1", Caller("director", ""), "2026-11-01T10:00:05Z")
    [kept] = ledger.db.execute("SELECT data FROM journal WHERE id = 3").fetchone()
    assert json.loads(kept)["type"] == "questions" and "questions" in json.loads(kept)  # the line keeps its data: never rewritten


# ---- the line is the event, the row the thing (D1, D4)


def test_a_deposits_line_keeps_its_type_alone_and_the_card_reads_the_rest_from_its_row(auto, tmp_path):
    (tmp_path / "q.toml").write_text(QUESTIONS)
    q = auto.cards.deposits.deposit("1", "questions", [tmp_path / "q.toml"], HANDLER)[0]
    [pr] = auto.cards.deposits.deposit("1", "pr", [], HANDLER, url="https://github.com/o/r/pull/7", title="La PR 7")
    data = dict(auto.ledger.db.execute("SELECT id, data FROM journal WHERE kind = 'artifact'").fetchall())
    assert {n: json.loads(x) for n, x in data.items()} == {q.id: {"type": "questions"}, pr.id: {"type": "pr"}}
    [shown] = auto.cards.get("1").artifacts[:1]
    assert ([x.id for x in shown.questions], shown.name) == (["mobile"], "q.toml")
    assert [x.id for x in auto.cards.links("1").links] == [pr.id]
    assert auto.cards.deposits.artifact("1", str(q.id)).name == "q.toml"


def test_pruning_marks_the_rows_whose_files_go_with_the_place_of_its_line(world, tmp_path):
    world.define("auto", BOARD.replace('label = "Cadrage"', 'label = "Cadrage"\nend = "success"'))
    world.cards.create(NewCard(title="Le tri", board="auto"))
    for name in ("a.md", "b.md"):
        (tmp_path / name).write_text("x")
        world.cards.deposits.deposit("1", "framing", [tmp_path / name], HANDLER)
    world.cards.recap("1", "Fini.")
    done = world.cards.deposits.prune("1")
    [line] = [e for e in world.cards.get("1").journal if e.kind == "pruned"]
    found = rows(world)
    assert done.dropped == [min(found)] and {p: r.pruned for p, r in found.items()} == {min(found): line.id, max(found): 0}
