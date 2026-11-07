"""Summaries: the summary of each release, at the service tier (the model call is a session `summary-<version>`: a fake agent, a fake GitHub, a fixed
clock, a throwaway home, no sleep) and the rules behind it (`domain.release_summary`) without any."""
import base64
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain import release_summary as R  # noqa: E402
from guildery.repository.agent_fake import FakeAgent  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.ledger import Ledger  # noqa: E402
from guildery.service.release_summaries import Summaries  # noqa: E402
from guildery.service.sessions import Sessions  # noqa: E402

NOW = datetime(2026, 11, 2, 12, 0, 0, tzinfo=timezone.utc)
REL = {"version": "1.7.0", "kind": "", "milestone": {"title": "v1.7.0"}, "prs": [{"number": 9, "title": "Un export", "state": "MERGED", "issues": [5]}],
       "issues": [{"number": 5, "title": "Exporter en PDF", "state": "CLOSED"}]}


class Rules(unittest.TestCase):
    def test_the_fingerprint_follows_the_content_of_the_milestone_not_its_order(self):
        a = {"issues": [{"number": 1, "title": "A", "state": "OPEN"}, {"number": 2, "title": "B", "state": "OPEN"}], "prs": []}
        b = {"issues": list(reversed(a["issues"])), "prs": []}
        self.assertEqual(R.fingerprint(a), R.fingerprint(b))
        self.assertNotEqual(R.fingerprint(a), R.fingerprint({**a, "issues": [{**a["issues"][0], "state": "CLOSED"}, a["issues"][1]]}))

    def test_wanted_table(self):
        fp = R.fingerprint(REL)
        for why, rel, entry, tried, want in [
            ("new", REL, {}, None, True),
            ("unchanged", REL, {"fingerprint": fp}, None, False),
            ("a lot", {**REL, "kind": "auto"}, {}, None, False),
            ("a deps lot", {**REL, "kind": "deps"}, {}, None, False),
            ("nothing to summarise", {**REL, "issues": [], "prs": []}, {}, None, False),
            ("tried 59 min ago", REL, {}, NOW - timedelta(minutes=59), False),
            ("tried 61 min ago", REL, {}, NOW - timedelta(minutes=61), True),
            ("changed, tried long ago", REL, {"fingerprint": "old"}, NOW - timedelta(days=1), True),
        ]:
            with self.subTest(why):
                self.assertEqual(R.wanted(rel, entry, tried, NOW), want)

    def test_frugal_week_is_a_week_still_in_force(self):
        later, earlier = NOW + timedelta(days=1), NOW - timedelta(days=1)
        self.assertEqual([R.frugal("frugal", later, NOW), R.frugal("frugal", earlier, NOW), R.frugal("frugal", None, NOW), R.frugal("burn", later, NOW)],
                         [True, False, False, False])

    def test_the_trace_of_an_issue_is_one_bounded_line(self):
        self.assertEqual(R.trace("Intro\nTrace: a\n  b"), "Trace: a b")
        self.assertEqual((R.trace("rien"), R.trace(None)), ("", ""))
        self.assertEqual(len(R.trace("Trace: " + "x" * 900)), 500)

    def test_the_prompt_names_the_works_and_leaves_out_a_pr_of_a_listed_issue(self):
        p = R.prompt(REL, bodies={5: "Trace: l'export"}, priority="Écrire plus vite")
        self.assertIn("version 1.7.0", p)
        self.assertIn("- Exporter en PDF (terminé) Trace: l'export", p)
        self.assertNotIn("Un export", p)
        self.assertIn("Orientation générale de la release", p)
        self.assertIn("Un export", R.prompt({**REL, "issues": []}))

    def test_the_notes_are_the_only_source_when_there_are_some(self):
        p = R.prompt(REL, notes="L'export PDF arrive.", priority="Écrire plus vite")
        self.assertIn("Notes de version :\nL'export PDF arrive.", p)
        self.assertNotIn("Exporter en PDF", p)
        self.assertNotIn("Orientation", p)

    def test_the_entries_kept_and_failed(self):
        k = R.kept(REL, "Un texte\n  sur deux lignes", NOW - timedelta(seconds=30), NOW)
        self.assertEqual(k, {"attempted_at": "2026-11-02T12:59:30+01:00",
                             "text": "Un texte sur deux lignes", "generated_at": "2026-11-02T12:00:00Z", "fingerprint": R.fingerprint(REL), "error": ""})
        self.assertEqual(R.failed(RuntimeError("boom\n  now"), NOW), {"attempted_at": "2026-11-02T13:00:00+01:00", "error": "boom now"})


class Answering(FakeAgent):
    def __init__(self, text="Vous pouvez exporter en PDF.", rc=0):
        super().__init__()
        self.text, self.rc = text, rc

    def start(self, launch):
        ref = super().start(launch)
        self.finish(launch.id, result=self.text, cost=0.01, rc=self.rc, error=bool(self.rc))
        return ref


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def make(self, agent=None, rest=None, releases=(REL,), pause=False):
        home = self.home
        (home / "runtime").mkdir(exist_ok=True)
        (home / "runtime/console-gh.json").write_text(json.dumps({"gh": list(releases)}))
        if pause:
            (home / "operating").mkdir(exist_ok=True)
            (home / "operating/PAUSE").write_text("")
        win = lambda u, h: {"utilization": u, "resets_at": (NOW + timedelta(hours=h)).isoformat(), "limit_dollars": None, "locked_reason": None}   # noqa: E731
        (home / "runtime/usage.json").write_text(json.dumps({"fetched_at": int(NOW.timestamp()), "five_hour": win(10.0, 3), "seven_day": win(40.0, 50)}))
        settings = Settings.load(ROOT, {"GUILDERY_HOME": str(home)})
        store = StateStore(home, clock=lambda: NOW)
        self.agent = agent or Answering()
        sessions = Sessions(store, settings, self.agent, Ledger(store, settings, home=home, clock=lambda: NOW), home=home, clock=lambda: NOW,
                            sleep=lambda s: None)
        self.github = FakeGithub(rest=rest or {}, issues=[])
        return Summaries(store, settings, self.github, lambda: sessions, repo="o/r", clock=lambda: NOW)

    def saved(self):
        return json.loads((self.home / "operating/release-summaries.json").read_text())["releases"]

    def test_generate_writes_the_summary_of_a_session_without_tools(self):
        s = self.make()
        self.assertTrue(s.generate("1.7.0"))
        e = self.saved()["1.7.0"]
        self.assertEqual((e["text"], e["error"], e["fingerprint"], e["generated_at"]),
                         ("Vous pouvez exporter en PDF.", "", R.fingerprint(REL), "2026-11-02T12:00:00Z"))
        (launch, _), = self.agent.launches
        self.assertEqual(launch.tools, "")
        prompt = launch.prompt_file.read_text()
        self.assertIn("1.7.0", prompt)
        self.assertIn("Exporter en PDF (terminé)", prompt)
        self.assertNotIn("Un export", prompt)   # the PR of a listed issue is not told again
        self.assertFalse(s.generate("9.9.9"))

    def test_the_traces_of_the_issues_reach_the_prompt(self):
        s = self.make()
        self.github._issues = [{"number": 5, "milestone": {"title": "v1.7.0"}, "state": "CLOSED", "body": "Contexte\nTrace: le PDF sort des notes"}]
        s.generate("1.7.0")
        self.assertIn("Trace: le PDF sort des notes", self.agent.launches[0][0].prompt_file.read_text())

    def test_the_validated_notes_are_the_only_source_when_they_exist(self):
        notes = base64.b64encode("# 1.7.0\nL'export PDF arrive.".encode()).decode()
        path = "repos/o/r/contents/frontend/content/release-notes/v1.7.0.md?ref=release/1.7.0"
        s = self.make(rest={path: {"content": notes}})
        s.generate("1.7.0")
        prompt = self.agent.launches[0][0].prompt_file.read_text()
        self.assertIn("Notes de version :", prompt)
        self.assertIn("L'export PDF arrive.", prompt)
        self.assertNotIn("Exporter en PDF", prompt)

    def test_the_orientation_of_the_release_is_context_for_the_titles(self):
        (self.home / "operating").mkdir()
        (self.home / "operating/release-priorities.json").write_text(json.dumps({"releases": {"1.7.0": {"text": "Écrire sans friction"}}}))
        self.make().generate("1.7.0")
        self.assertIn("Écrire sans friction", self.agent.launches[0][0].prompt_file.read_text())

    def test_a_failed_run_is_recorded_and_the_previous_text_stays(self):
        self.make().generate("1.7.0")
        self.make(agent=Answering(text="boom", rc=1)).generate("1.7.0")
        e = self.saved()["1.7.0"]
        self.assertEqual((e["text"], e["error"]), ("Vous pouvez exporter en PDF.", "boom"))

    def test_a_refused_launch_is_an_error_when_asked_and_silent_on_the_pace(self):
        s = self.make(pause=True)
        self.assertEqual(s.auto(), "")
        self.assertFalse((self.home / "operating/release-summaries.json").exists())
        self.assertEqual(self.agent.launches, [])
        self.assertTrue(s.generate("1.7.0"))
        self.assertIn("pause", self.saved()["1.7.0"]["error"].lower())

    def test_auto_takes_one_release_whose_milestone_changed_once_an_hour(self):
        other = {**REL, "version": "1.8.0", "milestone": {"title": "v1.8.0"}}
        lot = {**REL, "version": "auto-2026-11-01", "kind": "auto"}
        s = self.make(releases=(lot, REL, other))
        self.assertEqual(s.auto(), "1.7.0")   # the lot has no summary, one release per call
        self.assertEqual(s.auto(), "1.8.0")
        self.assertEqual(s.auto(), "")
        self.assertEqual(len(self.agent.launches), 2)   # nothing changed
        changed = {**REL, "issues": [*REL["issues"], {"number": 6, "title": "Nouveau", "state": "OPEN"}]}
        s = self.make(releases=(changed, other))
        self.assertEqual(s.auto(), "")   # one attempt per release and hour
        s._clock = lambda: NOW + timedelta(minutes=61)
        self.assertEqual(s.auto(), "1.7.0")

    def test_frugal_week_stops_the_automatic_pass(self):
        (self.home / "operating").mkdir()
        (self.home / "operating/budget.json").write_text(json.dumps({"week": {"mode": "frugal", "until": "2099-01-01T00:00:00Z"}}))
        s = self.make()
        self.assertEqual(s.auto(), "")
        self.assertEqual(self.agent.launches, [])

    def test_a_release_in_flight_is_not_started_twice(self):
        s = self.make()
        s._busy.add("1.7.0")
        self.assertFalse(s.generate("1.7.0"))
        self.assertEqual((s.auto(), self.agent.launches), ("", []))

    def test_for_tree_builds_on_the_real_adapters_without_touching_them(self):
        s = Summaries.for_tree(ROOT, {"GUILDERY_HOME": str(self.home)}, sessions=lambda: None)
        self.assertEqual(s.auto(), "")   # no GitHub cache in the home: nothing to summarise


if __name__ == "__main__":
    unittest.main()
