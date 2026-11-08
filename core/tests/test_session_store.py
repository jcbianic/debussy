import sqlite3

import pytest

from debussy.domain.session import Caller, Event, Message, Run, SessionEntry
from debussy.repository.session_store import SCHEMA_VERSION, SqliteSessionStore


def sess(i, name=None, **kw):
    return SessionEntry(**{"id": f"{i:08d}-aaaa", "name": name or f"s{i}", "status": "held", "started_at": f"2026-11-08T10:00:{i:02d}Z", **kw})


@pytest.fixture
def store():
    return SqliteSessionStore(":memory:")


def test_session_round_trips_every_field(store):
    s = sess(1, cwd="/w", model="sonnet", thread="fil-1", owner=Caller("session", session="beta"), cost_usd=1.5, ended_at="e",
             closed_at="c", closed_by=Caller("engine", entry="sweep"), closed_reason="done")
    store.save_session(s)
    assert store.session(s.id) == s


def test_save_session_updates_in_place(store):
    store.save_session(sess(1))
    store.save_session(sess(1, status="running"))
    assert [x.status for x in store.sessions()] == ["running"]


def test_lookup_by_id_name_and_prefix(store):
    store.save_session(sess(1, "alpha"))
    store.save_session(sess(2, "beta"))
    assert store.session("alpha").id.startswith("00000001")
    assert store.session("00000002").name == "beta"
    assert store.session("0000") is None   # ambiguous prefix
    assert store.session("000") is None    # below the minimum prefix
    assert store.session("nope") is None and store.session("") is None


def test_prefix_wildcards_are_not_patterns(store):
    store.save_session(sess(1))
    assert store.session("%%%%") is None and store.session("____") is None


def test_a_name_is_unique_among_open_sessions_only(store):
    store.save_session(sess(1, "alpha"))
    with pytest.raises(sqlite3.IntegrityError):
        store.save_session(sess(2, "alpha"))
    store.save_session(sess(1, "alpha", closed_at="c"))
    store.save_session(sess(2, "alpha"))   # the name is free again
    assert store.session("alpha").id.startswith("00000002")   # the open one wins


def test_a_closed_name_resolves_to_the_newest_closed(store):
    store.save_session(sess(1, "alpha", closed_at="c"))
    store.save_session(sess(2, "alpha", closed_at="c"))
    assert store.session("alpha").id.startswith("00000002")


def test_sessions_filters_and_order(store):
    store.save_session(sess(1, status="done", thread="a", closed_at="c"))
    store.save_session(sess(2, status="running", thread="a"))
    store.save_session(sess(3, status="running", thread="b"))
    assert [s.name for s in store.sessions()] == ["s3", "s2", "s1"]   # newest first
    assert [s.name for s in store.sessions(closed=False)] == ["s3", "s2"]
    assert [s.name for s in store.sessions(closed=True)] == ["s1"]
    assert [s.name for s in store.sessions(status="running", thread="a")] == ["s2"]
    assert [s.name for s in store.sessions(limit=1)] == ["s3"]
    with pytest.raises(ValueError):
        store.sessions(colour="red")


def test_runs_round_trip_and_order(store):
    store.save_session(sess(1))
    r2 = Run("r2", "00000001-aaaa", 2, "running", "t2", Caller("engine", entry="sweep"), pid=7)
    r1 = Run("r1", "00000001-aaaa", 1, "done", "t1", ended_at="e", cost_usd=0.5, turns=3, result="ok", exit_code=0, transcript="/t")
    store.save_run(r2)
    store.save_run(r1)
    assert store.runs("00000001-aaaa") == [r1, r2]
    assert store.runs(live=True) == [r2] and store.count_live_runs() == 1
    store.save_run(Run("r2", "00000001-aaaa", 2, "done", "t2", ended_at="e"))
    assert store.count_live_runs() == 0


def test_run_numbers_are_unique_per_session(store):
    store.save_session(sess(1))
    store.save_run(Run("r1", "00000001-aaaa", 1, "done", "t"))
    with pytest.raises(sqlite3.IntegrityError):
        store.save_run(Run("r2", "00000001-aaaa", 1, "done", "t"))


def test_messages_queue_deliver_and_undeliver(store):
    store.save_session(sess(1))
    sid = "00000001-aaaa"
    a = store.messages.add(Message(sid, "t1", "director", "un"))
    b = store.messages.add(Message(sid, "t2", "director", "deux"))
    assert (a.id, b.id) == (1, 2) and store.messages.count_pending(sid) == 2 and store.messages.count_pending() == 2
    assert [m.body for m in store.messages.pending(sid)] == ["un", "deux"]
    assert store.messages.deliver([a.id], "r1", "t3") == 1
    assert store.messages.deliver([a.id], "r9", "t4") == 0   # a message is delivered once
    assert store.messages.deliver([], "r1", "t") == 0
    assert [m.state for m in store.messages.all(sid)] == ["delivered", "pending"]
    assert store.messages.all(sid)[0].run == "r1"
    assert store.messages.undeliver("r1") == 1 and store.messages.count_pending(sid) == 2


def test_waiting_lists_sessions_to_wake(store):
    store.save_session(sess(1))                      # a pending message, no run: a held start
    store.save_session(sess(2))                      # a pending message, a live run: not yet
    store.save_session(sess(3))                      # nothing pending
    store.save_session(sess(4, closed_at="c"))       # closed
    for i in (1, 2, 4):
        store.messages.add(Message(f"{i:08d}-aaaa", "t", "d", "x"))
    store.save_run(Run("r2", "00000002-aaaa", 1, "running", "t"))
    assert [s.name for s in store.messages.waiting()] == ["s1"]
    store.save_run(Run("r2", "00000002-aaaa", 1, "done", "t"))
    assert [s.name for s in store.messages.waiting()] == ["s1", "s2"]


def test_transaction_commits_or_rolls_back(store):
    with store.transaction():
        store.save_session(sess(1))
    with pytest.raises(RuntimeError):
        with store.transaction():
            store.save_session(sess(2))
            raise RuntimeError("boom")
    assert [s.name for s in store.sessions()] == ["s1"]


def test_events_trail(store):
    store.save_session(sess(1))
    for i in range(3):
        store.log(Event(f"t{i}", Caller("session", session="beta"), "tell", "00000001-aaaa", f"r{i}", detail=str(i)))
    evs = store.events("00000001-aaaa", limit=2)
    assert [e.detail for e in evs] == ["1", "2"] and evs[0].actor == Caller("session", session="beta")


def test_the_file_persists_across_openings(tmp_path):
    path = tmp_path / "deep" / "sessions.sqlite"
    one = SqliteSessionStore(path)
    one.save_session(sess(1, "alpha"))
    assert [s.name for s in SqliteSessionStore(path).sessions()] == ["alpha"]


def test_a_ledger_of_another_version_is_never_half_read(tmp_path):
    path = tmp_path / "old.sqlite"
    db = sqlite3.connect(path)
    db.execute(f"PRAGMA user_version={SCHEMA_VERSION + 1}")
    db.execute("CREATE TABLE x (a)")
    db.commit()
    db.close()
    with pytest.raises(RuntimeError, match="schema"):
        SqliteSessionStore(path)


# ---- migrations

V1 = "CREATE TABLE a (x INTEGER);"
V2 = "ALTER TABLE a ADD COLUMN y TEXT;"
V3 = "CREATE TABLE b (z INTEGER);"


def _tables(path):
    db = sqlite3.connect(path)
    try:
        return {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}, [r[1] for r in db.execute("PRAGMA table_info(a)")]
    finally:
        db.close()


def test_a_new_file_gets_every_migration(tmp_path):
    s = SqliteSessionStore(tmp_path / "l.sqlite", migrations=(V1, V2))
    assert (s.version, s.migrated_from) == (2, 0)
    assert _tables(tmp_path / "l.sqlite")[1] == ["x", "y"]


def test_an_older_file_gets_only_the_missing_migrations_and_keeps_its_data(tmp_path):
    path = tmp_path / "l.sqlite"
    SqliteSessionStore(path, migrations=(V1,))
    db = sqlite3.connect(path)
    db.execute("INSERT INTO a (x) VALUES (7)")
    db.commit()
    db.close()
    s = SqliteSessionStore(path, migrations=(V1, V2, V3))
    assert (s.version, s.migrated_from) == (3, 1)
    tables, cols = _tables(path)
    assert {"a", "b"} <= tables and cols == ["x", "y"]
    db = sqlite3.connect(path)
    assert db.execute("SELECT x FROM a").fetchall() == [(7,)]
    db.close()


def test_opening_an_up_to_date_file_changes_nothing(tmp_path):
    path = tmp_path / "l.sqlite"
    SqliteSessionStore(path, migrations=(V1, V2))
    again = SqliteSessionStore(path, migrations=(V1, V2))
    assert (again.version, again.migrated_from) == (2, 2)


def test_a_file_from_a_newer_code_is_refused(tmp_path):
    path = tmp_path / "l.sqlite"
    SqliteSessionStore(path, migrations=(V1, V2))
    with pytest.raises(RuntimeError, match="reads up to v1"):
        SqliteSessionStore(path, migrations=(V1,))


def test_a_failing_migration_leaves_the_file_at_its_version(tmp_path):
    path = tmp_path / "l.sqlite"
    SqliteSessionStore(path, migrations=(V1,))
    with pytest.raises(sqlite3.OperationalError):
        SqliteSessionStore(path, migrations=(V1, "THIS IS NOT SQL;"))
    assert SqliteSessionStore(path, migrations=(V1,)).version == 1


def test_the_real_schema_is_the_list_of_its_migrations(store):
    from debussy.repository.session_store import MIGRATIONS
    assert store.version == len(MIGRATIONS) == SCHEMA_VERSION


def test_a_v1_ledger_gets_the_effort_column_and_keeps_its_sessions(tmp_path):
    from debussy.repository.session_store import MIGRATIONS
    from debussy.domain.session import SessionEntry
    path = tmp_path / "l.sqlite"
    old = SqliteSessionStore(path, migrations=MIGRATIONS[:1])
    old._db.execute("INSERT INTO sessions (id, name, status, started_at, owner_kind) VALUES ('s1','a','done','2026-11-08T10:00:00Z','director')")
    s = SqliteSessionStore(path)
    assert (s.version, s.migrated_from) == (len(MIGRATIONS), 1)
    assert s.session("a").effort == ""
    s.save_session(SessionEntry(id="s2", name="b", status="held", started_at="2026-11-08T10:00:01Z", effort="max"))
    assert s.session("b").effort == "max"
