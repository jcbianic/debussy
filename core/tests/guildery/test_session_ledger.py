"""The session ledger (ADR 0012): sessions and runs in SQLite, written only through `SessionLedger`, each write with its line
in the trail. Hermetic: a private in-memory database (or a file in the test's folder), a fixed clock."""
import sqlite3
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.domain import session_ledger as d  # noqa: E402
from guildery.domain.session_ledger import Caller, engine  # noqa: E402
from guildery.domain.moment import PARIS  # noqa: E402
from guildery.repository.session_store import SCHEMA_VERSION, SqliteSessionStore  # noqa: E402
from guildery.service.session_ledger import LedgerError, SessionLedger  # noqa: E402

ORCH = Caller("session", "S-orch", "card-d18")


class Clock:
    def __init__(self):
        self.t = datetime(2026, 11, 8, 10, 0, 0, tzinfo=PARIS)

    def __call__(self):
        self.t += timedelta(minutes=1)
        return self.t


class Ledger(unittest.TestCase):
    def setUp(self):
        self.store = SqliteSessionStore(":memory:")
        self.ledger = SessionLedger(self.store, Clock())

    def make(self, sid="S1", rid="R1", caller=ORCH, **kw):
        return self.ledger.create(caller, id=sid, run_id=rid, role=kw.pop("role", "dev"), **kw)

    def events(self):
        return [(r["verb"], r["session_id"], r["run_id"], r["actor_kind"], r["actor_session"], r["outcome"])
                for r in self.store._db.execute("SELECT * FROM events ORDER BY id")]

    def test_create_writes_the_session_its_first_run_and_the_trail(self):
        s = self.make(title="fais ceci", context="card-d18", board="inklyne", items=("pr-1", "pr-2"), cwd="/w", model="opus")
        self.assertEqual((s.status, s.requester, s.kind), ("starting", ORCH, "other"))
        got = self.ledger.get("S1")
        self.assertEqual((got.context, got.board, got.items, got.cwd, got.model, got.title),
                         ("card-d18", "inklyne", ("pr-1", "pr-2"), "/w", "opus", "fais ceci"))
        (run,) = self.ledger.runs("S1")
        self.assertEqual((run.id, run.n, run.status, run.requested_by), ("R1", 1, "starting", ORCH))
        self.assertEqual(self.events(), [("session.create", "S1", "R1", "session", "S-orch", "ok")])

    def test_kind_is_decided_once_from_the_role(self):
        for role, worker, kind in (("tm-self-3", False, "supervisor"), ("boardmaster", False, "supervisor"), ("build-2", False, "builder"),
                                   ("card-2026-11-04-d18", False, "orchestrator"), ("review", True, "worker"), ("governor", False, "other")):
            with self.subTest(role=role):
                self.assertEqual(d.kind_of(role, worker), kind)
        self.assertEqual(self.make("S9", "R9", role="tm-x").kind, "supervisor")
        self.assertEqual(self.make("S8", "R8", role="dev", kind="worker").kind, "worker")

    def test_create_is_atomic_and_refuses_a_known_id(self):
        self.make()
        with self.assertRaises(LedgerError) as cm:
            self.make(rid="R2")
        self.assertEqual(cm.exception.code, 2)
        self.assertEqual([r.id for r in self.ledger.runs("S1")], ["R1"])
        with self.assertRaises(LedgerError):   # a run id already used is never overwritten, and nothing of S2 is kept
            self.make("S2", "R1")
        self.assertIsNone(self.ledger.get("S2"))
        self.assertEqual(self.ledger.runs("S1")[0].session, "S1")
        self.ledger.settle_run(ORCH, "R1", "done")
        with self.assertRaises(LedgerError):
            self.ledger.open_run(ORCH, "S1", "R1")
        self.assertEqual(len(self.events()), 2)
        with self.assertRaises(sqlite3.IntegrityError), self.store.transaction():   # the rollback itself: both rows or none
            self.store.save_session(replace(self.ledger.get("S1"), id="S7"))
            self.store.save_run(replace(self.ledger.runs("S1")[0], id="R7", session="NOPE"))   # no such session: the foreign key fails
        self.assertIsNone(self.ledger.get("S7"))

    def test_a_run_goes_starting_running_done_and_the_session_follows(self):
        self.make()
        self.assertEqual(self.ledger.start_run(ORCH, "R1", pid=42, transcript="/t.jsonl").status, "running")
        self.assertEqual((self.ledger.get("S1").status, self.ledger.get("S1").ended_at), ("running", None))
        s = self.ledger.settle_run(engine("runner"), "R1", "done", cost_usd=0.4, turns=3, result="fini")
        self.assertEqual((s.status, s.cost_usd, s.ended_at is not None), ("done", 0.4, True))
        (run,) = self.ledger.runs("S1")
        self.assertEqual((run.pid, run.transcript, run.turns, run.result, run.cost_usd), (42, "/t.jsonl", 3, "fini", 0.4))
        self.assertEqual([e[0] for e in self.events()], ["session.create", "run.start", "run.settle"])
        self.assertEqual(self.events()[-1][3:], ("engine", "", "done"))

    def test_a_resume_is_run_two_of_the_same_session_and_costs_add_up(self):
        self.make()
        self.ledger.settle_run(ORCH, "R1", "done", cost_usd=0.5)
        run = self.ledger.open_run(Caller("session", "S-w", "dev"), "S1", "R2", resumed_from="R1")
        self.assertEqual((run.n, run.status, run.requested_by.session, run.resumed_from), (2, "starting", "S-w", "R1"))
        self.assertEqual(self.ledger.get("S1").status, "starting")
        self.assertIsNone(self.ledger.get("S1").ended_at)
        s = self.ledger.settle_run(ORCH, "R2", "failed", cost_usd=0.25)
        self.assertEqual((s.status, s.cost_usd), ("failed", 0.75))
        self.assertEqual(s.requester, ORCH)   # who asked for the session stays the one who created it

    def test_a_session_that_goes_cannot_be_opened_again_and_an_unknown_one_not_at_all(self):
        self.make()
        with self.assertRaises(LedgerError) as cm:
            self.ledger.open_run(ORCH, "S1", "R2")
        self.assertEqual(cm.exception.code, 4)
        with self.assertRaises(LedgerError) as cm:
            self.ledger.open_run(ORCH, "nope", "R2")
        self.assertEqual(cm.exception.code, 1)
        with self.assertRaises(LedgerError):
            self.ledger.settle_run(ORCH, "nope", "done")
        with self.assertRaises(LedgerError) as cm:
            self.ledger.settle_run(ORCH, "R1", "running")
        self.assertEqual(cm.exception.code, 2)

    def test_list_filters_newest_first_and_refuses_an_unknown_filter(self):
        self.make("S1", "R1", role="dev")
        self.make("S2", "R2", role="tm-a", caller=engine("tick"))
        self.make("S3", "R3", role="dev", context="card-x")
        self.ledger.settle_run(ORCH, "R1", "done")
        ids = lambda **kw: [s.id for s in self.ledger.list(**kw)]
        self.assertEqual(ids(), ["S3", "S2", "S1"])
        self.assertEqual(ids(status="starting"), ["S3", "S2"])
        self.assertEqual(ids(role="dev"), ["S3", "S1"])
        self.assertEqual(ids(kind="supervisor"), ["S2"])
        self.assertEqual(ids(requester_kind="engine"), ["S2"])
        self.assertEqual(ids(requester_session="S-orch", context="card-x"), ["S3"])
        self.assertEqual(ids(limit=1), ["S3"])
        with self.assertRaises(ValueError):
            self.ledger.list(cost_usd="1")

    def test_a_late_write_never_overwrites_a_newer_state(self):
        self.make()
        self.ledger.settle_run(ORCH, "R1", "failed", cost_usd=0.1, result="mort aussitôt")   # settled before the spawner's start
        self.assertEqual(self.ledger.start_run(ORCH, "R1", pid=9).status, "failed")          # the start is then a no-op
        self.assertEqual(self.ledger.get("S1").status, "failed")
        self.ledger.settle_run(ORCH, "R1", "stopped")                                          # a stop of a finished run
        self.ledger.settle_run(ORCH, "R1", "lost")
        (run,) = self.ledger.runs("S1")
        self.assertEqual((run.status, run.result, run.cost_usd, run.pid), ("failed", "mort aussitôt", 0.1, None))
        self.assertEqual([e[0] for e in self.events()], ["session.create", "run.settle"])   # and the trail has no phantom write
        self.ledger.open_run(ORCH, "S1", "R2")   # the session is free again: it never stayed `running`

    def test_a_run_is_found_by_its_id_to_reach_its_session(self):
        self.make()
        self.ledger.settle_run(ORCH, "R1", "done")
        self.ledger.open_run(ORCH, "S1", "R2", resumed_from="R1")
        (run,) = self.ledger.runs(id="R2")
        self.assertEqual((run.session, run.n), ("S1", 2))
        self.assertEqual(self.ledger.runs(id="nope"), [])

    def test_a_caller_is_one_of_three_kinds(self):
        self.assertEqual(Caller().kind, "unknown")
        with self.assertRaises(ValueError):
            Caller("director")


class Opening(unittest.TestCase):
    def test_several_processes_opening_a_new_file_at_once_all_get_the_schema(self):
        import threading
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


class OnDisk(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)

    def test_for_tree_makes_the_file_and_a_reader_cannot_write(self):
        ledger = SessionLedger.for_tree(self.home, clock=Clock())
        ledger.create(ORCH, id="S1", run_id="R1", role="dev")
        db = self.home / d.SESSIONS_DB
        self.assertTrue(db.is_file())
        with sqlite3.connect(db) as raw:
            self.assertEqual(raw.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
            self.assertEqual(raw.execute("PRAGMA journal_mode").fetchone()[0], "wal")
        reader = SessionLedger.for_tree(self.home, readonly=True)
        self.assertEqual([s.id for s in reader.list()], ["S1"])
        with self.assertRaises(sqlite3.OperationalError):
            reader.create(ORCH, id="S2", run_id="R2", role="dev")
        self.assertEqual([s.id for s in SessionLedger.for_tree(self.home).list()], ["S1"])   # reopening keeps the data and the schema


if __name__ == "__main__":
    unittest.main()
