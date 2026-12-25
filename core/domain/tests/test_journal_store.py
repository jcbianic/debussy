"""The module Journal, through its interface (ADR 0062): an owner's lines, written in the transaction it holds open, placed in one
sequence shared by every owner, read back as they were written, at any scope; never rewritten nor removed. The owners and the kinds
are made up (`ticket:12`, `opened`): the module reads neither."""

import sqlite3

import pytest

from debussy.journal import SCHEMA_V3, Entry, Journal
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.schema import open_ledger

AT = "2026-11-14T10:00:00Z"
BOT = Caller("session", "id-0001")


@pytest.fixture
def ledger():
    return open_ledger(":memory:")


def written(ledger, *entries):
    with ledger.lock, ledger.transaction():
        return [Journal(ledger).write(e) for e in entries]


def test_a_line_comes_back_placed_and_is_read_back_as_it_was_written(ledger):
    e = Entry("ticket:12", AT, BOT, "opened", "Le tri", data={"from": "x", "note": "é"}, state="new")
    [placed] = written(ledger, e)
    assert placed.id and placed == Entry("ticket:12", AT, BOT, "opened", "Le tri", placed.id, {"from": "x", "note": "é"}, "new")
    assert Journal(ledger).of("ticket:12") == [placed] and Journal(ledger).of("ticket:13") == []


def test_a_line_with_no_data_is_read_with_a_dict_of_its_own(ledger):
    written(ledger, Entry("ticket:12", AT, BOT, "opened"), Entry("ticket:12", AT, BOT, "closed"))
    a, b = Journal(ledger).of("ticket:12")
    assert a.data == b.data == {} and a.data is not b.data  # who fills one changes no other


def test_every_journal_shares_one_sequence_of_places(ledger):
    a, b, c = written(
        ledger, Entry("ticket:12", AT, DIRECTOR, "x"), Entry("note:7", AT, DIRECTOR, "y"), Entry("ticket:12", AT, DIRECTOR, "z")
    )
    assert a.id is not None and b.id == a.id + 1 and c.id == b.id + 1  # the order of two owners' lines is read on their places
    assert [e.kind for e in Journal(ledger).of("ticket:12")] == ["x", "z"]


def test_a_line_is_written_only_in_its_owners_transaction(ledger):
    with pytest.raises(RuntimeError, match="transaction"):
        Journal(ledger).write(Entry("ticket:12", AT, DIRECTOR, "opened"))
    with pytest.raises(ZeroDivisionError), ledger.lock, ledger.transaction():
        Journal(ledger).write(Entry("ticket:12", AT, DIRECTOR, "opened"))
        _ = 1 / 0
    assert Journal(ledger).of("ticket:12") == []


def test_a_line_is_never_rewritten_nor_removed(ledger):
    [e] = written(ledger, Entry("ticket:12", AT, DIRECTOR, "opened", "Le tri"))
    for sql in ("UPDATE journal SET text = 'autre' WHERE id = ?", "DELETE FROM journal WHERE id = ?"):  # the ledger refuses it
        with pytest.raises(sqlite3.IntegrityError, match="never"), ledger.lock, ledger.transaction():
            ledger.db.execute(sql, (e.id,))
    assert Journal(ledger).of("ticket:12") == [e]


def test_the_journal_of_an_owner_that_goes_goes_whole_and_no_other(ledger):
    written(
        ledger, Entry("ticket:12", AT, DIRECTOR, "opened"), Entry("ticket:13", AT, DIRECTOR, "opened"), Entry("ticket:12", AT, BOT, "x")
    )
    with ledger.lock, ledger.transaction():
        assert Journal(ledger).purge(["ticket:12"]) == 2
    assert Journal(ledger).of("ticket:12") == [] and [e.kind for e in Journal(ledger).of("ticket:13")] == ["opened"]
    [again] = written(ledger, Entry("ticket:13", AT, DIRECTOR, "y"))
    assert again.id is not None and again.id > 3  # a place is never given twice, a purged one included
    with pytest.raises(sqlite3.IntegrityError, match="never"), ledger.lock, ledger.transaction():
        ledger.db.execute("DELETE FROM journal WHERE id = ?", (again.id,))


def test_a_journal_is_purged_in_its_owners_transaction_alone(ledger):
    written(ledger, Entry("ticket:12", AT, DIRECTOR, "opened"))
    with pytest.raises(RuntimeError, match="transaction"):
        Journal(ledger).purge(["ticket:12"])
    with pytest.raises(ZeroDivisionError), ledger.lock, ledger.transaction():
        Journal(ledger).purge(["ticket:12"])
        _ = 1 / 0
    assert len(Journal(ledger).of("ticket:12")) == 1


def test_each_owners_lines_are_read_at_once_of_some_kinds_and_the_last_of_them(ledger):
    lines = written(
        ledger,
        Entry("ticket:12", AT, DIRECTOR, "opened"),
        Entry("ticket:13", AT, DIRECTOR, "said", "a"),
        Entry("ticket:12", AT, DIRECTOR, "said", "b"),
        Entry("note:12", AT, DIRECTOR, "said", "c"),
        Entry("ticket:12", AT, DIRECTOR, "said", "d"),
    )
    j = Journal(ledger)
    assert j.of_each(["ticket:12", "ticket:14"]) == {"ticket:12": [lines[0], lines[2], lines[4]], "ticket:14": []}
    assert j.of_each(["ticket:12", "note:12"], kinds=("said",)) == {"ticket:12": [lines[2], lines[4]], "note:12": [lines[3]]}
    assert j.of_each([]) == {} and j.of_each(["ticket:12"], kinds=()) == {"ticket:12": []}
    assert j.last(["ticket:12", "ticket:13", "ticket:14"], ("said",)) == {"ticket:12": lines[4], "ticket:13": lines[1]}
    assert j.last(["ticket:12"], ("opened", "gone")) == {"ticket:12": lines[0]} and j.last([], ("said",)) == {}


def test_a_page_of_the_last_lines_at_a_scope_and_whether_older_ones_remain(ledger):
    lines = written(
        ledger,
        Entry("ticket:1", AT, DIRECTOR, "a", state="new"),
        Entry("ticket:2", AT, BOT, "b", state="new"),
        Entry("note:1", AT, BOT, "c", state="new"),
        Entry("ticket:1", AT, BOT, "d", state="done"),
    )
    j = Journal(ledger)
    assert j.lines(limit=10) == (lines, False)
    assert j.lines(limit=2) == (lines[2:], True)
    assert j.lines(before=lines[2].id or 0, limit=10) == (lines[:2], False)
    assert j.lines(owners=["ticket:1"], limit=10) == ([lines[0], lines[3]], False)
    assert j.lines(owners=[], limit=10) == ([], False)
    assert j.lines(owner_kinds=["ticket"], limit=10) == ([lines[0], lines[1], lines[3]], False)
    assert j.lines(owner_kinds=["ticket"], state="new", actor=BOT, limit=10) == ([lines[1]], False)


@pytest.mark.parametrize("owner", ["12", "ticket", ":12", "Ticket:12", "ticket:"])
def test_an_owner_is_a_kind_and_a_ref(ledger, owner):
    with pytest.raises(ValueError, match="owner"), ledger.lock, ledger.transaction():
        Journal(ledger).write(Entry(owner, AT, DIRECTOR, "opened"))
    with pytest.raises(ValueError, match="owner"):
        Journal(ledger).of(owner)


def test_lines_are_cut_to_some_kinds_with_the_other_terms_of_the_scope(ledger):
    lines = written(
        ledger,
        Entry("ticket:1", AT, DIRECTOR, "told", state="new"),
        Entry("ticket:2", AT, BOT, "note", state="new"),
        Entry("note:1", AT, BOT, "told", state="done"),
        Entry("ticket:1", AT, BOT, "opened", state="done"),
    )
    j = Journal(ledger)
    assert j.lines(kinds=["told"], limit=10) == ([lines[0], lines[2]], False)
    assert j.lines(kinds=["told", "note"], limit=10) == (lines[:3], False)
    assert j.lines(kinds=[], limit=10) == (lines, False)
    assert j.lines(kinds=["told"], owners=["ticket:1"], limit=10) == ([lines[0]], False)
    assert j.lines(kinds=["told", "opened"], owner_kinds=["ticket"], state="done", actor=BOT, limit=10) == ([lines[3]], False)


def test_a_page_of_some_kinds_is_read_by_the_kind_index_at_a_scope_and_at_every_scope(ledger):
    written(ledger, *(Entry(f"ticket:{o}", AT, BOT, k) for o in "xy" for k in ("incident", "note") * 5))
    sql: list[str] = []
    ledger.db.set_trace_callback(sql.append)
    for owners, owner_kinds in ((["ticket:x", *(f"ticket:{n}" for n in range(1, 40))], []), (None, ["ticket", "note"])):
        sql.clear()
        Journal(ledger).lines(owners=owners, owner_kinds=owner_kinds, kinds=["incident"], limit=1)
        [query] = [q for q in sql if " FROM journal" in q]
        plan = " ".join(r[3] for r in ledger.db.execute("EXPLAIN QUERY PLAN " + query))
        assert "journal_kind" in plan and "SCAN journal" not in plan, plan


def test_a_ledger_at_97_migrates_to_98_and_gets_the_kind_index(tmp_path):
    from debussy.kernel.sqlite import Ledger
    from debussy.schema import MIGRATIONS

    assert MIGRATIONS[97] == SCHEMA_V3  # the index is the 98th migration
    Ledger(tmp_path / "l.sqlite", MIGRATIONS[:97], migrate=True)
    migrated = Ledger(tmp_path / "l.sqlite", MIGRATIONS[:98], migrate=True)
    assert (migrated.version, migrated.migrated_from) == (98, 97)
    assert migrated.db.execute("SELECT name FROM sqlite_master WHERE name='journal_kind'").fetchone()


def test_each_owners_lines_are_read_of_one_actor_alone(ledger):
    lines = written(
        ledger,
        Entry("ticket:12", AT, DIRECTOR, "said", "a"),
        Entry("ticket:12", AT, Caller("session", "s1"), "said", "b"),
        Entry("ticket:13", AT, DIRECTOR, "said", "c"),
        Entry("ticket:12", AT, DIRECTOR, "opened"),
    )
    j = Journal(ledger)
    assert j.of_each(["ticket:12", "ticket:13"], actor=DIRECTOR) == {"ticket:12": [lines[0], lines[3]], "ticket:13": [lines[2]]}
    assert j.of_each(["ticket:12"], ("said",), Caller("session", "s1")) == {"ticket:12": [lines[1]]}
