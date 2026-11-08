"""service/custody.py: the custody registry runtime/supervision/tm/<instance>.json, settled each tick from the journals and the
classes, reassigned by the Board Master, its failures counted after each wake (SUP-8, design § 7, § 8.3). A throwaway home, an
injected clock; every write under runtime/supervision/registry.lock."""
import json
import os
import sys
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain import card_log  # noqa: E402
from guildery.domain.custody import CustodyRefused  # noqa: E402
from guildery.domain.supervision import CardClass  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.custody import Custody  # noqa: E402
from tests.support import tmp_home  # noqa: E402

T0 = datetime(2026, 11, 5, 9, 0, tzinfo=timezone.utc)   # 10:00 in Paris
TM = "runtime/supervision/tm"


def t(n: float) -> datetime:
    return T0 + timedelta(minutes=n)


def paris(n: float) -> str:
    return (T0 + timedelta(minutes=n + 60)).replace(tzinfo=None).isoformat(timespec="seconds") + "+01:00"


def journal(go_min: int | None, *more: str, armed: int = 0, context: str = "") -> card_log.Journal:
    entries = [{"at": t(armed).isoformat(), "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "x", "context": context}]
    if go_min is not None:
        entries.append({"at": t(go_min).isoformat(), "from": "director", "kind": "answer", "verdict": "go"})
    entries += [{"at": t(go_min or 0).isoformat(), "from": "director", "kind": "answer", "verdict": v} for v in more]
    return card_log.fold(entries)


def landed(*ids: str) -> list[CardClass]:
    return [CardClass(cid, "closed", "landed", None, False) for cid in ids]


class Case(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.now = t(10)
        self.store = StateStore(self.home, clock=lambda: self.now)
        self.c = Custody(self.home, self.store, clock=lambda: self.now)
        self.six = {f"c{n}": journal(n) for n in range(1, 7)}

    def doc(self, instance: str):
        return json.loads((self.home / TM / f"{instance}.json").read_text())

    def put(self, instance: str, doc) -> None:
        p = self.home / TM / f"{instance}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc) if not isinstance(doc, str) else doc)

    def events(self, kind: str | None = None) -> list[dict]:
        f = self.home / "memory/log/events/2026-11-05.jsonl"
        lines = [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []
        return [e for e in lines if kind is None or e["kind"] == kind]

    def stamps(self) -> dict[str, int]:
        return {p.name: p.stat().st_mtime_ns for p in sorted((self.home / TM).glob("*.json"))}


class Settle(Case):
    def test_six_cards_with_a_go_fill_tm_self_1_and_spawn_tm_self_2(self):
        p = self.c.settle(self.six, [])
        self.assertEqual(p.spawned, ("tm-self-1", "tm-self-2"))
        self.assertEqual(self.doc("tm-self-1"), {
            "id": "tm-self-1", "board": "self", "created_at": paris(10),
            "slots": [{"card": f"c{n}", "assigned_at": paris(10)} for n in range(1, 6)], "failures": 0})
        self.assertEqual([s["card"] for s in self.doc("tm-self-2")["slots"]], ["c6"])
        self.assertEqual([e["instance"] for e in self.events("custody.spawn")], ["tm-self-1", "tm-self-2"])
        self.assertEqual([(e["card"], e["instance"]) for e in self.events("custody.assign")],
                         [(f"c{n}", "tm-self-1") for n in range(1, 6)] + [("c6", "tm-self-2")])
        self.assertEqual((self.c.holder("c6"), self.c.holder("c7")), ("tm-self-2", None))
        self.assertEqual([i.id for i in self.c.registry().instances], ["tm-self-1", "tm-self-2"])

    def test_an_inklyne_card_goes_to_tm_inklyne_1_and_tm_self_files_are_untouched(self):
        self.c.settle(self.six, [])
        before = {p.name: p.read_bytes() for p in (self.home / TM).glob("tm-self-*.json")}
        self.now = t(20)
        p = self.c.settle(self.six | {"i1": journal(7, context="inklyne")}, [])
        self.assertEqual((p.spawned, p.assigned), (("tm-inklyne-1",), (("i1", "tm-inklyne-1"),)))
        self.assertEqual((self.doc("tm-inklyne-1")["board"], [s["card"] for s in self.doc("tm-inklyne-1")["slots"]]), ("inklyne", ["i1"]))
        self.assertEqual([(e["card"], e["instance"]) for e in self.events("custody.assign")][-1], ("i1", "tm-inklyne-1"))
        self.assertEqual({p.name: p.read_bytes() for p in (self.home / TM).glob("tm-self-*.json")}, before)

    def test_a_context_that_is_no_board_is_refused_once_and_assigned_nowhere(self):
        cards = {"c1": journal(1), "x1": journal(2, context="Bad Ctx")}
        p = self.c.settle(cards, [])
        self.assertEqual((p.assigned, p.faults, self.c.holder("x1")), ((("c1", "tm-self-1"),), ("x1: context 'Bad Ctx' is no board",), None))
        self.assertEqual([e["faults"] for e in self.events("custody.refused")], [["x1: context 'Bad Ctx' is no board"]])
        self.now = t(20)
        self.assertEqual(self.c.settle(cards, []).faults, ())
        self.assertEqual(len(self.events("custody.refused")), 1)

    def test_a_second_settle_with_the_same_input_writes_nothing(self):
        self.c.settle(self.six, [])
        before, n = self.stamps(), len(self.events())
        self.now = t(20)
        p = self.c.settle(self.six, [])
        self.assertEqual((self.stamps(), len(self.events()), p.assigned, p.spawned), (before, n, (), ()))

    def test_dry_writes_nothing(self):
        p = self.c.settle(self.six, [], dry=True)
        self.assertEqual(p.spawned, ("tm-self-1", "tm-self-2"))
        self.assertEqual((list((self.home / "runtime").glob("supervision/tm/*")), self.events()), ([], []))

    def test_an_ended_card_frees_nothing_but_ends_its_slot_and_other_writers_keys_stay(self):
        self.c.settle(self.six, [])
        doc = self.doc("tm-self-1") | {"last_digest": "d1", "last_wake": {"run": "R1", "at": "x", "status": "done"},
                                       "day": {"date": "2026-11-05", "cost_usd": 0.4, "wakes": 2}}
        self.put("tm-self-1", doc)
        self.now = t(20)
        six = self.six | {"c2": journal(2, "close")}
        self.c.settle(six, landed("c1"))
        got = self.doc("tm-self-1")
        self.assertEqual({k: got[k] for k in ("last_digest", "last_wake", "day")}, {k: doc[k] for k in ("last_digest", "last_wake", "day")})
        self.assertEqual(got["slots"][:2], [{"card": "c1", "assigned_at": paris(10), "ended_at": paris(20), "outcome": "landed"},
                                            {"card": "c2", "assigned_at": paris(10), "ended_at": paris(20), "outcome": "close"}])
        self.assertEqual([(e["card"], e["outcome"]) for e in self.events("custody.release")], [("c1", "landed"), ("c2", "close")])

    def test_a_card_missing_from_the_journals_keeps_its_slot(self):
        self.c.settle(self.six, [])
        self.now = t(20)
        self.c.settle({k: v for k, v in self.six.items() if k != "c3"}, [])
        self.assertEqual(self.c.holder("c3"), "tm-self-1")

    def test_a_retired_instance_gets_its_summary_under_its_memo(self):
        self.c.settle(self.six, [])
        memo = self.home / "memory/log/supervision/tm-self-1.md"
        memo.parent.mkdir(parents=True, exist_ok=True)
        memo.write_text("# tm-self-1\n\nc3: the flaky test is the fixture.\n")
        self.now = t(30)
        p = self.c.settle(self.six | {"c5": journal(5, "close")}, landed("c1", "c2", "c3", "c4"))
        self.assertEqual(p.retired, ("tm-self-1",))
        self.assertEqual(self.doc("tm-self-1")["retired_at"], paris(30))
        text = memo.read_text()
        self.assertTrue(text.startswith("# tm-self-1\n\nc3: the flaky test is the fixture.\n\n## Retired " + paris(30) + "\n"), text)
        self.assertIn("| c1 | " + paris(10) + " | " + paris(30) + " | landed |", text)
        self.assertIn("| c5 | " + paris(10) + " | " + paris(30) + " | close |", text)
        self.assertEqual([e["instance"] for e in self.events("custody.retire")], ["tm-self-1"])
        self.now = t(40)
        self.c.settle(self.six | {"c5": journal(5, "close")}, landed("c1", "c2", "c3", "c4"))
        self.assertEqual(memo.read_text(), text)   # retired once

    def test_a_registry_that_breaks_the_rules_or_cannot_be_read_is_refused_and_not_written(self):
        self.c.settle(self.six, [])
        bad = self.doc("tm-self-2") | {"slots": [{"card": "c1", "assigned_at": paris(10)}]}   # c1 live in two instances
        self.put("tm-self-2", bad)
        before = self.stamps()
        self.now = t(20)
        p = self.c.settle(self.six | {"c7": journal(7)}, [])
        self.assertEqual((self.stamps(), p.assigned, self.c.holder("c7")), (before, (), None))
        self.assertEqual(self.events("custody.refused")[-1]["faults"], ["c1: live in tm-self-1, tm-self-2"])
        self.put("tm-self-2", "{not json")
        os.utime(self.home / TM / "tm-self-2.json", (t(20).timestamp(),) * 2)   # written after c7's Go: c6 and c7 may be in it
        p = self.c.settle(self.six | {"c7": journal(7)}, [])
        self.assertEqual((p.assigned, p.orphans, self.events("custody.refused")[-1]["faults"]), ((), ("c6", "c7"), ["tm-self-2.json: unreadable"]))
        self.assertEqual([i.id for i in self.c.registry().instances], ["tm-self-1"])   # a reader skips it

    def test_an_unreadable_instance_is_set_aside_said_once_and_the_others_go_on_until_it_is_repaired(self):
        # review 3 S3.2: one corrupt tm file froze the whole registry (29 h with no card taken into custody), said by one
        # custody.refused and nothing else; now the readable instances go on, a card armed after the file's last write (it cannot be in it) is assigned,
        # the others wait, and one incident.board custody-orphan says it
        self.c.settle(self.six, [])
        good = (self.home / TM / "tm-self-1.json").read_text()
        self.put("tm-self-1", "{garbage")
        os.utime(self.home / TM / "tm-self-1.json", (t(15).timestamp(),) * 2)   # its last write
        cards = self.six | {"c6": journal(6, "close"), "c7": journal(16, armed=16), "c9": journal(12, armed=12)}
        for k in range(3):
            self.now = t(20 + k)
            p = self.c.settle(cards, [])
            if k == 0:
                self.assertEqual((p.assigned, p.released, p.orphans), ((("c7", "tm-self-2"),), (("c6", "tm-self-2", "close"),),
                                                                       ("c1", "c2", "c3", "c4", "c5", "c9")))
                self.assertEqual(p.faults, ("tm-self-1.json: unreadable",))
            else:
                self.assertEqual(p.faults, ())
        self.assertEqual((self.c.holder("c7"), self.c.holder("c9"), self.c.holder("c1")), ("tm-self-2", None, None))
        [i] = self.events("incident.board")
        self.assertEqual((i["cause"], i["detail"], i["cards"]), ("custody-orphan", "tm-self-1.json: unreadable",
                                                                 ["c1", "c2", "c3", "c4", "c5", "c9"]))
        self.assertEqual(self.c.registry().unreadable, ("tm-self-1.json",))
        (self.home / TM / "tm-self-1.json").write_text(good)                    # the Director repairs it
        self.now = t(30)
        p = self.c.settle(cards, [])
        self.assertEqual((p.assigned, p.orphans, p.faults), ((("c9", "tm-self-2"),), (), ()))
        self.assertEqual((self.c.holder("c1"), self.c.registry().unreadable), ("tm-self-1", ()))
        self.assertFalse((self.home / "runtime/supervision/custody-refused.json").exists())
        self.assertEqual(len(self.events("incident.board")), 1)

    def test_the_same_faults_are_logged_once_not_every_pass(self):
        # one corrupt file left there: one custody.refused, not one a minute (review X5); a new fault, or the same after a
        # clean pass, is said again
        self.c.settle(self.six, [])
        self.put("tm-self-9", "{not json")
        for k in range(5):
            self.now = t(20 + k)
            self.c.settle(self.six, [])
        self.assertEqual(len(self.events("custody.refused")), 1)
        self.put("tm-self-8", "{not json")
        self.c.settle(self.six, [])
        self.assertEqual([e["faults"] for e in self.events("custody.refused")],
                         [["tm-self-9.json: unreadable"], ["tm-self-8.json: unreadable", "tm-self-9.json: unreadable"]])
        (self.home / TM / "tm-self-8.json").unlink()
        (self.home / TM / "tm-self-9.json").unlink()
        self.c.settle(self.six, [])
        self.put("tm-self-9", "{not json")
        self.c.settle(self.six, [])
        self.assertEqual(len(self.events("custody.refused")), 3)

    def test_a_write_waits_for_the_registry_lock(self):
        held, done = threading.Event(), threading.Event()
        release = threading.Event()

        def hold():
            with self.store.lock("runtime/supervision/registry.lock"):
                held.set()
                release.wait(5)

        threading.Thread(target=hold).start()
        held.wait(5)
        worker = threading.Thread(target=lambda: (self.c.settle(self.six, []), done.set()))
        worker.start()
        time.sleep(0.2)
        self.assertFalse(done.is_set())
        self.assertFalse((self.home / TM).exists() and any((self.home / TM).iterdir()))
        release.set()
        worker.join(5)
        self.assertEqual(self.c.holder("c1"), "tm-self-1")


class Reassign(Case):
    def test_to_new_spawns_an_instance_and_logs_who_asked(self):
        self.c.settle(self.six, [])
        self.now = t(20)
        self.assertEqual(self.c.reassign("c3", by="boardmaster"), "tm-self-3")
        self.assertEqual(self.doc("tm-self-1")["slots"][2],
                         {"card": "c3", "assigned_at": paris(10), "ended_at": paris(20), "outcome": "reassigned"})
        self.assertEqual(self.doc("tm-self-3")["slots"], [{"card": "c3", "assigned_at": paris(20)}])
        e = self.events("custody.reassign")[-1]
        self.assertEqual((e["card"], e["from"], e["to"], e["by"]), ("c3", "tm-self-1", "tm-self-3", "boardmaster"))
        self.assertEqual(self.c.reassign("c4", "tm-self-2", by="director"), "tm-self-2")

    def test_a_refused_reassignment_writes_nothing(self):
        self.c.settle(self.six, [])
        before = self.stamps()
        for card, to in (("c9", "new"), ("c6", "tm-self-1"), ("c1", "tm-self-7")):
            with self.assertRaises(CustodyRefused):
                self.c.reassign(card, to, by="boardmaster")
        self.assertEqual((self.stamps(), self.events("custody.reassign")), (before, []))


class WakeEnded(Case):
    def test_the_wake_sub_document_lands_in_the_same_write_as_the_count(self):
        self.c.settle(self.six, [])
        self.assertEqual(self.c.wake_ended("tm-self-1", "R1", "failed", wake={"run": "R1", "counted": True}), 1)
        doc = self.doc("tm-self-1")
        self.assertEqual((doc["failures"], doc["wake"]), (1, {"run": "R1", "counted": True}))

    def test_two_failures_in_a_row_then_done_resets_keeping_other_keys(self):
        self.c.settle(self.six, [])
        self.put("tm-self-1", self.doc("tm-self-1") | {"last_wake": {"run": "R0"}})
        self.assertEqual(self.c.wake_ended("tm-self-1", "R1", "failed"), 1)
        self.now = t(20)
        self.assertEqual(self.c.wake_ended("tm-self-1", "R2", "over-budget"), 2)
        self.assertEqual((self.doc("tm-self-1")["last_failure_at"], self.doc("tm-self-1")["last_wake"]), (paris(20), {"run": "R0"}))
        self.assertEqual([(e["run"], e["failures"]) for e in self.events("custody.failure")], [("R1", 1), ("R2", 2)])
        self.assertEqual(self.c.wake_ended("tm-self-1", "R3", "done"), 0)
        self.assertEqual(self.doc("tm-self-1")["failures"], 0)

    def test_an_unknown_instance_is_refused(self):
        with self.assertRaises(CustodyRefused):
            self.c.wake_ended("tm-self-4", "R1", "failed")


class Mark(Case):
    """mark(instance, wake): the tick's sub-document `wake` of the instance's file, kept by settle and wake_ended (SUP-11)."""
    WAKE = {"digest": "abc", "seen": {"c1": "run-silent|R1"}, "flagged": [], "run": "R9", "at": paris(10), "status": "running",
            "counted": False, "day": {"date": "2026-11-05", "wakes": 1, "cost_usd": 0.0}}

    def test_mark_then_settle_and_a_wake_end_keep_it_intact(self):
        self.c.settle(self.six, [])
        self.c.mark("tm-self-1", self.WAKE)
        self.assertEqual(self.doc("tm-self-1")["wake"], self.WAKE)
        self.now = t(20)
        self.c.settle(self.six | {"c7": journal(7)}, landed("c1"))
        self.c.wake_ended("tm-self-1", "R9", "failed")
        doc = self.doc("tm-self-1")
        self.assertEqual((doc["wake"], doc["failures"], doc["slots"][0]["outcome"]), (self.WAKE, 1, "landed"))

    def test_a_second_mark_replaces_the_first(self):
        self.c.settle(self.six, [])
        self.c.mark("tm-self-1", self.WAKE)
        self.c.mark("tm-self-1", self.WAKE | {"status": "done"})
        self.assertEqual(self.doc("tm-self-1")["wake"]["status"], "done")

    def test_an_unknown_instance_is_refused_and_nothing_is_written(self):
        self.c.settle(self.six, [])
        before = self.stamps()
        with self.assertRaises(CustodyRefused):
            self.c.mark("tm-self-4", self.WAKE)
        self.assertEqual(self.stamps(), before)

    def test_mark_waits_for_the_registry_lock(self):
        self.c.settle(self.six, [])
        held, done, release = threading.Event(), threading.Event(), threading.Event()

        def hold():
            with self.store.lock("runtime/supervision/registry.lock"):
                held.set()
                release.wait(5)

        threading.Thread(target=hold).start()
        held.wait(5)
        worker = threading.Thread(target=lambda: (self.c.mark("tm-self-1", self.WAKE), done.set()))
        worker.start()
        time.sleep(0.2)
        self.assertFalse(done.is_set())
        self.assertNotIn("wake", self.doc("tm-self-1"))
        release.set()
        worker.join(5)
        self.assertEqual(self.doc("tm-self-1")["wake"], self.WAKE)


class Slots(Case):
    """SUP-17: the slots of a new instance come from SUP_TM_SLOTS, recorded in its file; an old file holds its 5."""

    def test_three_slots_give_the_fourth_card_to_tm_self_2_recorded_in_its_file(self):
        c = Custody(self.home, self.store, clock=lambda: self.now, slots=3)
        c.settle({f"c{n}": journal(n) for n in range(1, 5)}, [])
        self.assertEqual((self.doc("tm-self-1")["capacity"], len(self.doc("tm-self-1")["slots"])), (3, 3))
        self.assertEqual([s["card"] for s in self.doc("tm-self-2")["slots"]], ["c4"])

    def test_lowered_to_three_an_old_file_holding_five_raises_no_fault_and_keeps_them(self):
        self.c.settle({f"c{n}": journal(n) for n in range(1, 5)}, [])
        c = Custody(self.home, self.store, clock=lambda: self.now, slots=3)
        p = c.settle({f"c{n}": journal(n) for n in range(1, 6)}, [])
        self.assertEqual((p.faults, p.assigned, self.events("custody.refused")), ((), (("c5", "tm-self-1"),), []))
        self.assertNotIn("capacity", self.doc("tm-self-1"))
        self.assertEqual(len(self.doc("tm-self-1")["slots"]), 5)


class ForTree(unittest.TestCase):
    def test_the_state_is_the_trees_guildery_home(self):
        home = tmp_home(self)
        Custody(home, StateStore(home), clock=lambda: t(10)).settle({"c1": journal(1)}, [])
        self.assertEqual(Custody.for_tree(home, {"GUILDERY_HOME": str(home)}).holder("c1"), "tm-self-1")

    def test_the_slots_come_from_sup_tm_slots(self):
        home = tmp_home(self)
        c = Custody.for_tree(home, {"GUILDERY_HOME": str(home), "SUP_TM_SLOTS": "2"})
        c.settle({f"c{n}": journal(n) for n in range(1, 4)}, [], dry=False)
        self.assertEqual(c.holder("c3"), "tm-self-2")


if __name__ == "__main__":
    unittest.main()
