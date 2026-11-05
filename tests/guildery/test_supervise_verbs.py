"""service/supervise_verbs.py: SupervisorVerbs.call, the one entry point of a supervisor's verbs (SUP-9, design § 4, § 8.2).

Every guard holds inside `call`, in order: the arguments (2), a caller that is a task-master's or the Board Master's session,
its kind allowed the verb, operating/NO_IMPROVE, a live orchestrated card, a task-master's custody of it, its class, the caps
(3); then the effect and one `ok` line of the ledger. A refusal is one `refused: <why>` line of the ledger and nothing else.
Hermetic: a throwaway home, Sessions on a FakeAgent (test_sessions' Case), the clock NOW (Paris day 2026-11-03)."""
import json
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.repository.settings import Settings as Conf  # noqa: E402
from guildery.repository.state_store import PARIS  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.custody import Custody  # noqa: E402
from guildery.service.supervise_verbs import Call, SupervisorVerbs  # noqa: E402
from tests.guildery.test_sessions import NOW, FakeGit  # noqa: E402
from tests.guildery import test_supervisor_runtime as runtime  # noqa: E402
from tests.guildery.test_supervisor_runtime import Sup  # noqa: E402

LEDGER = "runtime/supervision/actions.jsonl"


class Verbs(Sup):
    """c1 is in tm-self-1's custody, c2 in tm-self-2's; S-tm is a session of tm-self-1, S-bm one of the Board Master."""

    def setUp(self):
        super().setUp()
        self.tm = self.caller("S-tm", "tm-self-1")
        self.bm = self.caller("S-bm", "boardmaster")
        self.registry("tm-self-1", "c1")
        self.registry("tm-self-2", "c2")

    caller = runtime.Guards.caller

    def registry(self, instance, *cards):
        self.put(f"runtime/supervision/tm/{instance}.json",
                 {"id": instance, "board": "self", "created_at": "2026-11-01T09:00:00+01:00",
                  "slots": [{"card": c, "assigned_at": "2026-11-01T09:00:00+01:00"} for c in cards], "failures": 0})

    def line(self, cid, kind, sender="orchestrator", **fields):
        p = self.home / f"memory/log/cards/{cid}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as fh:
            fh.write(json.dumps({"at": self.now.isoformat(timespec="seconds"), "from": sender, "kind": kind, **fields}) + "\n")

    def card(self, cid="c1", run=True):
        """An orchestrated card with its Go and, `run`, a run of card-<id> going (class moving)."""
        self.line(cid, "armed", "engine", mode="orchestrated", idea="x", context="")
        self.line(cid, "answer", "director", verdict="go")
        return self.svc.open(f"card-{cid}", "run the card") if run else None

    def verbs(self, environ=None, **kw) -> SupervisorVerbs:
        env = self.tm if environ is None else environ
        settings = Conf.load(self.home, {}, now=NOW.timestamp())
        cards = CardJournal(self.home, self.store, settings, FakeGit(), clock=lambda: self.now,
                            signer=lambda cid: (env and self.signer(env, cid)) or None, environ=env)
        return SupervisorVerbs(self.home, self.store, settings, self.sup(environ=env), cards, self.svc,
                               Custody(self.home, self.store, clock=lambda: self.now), clock=lambda: self.now, environ=env, **kw)

    def signer(self, env, cid):
        role = self.record(env["GUILDERY_SESSION_ID"])["role"]
        return role if role == "boardmaster" or Custody(self.home, self.store).holder(cid) == role else None

    def call(self, verb, environ=None, **kw):
        return self.verbs(environ).call(Call(verb, **kw))

    def ledger(self):
        p = self.home / LEDGER
        return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []

    def results(self):
        return [(l["verb"], l["result"].split(":")[0].split(" ")[0]) for l in self.ledger()]

    def snapshot(self):
        """Every file of the home but the ledger and the locks: what a refusal must leave as it was."""
        return {str(p): p.read_bytes() for p in sorted(self.home.rglob("*"))
                if p.is_file() and p.suffix != ".lock" and not str(p).endswith(LEDGER)}

    def refused(self, verb, environ=None, **kw):
        """`call` refused (3): nothing written but one `refused` line of the ledger."""
        before, n = self.snapshot(), len(self.ledger())
        done = self.call(verb, environ, **kw)
        self.assertEqual(done.code, 3, done)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(len(self.ledger()), n + 1)
        self.assertTrue(self.ledger()[-1]["result"].startswith("refused: "), self.ledger()[-1])
        return done


class Look(Verbs):
    def test_a_task_master_looks_at_a_card_in_its_custody(self):
        run = self.card()
        self.agent.say(run.id, "Je lance bin/test.", kind="say")
        self.agent.say(run.id, "Bash: bin/test --fast", kind="tool")
        self.now += timedelta(minutes=25)
        done = self.call("look", card="c1")
        self.assertEqual((done.code, done.reason), (0, ""))
        self.assertIn("c1 · run-silent", done.out)
        self.assertIn(f"run {run.id} running", done.out)
        self.assertIn("Je lance bin/test.", done.out)
        self.assertIn("Bash: bin/test --fast", done.out)
        self.assertIn("respawns 0", done.out)

    def test_the_board_master_looks_at_any_card(self):
        self.card("c2")
        self.assertEqual(self.call("look", self.bm, card="c2").code, 0)

    def test_a_card_in_another_s_custody_is_refused(self):
        self.card("c2")
        done = self.refused("look", card="c2")
        self.assertIn("custody", done.reason)

    def test_no_improve_refuses_every_verb(self):
        self.card()
        self.put("operating/NO_IMPROVE", "pause\n")
        self.assertIn("NO_IMPROVE", self.refused("look", card="c1").reason)

    def test_a_dispatcher_or_no_session_is_refused(self):
        self.card()
        self.refused("look", self.caller("S-dis", "dispatch-self"), card="c1")
        self.refused("look", {}, card="c1")
        self.refused("look", self.caller("S-card", "card-c3"), card="c1")
        self.assertEqual([l["by"] for l in self.ledger()], ["dispatch-self", "not-a-supervisor", "not-a-supervisor"])

    def test_a_card_that_is_not_live_is_refused(self):
        self.card("c1", run=False)
        self.line("c1", "answer", "director", verdict="close")
        self.refused("look", card="c1")
        self.refused("look", card="nope")

    def test_one_ledger_line_per_call(self):
        run = self.card()
        self.call("look", card="c1")
        self.call("look", card="c1")
        self.call("look", self.bm, card="c1")
        [a, b, c] = self.ledger()
        self.assertEqual({k: a[k] for k in ("by", "verb", "card", "run", "episode")},
                         {"by": "tm-self-1", "verb": "look", "card": "c1", "run": run.id, "episode": f"c1:moving:{run.id}"})
        self.assertEqual((a["result"], c["by"]), ("ok", "boardmaster"))

    def test_the_episode_comes_from_the_seam(self):
        self.card()
        self.verbs(episode=lambda c: f"ep-{c.cls}").call(Call("look", card="c1"))
        self.assertEqual(self.ledger()[-1]["episode"], "ep-moving")

    def test_invalid_arguments_are_2_and_write_nothing(self):
        self.card()
        for call in (Call("look"), Call("bogus", card="c1"), Call("look", card="../x")):
            with self.subTest(call=call):
                self.assertEqual(self.verbs().call(call).code, 2)
        self.assertEqual(self.ledger(), [])

    def test_a_verb_still_to_come_says_so(self):
        for verb, card in (("propose", ""), ("aside", "c1")):
            with self.subTest(verb=verb):
                done = self.call(verb, self.bm, card=card, text="x")
                self.assertEqual(done.code, 2)
                self.assertIn("not yet", done.reason)
        self.assertEqual(self.ledger(), [])


if __name__ == "__main__":
    import unittest
    unittest.main()
