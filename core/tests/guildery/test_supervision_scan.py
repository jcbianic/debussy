"""service/supervision.py: Supervision.scan() gathers each live orchestrated card's signals from a throwaway home and classifies
it (SUP-1, design § 5.1-5.2). Activity is the run's files (stream, transcript, sub-agents), stat only, plus one transcript
tail for the tool in flight: never a journal line. The mtimes are set with os.utime against the injected clock."""
import json
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.sessions import Sessions  # noqa: E402
from guildery.service.supervision import Supervision  # noqa: E402
from tests.support import tmp_home  # noqa: E402

NOW = datetime(2026, 11, 5, 14, 0, tzinfo=timezone.utc)


def ago(minutes: float) -> datetime:
    return NOW - timedelta(minutes=minutes)


def iso(minutes: float) -> str:
    return ago(minutes).isoformat(timespec="seconds")


def use(tid: str, name: str, minutes: float) -> str:
    return json.dumps({"type": "assistant", "timestamp": iso(minutes),
                       "message": {"content": [{"type": "tool_use", "id": tid, "name": name, "input": {}}]}}) + "\n"


def result(tid: str, minutes: float) -> str:
    return json.dumps({"type": "user", "timestamp": iso(minutes), "message": {"content": [{"type": "tool_result", "tool_use_id": tid}]}}) + "\n"


class Gather(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.env = {"HOME": str(self.home), "PATH": os.environ.get("PATH", "")}
        self.transcript = self.home / "claude/projects/p/S1.jsonl"
        self.subagents = self.home / "claude/projects/p/S1/subagents"

    # the home
    def write(self, rel: str, text: str, minutes: float | None = None) -> Path:
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        if minutes is not None:
            self.age(p, minutes)
        return p

    def age(self, p: Path, minutes: float) -> None:
        t = ago(minutes).timestamp()
        os.utime(p, (t, t))

    def line(self, cid: str, kind: str, minutes: float, sender: str = "orchestrator", **f) -> None:
        p = self.home / f"memory/log/cards/{cid}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as fh:
            fh.write(json.dumps({"at": iso(minutes), "from": sender, "kind": kind, **f}) + "\n")

    def card(self, cid: str = "c1", go: bool = True, mode: str = "orchestrated") -> None:
        self.line(cid, "armed", 300, "engine", mode=mode, idea="x", context="")
        if go:
            self.line(cid, "answer", 240, "director", verdict="go")

    def put_run(self, id: str = "R1", cid: str = "c1", status: str = "running", started: float = 60, transcript: bool = True, **kw) -> None:
        rec = {"id": id, "role": f"card-{cid}", "agent": "claude", "model": "m", "status": status, "started_at": iso(started),
               "session": "S1", "cwd": str(self.home), "title": "t", "scope": {}, "worker": False, "pid": 1,
               "transcript": str(self.transcript) if transcript else None, **kw}
        self.write(f"runtime/sessions/{id}.json", json.dumps(rec))

    def files(self, minutes: float, body: str = "") -> None:
        """The run's transcript and stream, last written `minutes` ago."""
        self.write(str(self.transcript.relative_to(self.home)), body, minutes)
        self.write("runtime/logs/R1.jsonl", "{}\n", minutes)

    def subagent(self, aid: str, minutes: float, finished: bool, tool_use_id: str = "tA", body: str = "{}\n") -> None:
        self.write(str((self.subagents / f"agent-{aid}.jsonl").relative_to(self.home)), body, minutes)
        meta = {"agentType": "card-implementer", "toolUseId": tool_use_id, "finished": finished}
        self.write(str((self.subagents / f"agent-{aid}.meta.json").relative_to(self.home)), json.dumps(meta), minutes)

    # the service
    def sup(self) -> Supervision:
        settings = Settings.load(self.home, self.env)
        store = StateStore(self.home)
        return Supervision(self.home, store, settings, CardJournal.for_tree(self.home, self.env),
                           Sessions.for_tree(self.home, self.env, supervised=False), clock=lambda: NOW)

    def scan(self):
        return {s.card_class.card: s for s in self.sup().scan()}

    def cls(self, cid: str = "c1") -> str:
        return self.scan()[cid].card_class.cls


class GatherActivity(Gather):
    def test_a_live_sub_agent_writing_keeps_a_quiet_main_thread_moving(self):
        self.card()
        self.put_run()
        self.files(30, use("tA", "Agent", 30))
        self.subagent("a1", 1, finished=False)
        s = self.scan()["c1"]
        self.assertEqual((s.card_class.cls, s.signals.subagents_live, s.signals.in_flight), ("moving", 1, None))

    def test_a_sub_agent_quiet_for_25_min_is_run_silent(self):
        self.card()
        self.put_run()
        self.files(30, use("tA", "Agent", 30))
        self.subagent("a1", 25, finished=False)
        self.assertEqual(self.cls(), "run-silent")

    def test_a_bash_call_unanswered_for_50_min_is_run_silent(self):
        self.card()
        self.put_run()
        self.files(50, use("t1", "Read", 52) + result("t1", 51) + use("t2", "Bash", 50))
        s = self.scan()["c1"]
        self.assertEqual((s.card_class.cls, s.signals.in_flight.name, s.signals.in_flight.since), ("run-silent", "Bash", ago(50)))

    def test_a_bash_call_unanswered_for_30_min_is_moving(self):
        self.card()
        self.put_run()
        self.files(30, use("t2", "Bash", 30))
        self.assertEqual(self.cls(), "moving")

    def test_a_call_in_flight_in_a_live_sub_agent_counts(self):
        self.card()
        self.put_run()
        self.files(50, use("tA", "Agent", 50))
        self.subagent("a1", 25, finished=False, body=use("b1", "Bash", 25))
        s = self.scan()["c1"]
        self.assertEqual((s.card_class.cls, s.signals.in_flight.name), ("moving", "Bash"))

    def test_journal_lines_are_never_activity(self):
        self.card()
        self.put_run()
        self.files(25)
        before = self.scan()["c1"].card_class
        self.line("c1", "note", 1, "taskmaster", text="regarde", topic="flag")   # SUP-6's sender, raw
        self.line("c1", "armed", 1, "engine", mode="orchestrated", idea="x", context="")
        self.line("c1", "answer", 240, "director", verdict="go")
        after = self.scan()["c1"].card_class
        self.assertEqual((before.cls, after.cls, after.key), ("run-silent", "run-silent", before.key))

    def test_a_run_without_transcript_started_2_min_ago_is_moving(self):
        self.card()
        self.put_run(started=2, transcript=False)
        self.assertEqual(self.cls(), "moving")

    def test_a_resume_started_2_min_ago_on_an_old_transcript_is_moving(self):
        self.card()
        self.put_run(started=2)
        self.files(90)
        self.assertEqual(self.cls(), "moving")


class GatherState(Gather):
    def ready(self, cid: str = "c1") -> None:
        self.line(cid, "build", 60, worktree="w", branch=f"improve-{cid}")
        self.line(cid, "ready", 55)

    def test_a_land_refusal_spent_and_unchanged_for_31_min_is_land_stuck(self):
        self.card()
        self.ready()
        self.put_run(status="done")
        self.write("runtime/land/improve-c1", "3 abcdef 2\n", 31)
        s = self.scan()["c1"]
        self.assertEqual((s.card_class.cls, s.signals.land_refusal), ("land-stuck", (3, 2)))

    def test_a_land_ok_after_the_build_closes_the_card(self):
        self.card()
        self.ready()
        self.put_run(status="done")
        self.write(f"memory/log/events/{ago(0).date()}.jsonl", json.dumps({"ts": iso(10), "kind": "land.ok", "slug": "improve-c1"}) + "\n")
        self.assertEqual(self.cls(), "closed")

    def test_an_ask_waiting_41_min_is_overdue_only_if_the_director_was_there(self):
        self.card()
        self.put_run(status="done")
        self.line("c1", "ask", 41, id="q2", text="?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                  recommendation={"option": "a", "why": "w"}, validate=False)
        s = self.scan()["c1"]
        self.assertEqual((s.card_class.cls, s.signals.wait_item, s.signals.wait_since), ("awaiting-director", "q2", ago(41)))
        z = lambda m: ago(m).isoformat(timespec="seconds").replace("+00:00", "Z")
        self.write("runtime/presence.json", json.dumps({"span_start": z(20), "last_active_at": z(1), "last_seen_at": z(1), "route": "board"}))
        self.assertEqual(self.cls(), "director-overdue")

    def test_the_engine_state_feeds_respawns_and_budget(self):
        self.card()
        self.put_run(status="failed")
        self.write("runtime/cards/c1.engine.json", json.dumps({"respawns": 2}))
        self.assertEqual(self.cls(), "restarts-spent")
        self.write("runtime/cards/c1.engine.json", json.dumps({"respawns": 0, "budget_said": True}))
        self.assertEqual(self.cls(), "budget")

    def test_the_engine_state_feeds_held_why_and_a_run_over_its_cap_is_budget_run(self):
        self.card()
        self.put_run(status="failed", budget_exceeded=20.5)
        self.write("runtime/cards/c1.engine.json", json.dumps({"budget_said": True, "held_since": iso(70), "held_why": "five-hour"}))
        g = self.scan()["c1"].signals
        self.assertEqual((g.budget_run, g.held_why, g.held_since), (True, "five-hour", ago(70)))
        self.put_run(status="failed")
        self.assertFalse(self.scan()["c1"].signals.budget_run)   # the card over its budget, not the run

    def test_incidents_reads_the_event_log_normalized_and_deduplicated(self):
        v2 = {"ts": iso(30), "kind": "incident.card", "v": 2, "episode": "c1:run-silent:20261105T130000", "board": "self", "card": "c1",
              "cause": "run-silent", "duration_s": 600, "remedies": [], "outcome": "cleared"}
        v1 = {"ts": iso(60 * 30), "kind": "incident.card", "card": "c0", "step": "go-sent", "since": iso(60 * 31), "wait_s": 3600,
              "by": "tick", "unblocked": "card session resume asked", "message": "card-c0"}
        old = {**v1, "ts": iso(60 * 24 * 5)}
        lines = [v2, v2, v1, old, {"ts": iso(5), "kind": "land.ok"}]
        for e in lines:
            p = self.home / f"memory/log/events/{e['ts'][:10]}.jsonl"
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "a") as fh:
                fh.write(json.dumps(e) + "\n")
        found = self.sup().incidents(2)
        self.assertEqual([(i.card, i.cause) for i in found], [("c0", "stall-restart"), ("c1", "run-silent")])

    def test_only_live_orchestrated_cards_are_scanned(self):
        self.card("c1")
        self.card("c2", mode="classic")
        self.card("c3")
        self.line("c3", "answer", 10, "director", verdict="close")
        self.assertEqual(sorted(self.scan()), ["c1"])
        self.assertEqual(self.cls(), "restarting")

    def test_a_scan_of_some_cards_classifies_those_only_as_the_whole_scan_does(self):
        for cid in ("c1", "c2", "c3"):
            self.card(cid)
        self.card("c4", mode="classic")
        self.put_run("R2", "c2", started=60)
        whole = self.scan()
        part = {s.card_class.card: s for s in self.sup().scan(cards={"c2", "c3", "c4", "nope"})}
        self.assertEqual(sorted(part), ["c2", "c3"])
        self.assertEqual({k: v.card_class for k, v in part.items()}, {k: whole[k].card_class for k in ("c2", "c3")})
        self.assertEqual(self.sup().scan(cards=()), [])


if __name__ == "__main__":
    unittest.main()
