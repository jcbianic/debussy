"""`card <id> help "text"` (SUP-18): an orchestrator's call for help reaches the task-master that holds its card, in its session at once.
Hermetic: a throwaway home, the FakeAgent; the verbs' harness (c1 in tm-self-1's custody, c2 in tm-self-2's)."""
import json
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.settings import Settings as Conf  # noqa: E402
from guildery.service.card_help import CAP, CHARS, CardHelp  # noqa: E402
from guildery.service.card_journal import CardJournal, CardRefused  # noqa: E402
from guildery.service.custody import Custody  # noqa: E402
from tests.guildery import test_supervisor_runtime as runtime  # noqa: E402
from tests.guildery.test_sessions import NOW, FakeGit  # noqa: E402
from tests.guildery.test_supervise_verbs import Verbs  # noqa: E402


class Help(Verbs):
    def build(self, conf: str = runtime.SUP_CONF + 'SUP_WAKE="on"\n', policy=None):
        super().build(conf, policy)

    def setUp(self):
        super().setUp()
        self.me = self.caller("S-c1", "card-c1")

    def helper(self, environ=None) -> CardHelp:
        env = self.me if environ is None else environ
        settings = Conf.load(self.home, {}, now=NOW.timestamp())
        cards = CardJournal(self.home, self.store, settings, FakeGit(), clock=lambda: self.now, environ=env)
        return CardHelp(self.home, self.store, settings, self.sup(environ=env), cards, Custody(self.home, self.store, clock=lambda: self.now),
                        clock=lambda: self.now, environ=env)

    def ask(self, text="bin/land refuse avec le code 4", card="c1", environ=None):
        return self.helper(environ).ask(card, text)

    def refused(self, *a, code=3, **kw):
        with self.assertRaises(CardRefused) as cm:
            self.ask(*a, **kw)
        self.assertEqual(cm.exception.code, code, str(cm.exception))
        return str(cm.exception)

    def inbox(self, tm="tm-self-1"):
        d = self.home / "runtime/supervision/inbox" / tm
        return sorted(d.glob("*.md")) if d.is_dir() else []

    def tm_runs(self):
        """The task-master sessions the FakeAgent started (the callers' records of the harness left out)."""
        return [l for l, _ in self.agent.launches if self.record(l.id)["role"].startswith("tm-")]


class Delivery(Help):
    def test_the_text_reaches_the_holder_from_the_card_and_its_session_reads_it_at_once(self):
        self.card()
        self.instance_file("tm-self-1")
        out = self.ask()
        [f] = self.inbox()
        self.assertIn("\nfrom: card-c1\n", f.read_text())
        self.assertTrue(f.read_text().rstrip().endswith("bin/land refuse avec le code 4"))
        self.assertEqual(len(self.tm_runs()), 1)
        self.assertIn("told, and its session resumed with it", out)
        text = self.agent.launches[-1][0].prompt_file.read_text()
        self.assertIn("reason: inbox (1)", text)
        self.assertIn("- from card-c1 · ", text)
        self.assertIn("> bin/land refuse avec le code 4", text)
        self.assertEqual(self.ledger()[-2:][0]["by"], "card-c1")
        self.assertEqual([(l["by"], l["verb"], l["card"]) for l in self.ledger() if l["verb"] == "help"], [("card-c1", "help", "c1")])

    def instance_file(self, tm):
        # the holder's file read as a live instance by Supervision.wake(deliver=True): registry() already wrote it
        self.assertTrue((self.home / f"runtime/supervision/tm/{tm}.json").is_file())

    def test_a_held_wake_leaves_the_message_for_the_tick(self):
        self.card()
        self.put("operating/PAUSE", "x\n")
        out = self.ask()
        self.assertEqual(len(self.inbox()), 1)
        self.assertEqual(self.tm_runs(), [])
        self.assertIn("at the tick's next pass", out)

    def test_wake_off_leaves_the_message_for_the_tick(self):
        self.build(runtime.SUP_CONF)
        self.card()
        out = self.ask()
        self.assertEqual((len(self.inbox()), self.tm_runs()), (1, []))
        self.assertIn("SUP_WAKE", out)

    def test_it_goes_to_the_instance_that_holds_the_card_only(self):
        self.card("c2")
        self.ask(card="c2", environ=self.caller("S-c2", "card-c2"))
        self.assertEqual((self.inbox("tm-self-1"), len(self.inbox("tm-self-2"))), ([], 1))


class Guards(Help):
    def test_only_the_orchestrator_of_the_card_calls(self):
        self.card()
        self.card("c2")
        for who in (self.caller("S-c2", "card-c2"), self.caller("S-tm", "tm-self-1"), self.caller("S-g", "governor"), {}):
            with self.subTest(who=who):
                self.assertIn("only the orchestrator of c1", self.refused(environ=who))
        self.assertEqual((self.inbox(), self.tm_runs()), ([], []))

    def test_no_such_card_is_1_a_classic_one_3(self):
        self.refused(card="zz", code=1)
        self.refused(card="bad id", code=2)

    def test_no_improve_refuses_and_writes_nothing(self):
        self.card()
        self.put("operating/NO_IMPROVE", "pause\n")
        self.assertIn("NO_IMPROVE", self.refused())
        self.assertEqual(self.inbox(), [])

    def test_a_card_in_no_custody_is_refused(self):
        self.card("c3")
        self.assertIn("no task-master's custody", self.refused(card="c3", environ=self.caller("S-c3", "card-c3")))

    def test_a_closed_card_is_refused(self):
        self.card()
        self.line("c1", "answer", "director", verdict="close")
        self.assertIn("closed", self.refused())

    def test_the_text_is_one_to_a_thousand_characters(self):
        self.card()
        self.refused(text="  ", code=2)
        self.refused(text="x" * (CHARS + 1), code=2)
        self.ask(text="x" * CHARS)

    def test_two_calls_a_card_and_a_paris_day(self):
        self.card()
        for k in range(CAP):
            self.ask(text=f"call {k}")
        self.assertIn(f"{CAP} calls a card and a day", self.refused(text="one too many"))
        self.assertEqual(len(self.inbox()), CAP)
        self.now += timedelta(days=1)                      # another Paris day
        self.ask(text="tomorrow")
        self.assertEqual(len(self.inbox()), CAP + 1)

    def test_a_refusal_does_not_spend_a_call(self):
        self.card()
        self.put("operating/NO_IMPROVE", "pause\n")
        for _ in range(CAP + 1):
            self.refused()
        (self.home / "operating/NO_IMPROVE").unlink()
        self.ask()


if __name__ == "__main__":
    unittest.main()
