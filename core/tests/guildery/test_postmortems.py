"""service/postmortems.py: the post-mortems memory/log/supervision/postmortems/<id>.json (+ .md), written once under
runtime/supervision/registry.lock, judged once, sealed once (SUP-17). A throwaway home, an injected clock, fake journals and runs."""
import json
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain import card_log  # noqa: E402
from guildery.domain.moment import PARIS  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.postmortems import Postmortems, PostmortemRefused  # noqa: E402
from tests.support import tmp_home  # noqa: E402

T0 = datetime(2026, 11, 9, 9, 0, tzinfo=PARIS)
PM = "memory/log/supervision/postmortems"


def iso(d: datetime) -> str:
    return d.isoformat(timespec="seconds")


def instance(n: int, *, retired: bool = True, cards=None) -> dict:
    cards = cards or [f"c{n}{k}" for k in range(1, 6)]
    start = T0 - timedelta(days=3)
    return {"id": f"tm-self-{n}", "board": "self", "created_at": iso(start), **({"retired_at": iso(T0)} if retired else {}),
            "slots": [{"card": c, "assigned_at": iso(start)} | ({"ended_at": iso(T0), "outcome": "landed"} if retired else {})
                      for c in cards], "failures": 0}


def go(card: str) -> card_log.Journal:
    at = iso(T0 - timedelta(days=3, hours=1))
    return card_log.fold([{"at": at, "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "x", "context": ""},
                          {"at": at, "from": "director", "kind": "answer", "verdict": "go"}])


class Case(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.now = T0 + timedelta(minutes=5)
        self.store = StateStore(self.home, clock=lambda: self.now)
        self.env = {"SUP_PM_EVERY_TM": "5"}
        self.journals = {}
        self.runs = [SimpleNamespace(id="R1", role="tm-self-1", status="done", cost_usd=0.1, started_at=iso(T0 - timedelta(days=1)))]
        self.put_instance(instance(1))

    def pm(self) -> Postmortems:
        return Postmortems(self.home, self.store, Settings.load(self.home, self.env), journals=lambda: self.journals,
                           runs=lambda: self.runs, clock=lambda: self.now)

    def put_instance(self, doc: dict) -> None:
        p = self.home / "runtime/supervision/tm" / f"{doc['id']}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc))
        self.journals.update({s["card"]: go(s["card"]) for s in doc["slots"]})

    def put_report(self, doc: dict) -> None:
        p = self.home / PM / f"{doc['id']}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc))

    def doc(self, id: str) -> dict:
        return json.loads((self.home / PM / f"{id}.json").read_text())

    def events(self) -> list[dict]:
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [e for e in map(json.loads, f.read_text().splitlines()) if e["kind"] == "postmortem"]
        return out


def sealed_tm(n: int, day: int) -> dict:
    at = iso(T0 + timedelta(days=day))
    return {"v": 1, "kind": "tm", "id": f"tm-self-{n}", "instance": f"tm-self-{n}", "status": "facts-only", "facts_at": at,
            "sealed_at": at, "created_at": at, "retired_at": at, "slots": [], "metrics": {}, "findings": [], "judgment": None,
            "index": {"causes": ["run-silent"] if n % 2 else [], "outcomes": ["landed"], "period": [at, at]}}


class RecordFacts(Case):
    def test_twice_is_one_file_its_markdown_and_one_event(self):
        a = self.pm().record_facts("tm-self-1")
        b = self.pm().record_facts("tm-self-1")
        self.assertEqual((a["status"], a["id"], a, b), ("facts", "tm-self-1", b, a))
        self.assertTrue((self.home / PM / "tm-self-1.md").read_text().startswith("# Post-mortem tm-self-1 · "))
        self.assertEqual([(e["id"], e["report"], e["stage"]) for e in self.events()], [("tm-self-1", "tm", "facts")])
        self.assertEqual(a["metrics"]["wakes"], {"n": 1, "failed": 0, "usd": 0.1})

    def test_the_context_fill_is_read_from_the_instance_s_runs(self):
        """SUP-18: the report says how full the session was when the instance went out, from the records of its runs."""
        def run(id, role, minute, pct, resumed_from=""):
            return SimpleNamespace(id=id, role=role, status="done", cost_usd=0.1, started_at=iso(T0 - timedelta(hours=3, minutes=-minute)),
                                   resumed_from=resumed_from, raw={"context_tokens": pct * 10_000, "context_window": 1_000_000})
        self.runs = [run("R9", "tm-self-1", 30, 45, "R8"), run("R8", "tm-self-1", 20, 30, "R7"), run("R7", "tm-self-1", 10, 15),
                     run("B1", "boardmaster", 15, 99)]
        c = self.pm().record_facts("tm-self-1")["metrics"]["context"]
        self.assertEqual((c["wakes"], c["first_pct"], c["last_pct"], c["max_pct"], c["growth_pct_per_wake"], c["rotations"], c["last_run"]),
                         (3, 15.0, 45.0, 45.0, 15.0, 0, "R9"))

    def test_runs_that_carry_no_context_leave_it_none(self):
        self.assertIsNone(self.pm().record_facts("tm-self-1")["metrics"]["context"])

    def test_a_kill_between_the_file_and_its_event_is_completed_by_the_next_call_once(self):
        log = self.store.log
        calls = []

        def killed(kind, **kw):
            calls.append(kind)
            raise KeyboardInterrupt("killed")

        self.store.log = killed
        with self.assertRaises(KeyboardInterrupt):
            self.pm().record_facts("tm-self-1")
        (self.home / PM / "tm-self-1.md").unlink(missing_ok=True)
        self.store.log = log
        self.pm().record_facts("tm-self-1")
        self.pm().record_facts("tm-self-1")
        self.assertEqual(([e["stage"] for e in self.events()], calls), (["facts"], ["postmortem"]))
        self.assertTrue((self.home / PM / "tm-self-1.md").exists())

    def test_a_live_or_unknown_instance_is_refused_and_nothing_is_written(self):
        self.put_instance(instance(2, retired=False))
        for bad in ("tm-self-2", "tm-self-9", "nope", "bm-1"):
            with self.assertRaises(PostmortemRefused, msg=bad):
                self.pm().record_facts(bad)
        self.assertEqual(sorted(p.name for p in (self.home / PM).glob("*")) if (self.home / PM).exists() else [], [])

    def test_the_next_roll_up_takes_the_five_oldest_uncovered_and_never_a_covered_one(self):
        for n, day in ((1, 3), (2, 1), (3, 2), (4, 5), (5, 4), (6, 6), (7, 7), (8, 8)):
            self.put_report(sealed_tm(n, day))
        self.put_report({"v": 1, "kind": "bm", "id": "bm-1", "covers": ["tm-self-2", "tm-self-9"], "status": "facts-only",
                         "sealed_at": iso(T0), "facts_at": iso(T0), "index": {"causes": [], "outcomes": [], "period": [None, None]}})
        pm = self.pm()
        self.assertEqual(pm.pending().rollups, (("tm-self-3", "tm-self-1", "tm-self-5", "tm-self-4", "tm-self-6"),))
        d = pm.record_facts("bm-next")
        self.assertEqual((d["id"], d["covers"], d["status"]), ("bm-2", ["tm-self-3", "tm-self-1", "tm-self-5", "tm-self-4", "tm-self-6"], "facts"))
        self.assertIsNone(pm.record_facts("bm-next"))   # tm-self-7 and 8 wait for three more
        self.assertEqual(pm.pending().rollups, ())
        self.assertEqual([(e["id"], e["report"], e["stage"]) for e in self.events()], [("bm-2", "bm", "facts")])


class Pending(Case):
    def test_a_retired_instance_without_report_then_a_report_waiting_for_its_judgment(self):
        self.put_instance(instance(2, retired=False))
        pm = self.pm()
        self.assertEqual((pm.pending().facts, pm.pending().waiting), (("tm-self-1",), ()))
        pm.record_facts("tm-self-1")
        self.assertEqual((pm.pending().facts, pm.pending().waiting), ((), ("tm-self-1",)))
        pm.seal("tm-self-1", "det")
        self.assertEqual((pm.pending().facts, pm.pending().waiting), ((), ()))


JUDGMENT = {"worked": [{"text": "landed all five", "evidence": ["c11"]}], "lessons": [{"text": "x", "evidence": ["nope"]}]}


class Judge(Case):
    def setUp(self):
        super().setUp()
        self.pm().record_facts("tm-self-1")

    def test_its_own_task_master_judges_once_and_the_report_is_sealed(self):
        d = self.pm().judge("tm-self-1", json.dumps(JUDGMENT), by="tm-self-1", run="R9")
        self.assertEqual((d["status"], d["judged_at"], d["sealed_at"]), ("judged", iso(self.now), iso(self.now)))
        self.assertEqual(d["judgment"], {"by": "tm-self-1", "run": "R9", "worked": [{"text": "landed all five", "evidence": ["c11"]}],
                                         "worked_less": [], "lessons": [], "suggestions": []})
        self.assertEqual(d["dropped"], ["lessons[0]: unknown evidence nope", "lessons[0]: no evidence left, dropped"])
        self.assertEqual(self.doc("tm-self-1"), d)
        self.assertIn("- landed all five [c11]", (self.home / PM / "tm-self-1.md").read_text().splitlines())
        self.assertEqual([e["stage"] for e in self.events()], ["facts", "judged", "sealed"])
        with self.assertRaises(PostmortemRefused):
            self.pm().judge("tm-self-1", json.dumps(JUDGMENT), by="tm-self-1")
        self.assertEqual(self.doc("tm-self-1"), d)

    def test_another_caller_invented_evidence_or_bad_json_is_refused_and_nothing_changes(self):
        before = self.doc("tm-self-1")
        for text, by in ((json.dumps(JUDGMENT), "tm-self-2"), (json.dumps(JUDGMENT), "boardmaster"),
                         (json.dumps({"worked": [{"text": "x", "evidence": ["zz"]}]}), "tm-self-1"), ("{not json", "tm-self-1")):
            with self.assertRaises(PostmortemRefused, msg=(text, by)):
                self.pm().judge("tm-self-1", text, by=by)
        self.assertEqual(self.doc("tm-self-1"), before)

    def test_a_sealed_report_takes_no_judgment_and_no_second_seal(self):
        d = self.pm().seal("tm-self-1", "SUP_PM_TM=det")
        self.assertEqual((d["status"], d["sealed_at"], d["sealed_why"], d["judged_at"]), ("facts-only", iso(self.now), "SUP_PM_TM=det", None))
        for call in (lambda: self.pm().judge("tm-self-1", json.dumps(JUDGMENT), by="tm-self-1"), lambda: self.pm().seal("tm-self-1", "x")):
            with self.assertRaises(PostmortemRefused):
                call()
        self.assertEqual([e["stage"] for e in self.events()], ["facts", "sealed"])
        self.assertIn("_No judgment: facts only._", (self.home / PM / "tm-self-1.md").read_text())


class ListGet(Case):
    def test_filters_and_detail(self):
        for n, day in ((2, 1), (3, 2), (4, 3)):
            self.put_report(sealed_tm(n, day))
        self.put_report({"v": 1, "kind": "bm", "id": "bm-1", "covers": ["tm-self-2", "tm-self-3"], "status": "facts-only",
                         "facts_at": iso(T0 + timedelta(days=4)), "sealed_at": iso(T0 + timedelta(days=4)),
                         "index": {"causes": ["run-silent"], "outcomes": ["landed"], "period": [None, None]}})
        pm = self.pm()
        self.assertEqual([d["id"] for d in pm.list()], ["bm-1", "tm-self-4", "tm-self-3", "tm-self-2"])
        self.assertEqual([d["id"] for d in pm.list(kind="tm", cause="run-silent")], ["tm-self-3"])
        self.assertEqual([d["id"] for d in pm.list(instance="tm-self-2")], ["bm-1", "tm-self-2"])
        self.assertEqual([d["id"] for d in pm.list(since=T0 + timedelta(days=2))], ["bm-1", "tm-self-4", "tm-self-3"])
        self.assertEqual([d["id"] for d in pm.list(outcome="close")], [])
        got = pm.get("tm-self-3")
        self.assertEqual((got["json"]["id"], got["md"]), ("tm-self-3", ""))
        self.assertIsNone(pm.get("tm-self-9"))
        self.assertIsNone(pm.get("../x"))


if __name__ == "__main__":
    unittest.main()
