"""The cards of a board that is deleted go with it: each card, its journal, its deposits' rows and files, what Card kept of it (put aside,
watched, in line, told), the routines switched off for the board; its sessions are archived, never destroyed. The cards of another board
stay whole. Through `Cards`, on an in-memory ledger."""

from pathlib import Path

import pytest

from conftest import git
from debussy.artifact import Artifacts
from debussy.card import Change, NewCard, Progress
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError
from debussy.session import Start, Tell

BOARD = """
[board]
name = "{name}"

[[types]]
id = "work"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[states]]
id = "framing"
label = "Cadrage"
"""

HANDLER = Caller("session", "id-0001")


@pytest.fixture
def two(world, tmp_path):
    for id in ("doomed", "kept"):
        world.define(id, BOARD.format(name=id))
    ids: dict[str, list[int]] = {}
    for board in ("doomed", "doomed", "kept"):
        c = world.cards.create(NewCard(title="Une carte", board=board)).id
        ids.setdefault(board, []).append(c)
        (tmp_path / f"a{c}.md").write_text("x")
        world.cards.deposit(str(c), "framing", [tmp_path / f"a{c}.md"], HANDLER)
        world.cards.write(str(c), Progress(text="en cours"), Caller("director"))
    return world, ids


def count(w, table, where="1"):
    return w.ledger.db.execute(f"SELECT COUNT(*) FROM {table} WHERE {where}").fetchone()[0]


def test_a_board_says_how_many_cards_it_holds_archived_ones_too(two):
    w, ids = two
    w.cards.set(str(ids["doomed"][0]), Change.archived())
    assert (w.cards.held("doomed"), w.cards.held("kept"), w.cards.held("nope")) == (2, 1, 0)


def test_purging_a_board_removes_its_cards_with_all_they_kept_and_no_other_card(two):
    w, ids = two
    gone, kept = ids["doomed"], ids["kept"][0]
    w.cards.set(str(gone[0]), Change.aside(reason="un temps"))
    db = w.ledger.db
    db.execute("INSERT INTO card_told (card_id, kind, key) VALUES (?, 'line', '[\"framing\", \"\"]')", (gone[1],))
    db.execute("INSERT INTO card_watch (card_id, watcher) VALUES (?, 'gardien')", (gone[1],))
    db.execute(
        "INSERT INTO card_off (board, what, since) VALUES ('doomed', 'routine:nuit', ''), ('doomed', 'watch', ''), ('kept', 'routine:nuit', '')"
    )
    assert w.cards.held("doomed") == 2
    assert w.cards.purge("doomed") == []
    assert w.cards.held("doomed") == 0 and [c.id for c in w.cards.list(board="doomed", archived=None).cards] == []
    marks = f"({gone[0]}, {gone[1]})"
    for table, column in (("journal", "owner_ref"), ("artifacts", "owner_ref")):
        assert count(w, table, f"owner_kind = 'card' AND CAST({column} AS INTEGER) IN {marks}") == 0
    for table in ("card_pause", "card_told", "card_watch"):
        assert count(w, table, f"card_id IN {marks}") == 0
    assert count(w, "card_off", "board = 'doomed'") == 0 and count(w, "card_off", "board = 'kept'") == 1
    assert [e.kind for e in w.cards.get(str(kept)).journal if e.kind in ("artifact", "progress")] == ["artifact", "progress"]
    assert list(Artifacts(w.ledger, media=w.media).of(f"card:{kept}")) and (w.media / str(kept)).is_dir()
    assert not any((w.media / str(c)).exists() for c in gone)  # their files went too
    assert w.cards.purge("doomed") == []


def test_purging_a_board_removes_the_benches_of_its_cards_and_no_other(two, tmp_path):
    w, ids = two
    benches = tmp_path / "instance" / ".cards"
    w.with_benches(None, benches)
    for c in (*ids["doomed"], *ids["kept"]):
        (Path(w.cards._worksite.bench(str(c))) / "draft.md").write_text("x")
    assert w.cards.purge("doomed") == []
    assert [p.name for p in sorted(benches.iterdir(), key=lambda p: p.name)] == [".gitignore", str(ids["kept"][0])]


def test_the_sessions_of_the_cards_that_go_are_archived_and_what_runs_is_stopped_first(two):
    w, ids = two
    running = w.sessions.tell(Tell(name="chef", text="x", start=Start(cwd="/w", model="sonnet", owner=f"card:{ids['doomed'][0]}")))
    w.sessions.tell(Tell(name="autre", text="x", start=Start(cwd="/w", model="sonnet", owner=f"card:{ids['kept'][0]}")))
    w.cards.purge("doomed")
    by = {v.name: v for v in w.sessions.list(archived=None).sessions}
    assert (by["chef"].archived, by["chef"].status, by["autre"].archived) == (True, "stopped", False)
    assert [r.run for r in w.agent.stopped] == [running.run]


def test_a_run_that_cannot_be_stopped_refuses_and_leaves_every_card_as_it_was(two):
    w, ids = two
    w.sessions.tell(Tell(name="chef", text="x", start=Start(cwd="/w", model="sonnet", owner=f"card:{ids['doomed'][0]}")))

    def stuck(ref):
        raise OSError("ne s'arrête pas")

    w.agent.kill = stuck
    with pytest.raises(OSError, match="ne s'arrête pas"):
        w.cards.purge("doomed")
    assert w.cards.held("doomed") == 2 and count(w, "journal", "owner_kind = 'card'") > 0 and (w.media / str(ids["doomed"][0])).is_dir()


def test_no_board_named_is_no_card_removed(two):
    w, _ = two
    with pytest.raises(DomainError):
        w.cards.purge("")
    assert w.cards.held("doomed") + w.cards.held("kept") == 3


def a_work_folder(sites, card, *, git_too: bool) -> Path:
    place = sites.open(str(card), ["api"])
    assert place is not None
    work = Path(place.works[0])
    (work / "a.py").write_text("one\n")
    if git_too:
        git(work, "init", "-q", "-b", "main")  # never pushed: its work is not anywhere else
        git(work, "add", "."), git(work, "commit", "-qm", "work")
    return work


def test_the_purge_of_a_board_names_the_work_folders_it_keeps_for_work_not_pushed(two, tmp_path):
    w, ids = two
    sites = w.with_servers(tmp_path / "sites")
    with_work, plain = ids["doomed"]
    kept = a_work_folder(sites, with_work, git_too=True)
    a_work_folder(sites, plain, git_too=False)
    assert w.cards.purge("doomed") == [str(kept)]
    assert (kept / "a.py").is_file() and not (tmp_path / "sites" / str(plain)).exists()
