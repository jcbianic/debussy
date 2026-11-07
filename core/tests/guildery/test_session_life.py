"""domain/session_life: the pure rules of an identity (docs/operating/session-module.md § 7, table D of § 11.1, slice 1). No file."""
import sys
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain import session_life as sl  # noqa: E402
from guildery.domain.session_life import Charter, Closure, RunFacts  # noqa: E402

NOW = "2026-11-06T12:00:00+01:00"
RESUME, FRESH = sl.Rule("card", continuity="resume"), sl.Rule("", continuity="fresh")


def ident(state="open", **kw):
    closure = Closure("2026-11-06T10:00:00+01:00", "tick", "delivered", "bin/land ok")
    doc = {"v": 1, "name": "card-x", "role": "card-x", "thread": "", "state": state, "created_at": NOW, "created_by": "tick",
           "adopted": False, "charter": {"cwd": "/h"}, "keys": [], "lineage": [],
           "closing": sl.closure_doc(closure) if state == "closing" else None,
           "closed": sl.closure_doc(closure) if state == "closed" else None, **kw}
    return sl.identity_of(doc)


def run(status="done", id="r1", session="s1", started="2026-11-06T11:00:00+01:00", **kw):
    return RunFacts(id=id, status=status, session=session, started_at=started, ended_at=None if status == "running" else started,
                    cost_usd=kw.get("cost", 0.0), context_tokens=kw.get("context", 0), transcript_bytes=0)


class Names(unittest.TestCase):
    def test_d1_names(self):
        self.assertEqual(sl.parse("card-x"), sl.Name("card-x", ""))
        self.assertEqual(sl.parse("governor@gov-ops"), sl.Name("governor", "gov-ops"))
        self.assertEqual(sl.parse("release-review-1.3.10"), sl.Name("release-review-1.3.10", ""))
        self.assertEqual(sl.name_of("governor", "gov-ops"), "governor@gov-ops")
        for bad in ("Card", "-x", "a@", "a@b@c", "a" * 81, "", "a/b", "../x"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    sl.parse(bad)
        self.assertEqual(sl.name_of("a", ""), "a")
        for role, thread in (("Card", ""), ("-x", ""), ("a" * 81, ""), ("a", "b@c"), ("a/b", ""), ("", "t")):
            self.assertEqual(sl.name_of(role, thread), "", (role, thread))


class Files(unittest.TestCase):
    def test_a_document_reads_back_as_it_was_written(self):
        i = ident("closing")
        self.assertEqual(sl.identity_of(sl.doc_of(i)), i)
        self.assertEqual((i.state, i.closing.reason, i.charter.cwd), ("closing", "delivered", "/h"))

    def test_an_unreadable_document_is_none(self):
        for bad in (None, [], "x", {"v": 2}, {"v": 1, "name": "card-x", "state": "gone"}, {"v": 1, "name": "Bad", "state": "open"}):
            with self.subTest(bad=bad):
                self.assertIsNone(sl.identity_of(bad))


class Wake(unittest.TestCase):
    def test_d2_the_guard_of_the_coexistence(self):
        expected = {   # (state, path) -> refused
            ("none", "tell"): False, ("none", "open"): False, ("none", "deliver"): False,
            ("open", "tell"): False, ("open", "open"): False, ("open", "deliver"): False,
            ("closing", "tell"): True, ("closing", "open"): False, ("closing", "deliver"): False,
            ("closed", "tell"): True, ("closed", "open"): True, ("closed", "deliver"): True,
            ("unreadable", "tell"): True, ("unreadable", "open"): True, ("unreadable", "deliver"): True}
        for (state, path), refused in expected.items():
            with self.subTest(state=state, path=path):
                i = None if state in ("none", "unreadable") else ident(state)
                why = sl.wake_refusal(i, path, unreadable=state == "unreadable")
                self.assertEqual(why is not None, refused, why)
        why = sl.wake_refusal(ident("closed"), "tell")
        self.assertEqual(why, "refusing to wake card-x: session fermée (delivered, 2026-11-06T10:00:00+01:00 par tick)")


class Charters(unittest.TestCase):
    def test_d3_frozen_and_evolving_fields(self):
        stored = Charter(cwd="/h", items=("b", "a"), model="default")
        self.assertEqual(sl.charter_faults(stored, Charter(cwd="/other", items=("b", "a"))), ["cwd"])
        self.assertEqual(sl.charter_faults(stored, Charter(cwd="/h", items=("a", "b"))), [])
        self.assertEqual(sl.charter_faults(stored, Charter(cwd="/h", items=("a", "b"), model="slow")), [])
        self.assertEqual(sl.merged(stored, Charter(cwd="/h", items=("a", "b"), model="slow", run_budget_usd=30)).model, "slow")
        self.assertEqual(sl.merged(stored, Charter(cwd="/h", items=("a", "b"), run_budget_usd=30)).run_budget_usd, 30)


class NextMove(unittest.TestCase):
    def kind(self, identity, runs, pending, rule=RESUME, **kw):
        return sl.next_move(identity, runs, pending, rule, NOW, **kw)

    def test_d4_no_run_nothing_queued_is_nothing(self):
        self.assertEqual(self.kind(ident(), [], 0).kind, "nothing")

    def test_d5_no_run_a_message_is_a_start(self):
        self.assertEqual(self.kind(ident(), [], 1).kind, "start")
        self.assertEqual(self.kind(None, [], 1).kind, "start")

    def test_d6_a_run_going_waits(self):
        self.assertEqual(self.kind(ident(), [run("done", "r0", started="2026-11-06T10:00:00+01:00"), run("running")], 1).kind, "wait")

    def test_d7_an_idle_resume_identity_resumes_its_last_claude_session(self):
        m = self.kind(ident(), [run("done", "r0", "s0", "2026-11-06T10:00:00+01:00"), run("done", "r1", "s1")], 1)
        self.assertEqual((m.kind, m.session), ("resume", "s1"))

    def test_d8_fresh_continuity_or_fresh_starts(self):
        self.assertEqual(self.kind(ident(), [run()], 1, FRESH).kind, "start")
        self.assertEqual(self.kind(ident(), [run()], 1, fresh=True).kind, "start")

    def test_d10_closing_drains_then_finalizes(self):
        self.assertEqual(self.kind(ident("closing"), [run()], 1).kind, "resume")
        self.assertEqual(self.kind(ident("closing"), [run()], 0).kind, "finalize")
        self.assertEqual(self.kind(ident("closing"), [run("running")], 0).kind, "wait")

    def test_d11_a_run_of_a_closed_or_unreadable_identity_is_a_stray(self):
        self.assertEqual(self.kind(ident("closed"), [run("running")], 0).kind, "stop-stray")
        self.assertEqual(self.kind(None, [run("running")], 0, unreadable=True).kind, "stop-stray")
        self.assertEqual(self.kind(ident("closed"), [run()], 3).kind, "nothing")

    def test_d12_a_stopped_last_run_is_idle_in_slice_one(self):
        self.assertEqual(self.kind(ident(), [run("stopped")], 1).kind, "resume")


class Rules(unittest.TestCase):
    def test_d14_rule_for_in_slice_one(self):
        self.assertEqual(sl.rule_for(sl.DEFAULTS, "card-x").continuity, "resume")
        self.assertEqual(sl.rule_for(sl.DEFAULTS, "card-2026-11-04-d18").key, "card")
        self.assertEqual(sl.rule_for(sl.DEFAULTS, "cards").continuity, "fresh")
        self.assertEqual(sl.rule_for(sl.DEFAULTS, "inconnu").continuity, "fresh")
        self.assertEqual(sl.rule_for(sl.DEFAULTS, "governor@gov-ops").continuity, "fresh")


if __name__ == "__main__":
    unittest.main()
