"""The session store (ADR 0012/0013): schema v2, names, closure, held starts and the messages table. Hermetic: `:memory:` or a file
in the test's own folder."""
import sqlite3
import sys
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from debussy.domain import session_ledger as d  # noqa: E402
from debussy.domain.session_ledger import Caller, Message, Run, SessionEntry  # noqa: E402
from debussy.repository.session_store import SCHEMA_VERSION, SqliteSessionStore  # noqa: E402

WHO = Caller("engine", entry="test")


def entry(sid, name="", **kw):
    kw.setdefault("status", "starting")
    return SessionEntry(id=sid, name=name, role="dev", kind="other", backend="claude", started_at=kw.pop("started_at", "2026-11-08T10:00:00"),
                        requester=WHO, **kw)


def msg(sid, body="hi", at="2026-11-08T10:01:00", **kw):
    return Message(sid, at, "engine", body, **kw)


class Stores(unittest.TestCase):
    """Every test runs on `:memory:` and on a file."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "memory/log/sessions.sqlite"

    def stores(self):
        return (SqliteSessionStore(":memory:"), SqliteSessionStore(self.path))

    def each(self, check):
        for store in self.stores():
            with self.subTest(store=store._path):
                check(store)

    # ------------------------------------------------------------------ names

    def test_a_live_name_is_unique_a_closed_one_frees_it_unnamed_ones_coexist(self):
        def check(s):
            s.save_session(entry("A", "build-1"))
            with self.assertRaises(sqlite3.IntegrityError):
                s.save_session(entry("B", "build-1"))
            s.save_session(entry("U1"))
            s.save_session(entry("U2"))
            s.save_session(d.close(s.session("A"), "2026-11-08T11:00:00", WHO, "done", "ok"))
            s.save_session(entry("B", "build-1", started_at="2026-11-08T12:00:00"))   # the name is free again
            with self.assertRaises(sqlite3.IntegrityError):
                s.save_session(replace(s.session("A"), closed_at=None))   # reopening A would take the name from B
            self.assertEqual(s.session("build-1").id, "B")   # the newest that carries it
        self.each(check)

    def test_closure_round_trips_and_filters(self):
        def check(s):
            s.save_session(entry("A", "x"))
            s.save_session(d.close(entry("B", "y"), "t", Caller("session", "S", "boss"), "idle", "note"))
            got = s.session("B")
            self.assertEqual((got.closed, got.closed_by, got.closed_reason, got.closed_note), (True, Caller("session", "S", "boss"), "idle", "note"))
            self.assertEqual([x.id for x in s.sessions(closed=True)], ["B"])
            self.assertEqual([x.id for x in s.sessions(closed=False)], ["A"])
            self.assertEqual(d.close(got, "later", WHO).closed_at, "t")   # the first closure stands
        self.each(check)

    def test_a_session_is_found_by_uuid_name_or_unique_prefix(self):
        def check(s):
            s.save_session(entry("abcd1111", "card-12"))
            s.save_session(entry("abcd2222", "card-13"))
            s.save_session(entry("zzzz3333"))
            self.assertEqual(s.session("abcd1111").name, "card-12")
            self.assertEqual(s.session("card-13").id, "abcd2222")
            self.assertEqual(s.session("zzzz").id, "zzzz3333")
            self.assertIsNone(s.session("abcd"))   # ambiguous
            self.assertIsNone(s.session("zzz"))    # too short
            self.assertIsNone(s.session("nobody"))
            self.assertIsNone(s.session(""))
        self.each(check)

    def test_filters_by_name_cwd_and_limit(self):
        def check(s):
            for i in range(4):
                s.save_session(entry(f"S{i}", f"n{i}", cwd="/w" if i % 2 else "/v", started_at=f"2026-11-08T10:0{i}:00"))
            self.assertEqual([x.id for x in s.sessions(cwd="/w")], ["S3", "S1"])
            self.assertEqual([x.id for x in s.sessions(name="n2")], ["S2"])
            self.assertEqual([x.id for x in s.sessions(limit=2)], ["S3", "S2"])
            with self.assertRaises(ValueError):
                s.sessions(nope="x")
        self.each(check)

    def test_the_new_columns_round_trip(self):
        def check(s):
            s.save_session(entry("A", "n", model_role="builder", effort="high", tools=("Read", "Bash"), permissions={"allow": ["Read"]},
                                 worker=True, cloud_url="https://c/1", branch="b"))
            s.save_session(entry("B"))
            a, b = s.session("A"), s.session("B")
            self.assertEqual((a.model_role, a.effort, a.tools, a.permissions, a.worker, a.cloud_url, a.branch),
                             ("builder", "high", ("Read", "Bash"), {"allow": ["Read"]}, True, "https://c/1", "b"))
            self.assertEqual((b.tools, b.permissions, b.worker), (None, {}, False))   # None: all tools
            s.save_run(Run("R1", "A", 1, "lost", "t", WHO, exit_code=137, usage={"in": 3}, context_tokens=10, context_window=200,
                           model_id="m", budget_exceeded=5.5, budget_alert=2.0, lost_cause="oom", pid_started=12.5, pid=9))
            r = s.runs("A")[0]
            self.assertEqual((r.exit_code, r.usage, r.context_tokens, r.context_window, r.model_id, r.budget_exceeded, r.budget_alert,
                              r.lost_cause, r.pid_started, r.pid), (137, {"in": 3}, 10, 200, "m", 5.5, 2.0, "oom", 12.5, 9))
        self.each(check)

    # ------------------------------------------------------------------ rules

    def test_rollup_of_no_run_is_held(self):
        self.assertEqual(d.rollup([]), ("held", None, 0.0))
        self.assertEqual(entry("A", status="held").status, "held")
        with self.assertRaises(ValueError):
            Run("R", "A", 1, "held", "t")   # a run is never held
        with self.assertRaises(ValueError):
            Message("A", "t", "x", "b", state="gone")

    # ------------------------------------------------------------------ messages

    def test_a_held_start_is_a_session_with_no_run_and_a_pending_message(self):
        def check(s):
            with s.transaction():
                s.save_session(entry("H", "held-1", status="held"))
                s.messages.add(msg("H", "first"))
            s.save_session(entry("R", "running-1"))
            s.save_run(Run("R1", "R", 1, "running", "t", WHO))
            s.messages.add(msg("R", "queued"))
            s.save_session(entry("E", "empty", status="held"))   # no message: not a held start
            self.assertEqual([x.id for x in s.messages.held()], ["H"])
            self.assertEqual(s.session("H").status, "held")
            self.assertEqual(s.messages.count_pending(), 2)
            s.messages.deliver([s.messages.pending("H")[0].id], "R9", "t2")
            self.assertEqual(s.messages.held(), [])
        self.each(check)

    def test_messages_come_in_order_and_are_delivered_in_one_batch(self):
        def check(s):
            s.save_session(entry("A"))
            s.save_session(entry("B"))
            ids = [s.messages.add(msg("A", f"m{i}", awaited=bool(i % 2))).id for i in range(3)]
            s.messages.add(msg("B", "other"))
            self.assertEqual(ids, sorted(ids))
            got = s.messages.pending("A")
            self.assertEqual([(m.body, m.awaited, m.state) for m in got], [("m0", False, "pending"), ("m1", True, "pending"), ("m2", False, "pending")])
            self.assertEqual((s.messages.count_pending("A"), s.messages.count_pending()), (3, 4))
            self.assertEqual(s.messages.deliver(ids[:2], "R1", "2026-11-08T10:05:00"), 2)
            self.assertEqual([m.body for m in s.messages.pending("A")], ["m2"])
            self.assertEqual(s.messages.deliver(ids, "R2", "later"), 1)   # only the pending one moves: delivered once
            self.assertEqual(s.messages.deliver([], "R3", "x"), 0)
            row = s._db.execute("SELECT run_id, delivered_at, state FROM messages WHERE id=?", (ids[0],)).fetchone()
            self.assertEqual(tuple(row), ("R1", "2026-11-08T10:05:00", "delivered"))
            self.assertEqual(s.messages.pending("A"), [])
            every = s.messages.all("A")   # pending and delivered, oldest first, the delivery recorded
            self.assertEqual([(m.body, m.state, m.run) for m in every], [("m0", "delivered", "R1"), ("m1", "delivered", "R1"), ("m2", "delivered", "R2")])
            self.assertEqual([m.body for m in s.messages.all("B")], ["other"])
        self.each(check)

    def test_session_first_run_and_first_message_are_all_or_nothing(self):
        def check(s):
            with self.assertRaises(sqlite3.IntegrityError), s.transaction():
                s.save_session(entry("A", "n"))
                s.save_run(Run("R1", "A", 1, "starting", "t", WHO))
                s.messages.add(msg("A"))
                s.messages.add(msg("NOPE"))   # no such session: the foreign key fails
            self.assertEqual((s.session("A"), s.runs("A"), s.messages.count_pending()), (None, [], 0))
            with s.transaction():
                s.save_session(entry("A", "n"))
                s.save_run(Run("R1", "A", 1, "starting", "t", WHO))
                s.messages.add(msg("A"))
            self.assertEqual((s.session("A").id, len(s.runs("A")), s.messages.count_pending()), ("A", 1, 1))
        self.each(check)

    # ------------------------------------------------------------------ the file

    def test_two_connections_racing_for_one_name_one_wins(self):
        SqliteSessionStore(self.path)   # the file exists; each racer opens its own connection in its own thread
        gate, outcomes = threading.Barrier(2), {}

        def go(sid):
            store = SqliteSessionStore(self.path)
            gate.wait()
            try:
                with store.transaction():
                    if store.sessions(name="card-1", closed=False):   # the check and the write are one transaction
                        raise LookupError("taken")
                    store.save_session(entry(sid, "card-1"))
                outcomes[sid] = "won"
            except (LookupError, sqlite3.IntegrityError):
                outcomes[sid] = "lost"
        threads = [threading.Thread(target=go, args=("A",)), threading.Thread(target=go, args=("B",))]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(sorted(outcomes.values()), ["lost", "won"])
        self.assertEqual(len(SqliteSessionStore(self.path).sessions(name="card-1")), 1)

    def test_the_index_alone_settles_a_race_without_the_check(self):
        a, b = SqliteSessionStore(self.path), SqliteSessionStore(self.path)
        a.save_session(entry("A", "card-1"))
        with self.assertRaises(sqlite3.IntegrityError):
            b.save_session(entry("B", "card-1"))

    def test_a_v1_file_is_moved_aside_and_recreated(self):
        self.path.parent.mkdir(parents=True)
        old = sqlite3.connect(self.path)
        old.executescript("PRAGMA journal_mode=WAL; CREATE TABLE sessions (id TEXT PRIMARY KEY, role TEXT); INSERT INTO sessions VALUES ('old','dev');"
                          "PRAGMA user_version=1;")
        old.close()
        reader = SqliteSessionStore(self.path, readonly=True)   # a reader meanwhile sees an empty ledger and moves nothing
        self.assertEqual(reader.sessions(), [])
        self.assertTrue(self.path.exists() and not list(self.path.parent.glob("*.v1-*")))
        s = SqliteSessionStore(self.path)
        self.assertEqual(s.sessions(), [])
        s.save_session(entry("A", "n"))
        self.assertEqual(len(list(self.path.parent.glob("sessions.sqlite.v1-*"))), 1)
        aside = sqlite3.connect(next(self.path.parent.glob("sessions.sqlite.v1-*")))
        self.assertEqual(aside.execute("SELECT id FROM sessions").fetchall(), [("old",)])
        aside.close()
        self.assertEqual(sqlite3.connect(self.path).execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        SqliteSessionStore(self.path)   # the current version is left alone
        self.assertEqual(len(list(self.path.parent.glob("sessions.sqlite.v1-*"))), 1)

    def test_a_second_v1_file_gets_the_next_number(self):
        self.path.parent.mkdir(parents=True)
        for i in (1, 2):
            old = sqlite3.connect(self.path)
            old.execute("PRAGMA user_version=1")
            old.execute("CREATE TABLE IF NOT EXISTS t (x)")
            old.commit()
            old.close()
            SqliteSessionStore(self.path)
            self.path.unlink()
        self.assertEqual(sorted(p.name for p in self.path.parent.glob("sessions.sqlite.v1-*")), ["sessions.sqlite.v1-1", "sessions.sqlite.v1-2"])

    def test_reading_an_absent_file_is_an_empty_ledger_and_takes_no_write(self):
        s = SqliteSessionStore(self.path, readonly=True)
        self.assertEqual((s.sessions(), s.runs("x"), s.session("x"), s.messages.pending("x"), s.messages.held(), s.messages.count_pending()),
                         ([], [], None, [], [], 0))
        self.assertFalse(self.path.exists() or self.path.parent.exists())
        with self.assertRaises(sqlite3.OperationalError):
            s.save_session(entry("A"))
        with self.assertRaises(sqlite3.OperationalError):
            s.messages.add(msg("A"))

    def test_a_reader_of_a_current_file_cannot_write_messages(self):
        SqliteSessionStore(self.path).save_session(entry("A"))
        r = SqliteSessionStore(self.path, readonly=True)
        self.assertEqual(r.session("A").id, "A")
        with self.assertRaises(sqlite3.OperationalError):
            r.messages.add(msg("A"))


class Opening(unittest.TestCase):
    """(From the v1 ledger service's suite, folded into the session module: the store's own concurrency.)"""

    def test_several_processes_opening_a_new_file_at_once_all_get_the_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, errors, gate = Path(tmp) / "s.sqlite", [], threading.Barrier(6)

            def open_it():
                try:
                    gate.wait()
                    SqliteSessionStore(path)
                except Exception as e:   # noqa: BLE001
                    errors.append(repr(e))
            threads = [threading.Thread(target=open_it) for _ in range(6)]
            [t.start() for t in threads]
            [t.join() for t in threads]
            self.assertEqual(errors, [])
            with sqlite3.connect(path) as raw:
                self.assertEqual(raw.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)

    def test_a_caller_is_one_of_three_kinds(self):
        self.assertEqual(Caller().kind, "unknown")
        with self.assertRaises(ValueError):
            Caller("director")


if __name__ == "__main__":
    unittest.main()
