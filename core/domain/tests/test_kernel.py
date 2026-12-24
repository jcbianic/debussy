"""The kernel: who asks, the errors and their kinds, the ledger's machinery that every brick's store uses, the media where files
deposited on what a brick holds are kept."""

import hashlib
import os
import re
import signal
import sqlite3
import subprocess
import time
from pathlib import Path
from types import ModuleType

import pytest

from debussy import schema
from debussy.kernel.caller import DIRECTOR, OF_THE_DIRECTOR, Caller, Owner, director, engine, is_director, key, pair, shown
from debussy.kernel.clock import instant, now, seconds, shifted, stamp
from debussy.kernel.errors import DomainError, Kind, invalid, not_found, refused
from debussy.kernel.media import Media, read_text
from debussy.kernel.period import BUCKET_S, PERIODS, SPAN_S, STEP, checked_period, slot
from debussy.kernel.process import PROC, _state_in, runs
from debussy.kernel.settings import Settings, checkout
from debussy.kernel.sqlite import PAIRS, Ledger, Settled, _statements, pairs
from debussy.kernel.stamp import stat_stamp
from debussy.kernel.text import TITLE_MAX, clipped_title, duration, opening_title


def test_a_caller_is_the_director_unless_declared():
    assert Caller() == DIRECTOR == Caller("director", "")
    assert engine("sweep") == Caller("engine", "sweep")


def test_a_named_director_has_a_key_and_is_shown_by_its_login():
    alice = director("alice")
    assert alice == Caller("director", "alice") and key(alice) == "director:alice" and key(DIRECTOR) == "director"
    assert shown(alice, {}) == "alice" and shown(DIRECTOR, {}) == "director"


def test_the_director_is_recognised_by_its_predicate_whoever_it_is():
    assert all(is_director(x) for x in (DIRECTOR, director("alice"), "director", "director:alice"))
    assert not any(is_director(x) for x in (Caller("session", "abc"), engine("sweep"), "external", "directors", "engine:sweep"))


@pytest.mark.parametrize("login", ["Alice", "a b", "", "1a", "a" * 33])
def test_a_login_outside_its_form_is_refused(login):
    with pytest.raises(ValueError, match="login"):
        director(login)


def test_an_owner_is_the_director_s_unless_said_and_its_text_is_cut_in_two():
    assert Owner() == OF_THE_DIRECTOR == Owner("director", "")
    assert pair("ticket:12") == ("ticket", "12")
    assert pair("card:7:left") == ("card", "7:left")  # cut at the first colon: the ref is its owner's, never read


@pytest.mark.parametrize("text", ["", "director", "ticket:", ":12", "Ticket:12", "ticket:1 2"])
def test_a_text_that_is_not_a_kind_and_a_ref_is_no_owner_to_cut(text):
    with pytest.raises(ValueError, match="an owner is"):
        pair(text)


def test_many_parties_are_bound_as_one_parameter():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE t (owner_kind TEXT, owner_ref TEXT, n INTEGER)")
    db.executemany("INSERT INTO t VALUES (?, ?, ?)", [("ticket", "12", 1), ("ticket", "13", 2), ("director", "", 3)])
    found = db.execute(f"SELECT n FROM t WHERE (owner_kind, owner_ref) IN {PAIRS} ORDER BY n", (pairs([Owner("ticket", "12"), Owner()]),))
    assert [r[0] for r in found] == [1, 3]


def test_an_error_carries_its_kind_its_code_and_one_line():
    e = refused("PAUSE", "en pause")
    assert (e.kind, e.code, e.why, str(e)) == (Kind.REFUSED, "PAUSE", "en pause", "PAUSE: en pause")
    assert not_found("X", "x").kind == Kind.NOT_FOUND and invalid("X", "x").kind == Kind.INVALID
    assert isinstance(e, DomainError) and isinstance(e, Exception)


def test_the_clock_reads_and_writes_the_ledgers_stamps():
    at = "2026-11-08T10:00:00Z"
    assert stamp(instant(at)) == at and instant(at).tzinfo is not None and len(now()) == len(at)
    assert stamp(instant(at).timestamp()) == at and stamp(instant(at).timestamp() + 0.9) == at
    assert stamp(instant("2026-11-08T11:00:00+01:00")) == at and stamp(instant("2026-11-08T10:00:00")) == at
    assert stamp(instant(at).replace(tzinfo=None)) == at
    assert seconds(at, "2026-11-08T10:01:30Z") == 90 and seconds("2026-11-08T10:01:30Z", at) == -90
    assert shifted(at, 90) == "2026-11-08T10:01:30Z" and shifted(at, -86400) == "2026-11-07T10:00:00Z"
    with pytest.raises(ValueError, match="isoformat"):
        instant("hier")


class Notes(Ledger):
    """A brick's store as any brick would write one: its migrations, its rows."""

    V1 = "CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL);"
    V2 = "ALTER TABLE notes ADD COLUMN tag TEXT NOT NULL DEFAULT '';"

    def __init__(self, path, migrations=(V1, V2), *, migrate=True):  # its opener migrates, as `debussy start` does
        super().__init__(path, migrations, migrate=migrate)

    def add(self, body):
        self.db.execute("INSERT INTO notes (body) VALUES (?)", (body,))

    def bodies(self):
        return [r["body"] for r in self.db.execute("SELECT body FROM notes ORDER BY id")]


def test_a_new_file_gets_every_migration(tmp_path):
    n = Notes(tmp_path / "notes.sqlite")
    assert (n.version, n.migrated_from) == (2, 0)


def test_an_older_file_gets_only_what_it_lacks_and_keeps_its_rows(tmp_path):
    old = Notes(tmp_path / "n.sqlite", migrations=(Notes.V1,))
    old.add("kept")
    n = Notes(tmp_path / "n.sqlite")
    assert (n.version, n.migrated_from, n.bodies()) == (2, 1, ["kept"])


def test_an_older_file_is_refused_unless_its_opener_migrates_and_is_left_as_it_was(tmp_path):
    old = Notes(tmp_path / "n.sqlite", migrations=(Notes.V1,))
    old.add("kept")
    with pytest.raises(DomainError) as e:  # a code ahead of the file (a branch's, run where the instance's ledger is) only reads it
        Notes(tmp_path / "n.sqlite", migrate=False)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "LEDGER_BEHIND") and "v1" in e.value.why and "v2" in e.value.why
    assert Notes(tmp_path / "n.sqlite", migrations=(Notes.V1,), migrate=False).bodies() == ["kept"]


def test_a_ledger_knows_the_version_its_code_reads_up_to_and_the_files_apart(tmp_path):
    first = Notes(tmp_path / "n.sqlite", migrations=(Notes.V1,))
    Notes(tmp_path / "n.sqlite")
    assert (first.latest, first.version) == (1, 2)


def test_a_new_file_is_created_without_asking(tmp_path):
    n = Notes(tmp_path / "new.sqlite", migrate=False)
    assert (n.version, n.migrated_from) == (2, 0)


def test_opening_an_up_to_date_file_changes_nothing(tmp_path):
    Notes(tmp_path / "n.sqlite")
    again = Notes(tmp_path / "n.sqlite")
    assert (again.version, again.migrated_from) == (2, 2)


def test_a_failing_migration_leaves_the_file_at_its_version(tmp_path):
    Notes(tmp_path / "n.sqlite", migrations=(Notes.V1,))
    with pytest.raises(sqlite3.OperationalError):
        Notes(tmp_path / "n.sqlite", migrations=(Notes.V1, "THIS IS NOT SQL;"))
    assert Notes(tmp_path / "n.sqlite", migrations=(Notes.V1,)).version == 1


class Family(Ledger):
    """A parent table and a child that references it, as a brick's runs reference its sessions."""

    V1 = """
        CREATE TABLE parents (id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('a', 'b')));
        CREATE TABLE children (id TEXT PRIMARY KEY, parent TEXT NOT NULL REFERENCES parents(id));
        INSERT INTO parents VALUES ('p1', 'a'); INSERT INTO children VALUES ('c1', 'p1');
    """
    # SQLite cannot drop a CHECK: the table is rebuilt (create, copy, drop, rename), the children still pointing at it.
    REBUILD = """
        CREATE TABLE parents_v2 (id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind <> ''));
        INSERT INTO parents_v2 SELECT id, kind FROM parents;
        DROP TABLE parents;
        ALTER TABLE parents_v2 RENAME TO parents;
    """

    def __init__(self, path, migrations=(V1, REBUILD)):
        super().__init__(path, migrations, migrate=True)


def test_a_migration_may_rebuild_a_table_that_others_reference(tmp_path):
    f = Family(tmp_path / "f.sqlite")
    f.db.execute("INSERT INTO parents VALUES ('p2', 'c')")
    assert f.version == 2 and f.db.execute("SELECT parent FROM children").fetchone()[0] == "p1"
    with pytest.raises(sqlite3.IntegrityError):
        f.db.execute("INSERT INTO children VALUES ('c2', 'nobody')")


def test_a_migration_that_leaves_rows_pointing_nowhere_is_not_kept(tmp_path):
    Family(tmp_path / "f.sqlite", migrations=(Family.V1,))
    with pytest.raises(RuntimeError, match="point nowhere"):
        Family(tmp_path / "f.sqlite", migrations=(Family.V1, "DELETE FROM parents;"))
    f = Family(tmp_path / "f.sqlite", migrations=(Family.V1,))
    assert f.version == 1 and f.db.execute("SELECT COUNT(*) FROM parents").fetchone()[0] == 1


def test_a_migration_another_process_applied_meanwhile_is_not_run_again(tmp_path):
    early = Notes(tmp_path / "n.sqlite", migrations=(Notes.V1,))
    Notes(tmp_path / "n.sqlite")
    early._migrations = (Notes.V1, Notes.V2)
    early._migrate(True)
    assert early.version == 2 and early.migrated_from == 2


def test_a_migration_is_read_statement_by_statement():
    assert list(_statements("CREATE TABLE a (x);\n  -- a note\nINSERT INTO a VALUES (';');  ")) == [
        "CREATE TABLE a (x);",
        "\n  -- a note\nINSERT INTO a VALUES (';');",
    ]


def test_a_file_newer_than_the_code_is_refused(tmp_path):
    Notes(tmp_path / "n.sqlite")
    with pytest.raises(RuntimeError, match="v2"):
        Notes(tmp_path / "n.sqlite", migrations=(Notes.V1,))


# A migration applied is never edited: a file migrated past it would never see the change. `schema.lock` carries the fingerprint of
# each one, in order; the migrations of `debussy.schema` must start with them, and a new one is a new line at the end.
LOCK = Path(__file__).with_name("schema.lock")


def fingerprint(sql: str) -> str:
    return hashlib.sha256(sql.encode()).hexdigest()[:16]


def rewritten(locked: list[str], migrations: list[tuple[str, str]]) -> list[str]:
    """What breaks the rule, for `migrations` (each its name and its SQL, in order) against the `locked` fingerprints: one edited, one
    removed, and one added that the lock does not carry yet (with the line to append)."""
    found = [fingerprint(sql) for _, sql in migrations]
    wrong = [
        f"migration {n} ({name}) was edited: a change is a new migration at the end"
        for n, ((name, _), was, now) in enumerate(zip(migrations, locked, found, strict=False), 1)
        if was != now
    ]
    wrong += [f"migration {n} is gone: one applied is never removed" for n in range(len(found) + 1, len(locked) + 1)]
    wrong += [
        f"migration {n} is not in schema.lock: append `{found[n - 1]} {name}`"
        for n, (name, _) in enumerate(migrations, 1)
        if n > len(locked)
    ]
    return wrong


def test_a_migration_once_applied_is_never_rewritten():
    bricks = [m for m in vars(schema).values() if isinstance(m, ModuleType) and m.__name__.startswith("debussy.")]
    names: dict[str, str] = {}
    for b in bricks:
        for k, v in vars(b).items():
            if re.fullmatch(r"SCHEMA_V\d+", k):
                names.setdefault(v, f"{b.__name__.rpartition('.')[2]}.{k}")
    locked = [line.split()[0] for line in LOCK.read_text().splitlines() if line.strip() and not line.startswith("#")]
    wrong = rewritten(locked, [(names.get(sql, "?"), sql) for sql in schema.MIGRATIONS])
    assert not wrong, "\n".join(wrong)


def test_the_migration_guard_bites():
    a, b = ("x.SCHEMA_V1", "CREATE TABLE a (x);"), ("x.SCHEMA_V2", "ALTER TABLE a ADD COLUMN y;")
    locked = [fingerprint(a[1]), fingerprint(b[1])]
    assert rewritten(locked, [a, b]) == []
    assert rewritten(locked, [a, (b[0], b[1] + " ")]) == ["migration 2 (x.SCHEMA_V2) was edited: a change is a new migration at the end"]
    assert rewritten(locked, [a]) == ["migration 2 is gone: one applied is never removed"]
    assert rewritten(locked[:1], [a, b]) == [f"migration 2 is not in schema.lock: append `{locked[1]} x.SCHEMA_V2`"]


def test_the_mark_moves_when_a_commit_reaches_the_file_from_this_connection_or_another(tmp_path):
    here, there = Notes(tmp_path / "n.sqlite"), Notes(tmp_path / "n.sqlite")  # the gateway, and a CLI in another process
    before = here.mark()
    assert here.mark() == before, "a read moves nothing"
    with here.transaction():
        here.add("from here")
    mine = here.mark()
    assert mine != before
    with there.transaction():
        there.add("from there")
    assert here.mark() != mine, "another connection's commit moves it too"
    theirs = here.mark()
    with pytest.raises(sqlite3.IntegrityError), there.transaction():
        there.add(None)
    assert here.mark() == theirs, "a rolled-back transaction leaves it where it was"


def test_a_step_settled_runs_again_only_once_the_mark_moved_or_after_a_refusal():
    at = ["1.0"]
    step = Settled(lambda: at[0])
    assert step.due() == "1.0", "a step never run is due"
    step.ran("1.0")
    assert step.due() is None, "nothing was written since it ran whole"
    at[0] = "1.1"
    first = step.due()
    assert first == "1.1"
    at[0] = "1.2"  # a commit lands while it runs: read before its reads, the mark it settles at is behind
    step.ran(first)
    assert step.due() == "1.2"
    step.refused()  # an act refused by what the ledger does not say (the pause)
    step.ran("1.2")
    assert step.due() == "1.2", "a refused run is not settled: the next pass runs it again"
    step.ran("1.2")
    assert step.due() is None, "the next run, refused nothing, settles"


def test_a_step_settled_with_a_clock_runs_again_once_it_is_30_s_old_or_the_clock_went_back():
    now = ["2026-11-10T10:00:00Z"]
    step = Settled(lambda: "1.0", lambda: now[0])
    first = step.due()
    assert first == "1.0"
    now[0] = "2026-11-10T10:00:10Z"  # the run takes 10 s: its age counts from its start
    step.ran(first)
    now[0] = "2026-11-10T10:00:29Z"
    assert step.due() is None
    now[0] = "2026-11-10T10:00:30Z"
    assert step.due() == "1.0"
    step.ran("1.0")
    now[0] = "2026-11-10T09:00:00Z"
    assert step.due() == "1.0", "a clock set back runs it again rather than hold it for an hour"


def test_a_transaction_keeps_all_or_nothing():
    n = Notes(":memory:")
    with n.transaction():
        n.add("a")
    with pytest.raises(sqlite3.IntegrityError), n.transaction():
        n.add("b")
        n.add(None)
    assert n.bodies() == ["a"]


def test_the_checkout_is_found_from_a_file_inside_it_and_is_none_once_installed(tmp_path):
    home = checkout()
    assert home is not None and (home / "core" / "pyproject.toml").is_file()
    assert checkout(tmp_path / "site-packages" / "debussy" / "settings.py") is None


def test_a_file_is_kept_under_its_key_with_a_name_no_other_deposit_has(tmp_path):
    media = Media(tmp_path / "media" / "cards")
    source = tmp_path / "capture écran (1).png"
    source.write_text("png")
    first, second = media.keep(12, source), media.keep(12, source)
    assert first != second and first.endswith("-capture-cran-1-.png")
    assert media.path(12, first) == tmp_path / "media" / "cards" / "12" / first and media.path(12, first).read_text() == "png"
    source.unlink()  # a copy: the folder it came from may go
    assert media.path(12, first).read_text() == "png"
    assert not media.path(13, first).exists()


def test_a_file_dropped_is_gone_and_dropping_it_again_is_no_mistake(tmp_path):
    media = Media(tmp_path)
    source = tmp_path / "a.txt"
    source.write_text("a")
    name = media.keep(1, source)
    media.drop(1, name)
    media.drop(1, name)
    assert not media.path(1, name).exists() and source.exists()


def test_a_file_that_is_not_there_or_cannot_be_kept_is_refused(tmp_path):
    media = Media(tmp_path / "media")
    with pytest.raises(DomainError) as e:
        media.keep(1, tmp_path / "absent.txt")
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "FILE")
    (tmp_path / "media").write_text("not a folder")  # the root is a file: nothing can be kept under it
    source = tmp_path / "a.txt"
    source.write_text("a")
    with pytest.raises(DomainError) as e:
        media.keep(1, source)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "FILE")


def test_a_name_is_cut_to_its_last_eighty_characters(tmp_path):
    media = Media(tmp_path)
    source = tmp_path / ("x" * 200 + ".md")
    source.write_text("x")
    name = media.keep(1, source)
    assert name.split("-", 1)[1] == ("x" * 77 + ".md")  # NAME_MAX, the end of the name (its extension) kept


def test_media_drops_only_a_file_of_its_own_key_never_a_path_that_leaves_it(tmp_path):
    media = Media(tmp_path / "media")
    kept = media.write(1, "a.md", b"x")
    outside = tmp_path / "outside.txt"
    outside.write_text("x")
    for name in (
        "",
        "..",
        "../outside.txt",
        "../../outside.txt",
        "a/b/c.md",
        "sub/..",
        "../a.md",
        "/a.md",
        "sub/",
        "sub\\a.md",
        kept + "/..",
    ):
        with pytest.raises(DomainError) as e:
            media.drop(1, name)
        assert (e.value.kind, e.value.code) == (Kind.INVALID, "FILE")
    assert outside.exists() and media.path(1, kept).exists()
    media.drop(1, kept)
    media.drop(1, kept)
    assert not media.path(1, kept).exists()


def test_media_keeps_a_file_under_a_folder_of_its_own_and_drops_it_there(tmp_path):
    media = Media(tmp_path / "media")
    source = tmp_path / "f.md"
    source.write_text("x")
    name = media.keep(12, source, under="framing")
    assert name.startswith("framing/") and name.endswith("-f.md")
    assert media.path(12, name).parent == tmp_path / "media" / "12" / "framing"
    assert media.path(12, name).read_text() == "x"
    odd = media.keep(12, source, under="we ird/ty pe")
    assert odd.split("/")[0] == "we-ird-ty-pe" and odd.count("/") == 1
    media.drop(12, name)
    assert not media.path(12, name).exists() and source.exists()
    for bad in ("..", "."):
        with pytest.raises(DomainError) as e:
            media.keep(12, source, under=bad)
        assert (e.value.kind, e.value.code) == (Kind.INVALID, "FILE")


def test_a_keys_folder_is_cleared_whole_and_no_other(tmp_path):
    source = tmp_path / "a.png"
    source.write_text("png")
    media = Media(tmp_path / "media")
    media.keep(12, source)
    kept = media.keep(13, source)
    media.clear(12)
    media.clear(99)
    assert not (tmp_path / "media" / "12").exists() and media.path(13, kept).exists()


def test_an_opening_title_is_the_first_non_empty_line_folded_and_cut():
    assert opening_title("\n  \n  Où en est-on ?  \nLe détail suit.") == "Où en est-on ?"
    assert opening_title("Un   titre\tespacé") == "Un titre espacé"
    cut = opening_title("x" * 300)
    assert len(cut) == TITLE_MAX and cut.endswith("x…")
    assert opening_title("") == opening_title(" \n\t \n") == ""


@pytest.mark.parametrize("gap", [" ", "\n\n  ", "\u00a0", " " * 30, "\x1f\x85"])
def test_a_clipped_title_is_the_whole_text_folded_then_cut_wherever_its_spaces_are(gap):
    for words in range(12):
        for tail in ("", gap, "x" * 30):
            text = gap + gap.join("mot"[: 1 + i % 3] for i in range(words)) + tail
            whole = " ".join(text.split())
            for at in (2, 7, 10, 20):
                assert clipped_title(text, at) == (whole if len(whole) <= at else whole[: at - 1] + "…")


def test_a_metered_lock_counts_the_outermost_take_only(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite", ())
    with ledger.metered() as meter, ledger.lock, ledger.lock:
        pass
    assert meter.taken == 1 and meter.held > 0 and meter.longest == meter.held


def test_a_meter_says_how_long_its_scope_lasted(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite", ())
    with ledger.metered() as outer, ledger.metered() as inner, ledger.lock:
        time.sleep(0.01)
    assert outer.elapsed >= 0.01 and outer.elapsed >= outer.waited + outer.held
    assert 0.01 <= inner.elapsed <= outer.elapsed


def test_a_metered_lock_says_how_long_it_waited(tmp_path):
    import threading

    ledger = Ledger(tmp_path / "l.sqlite", ())
    taken, release = threading.Event(), threading.Event()

    def other():
        with ledger.lock:
            taken.set()
            release.wait(5)

    t = threading.Thread(target=other)
    t.start()
    taken.wait(5)
    with ledger.metered() as meter:
        threading.Timer(0.05, release.set).start()
        with ledger.lock:
            pass
    t.join()
    assert meter.waited > 0 and meter.taken == 1


def test_a_meter_counts_the_takes_of_a_thread_that_copied_its_context(tmp_path):
    import asyncio

    ledger = Ledger(tmp_path / "l.sqlite", ())

    def take():
        with ledger.lock:
            pass

    async def run():
        with ledger.metered() as outer, ledger.metered() as inner:
            await asyncio.to_thread(take)
        return outer, inner

    outer, inner = asyncio.run(run())
    assert outer.taken == 1 and inner.taken == 1


def test_a_meter_counts_the_statements_run_in_its_scope(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite", ())
    ledger.db.execute("CREATE TABLE t (a)")
    with ledger.metered() as meter:
        for i in range(3):
            ledger.db.execute("INSERT INTO t VALUES (?)", (i,))
        ledger.db.executemany("INSERT INTO t VALUES (?)", [(1,), (2,)])
    assert meter.statements == 4
    ledger.db.execute("SELECT 1")
    assert meter.statements == 4


def test_nested_meters_both_count_a_statement(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite", ())
    with ledger.metered() as outer:
        ledger.db.execute("SELECT 1")
        with ledger.metered() as inner:
            ledger.db.execute("SELECT 2")
    assert (outer.statements, inner.statements) == (2, 1)


def test_a_read_apart_is_counted_and_the_connection_stays_sqlite_s(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite", ())
    with ledger.metered() as meter, ledger.reading():
        ledger.db.execute("SELECT 1").fetchall()
        ledger.db.execute("SELECT 2").fetchall()
        assert type(ledger._connection()).__mro__[1] is sqlite3.Connection
    assert meter.statements == 2
    assert isinstance(ledger._writer, sqlite3.Connection)


def test_threads_that_copied_the_context_count_exactly(tmp_path):
    import asyncio

    ledger = Ledger(tmp_path / "l.sqlite", ())

    def run_many():
        for _ in range(200):
            ledger.db.execute("SELECT 1")

    async def run():
        with ledger.metered() as meter:
            await asyncio.gather(*(asyncio.to_thread(run_many) for _ in range(4)))
        return meter

    assert asyncio.run(run()).statements == 800


def test_a_script_is_not_counted(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite", ())
    with ledger.metered() as meter:
        ledger.db.executescript("CREATE TABLE t (a); INSERT INTO t VALUES (1);")
    assert meter.statements == 0


def test_the_query_test_of_the_method_holds(world):
    """The example of docs/agents/performance.md against a real verb of a brick: the count stays when N goes from 1 to 10."""
    from debussy.session import Start, Tell

    def names_of(n: int) -> int:
        ids = [world.sessions.tell(Tell(name=f"q{n}-{i}", text="x", start=Start(cwd="."))).session for i in range(n)]
        with world.ledger.metered() as took:
            assert len(world.sessions.names(ids)) == n
        return int(took.statements)

    one, ten = names_of(1), names_of(10)
    assert one == ten and 1 <= ten <= 3


def test_the_ledger_s_lock_keeps_the_api_of_an_rlock(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite", ())
    assert not ledger.lock._is_owned()
    assert ledger.lock.acquire(blocking=False)
    assert ledger.lock._is_owned()
    ledger.lock.release()
    assert not ledger.lock._is_owned()
    assert ledger.lock.acquire(timeout=1)
    ledger.lock.release()


def _scratch(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite", ("CREATE TABLE t (n INTEGER);",))
    return ledger


def test_a_read_apart_does_not_wait_for_the_held_lock(tmp_path):
    import threading

    ledger = _scratch(tmp_path)
    with ledger.lock, ledger.transaction():
        ledger.db.execute("INSERT INTO t VALUES (1)")
    held, release, seen = threading.Event(), threading.Event(), []

    def hold():
        with ledger.lock:
            held.set()
            release.wait(5)

    def read():
        with ledger.reading(), ledger.lock:
            seen.append(ledger.db.execute("SELECT n FROM t").fetchall())

    a = threading.Thread(target=hold)
    a.start()
    held.wait(5)
    b = threading.Thread(target=read)
    b.start()
    b.join(2)
    finished = not b.is_alive()
    release.set()
    a.join()
    assert finished and [tuple(r) for r in seen[0]] == [(1,)]


def test_a_write_apart_outside_a_transaction_fails(tmp_path):
    ledger = _scratch(tmp_path)
    with ledger.reading(), pytest.raises(sqlite3.OperationalError):
        ledger.db.execute("INSERT INTO t VALUES (1)")


def test_a_transaction_apart_runs_on_the_writer_under_the_lock(tmp_path):
    ledger = _scratch(tmp_path)
    with ledger.reading():
        with ledger.transaction():
            ledger.db.execute("INSERT INTO t VALUES (7)")
            assert ledger.lock._is_owned()
        assert not ledger.lock._is_owned()
        assert ledger.db.execute("SELECT n FROM t").fetchone()[0] == 7


def test_a_read_apart_sees_what_another_thread_just_committed(tmp_path):
    import threading

    ledger = _scratch(tmp_path)
    with ledger.reading():
        assert ledger.db.execute("SELECT count(*) FROM t").fetchone()[0] == 0

        def write():
            with ledger.lock, ledger.transaction():
                ledger.db.execute("INSERT INTO t VALUES (1)")

        t = threading.Thread(target=write)
        t.start()
        t.join()
        assert ledger.db.execute("SELECT count(*) FROM t").fetchone()[0] == 1


def test_a_reader_refuses_a_ledger_whose_schema_is_not_this_code_s(tmp_path):
    ledger = _scratch(tmp_path)
    other = sqlite3.connect(tmp_path / "l.sqlite")
    other.execute(f"PRAGMA user_version={ledger.latest + 1}")
    other.close()
    with ledger.reading(), pytest.raises(RuntimeError, match="ledger schema v2, this code reads up to v1"):
        ledger.db.execute("SELECT 1")
    check = sqlite3.connect(tmp_path / "l.sqlite")
    assert check.execute("PRAGMA user_version").fetchone()[0] == ledger.latest + 1


def test_a_function_is_on_every_connection(tmp_path):
    from debussy.card.store import CardStore

    ledger = _scratch(tmp_path)
    ledger.function("twice", 1, lambda x: x * 2)
    with ledger.reading():
        assert ledger.db.execute("SELECT twice(2)").fetchone()[0] == 4
        ledger.function("thrice", 1, lambda x: x * 3)  # after the reader is open
        assert ledger.db.execute("SELECT thrice(2)").fetchone()[0] == 6
    full = Ledger(tmp_path / "full.sqlite", schema.MIGRATIONS)
    CardStore(full)
    with full.reading():
        assert full.db.execute("SELECT card_fold('Été')").fetchone()[0] == "ete"


def test_reading_changes_nothing_in_memory():
    ledger = Ledger(":memory:", ())
    with ledger.reading():
        with ledger.lock:
            assert ledger.lock._is_owned()
        with ledger.lock:
            assert ledger.db.execute("SELECT 1").fetchone()[0] == 1
            assert ledger._writer is ledger._connection()


def test_the_mark_moves_at_every_commit_whoever_makes_it_and_stays_while_nothing_is_kept(tmp_path):
    ledger = _scratch(tmp_path)
    marks = [ledger.mark()]
    with ledger.reading():
        assert ledger.mark() == marks[0], "the same inside a reading and outside"
        with ledger.transaction():
            ledger.db.execute("INSERT INTO t VALUES (1)")
        marks.append(ledger.mark())
    other = sqlite3.connect(tmp_path / "l.sqlite")  # another process, as the CLI
    with other:
        other.execute("INSERT INTO t VALUES (2)")
    other.close()
    marks.append(ledger.mark())
    with pytest.raises(KeyError), ledger.transaction():
        ledger.db.execute("INSERT INTO t VALUES (3)")
        raise KeyError
    assert ledger.mark() == marks[-1] and len(set(marks)) == 3


def test_a_mark_waits_for_no_transaction_says_the_last_one_kept_and_is_counted_by_no_scope(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    ledger = _scratch(tmp_path)
    before = ledger.mark()
    with ThreadPoolExecutor(1) as loop, ledger.transaction():  # the gateway's loop asks while the pass writes
        ledger.db.execute("INSERT INTO t VALUES (1)")
        assert loop.submit(ledger.mark).result(5) == before
    with ledger.metered() as took:
        assert ledger.mark() != before
    assert (took.taken, took.statements) == (0, 0)


def test_the_version_is_read_apart_while_the_lock_is_held(tmp_path):
    import threading

    ledger = _scratch(tmp_path)
    held, release = threading.Event(), threading.Event()

    def hold():
        with ledger.lock:
            held.set()
            release.wait(5)

    t = threading.Thread(target=hold)
    t.start()
    held.wait(5)
    try:
        with ledger.reading():
            assert ledger.version == ledger.latest  # would wait for the release, then fail the test's 5 s bound
    finally:
        release.set()
        t.join()


def test_a_ledger_with_a_dev_mode_row_migrates_and_loses_the_table(tmp_path):
    path = tmp_path / "l.sqlite"
    upto = schema.MIGRATIONS[:102]  # before the dev mode went
    ledger = Ledger(path, upto, migrate=True)
    ledger.db.execute("INSERT INTO instance_mode (id, checkout) VALUES (1, '/src/debussy')")
    ledger.db.commit()
    ledger.db.close()
    migrated = Ledger(path, schema.MIGRATIONS, migrate=True)
    assert migrated.version == migrated.latest
    assert migrated.db.execute("SELECT 1 FROM sqlite_master WHERE name = 'instance_mode'").fetchone() is None


def _clone(tmp_path):
    clone = tmp_path / "acme"
    (clone / "src").mkdir(parents=True)
    (clone / "debussy.toml").write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\n')
    return clone


def test_in_the_work_debussy_finds_no_runtime(tmp_path):
    """ADR 0075 (amended): a run's token, a working folder inside a clone of the instance and no runtime named: the clone's Debussy
    does not find the instance's state by the folder; one that is told its runtime passes, and so does one with no token."""
    clone = _clone(tmp_path)
    with pytest.raises(DomainError) as e:
        Settings.from_env({"DEBUSSY_TOKEN": "t"}, cwd=clone / "src")
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "IN_THE_WORK")
    assert "DEBUSSY_RUNTIME" in e.value.why and "travail" in e.value.why
    named = Settings.from_env({"DEBUSSY_TOKEN": "t", "DEBUSSY_RUNTIME": str(tmp_path / "st")}, cwd=clone / "src")
    assert named.runtime == tmp_path / "st"
    # a named instance with no named runtime is the same hole: it would resolve the real ledger by the instance's id
    with pytest.raises(DomainError) as e:
        Settings.from_env({"DEBUSSY_TOKEN": "t", "DEBUSSY_INSTANCE": str(clone)}, cwd=tmp_path)
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "IN_THE_WORK")
    assert Settings.from_env({}, cwd=clone / "src").instance is not None


def test_in_the_work_a_checkout_keeps_its_own_runtime(tmp_path):
    """ADR 0075 (amended): a folder with no instance above it (a checkout of Debussy, a worktree) keeps the runtime of its own."""
    bare = tmp_path / "wt"
    bare.mkdir()
    s = Settings.from_env({"DEBUSSY_TOKEN": "t", "DEBUSSY_HOME": str(bare)}, cwd=bare)
    assert s.instance is None and s.runtime == bare / "runtime"


def test_a_period_is_one_of_three_and_another_is_refused_naming_them():
    assert [checked_period(p) for p in PERIODS] == ["24h", "7d", "30d"]
    assert set(SPAN_S) == set(BUCKET_S) == set(PERIODS) and BUCKET_S["24h"] == STEP
    with pytest.raises(DomainError) as e:
        checked_period("1y")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "PERIOD") and "24h, 7d, 30d" in e.value.why


def test_a_stamp_falls_in_one_slot_of_five_minutes_or_of_the_width_asked():
    assert slot("2026-11-09T09:00:00Z") == slot("2026-11-09T09:04:59Z") != slot("2026-11-09T09:05:00Z")
    assert slot("2026-11-09T09:00:00Z", 3600) == slot("2026-11-09T09:59:59Z", 3600) != slot("2026-11-09T10:00:00Z", 3600)


def test_a_file_is_read_as_text_or_says_why_not(tmp_path):
    (tmp_path / "a.md").write_text("été", encoding="utf-8")
    (tmp_path / "b.bin").write_bytes(b"\xff\xfe")
    assert read_text(tmp_path / "a.md") == "été"
    with pytest.raises(DomainError) as e:
        read_text(tmp_path / "none.md")
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "FILE")
    with pytest.raises(DomainError) as e:
        read_text(tmp_path / "b.bin")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "FILE")


def test_a_duration_is_said_in_seconds_minutes_hours_or_days():
    assert [duration(s) for s in (0, 59, 60, 3599, 3900, 86399, 183600)] == ["0s", "59s", "1m", "59m", "1h05", "23h59", "2d03h"]


def test_a_group_runs_while_a_member_runs_and_not_once_it_is_only_a_zombie():
    child = subprocess.Popen(["sleep", "30"], start_new_session=True)
    try:
        assert runs(child.pid)
        os.kill(child.pid, signal.SIGKILL)
        while _state_in(PROC / str(child.pid) / "stat", child.pid) != "Z":
            time.sleep(0.01)
        os.killpg(child.pid, 0)  # the zombie keeps its group there, left unreaped as an orphan's would be by a slow init
        assert not runs(child.pid)
    finally:
        child.kill()
        child.wait()
    assert not runs(child.pid)


def _proc(tmp_path: Path, *stats: str) -> Path:
    for pid, stat in enumerate(stats, 100):
        (tmp_path / str(pid)).mkdir(parents=True)
        (tmp_path / str(pid) / "stat").write_text(stat)
    (tmp_path / "self").mkdir(parents=True)
    return tmp_path


def test_a_group_s_members_are_read_from_proc_by_their_state_whatever_their_name(tmp_path):
    g = os.getpgrp()  # a group that is there: `runs` asks `proc` of it only then
    zombies = (f"100 (sh) Z 1 {g} 0", f"101 (a) S 1 b) Z 1 {g} 0", f"102 (other) S 1 {g + 1} 0")
    assert not runs(g, _proc(tmp_path / "z", *zombies))
    assert runs(g, _proc(tmp_path / "r", *zombies, f"103 (python3) S 1 {g} 0"))
    assert runs(g, _proc(tmp_path / "none", f"100 (other) R 1 {g + 1} 0"))  # none of the group seen: another namespace's /proc
    assert runs(g, tmp_path / "missing")  # no /proc (macOS): the group being there is all that is known


def test_a_group_whose_leader_runs_is_told_by_it_alone(tmp_path, monkeypatch):
    g = os.getpgrp()
    (tmp_path / str(g)).mkdir()
    leader = tmp_path / str(g) / "stat"
    leader.write_text(f"{g} (sh) S 1 {g} 0")
    with monkeypatch.context() as patch:
        patch.setattr(os, "listdir", None)  # no other process is looked for
        assert runs(g, tmp_path)
    leader.write_text(f"{g} (sh) Z 1 {g} 0")
    assert not runs(g, tmp_path)
    (tmp_path / "7").mkdir()
    (tmp_path / "7" / "stat").write_text(f"7 (left) S 1 {g} 0")
    assert runs(g, tmp_path)  # what its leader left behind still runs


def test_a_group_reaped_while_proc_is_read_does_not_run(tmp_path, monkeypatch):
    there = iter([None, ProcessLookupError()])  # there when asked, gone once its members were looked for

    def killpg(pgid, sig):
        if gone := next(there):
            raise gone

    monkeypatch.setattr(os, "killpg", killpg)
    assert not runs(4242, _proc(tmp_path))


def test_a_view_builds_its_validator_and_serializer_on_first_use():
    """A command uses a handful of the domain's views: none pays at import for the others' validators and serializers (defer_build)."""
    from debussy.kernel.views import View

    class Probe(View):
        n: int = 0
        label: str = ""

    assert not Probe.__pydantic_complete__
    assert Probe.model_validate({"n": 1}).model_dump() == {"n": 1, "label": ""}
    assert Probe.__pydantic_complete__
    assert Probe.model_json_schema(mode="serialization")["required"] == ["n", "label"]  # every field said, as before


def test_a_stamp_moves_with_a_file_or_an_entry_and_one_entry_that_does_not_stat_blinds_it_to_none_other(tmp_path):
    """What the gateway's mark adds of the instance's files (ADR 0087, amended): an entry that does not stat (a dangling link, a file
    gone while the folder was read) says so, and the folder's other entries still move the stamp."""
    folder, file = tmp_path / "boards", tmp_path / "debussy.toml"
    folder.mkdir()
    (folder / "lost.toml").symlink_to(tmp_path / "nowhere")
    before = stat_stamp([file], [folder])
    assert stat_stamp([file], [folder]) == before and len(before) == 12
    file.write_text("x")
    assert stat_stamp([file], [folder]) != before
    before = stat_stamp([file], [folder])
    (folder / "x.toml").write_text("")
    assert stat_stamp([file], [folder]) != before
    before = stat_stamp([file], [folder])
    (folder / "x.toml").write_text("[board]")
    assert stat_stamp([file], [folder]) != before
    assert stat_stamp([file], [folder], known=("cast", 1)) != stat_stamp([file], [folder], known=("cast", 2))
