"""The supervisor runtime (SUP-7): its settings and model policy, the wake, the inbox and outbox, the action ledger,
the daily caps and the guards that keep a supervisor off the Director's channels. Hermetic: a throwaway home."""
import json
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.repository.settings import Settings as Conf  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.supervision import Supervision, Wake  # noqa: E402
from tests.guildery.test_sessions import CONF, NOW, Case, FakeGit  # noqa: E402

SUP_CONF = CONF + 'SUP_TM_DAY_USD="5" SUP_BM_DAY_USD="6" SUP_WAKE_USD="1" SUP_CONCURRENT="2"\n'
SUP_POLICY = {"tm": {"model": "default", "effort": "low"}, "boardmaster": {"model": "default", "effort": "medium"},
              "dispatch": {"model": "scout", "effort": "low"}}
BRIEF = "- c1 · class moving → run-silent · run R1 running · activity 25 min"


class Settings(unittest.TestCase):
    """guildery.conf's SUP_*_DAY_USD, SUP_WAKE_USD and SUP_CONCURRENT, read as bash would source them."""

    def settings(self, **env):
        from guildery.repository.settings import Settings
        return Settings.load(ROOT, env)

    def test_the_real_file_sets_the_caps(self):
        s = self.settings()
        self.assertEqual([s.number(k) for k in ("SUP_TM_DAY_USD", "SUP_BM_DAY_USD", "SUP_WAKE_USD", "SUP_CONCURRENT")],
                         [5, 6, 1, 2])

    def test_the_environment_overrides_a_cap(self):
        self.assertEqual(self.settings(SUP_WAKE_USD="0.5").number("SUP_WAKE_USD"), 0.5)


class ModelPolicy(unittest.TestCase):
    """operating/model-policy.json: task-masters and the dispatcher run low, the Board Master medium."""

    def test_the_real_file_names_the_supervisors_models(self):
        from guildery.domain.policy import Model, Policy
        doc = json.loads((ROOT / "operating/model-policy.json").read_text())
        p = Policy.from_docs({"version": 1, "threads": {}, "roles": [], "topic_owners": [], "issue_gestures": {}}, doc)
        self.assertEqual(p.model_for("tm-self-1"), Model("default", "low"))
        self.assertEqual(p.model_for("boardmaster"), Model("default", "medium"))
        self.assertEqual(p.model_for("dispatch-self"), Model("scout", "low"))



class Sup(Case):
    """The service on a throwaway home: Sessions on a FakeAgent (test_sessions' Case), the clock NOW (Paris day 2026-11-03)."""

    def build(self, conf: str = SUP_CONF, policy=None):
        super().build(conf, SUP_POLICY if policy is None else policy)

    def sup(self, environ=None) -> Supervision:
        settings = Conf.load(self.home, {}, now=NOW.timestamp())
        return Supervision(self.home, self.store, settings, CardJournal(self.home, self.store, settings, FakeGit(), clock=lambda: self.now),
                           self.svc, clock=lambda: self.now, environ={} if environ is None else environ)

    def wake(self, instance="tm-self-1", reason="changed cards", brief=BRIEF, **kw) -> Wake:
        return self.sup().wake(instance, reason, brief, **kw)

    def prompt(self, n=-1) -> str:
        return self.agent.launches[n][0].prompt_file.read_text()


class WakeOpens(Sup):
    def test_a_wake_opens_one_fresh_capped_session_on_read_and_bash(self):
        w = self.wake()
        self.assertEqual(w.status, "opened")
        [(launch, resumes)] = self.agent.launches
        self.assertIsNone(resumes)
        rec = self.record(w.run)
        self.assertEqual((rec["role"], rec["budget_usd"], rec["effort"], launch.budget_usd, launch.tools),
                         ("tm-self-1", 1.0, "low", 1.0, "Read,Bash"))
        self.assertNotIn("resumed_from", rec)

    def test_the_prompt_is_the_role_prompt_then_the_brief_of_the_wake_contract(self):
        self.put("memory/log/supervision/tm-self-1.md", "c1 was stuck in bin/test last time.\n")
        self.wake()
        text = self.prompt()
        self.assertTrue(text.startswith("[SUP-7 PLACEHOLDER ROLE PROMPT"))
        heads = ["## Wake tm-self-1 · 2026-11-03T13:00:00+01:00 · reason: changed cards", "## Memo", "## Inbox",
                 "## Cards in custody", "## Your verbs and caps"]
        at = [text.index(h) for h in heads]
        self.assertEqual(at, sorted(at))
        self.assertIn("c1 was stuck in bin/test last time.", text[at[1]:at[2]])
        self.assertIn(BRIEF, text[at[3]:at[4]])
        self.assertIn("supervise memo", text.rstrip().splitlines()[-1])

    def test_the_role_prompt_file_wins_over_the_placeholder(self):
        self.put("operating/prompts/taskmaster.md", "You are a task-master.\n")
        self.put("operating/prompts/boardmaster.md", "You are the Board Master.\n")
        self.wake()
        self.wake("boardmaster")
        self.assertTrue(self.prompt(0).startswith("You are a task-master.\n"))
        self.assertTrue(self.prompt(1).startswith("You are the Board Master.\n"))
        self.assertEqual(self.record(self.agent.launches[1][0].id)["effort"], "medium")

    def test_each_wake_is_a_fresh_session_never_a_resume(self):
        first = self.wake()
        self.end(self.svc.list()[0], cost=0.1)
        second = self.wake()
        self.assertNotEqual(first.run, second.run)
        self.assertEqual([r for _, r in self.agent.launches], [None, None])
        self.assertNotIn("resumed_from", self.record(second.run))

    def test_the_wake_file_names_the_run(self):
        w = self.wake()
        doc = json.loads((self.home / "runtime/supervision/wakes/tm-self-1.json").read_text())
        self.assertEqual((doc["run"], doc["reason"], doc["at"]), (w.run, "changed cards", "2026-11-03T13:00:00+01:00"))

    def test_a_refusal_of_the_limits_holds_it_with_its_cause(self):
        self.put("runtime/usage.json", {"fetched_at": NOW.timestamp(),
                                        "five_hour": {"utilization": 10.0, "resets_at": (NOW + timedelta(hours=2)).isoformat()},
                                        "seven_day": {"utilization": 90.0, "resets_at": (NOW + timedelta(hours=100)).isoformat()}})
        w = self.wake()
        self.assertEqual((w.status, w.cause, w.run), ("held", "ahead-of-pace", ""))
        self.assertIn("ahead of the weekly pace", w.reason)
        self.assertEqual(self.agent.launches, [])
        self.assertFalse((self.home / "runtime/supervision/wakes/tm-self-1.json").exists())

    def test_only_a_task_master_or_the_board_master_is_woken(self):
        for bad in ("card-c1", "tm-", "tm-self", "dispatch-self", "governor", "", "tm-self-1/../x"):
            with self.subTest(instance=bad), self.assertRaises(ValueError):
                self.wake(bad)
        self.assertEqual(self.agent.launches, [])


if __name__ == "__main__":
    unittest.main()
