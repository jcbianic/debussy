"""service/supervise_verbs.py: SupervisorVerbs.call, the one entry point of a supervisor's verbs (SUP-9, design § 4, § 8.2).

Every guard holds inside `call`, in order: the arguments (2), a caller that is a task-master's or the Board Master's session,
its kind allowed the verb, operating/NO_IMPROVE, a live orchestrated card, a task-master's custody of it, its class, the caps
(3); then the effect and one `ok` line of the ledger. A refusal is one `refused: <why>` line of the ledger and nothing else.
Hermetic: a throwaway home, Sessions on a FakeAgent (test_sessions' Case), the clock NOW (Paris day 2026-11-03)."""
import json
import os
import sys
import tempfile
import threading
import types
from datetime import timedelta
from pathlib import Path
from unittest import mock

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.settings import Settings as Conf  # noqa: E402
from guildery.repository.side_ask import Answer  # noqa: E402
from guildery.repository.side_ask_fake import FakeAsk  # noqa: E402
from guildery.repository.state_store import PARIS  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.custody import Custody  # noqa: E402
from guildery.service import supervise_verbs  # noqa: E402
from guildery.service.supervise_verbs import Call, SupervisorVerbs  # noqa: E402
from tests.guildery.test_sessions import NOW, FakeGit  # noqa: E402
from tests.guildery import test_supervisor_runtime as runtime  # noqa: E402
from tests.guildery.test_supervisor_runtime import Sup  # noqa: E402

LEDGER = "runtime/supervision/actions.jsonl"


class Verbs(Sup):
    """c1 is in tm-self-1's custody, c2 in tm-self-2's; S-tm is a session of tm-self-1, S-bm one of the Board Master; the Board
    Master's acts are `acts` (SUP_BM_ACTS, on unless a test says)."""
    acts = "on"

    def build(self, conf: str = runtime.SUP_CONF, policy=None):
        super().build(conf + f'SUP_BM_ACTS="{self.acts}"\n', policy)

    def setUp(self):
        super().setUp()
        self.asker = FakeAsk()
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
        kw.setdefault("asker", self.asker)
        return SupervisorVerbs(self.home, self.store, settings, self.sup(environ=env), cards, self.svc,
                               Custody(self.home, self.store, clock=lambda: self.now), clock=lambda: self.now, environ=env, **kw)

    def signer(self, env, cid):
        role = self.record(env["GUILDERY_SESSION_ID"])["role"]
        return role if role.startswith("boardmaster") or Custody(self.home, self.store).holder(cid) == role else None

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

    def test_a_proposal_that_is_no_idea_json_is_2_and_writes_nothing(self):
        for text in ("x", "{}", '{"idea": "i", "cause": "nope", "evidence": ["a", "b"], "expected_effect": "e"}'):
            done = self.call("propose", self.bm, text=text)
            self.assertEqual(done.code, 2, text)
        self.assertEqual(self.ledger(), [])


class Note(Verbs):
    def journal(self, cid="c1"):
        return [json.loads(l) for l in (self.home / f"memory/log/cards/{cid}.jsonl").read_text().splitlines()]

    def test_a_note_is_a_journal_line_signed_by_the_instance(self):
        run = self.card()
        done = self.call("note", card="c1", topic="diagnosis", text="Il tourne en rond sur bin/test.")
        self.assertEqual(done.code, 0, done)
        note = self.journal()[-1]
        self.assertEqual({k: note[k] for k in ("from", "kind", "text", "topic", "by", "episode")},
                         {"from": "taskmaster", "kind": "note", "text": "Il tourne en rond sur bin/test.", "topic": "diagnosis",
                          "by": "tm-self-1", "episode": f"c1:moving:{run.id}"})
        self.assertEqual(self.results(), [("note", "ok")])

    def test_the_board_master_notes_any_card(self):
        self.card("c2")
        self.assertEqual(self.call("note", self.bm, card="c2", topic="flag", text="x").code, 0)
        self.assertEqual(self.journal("c2")[-1]["by"], "boardmaster")

    def test_the_seventh_note_of_a_paris_day_is_refused_the_next_day_allowed(self):
        self.card()
        for n in range(6):
            self.assertEqual(self.call("note", card="c1", topic="flag", text=f"n{n}").code, 0)
        self.assertIn("6 per card per day", self.refused("note", card="c1", topic="flag", text="n6").reason)
        self.now += timedelta(hours=12)        # 01:00 in Paris the next day
        self.assertEqual(self.call("note", card="c1", topic="flag", text="n7").code, 0)

    def test_a_note_outside_custody_or_under_no_improve_is_refused(self):
        self.card()
        self.card("c2")
        self.refused("note", card="c2", topic="flag", text="x")
        self.put("operating/NO_IMPROVE", "pause\n")
        self.refused("note", card="c1", topic="flag", text="x")

    def test_a_bad_topic_or_a_long_text_is_2(self):
        self.card()
        self.assertEqual(self.call("note", card="c1", topic="go", text="x").code, 2)
        self.assertEqual(self.call("note", card="c1", topic="flag", text="x" * 601).code, 2)
        self.assertEqual(self.ledger(), [])


class Memo(Verbs):
    MEMO = "memory/log/supervision/tm-self-1.md"

    def test_a_memo_replaces_the_instance_s_memo(self):
        self.put(self.MEMO, "old memo\n")
        self.assertEqual(self.call("memo", text="c1: rebase demandé, à revoir.").code, 0)
        self.assertEqual((self.home / self.MEMO).read_text(), "c1: rebase demandé, à revoir.\n")
        [line] = self.ledger()
        self.assertEqual((line["by"], line["run"], line["result"]), ("tm-self-1", "S-tm", "ok"))
        self.assertNotIn("card", line)

    def test_one_memo_per_wake(self):
        self.call("memo", text="first")
        self.refused("memo", text="second")
        self.assertEqual((self.home / self.MEMO).read_text(), "first\n")
        self.assertEqual(self.call("memo", self.caller("S-tm2", "tm-self-1"), text="next wake").code, 0)

    def wakes(self, **doc):
        self.put("runtime/supervision/wakes/tm-self-1.json", {"at": "2026-11-03T13:00:00+01:00", "reason": "r", "inbox": [], **doc})

    def test_a_resident_gets_one_memo_per_turn(self):
        self.wakes(run="S-tm", resident=True, turn=1)
        self.assertEqual(self.call("memo", text="turn one").code, 0)
        self.refused("memo", text="again in turn one")
        self.wakes(run="S-tm", resident=True, turn=2)
        self.assertEqual(self.call("memo", text="turn two").code, 0)
        self.refused("memo", text="again in turn two")
        self.assertEqual((self.home / self.MEMO).read_text(), "turn two\n")
        self.assertEqual([l["run"] for l in self.ledger() if l["result"] == "ok"], ["S-tm#1", "S-tm#2"])

    def test_a_wakes_file_of_another_run_or_a_one_shot_keeps_the_plain_session_id(self):
        self.wakes(run="S-other", resident=True, turn=1)
        self.call("memo", text="a")
        self.wakes(run="S-tm", turn=3)
        self.refused("memo", text="b")        # same wake, no turn counted
        self.assertEqual([l["run"] for l in self.ledger() if l["result"] == "ok"], ["S-tm"])

    def test_a_memo_of_2001_characters_is_2(self):
        self.assertEqual(self.call("memo", text="x" * 2001).code, 2)
        self.assertEqual(self.call("memo", text="x" * 2000).code, 0)

    def test_the_board_master_writes_its_own(self):
        self.call("memo", self.bm, text="board ok")
        self.assertEqual((self.home / "memory/log/supervision/boardmaster.md").read_text(), "board ok\n")


class Escalate(Verbs):
    def inbox(self):
        d = self.home / "runtime/supervision/inbox/boardmaster"
        return sorted(d.glob("*.md")) if d.is_dir() else []

    def test_an_escalation_is_a_message_for_the_board_master(self):
        self.assertEqual(self.call("escalate", text="c1 tourne depuis 3 h sans avancer.").code, 0)
        [msg] = self.inbox()
        self.assertIn("from: tm-self-1", msg.read_text())
        self.assertIn("c1 tourne depuis 3 h sans avancer.", msg.read_text())

    def test_the_output_says_whether_the_board_master_reads_it(self):
        """Review 1, Y7: SUP_BM off (the default) or dry, nobody reads it; the task-master's escalated note is the signal."""
        out = self.call("escalate", text="c1 bloquée").out
        self.assertIn("the Board Master is off (SUP_BM=off)", out)
        self.assertIn("--topic escalated", out)
        conf = self.home / "guildery.conf"
        conf.write_text(conf.read_text() + 'SUP_BM="on"\n')
        self.now += timedelta(minutes=1)
        out = self.call("escalate", text="c1 bloquée encore").out
        self.assertTrue(out.startswith("escalated to the Board Master ("), out)
        self.assertNotIn("is off", out)

    def test_the_fourth_of_a_day_is_refused(self):
        for n in range(3):
            self.now += timedelta(minutes=1)
            self.assertEqual(self.call("escalate", self.caller(f"S{n}", "tm-self-1"), text=f"e{n}").code, 0)
        self.assertIn("3 per day", self.refused("escalate", text="e3").reason)
        self.assertEqual(len(self.inbox()), 3)
        self.assertEqual(self.call("escalate", self.caller("S-tm2", "tm-self-2"), text="other instance").code, 0)

    def test_the_board_master_does_not_escalate(self):
        self.refused("escalate", self.bm, text="x")


class Nudge(Verbs):
    def resumes(self):
        """The resumes of card-c1 started (records with resumed_from)."""
        return [s for s in self.svc.list(settle=False) if s.resumed_from]

    def told(self, run):
        """The tell files of `run`'s session, delivered or waiting."""
        d = self.home / "runtime/tell" / (self.record(run.id).get("session") or run.id)
        return [p.read_text() for p in sorted(d.rglob("*.md"))] if d.is_dir() else []

    def ask(self, cid="c1"):
        self.line(cid, "ask", id="q1", text="Lequel ?", options=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                  recommendation={"option": "a", "why": "w"}, validate=False)

    def test_a_nudge_resumes_a_run_that_ended_once_from_taskmaster(self):
        run = self.card()
        self.end(run, cost=0.1)
        done = self.call("nudge", card="c1", text="Reprends : le rebase est à faire.")
        self.assertEqual(done.code, 0, done)
        self.assertEqual(len(self.resumes()), 1)
        [msg] = self.told(run)
        self.assertIn("from: taskmaster", msg)
        self.assertIn("Reprends : le rebase est à faire.", msg)
        self.assertEqual(self.ledger()[-1]["run"], run.id)

    def test_a_nudge_to_a_running_run_waits_for_its_end(self):
        run = self.card()
        self.assertEqual(self.call("nudge", card="c1", text="x").code, 0)
        self.assertEqual(self.resumes(), [])
        [msg] = self.told(run)
        self.assertIn("from: taskmaster", msg)

    def test_one_nudge_per_episode_a_new_run_opens_another(self):
        run = self.card()                               # running: the nudge waits, the episode stays
        self.assertEqual(self.call("nudge", card="c1", text="first").code, 0)
        self.assertIn("1 per episode", self.refused("nudge", card="c1", text="second").reason)
        self.end(run, cost=0.1)                         # its end delivers the first: a resume, a new run, a new episode
        self.assertEqual(len(self.resumes()), 1)
        self.assertEqual(self.call("nudge", card="c1", text="third").code, 0)

    def test_a_card_awaiting_the_director_takes_no_nudge(self):
        run = self.card()
        self.end(run, cost=0.1)
        self.ask()
        self.assertIn("awaiting-director", self.refused("nudge", card="c1", text="x").reason)
        self.refused("rebase", card="c1")
        self.assertEqual(self.resumes(), [])

    def test_a_director_overdue_card_takes_a_flag_note_only(self):
        run = self.card()
        self.end(run, cost=0.1)
        self.ask()
        self.now += timedelta(minutes=41)
        self.put("runtime/presence.json", {"span_start": (self.now - timedelta(minutes=20)).isoformat(),
                                           "last_active_at": (self.now - timedelta(minutes=1)).isoformat()})
        self.assertIn("director-overdue", self.refused("nudge", card="c1", text="x").reason)
        self.assertEqual(self.call("note", card="c1", topic="flag", text="Le Director doit choisir A ou B.").code, 0)

    def stuck(self, cid="c1", worktree=True):
        """c1's run ended and the orchestrator wrote `blocked`: a class with no run to wait for; its worktree exists."""
        run = self.card(cid)
        self.end(run, cost=0.1)
        self.line(cid, "blocked", why="rebase conflict")
        if worktree:
            self.put(f".worktrees/improve-{cid}/README", "x")
        return run

    def rebases(self):
        return [s for s in self.svc.list(settle=False) if s.role.startswith("card-rebase-")]

    def test_a_rebase_is_the_ticks_short_session_on_the_cards_worktree(self):
        run = self.stuck()
        self.put("runtime/land/improve-c1", "2 abc 1")
        done = self.call("rebase", card="c1")
        self.assertEqual(done.code, 0, done)
        [r] = self.rebases()
        self.assertEqual((r.role, r.cwd, r.running), ("card-rebase-c1", str(self.home / ".worktrees/improve-c1"), True))
        text = self.agent.launches[-1][0].prompt_file.read_text()
        from guildery.service import _tick_land
        self.assertEqual(text.rstrip(), _tick_land.REBASE)                 # the tick's own text, not a copy
        self.assertEqual((self.record(r.id)["budget_usd"], self.record(r.id)["scope"].get("dept")), (_tick_land.REBASE_USD, "ops"))
        self.assertEqual(self.resumes(), [])                   # the card's own session is not touched
        self.assertEqual(self.told(run), [])
        last = self.ledger()[-1]
        self.assertEqual((last["verb"], last["result"].split()[0], last["result"].split()[-1] == r.id), ("rebase", "ok", True))

    def test_a_rebase_waits_while_a_run_of_the_card_goes(self):
        self.card()
        self.line("c1", "blocked", why="x")                    # blocked, but its run still goes
        self.put(".worktrees/improve-c1/README", "x")
        self.assertIn("has a run going", self.refused("rebase", card="c1").reason)
        self.assertEqual(self.rebases(), [])

    def test_a_rebase_needs_a_worktree_and_runs_once_at_a_time(self):
        self.stuck(worktree=False)
        self.assertIn("no worktree", self.refused("rebase", card="c1").reason)
        self.put(".worktrees/improve-c1/README", "x")
        self.svc.open("card-rebase-c1", "by hand")
        self.assertIn("already running", self.refused("rebase", card="c1").reason)

    def test_a_second_rebase_in_the_same_episode_is_refused(self):
        self.stuck()
        self.assertEqual(self.call("rebase", card="c1").code, 0)
        self.refused("rebase", card="c1")
        self.assertEqual(len(self.rebases()), 1)

    def test_a_rebase_held_by_the_limits_is_refused_and_does_not_spend_the_cap(self):
        self.stuck()
        self.put("operating/PAUSE", "x\n")
        self.refused("rebase", card="c1")
        (self.home / "operating/PAUSE").unlink()
        self.assertEqual(self.call("rebase", card="c1").code, 0)

    def test_a_card_that_moves_takes_no_rebase_only_a_nudge(self):
        self.card()
        self.assertIn("moving", self.refused("rebase", card="c1").reason)

    def test_c9_a_nudge_to_a_closed_session_is_refused_not_queued(self):
        # docs/operating/session-module.md slice 1: the card landed, its session card-c1 is closed; the verb says so
        run = self.card()
        self.end(run, cost=0.1)
        self.put("memory/log/identities/closed/card-c1.json",
                 {"v": 1, "name": "card-c1", "role": "card-c1", "thread": "", "state": "closed", "created_at": "x", "created_by": "tick",
                  "charter": {}, "keys": [], "lineage": [], "closing": None,
                  "closed": {"at": "2026-11-03T12:00:00+01:00", "by": "tick", "reason": "delivered", "note": ""}})
        done = self.refused("nudge", card="c1", text="x")
        self.assertIn("session fermée (delivered", done.reason)
        self.assertEqual((self.resumes(), self.told(run)), ([], []))

    def test_the_board_master_does_not_nudge_and_custody_holds(self):
        self.card("c2")
        self.refused("nudge", self.bm, card="c2", text="x")
        self.refused("nudge", card="c2", text="x")
        self.refused("rebase", card="c2")


class Incident(Verbs):
    """`incident <card> -- text` (SUP-18): an incident.card v2 of cause tm-reported in the event log."""

    def logged(self):
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [e for e in map(json.loads, f.read_text().splitlines()) if e.get("kind", "").startswith("incident.")]
        return out

    def test_it_writes_one_v2_incident_of_the_task_master_with_the_text_as_detail(self):
        self.card()
        done = self.call("incident", card="c1", text="L'orchestrateur ne lit pas le message de bin/land (code 4).")
        self.assertEqual(done.code, 0, done)
        [e] = self.logged()
        self.assertEqual((e["kind"], e["v"], e["cause"], e["card"], e["board"], e["detected_by"], e["remedies"], e["outcome"]),
                         ("incident.card", 2, "tm-reported", "c1", "self", "tm-self-1", [], None))
        self.assertEqual((e["detail"], e["duration_s"], e["since"] == e["until"]), ("L'orchestrateur ne lit pas le message de bin/land (code 4).", 0, True))
        self.assertRegex(e["episode"], r"^c1:tm-reported:\d{8}T\d{6}$")
        self.assertIn(e["episode"], done.out)
        self.assertEqual(self.results(), [("incident", "ok")])

    def test_the_readers_of_the_log_see_it(self):
        from guildery.domain import incidents
        self.card()
        self.call("incident", card="c1", text="worktree cassé")
        [i] = [i for i in (incidents.normalize(e) for e in self.logged()) if i is not None]
        self.assertEqual((i.cause, i.card, i.detail, i.detected_by, i.duration_s, i.episode.startswith("c1:tm-reported:")),
                         ("tm-reported", "c1", "worktree cassé", "tm-self-1", 0, True))
        [seen] = self.sup().incidents(1)
        self.assertEqual(seen.episode, i.episode)

    def test_two_a_card_and_a_day_then_another_day(self):
        self.card()
        for k in range(2):
            self.now += timedelta(seconds=5)
            self.assertEqual(self.call("incident", card="c1", text=f"i{k}").code, 0)
        self.now += timedelta(seconds=5)
        self.assertIn("2 per card per day", self.refused("incident", card="c1", text="i2").reason)
        self.assertEqual(len(self.logged()), 2)
        self.now += timedelta(days=1)
        self.assertEqual(self.call("incident", card="c1", text="i3").code, 0)

    def test_any_live_class_is_allowed_a_card_of_another_instance_and_the_board_master_are_not(self):
        run = self.card()
        self.end(run, cost=0.1)
        self.line("c1", "blocked", why="x")                      # blocked
        self.assertEqual(self.call("incident", card="c1", text="a").code, 0)
        self.card("c2")
        self.refused("incident", card="c2", text="b")            # tm-self-2's
        self.refused("incident", self.bm, card="c1", text="c")   # the Board Master has no such verb
        self.assertEqual(len(self.logged()), 1)

    def test_it_takes_a_text_of_500_characters_at_most(self):
        self.card()
        self.assertEqual(self.call("incident", card="c1", text="x" * 501).code, 2)
        self.assertEqual(self.call("incident", card="c1").code, 2)
        self.assertEqual(self.call("incident", card="c1", text="x" * 500).code, 0)

    def test_no_improve_refuses_and_writes_nothing(self):
        self.card()
        self.put("operating/NO_IMPROVE", "pause\n")
        self.refused("incident", card="c1", text="x")
        self.assertEqual(self.logged(), [])


class Retry(Verbs):
    RETRY = "runtime/cards/c1.retry"

    def spent(self, cid="c1"):
        """card-<id>'s last run failed and the tick's tries are spent: class restarts-spent."""
        run = self.card(cid)
        self.end(run, rc=1, error=True)
        self.put(f"runtime/cards/{cid}.engine.json", {"told": 0, "respawns": 2, "capped_said": True})
        return run

    def test_a_retry_names_the_run_and_its_author(self):
        run = self.spent()
        self.assertEqual(self.call("retry", card="c1").code, 0)
        self.assertEqual(json.loads((self.home / self.RETRY).read_text()),
                         {"at": "2026-11-03T13:00:00+01:00", "by": "tm-self-1", "run": run.id})

    def test_a_retry_is_written_under_the_card_s_lock(self):
        self.spent()
        locked, release = threading.Event(), threading.Event()

        def hold():
            with self.store.lock(self.home / "runtime/cards/c1.lock"):
                locked.set()
                release.wait(10)
        holder = threading.Thread(target=hold)
        holder.start()
        self.addCleanup(holder.join, 10)
        self.addCleanup(release.set)
        self.assertTrue(locked.wait(5))
        retry = threading.Thread(target=lambda: self.call("retry", card="c1"))
        retry.start()
        retry.join(0.5)
        self.assertFalse((self.home / self.RETRY).exists())          # waits while the card's lock is held
        release.set()
        retry.join(10)
        self.assertTrue((self.home / self.RETRY).exists())

    def test_once_per_episode(self):
        self.spent()
        self.call("retry", card="c1")
        (self.home / self.RETRY).unlink()             # the tick took it, but the run did not start yet
        self.assertIn("1 per episode", self.refused("retry", card="c1").reason)

    def test_a_moving_card_takes_no_retry(self):
        self.card()
        self.assertIn("moving", self.refused("retry", card="c1").reason)

    def test_the_board_master_may_a_task_master_only_in_its_custody(self):
        self.spent("c2")
        self.refused("retry", card="c2")
        self.assertEqual(self.call("retry", self.bm, card="c2").code, 0)
        self.assertEqual(json.loads((self.home / "runtime/cards/c2.retry").read_text())["by"], "boardmaster")


class Reland(Verbs):
    MARK = "runtime/land/improve-c1"

    def stuck(self, mark="4 " + "a" * 40 + " 0\n"):
        """c1 is ready and its landing was refused with exit 4 (the home's changes conflict): class land-stuck."""
        self.card("c1", run=False)
        self.line("c1", "ready")
        self.put(self.MARK, mark)

    def test_a_reland_clears_the_marker_and_opens_no_session(self):
        self.stuck()
        before = len(self.svc.list(settle=False))
        done = self.call("reland", card="c1")
        self.assertEqual(done.code, 0, done)
        self.assertFalse((self.home / self.MARK).exists())
        self.assertEqual(len(self.svc.list(settle=False)), before)
        self.assertEqual(self.ledger()[-1]["result"], "ok was 4")

    def test_a_moving_card_takes_no_reland(self):
        self.card()
        self.put(self.MARK, "4 " + "a" * 40 + " 0\n")
        self.refused("reland", card="c1")
        self.assertTrue((self.home / self.MARK).exists())

    def test_a_marker_that_is_not_a_4_stays(self):
        self.stuck("3 " + "a" * 40 + " 2\n")
        os.utime(self.home / self.MARK, (NOW.timestamp() - 7200,) * 2)
        self.assertIn("exit 4", self.refused("reland", card="c1").reason)

    def test_the_board_master_may_not_even_with_acts_on(self):
        self.stuck()
        self.assertIn("task-master", self.refused("reland", self.bm, card="c1").reason)

    def test_no_improve_holds_it(self):
        self.stuck()
        self.put("operating/NO_IMPROVE", "pause\n")
        self.assertIn("NO_IMPROVE", self.refused("reland", card="c1").reason)
        self.assertTrue((self.home / self.MARK).exists())


class Stop(Verbs):
    """stop <card> --run <id>: under runtime/cards/<id>.lock, the run must still be card-<id>'s last and running; then
    Sessions.stop and a .retry naming it (the tick resumes a stopped run once when the retry names it: test_tick_cards)."""

    def silent(self, cid="c1"):
        run = self.svc.open(f"card-{cid}", "run the card")
        self.now += timedelta(minutes=25)
        return run

    def test_a_silent_run_is_stopped_and_a_retry_names_it(self):
        self.card(run=False)
        run = self.silent()
        done = self.call("stop", card="c1", run=run.id)
        self.assertEqual(done.code, 0, done)
        self.assertEqual(self.record(run.id)["status"], "stopped")
        self.assertEqual([r.id for r in self.agent.stopped], [run.id])
        self.assertEqual(json.loads((self.home / "runtime/cards/c1.retry").read_text()),
                         {"at": self.now.isoformat(timespec="seconds"), "by": "tm-self-1", "run": run.id})
        self.assertEqual(self.ledger()[-1]["run"], run.id)

    def test_a_moving_run_is_not_stopped(self):
        run = self.card()
        self.assertIn("run-silent", self.refused("stop", card="c1", run=run.id).reason)
        self.assertEqual(self.agent.stopped, [])

    def test_an_older_run_is_not_stopped_while_a_newer_one_exists(self):
        self.card(run=False)
        old = self.svc.open("card-c1", "first")
        self.end(old, cost=0.1)
        self.now += timedelta(minutes=1)
        self.silent()
        done = self.refused("stop", card="c1", run=old.id)
        self.assertIn("no longer the last", done.reason)
        self.assertEqual(self.agent.stopped, [])
        self.assertFalse((self.home / "runtime/cards/c1.retry").exists())

    def test_a_run_the_tick_starts_after_the_scan_is_never_stopped(self):
        self.card(run=False)
        run = self.silent()
        started = []

        def tick_starts_one(c):        # called between the scan and the card's lock: the tick starts a newer run there
            self.now += timedelta(seconds=1)
            started.append(self.svc.open("card-c1", "a resume of the tick"))
            return f"{c.card}:{c.cls}:{c.key}"

        done = self.verbs(episode=tick_starts_one).call(Call("stop", card="c1", run=run.id))
        self.assertEqual(done.code, 3)
        self.assertIn(f"no longer the last run of card-c1 ({started[0].id} is)", done.reason)
        self.assertEqual(self.agent.stopped, [])
        self.assertFalse((self.home / "runtime/cards/c1.retry").exists())

    def test_a_run_that_ended_meanwhile_is_not_stopped(self):
        self.card(run=False)
        run = self.silent()
        self.agent.finish(run.id, cost=0.1)          # ended, its record not settled yet: the scan still says running
        done = self.call("stop", card="c1", run=run.id)   # the stop's own read settles it (a write of Sessions, not of the verb)
        self.assertEqual(done.code, 3)
        self.assertIn("not running", done.reason)
        self.assertFalse((self.home / "runtime/cards/c1.retry").exists())
        self.assertEqual(self.agent.stopped, [])

    def test_twice_per_card_per_day_once_per_episode(self):
        self.card(run=False)
        first = self.silent()
        self.assertEqual(self.call("stop", card="c1", run=first.id).code, 0)
        second = self.silent()
        self.assertEqual(self.call("stop", card="c1", run=second.id).code, 0)
        third = self.silent()
        self.assertIn("2 per card per day", self.refused("stop", card="c1", run=third.id).reason)
        self.assertEqual(self.record(third.id)["status"], "running")

    def test_the_board_master_does_not_stop(self):
        self.card(run=False)
        run = self.silent()
        self.refused("stop", self.bm, card="c1", run=run.id)


class Grant(Verbs):
    GRANT = "runtime/cards/c1.grant.json"

    def budget(self, cid="c1"):
        """card-<id>'s run ended and the tick said the budget: class budget."""
        run = self.card(cid)
        self.end(run, cost=20.5)
        self.put(f"runtime/cards/{cid}.engine.json", {"told": 0, "respawns": 0, "budget_said": True})
        return run

    def test_a_grant_appends_one_run_budget_with_its_why(self):
        self.budget()
        self.assertEqual(self.call("grant", card="c1", text="il reste la preuve à déposer").code, 0)
        self.assertEqual(json.loads((self.home / self.GRANT).read_text()),
                         {"grants": [{"usd": 20, "by": "tm-self-1", "at": "2026-11-03T13:00:00+01:00", "why": "il reste la preuve à déposer"}]})

    def test_a_grant_keeps_the_ones_before_it(self):
        self.budget()
        self.put(self.GRANT, {"grants": [{"usd": 20, "by": "director", "at": "2026-11-02T10:00:00+01:00", "why": "d"}]})
        self.call("grant", card="c1", text="w")
        self.assertEqual([g["by"] for g in json.loads((self.home / self.GRANT).read_text())["grants"]], ["director", "tm-self-1"])

    def test_one_grant_per_card_for_its_lifetime(self):
        self.budget()
        self.call("grant", card="c1", text="w")
        self.now += timedelta(days=3)
        self.assertIn("1 per card", self.refused("grant", card="c1", text="again").reason)

    def test_a_grant_needs_its_why_and_a_card_over_budget(self):
        self.budget()
        self.assertEqual(self.call("grant", card="c1").code, 2)
        self.card("c3")
        self.registry("tm-self-1", "c1", "c3")
        self.assertIn("moving", self.refused("grant", card="c3", text="w").reason)

    def test_the_board_master_does_not_grant(self):
        self.budget()
        self.refused("grant", self.bm, card="c1", text="w")


class BoardMaster(Verbs):
    BOARD = "runtime/supervision/board.json"

    def test_a_reassign_moves_the_card_to_a_new_instance(self):
        self.card()
        done = self.call("reassign", self.bm, card="c1", to="new")
        self.assertEqual(done.code, 0, done)
        self.assertEqual(Custody(self.home, self.store).holder("c1"), "tm-self-3")
        self.assertIn("tm-self-3", done.out)

    def test_a_refused_move_is_3_and_moves_nothing(self):
        self.card()
        self.assertIn("no such instance", self.refused("reassign", self.bm, card="c1", to="tm-self-9").reason)
        self.assertEqual(Custody(self.home, self.store).holder("c1"), "tm-self-1")

    def test_three_reassigns_a_day(self):
        self.card()
        for _ in range(3):
            self.assertEqual(self.call("reassign", self.bm, card="c1", to="new").code, 0)
        self.assertIn("3 per day", self.refused("reassign", self.bm, card="c1", to="new").reason)

    def test_a_bad_destination_is_2(self):
        self.card()
        self.assertEqual(self.call("reassign", self.bm, card="c1", to="../x").code, 2)

    def test_a_report_is_the_board_s_and_one_per_wake(self):
        self.put(self.BOARD, {"last_digest": "abc"})
        self.assertEqual(self.call("report", self.bm, text="3 cartes, une bloquée.").code, 0)
        self.assertEqual(json.loads((self.home / self.BOARD).read_text()),
                         {"last_digest": "abc", "report": "3 cartes, une bloquée.", "report_at": "2026-11-03T13:00:00+01:00"})
        self.refused("report", self.bm, text="again")
        self.assertEqual(self.call("report", self.bm, text="x" * 1501).code, 2)

    def test_tell_director_is_a_line_of_the_board_master_s_outbox_three_a_day(self):
        for n in range(3):
            self.assertEqual(self.call("tell-director", self.bm, text=f"t{n}").code, 0)
        self.refused("tell-director", self.bm, text="t3")
        rows = [json.loads(l) for l in (self.home / "runtime/supervision/outbox/boardmaster.jsonl").read_text().splitlines()]
        self.assertEqual([r["text"] for r in rows], ["t0", "t1", "t2"])

    def test_a_task_master_replies_only_to_a_newer_message_of_the_director(self):
        sup = self.sup()
        self.refused("reply", text="nobody asked")
        sup.post("tm-self-1", "ton avis sur c1 ?", sender="director")
        self.now += timedelta(minutes=1)
        self.assertEqual(self.call("reply", text="c1 avance").code, 0)
        self.refused("reply", text="and again")
        self.now += timedelta(minutes=1)
        sup.post("tm-self-1", "et c2 ?", sender="director")
        self.now += timedelta(minutes=1)
        self.assertEqual(self.call("reply", text="c2 attend").code, 0)
        rows = [json.loads(l) for l in (self.home / "runtime/supervision/outbox/tm-self-1.jsonl").read_text().splitlines()]
        self.assertEqual([r["text"] for r in rows], ["c1 avance", "c2 attend"])
        self.assertEqual(self.call("reply", text="x" * 1501).code, 2)
        self.refused("reply", self.bm, text="the Board Master has tell-director")

    def test_a_task_master_tells_the_director_three_a_day_in_its_own_outbox(self):
        self.card()
        for n in range(3):
            done = self.call("tell-director", text=f"s{n}")
            self.assertEqual(done.code, 0, done)
        self.assertIn("outbox/tm-self-1.jsonl", done.out)
        self.assertIn("3 per day", self.refused("tell-director", text="s3").reason)
        rows = [json.loads(l) for l in (self.home / "runtime/supervision/outbox/tm-self-1.jsonl").read_text().splitlines()]
        self.assertEqual(([r["role"] for r in rows], [r["text"] for r in rows]), (["tm-self-1"] * 3, ["s0", "s1", "s2"]))
        self.assertEqual(self.call("tell-director", self.bm, text="b0").code, 0)          # the Board Master's three are its own

    def test_a_task_master_has_none_of_them(self):
        self.card()
        self.refused("reassign", card="c1", to="new")
        self.refused("report", text="x")


class AsideResident(Verbs):
    """The aside's cap sees a running resident at its cost so far, as the wakes' gate does."""

    def build(self, conf: str = runtime.SUP_CONF + 'SUP_RESIDENT="on"\n', policy=None):
        super().build(conf, policy)

    def test_an_aside_is_paid_from_what_the_resident_has_cost_not_from_its_budget(self):
        self.card()
        run = self.sup().wake("tm-self-2", "r", "- c2").run   # S-tm (a running tm-self-1, 1 $) and this resident
        self.agent.progress(run, cost_est=3.0)
        self.assertEqual(self.call("aside", card="c1", text="q").code, 0)   # 1 + 3 + 0.5 <= 5
        self.agent.progress(run, cost_est=4.8)
        self.assertIn("aside: tm-self spent", self.refused("aside", card="c1", text="q").reason)


class Aside(Verbs):
    """aside <card> -- "question": a side question on the card, answered by a no-tools turn (SideAsk) that never reaches the
    run; the answer goes to the caller and to memory/log/supervision/asides.jsonl, never through Sessions.tell or the journal."""
    ASIDES = "memory/log/supervision/asides.jsonl"

    def asides(self):
        p = self.home / self.ASIDES
        return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []

    def test_the_real_file_sets_the_aside_settings(self):
        s = Conf.load(ROOT, {})
        self.assertEqual((s.number("SUP_ASIDE_USD"), s.get("SUP_ASIDE_FORK"), s.number("SUP_ASIDE_TIMEOUT_S")), (0.5, "off", 100))

    def test_an_aside_answers_the_caller_on_a_digest_of_the_card(self):
        run = self.card()
        self.agent.say(run.id, "Je relance bin/test, le port 8910 était pris.", kind="say")
        self.asker = FakeAsk(Answer(0, "Il relance bin/test : un port pris.", 0.031))
        done = self.call("aside", card="c1", text="Pourquoi relance-t-il bin/test ?")
        self.assertEqual(done, type(done)(0, "Il relance bin/test : un port pris.\n"))
        [ask] = self.asker.asks
        self.assertEqual((ask.model, ask.budget_usd, ask.resume), ("claude-haiku-4-5", 0.5, ""))
        self.assertTrue(99 < ask.timeout_s <= 100, ask.timeout_s)
        self.assertIn("Je relance bin/test, le port 8910 était pris.", ask.question)
        self.assertIn("Pourquoi relance-t-il bin/test ?", ask.question)
        self.assertIn("NO tools", ask.question)

    def test_the_question_and_answer_are_one_line_of_asides_jsonl_and_the_ledger_says_its_cost(self):
        run = self.card()
        self.asker = FakeAsk(Answer(0, "Parce que.", 0.031))
        self.call("aside", card="c1", text="Pourquoi ?")
        self.assertEqual(self.asides(), [{"at": "2026-11-03T13:00:00+01:00", "by": "tm-self-1", "card": "c1", "run": run.id,
                                          "q": "Pourquoi ?", "a": "Parce que.", "tier": "digest", "cost_usd": 0.031}])
        pending, line = self.ledger()
        self.assertEqual((pending["result"], pending["cost_usd"], pending["run"]), ("pending", 0.5, run.id))
        self.assertEqual((line["verb"], line["result"], line["cost_usd"], line["run"]), ("aside", "ok digest", 0.031, run.id))

    def test_an_aside_never_touches_the_gesture_channel(self):
        run = self.card()
        journal = (self.home / "memory/log/cards/c1.jsonl").read_bytes()
        launches = list(self.agent.launches)
        self.assertEqual(self.call("aside", card="c1", text="q").code, 0)
        self.assertEqual((self.home / "memory/log/cards/c1.jsonl").read_bytes(), journal)
        self.assertEqual(self.agent.launches, launches)
        tell = self.home / "runtime/tell"
        self.assertEqual([p for p in tell.rglob("*") if p.is_file()] if tell.exists() else [], [])
        self.assertEqual(self.record(run.id)["status"], "running")

    def test_a_digest_aside_runs_in_a_fresh_private_folder_removed_after(self):
        self.card()
        seen = []

        class Probe(FakeAsk):
            def ask(self, a):
                p = Path(a.cwd)
                seen.append((a.cwd, p.is_dir() and (p.stat().st_mode & 0o777), sorted(p.iterdir()) if p.is_dir() else None))
                return super().ask(a)
        self.asker = Probe()
        self.assertEqual(self.call("aside", card="c1", text="q").code, 0)
        self.assertEqual(self.call("aside", card="c1", text="q").code, 0)
        (cwd1, mode, files), (cwd2, _, _) = seen
        self.assertNotEqual(cwd1, tempfile.gettempdir())
        self.assertNotEqual(cwd1, cwd2)
        self.assertEqual((mode, files), (0o700, []))
        self.assertFalse(Path(cwd1).exists())

    def test_another_verb_is_not_held_while_an_aside_waits_on_its_turn(self):
        self.card()
        entered, release = threading.Event(), threading.Event()

        class Slow(FakeAsk):
            def ask(self, a):
                entered.set()
                release.wait(10)
                return super().ask(a)
        self.asker = Slow()
        aside = threading.Thread(target=lambda: self.call("aside", card="c1", text="q"))
        aside.start()
        self.addCleanup(aside.join, 10)
        self.addCleanup(release.set)
        self.assertTrue(entered.wait(5))
        self.assertEqual(self.ledger()[-1]["result"], "pending")             # reserved before the turn, the lock released
        memo = threading.Thread(target=lambda: self.call("memo", text="calme"))
        memo.start()
        memo.join(5)
        self.assertFalse(memo.is_alive(), "memo held by the aside's turn")
        release.set()
        aside.join(10)
        self.assertEqual([r for _, r in self.results()], ["pending", "ok", "ok"])

    def test_a_killed_aside_leaves_its_pending_line_counted_by_both_caps(self):
        self.card()

        class Killed(BaseException):
            pass

        class Kill(FakeAsk):
            def ask(self, a):
                raise Killed()
        self.put("runtime/sessions/S-old.json", {"id": "S-old", "role": "tm-self-2", "agent": "claude", "status": "done",
                                                 "session": "S-old", "started_at": "2026-11-03T09:00:00+01:00", "scope": {},
                                                 "cwd": "/x", "cost_usd": 3.6})
        self.asker = Kill()
        for _ in range(2):
            with self.assertRaises(Killed):
                self.call("aside", card="c1", text="q")
        self.assertEqual([(l["result"], l["cost_usd"]) for l in self.ledger()], [("pending", 0.5), ("pending", 0.5)])
        self.asker = FakeAsk()
        done = self.refused("aside", card="c1", text="q")                     # 3.6 + 2 x 0.5 + 0.5 > 5
        self.assertIn("4.6/5", done.reason)
        self.put("runtime/sessions/S-old.json", {"id": "S-old", "role": "tm-self-2", "agent": "claude", "status": "done",
                                                 "session": "S-old", "started_at": "2026-11-02T09:00:00+01:00", "scope": {},
                                                 "cwd": "/x", "cost_usd": 3.6})
        self.assertEqual(self.call("aside", card="c1", text="q").code, 0)     # the third of the day
        self.assertIn("3 per card per day", self.refused("aside", card="c1", text="q").reason)

    def test_an_aside_and_a_wake_at_once_never_both_pass_the_day_s_cap(self):
        # review 2 P4: 3.6 spent of 5; a wake (1 $) between its gate and its record, then an aside (0.5 $): 5.1 > 5, refused
        self.card()
        self.put("runtime/sessions/S-old.json", {"id": "S-old", "role": "tm-self-2", "agent": "claude", "status": "done",
                                                 "session": "S-old", "started_at": "2026-11-03T09:00:00+01:00", "scope": {},
                                                 "cwd": "/x", "cost_usd": 3.6})
        in_open, release, asked = threading.Event(), threading.Event(), threading.Event()
        real_open, real_lock = self.svc.open, self.store.lock

        def held_open(*a, **kw):
            in_open.set()
            release.wait(10)
            return real_open(*a, **kw)

        def watched_lock(path, *a, **kw):
            if str(path).endswith("wake.lock") and threading.current_thread() is aside:
                asked.set()                  # the aside waits on the wake's gate
            return real_lock(path, *a, **kw)
        self.svc.open = held_open
        self.store.lock = watched_lock
        out = {}
        wake = threading.Thread(target=lambda: out.update(wake=self.sup().wake("tm-self-1", "changed", "brief")))
        aside = threading.Thread(target=lambda: (out.update(aside=self.call("aside", card="c1", text="q")), asked.set()))
        self.addCleanup(release.set)
        wake.start()
        self.assertTrue(in_open.wait(5))
        aside.start()
        self.assertTrue(asked.wait(5))
        release.set()
        wake.join(10)
        aside.join(10)
        self.assertEqual(out["wake"].status, "opened")
        self.assertEqual(out["aside"].code, 3, out["aside"])
        self.assertIn("4.6/5", out["aside"].reason)

    def test_the_final_line_replaces_the_reservation_in_the_day_s_spend(self):
        self.card()
        self.asker = FakeAsk(Answer(0, "a", 0.02))
        self.call("aside", card="c1", text="q")
        pending, ok = self.ledger()
        self.assertEqual((pending["result"], pending["cost_usd"], ok["result"], ok["cost_usd"]), ("pending", 0.5, "ok digest", 0.02))
        self.assertEqual(pending["hold"], ok["hold"])
        self.put("runtime/sessions/S-old.json", {"id": "S-old", "role": "tm-self-2", "agent": "claude", "status": "done",
                                                 "session": "S-old", "started_at": "2026-11-03T09:00:00+01:00", "scope": {},
                                                 "cwd": "/x", "cost_usd": 4.4})
        self.assertEqual(self.call("aside", card="c1", text="q").code, 0)     # 4.4 + 0.02 + 0.5 <= 5: the 0.5 reserved is gone

    def test_an_unknown_nan_or_zero_cost_keeps_the_reservation_in_the_ledger(self):
        # review 2 P3: an answer whose cost is not a finite number > 0 never makes the aside free nor the day's spend nan
        self.card()
        for cost in (float("nan"), None, 0.0, -0.3, float("inf")):
            with self.subTest(cost=cost):
                (self.home / LEDGER).unlink(missing_ok=True)
                self.asker = FakeAsk(Answer(0, "a", cost))
                self.assertEqual(self.call("aside", card="c1", text="q").code, 0)
                pending, ok = self.ledger()
                self.assertEqual((ok["result"], ok["cost_usd"]), ("ok digest", 0.5))
        self.asker = FakeAsk(Answer(1, "", float("nan")))
        (self.home / LEDGER).unlink()
        self.assertEqual(self.call("aside", card="c1", text="q").code, 1)
        self.assertEqual(self.ledger()[-1]["cost_usd"], 0.5)

    def test_fork_and_fallback_share_one_time_budget_under_a_bash_tool_s_120_s(self):
        self.forking()
        clock = types.SimpleNamespace(t=1000.0)
        clock.monotonic = lambda: clock.t

        class Timed(FakeAsk):
            def ask(self, a):
                clock.t += 0.3   # the fork's turn takes 0.3 s of the shared budget
                return super().ask(a)
        self.asker = Timed(Answer(1, "No conversation found", None), Answer(0, "ok", 0.02))
        with mock.patch.object(supervise_verbs, "time", clock):
            self.assertEqual(self.call("aside", card="c1", text="q").code, 0)
        fork, digest = self.asker.asks
        self.assertEqual(fork.timeout_s, 100)
        self.assertAlmostEqual(digest.timeout_s, 99.7)

    def test_the_board_master_asks_too(self):
        self.card("c2")
        self.assertEqual(self.call("aside", self.bm, card="c2", text="q").code, 0)
        self.assertEqual(self.asides()[0]["by"], "boardmaster")

    def test_a_failed_turn_is_1_its_cost_in_the_ledger_nothing_in_asides(self):
        self.card()
        self.asker = FakeAsk(Answer(1, "", 0.07, capped=True), Answer(124))
        done = self.call("aside", card="c1", text="q")
        self.assertEqual(done.code, 1)
        self.assertEqual(self.call("aside", card="c1", text="q").code, 1)
        self.assertEqual([(l["result"].split(":")[0], l["cost_usd"]) for l in self.ledger()],
                         [("pending", 0.5), ("failed", 0.07), ("pending", 0.5), ("failed", 0.5)])
        self.assertEqual(self.asides(), [])

    def test_refusals_hold_as_for_every_verb(self):
        self.card()
        self.card("c2")
        self.assertIn("custody", self.refused("aside", card="c2", text="q").reason)
        self.refused("aside", self.caller("S-dis", "dispatch-self"), card="c1", text="q")
        self.refused("aside", card="nope", text="q")
        self.put("operating/NO_IMPROVE", "pause\n")
        self.assertIn("NO_IMPROVE", self.refused("aside", card="c1", text="q").reason)
        self.assertEqual(self.asker.asks, [])

    def test_three_asides_per_card_per_day_the_board_master_s_counted(self):
        self.card()
        self.assertEqual(self.call("aside", self.bm, card="c1", text="q0").code, 0)
        for n in (1, 2):
            self.assertEqual(self.call("aside", card="c1", text=f"q{n}").code, 0)
        self.assertIn("3 per card per day", self.refused("aside", card="c1", text="q3").reason)
        self.assertEqual(self.call("aside", self.bm, card="c1", text="q4").code, 0)
        self.now += timedelta(hours=12)        # 01:00 in Paris the next day
        self.assertEqual(self.call("aside", card="c1", text="q5").code, 0)

    def test_an_aside_the_family_s_day_cannot_pay_is_refused(self):
        self.card()
        self.put("runtime/sessions/S-old.json", {"id": "S-old", "role": "tm-self-2", "agent": "claude", "status": "done",
                                                 "session": "S-old", "started_at": "2026-11-03T09:00:00+01:00", "scope": {},
                                                 "cwd": "/x", "cost_usd": 4.6})
        done = self.refused("aside", card="c1", text="q")          # 4.6 spent + 0.5 > 5 (SUP_TM_DAY_USD)
        self.assertIn("tm-self", done.reason)
        self.assertEqual(self.asker.asks, [])
        self.assertEqual(self.call("aside", self.bm, card="c1", text="q").code, 0)   # the Board Master's own cap

    def forking(self, flag="idle", status="done", **rec):
        """SUP_ASIDE_FORK=`flag` and MODEL_PRICES in the home's conf; card-c1's last run R-fork a Claude Code run whose session,
        transcript and folder are there, 40k tokens of context."""
        with open(self.home / "guildery.conf", "a") as f:
            f.write(f'SUP_ASIDE_FORK="{flag}"\nMODEL_PRICES=\'{{"claude-sonnet-5-5": {{"in": 3, "out": 15}}}}\'\n')
        self.card(run=False)
        wt = self.home / "wt"
        wt.mkdir()
        (wt / "t.jsonl").write_text("{}\n")
        self.put("runtime/sessions/R-fork.json", {"id": "R-fork", "role": "card-c1", "agent": "claude", "status": status,
                                                  "session": "sess-1", "transcript": str(wt / "t.jsonl"), "cwd": str(wt),
                                                  "model": "claude-sonnet-5-5", "context_tokens": 40000, "scope": {},
                                                  "started_at": "2026-11-03T12:00:00+01:00", **rec})
        return wt

    def test_with_the_fork_allowed_an_ended_run_s_session_is_forked(self):
        wt = self.forking()
        self.asker = FakeAsk(Answer(0, "J'attendais le rebase.", 0.14))
        self.assertEqual(self.call("aside", card="c1", text="Qu'attends-tu ?").out, "J'attendais le rebase.\n")
        [ask] = self.asker.asks
        self.assertEqual((ask.resume, ask.cwd, ask.model, ask.budget_usd), ("sess-1", str(wt), "claude-sonnet-5-5", 0.5))
        self.assertIn("NO tools", ask.question)
        self.assertTrue(ask.question.rstrip().endswith("Qu'attends-tu ?"))
        self.assertNotIn("## The card", ask.question)
        self.assertEqual((self.asides()[0]["tier"], self.asides()[0]["run"]), ("fork", "R-fork"))
        self.assertEqual((self.ledger()[-1]["result"], self.ledger()[-1]["cost_usd"]), ("ok fork", 0.14))

    def test_a_fork_that_fails_having_spent_nothing_falls_back_once_to_the_digest(self):
        self.forking()
        self.asker = FakeAsk(Answer(1, "No conversation found", None), Answer(0, "Sur le condensé.", 0.02))
        self.assertEqual(self.call("aside", card="c1", text="q").code, 0)
        self.assertEqual([a.resume for a in self.asker.asks], ["sess-1", ""])
        self.assertEqual(self.asides()[0]["tier"], "digest")

    def test_a_fork_that_fails_having_spent_is_a_failure(self):
        self.forking()
        self.asker = FakeAsk(Answer(1, "", 0.3, capped=True))
        self.assertEqual(self.call("aside", card="c1", text="q").code, 1)
        self.assertEqual(len(self.asker.asks), 1)
        self.assertEqual(self.ledger()[-1]["cost_usd"], 0.3)

    def test_a_running_run_is_forked_only_when_the_flag_is_live(self):
        self.forking("idle", status="running", pid=999999)
        self.call("aside", card="c1", text="q")
        self.assertEqual(self.asker.asks[-1].resume, "")
        with open(self.home / "guildery.conf", "a") as f:
            f.write('SUP_ASIDE_FORK="live"\n')
        self.call("aside", card="c1", text="q")
        self.assertEqual(self.asker.asks[-1].resume, "sess-1")

    def test_the_flag_off_keeps_the_digest(self):
        self.forking("off")
        self.call("aside", card="c1", text="q")
        self.assertEqual((self.asker.asks[-1].resume, self.asides()[-1]["tier"]), ("", "digest"))

    def test_an_aside_needs_its_question_at_most_1000_characters(self):
        self.card()
        self.assertEqual(self.call("aside", card="c1").code, 2)
        self.assertEqual(self.call("aside", card="c1", text="x" * 1001).code, 2)
        self.assertEqual(self.ledger(), [])


class BoardMasterActs(Verbs):
    """SUP_BM_ACTS (SUP-13): off holds every Board Master act but look, aside, memo and report; talk adds note, tell-director and
    message (to a task-master's inbox, 4 a day)."""
    acts = "off"

    def inbox(self, role):
        d = self.home / "runtime/supervision/inbox" / role
        return sorted(d.glob("*.md")) if d.is_dir() else []

    def test_under_off_a_note_is_3_and_one_ledger_line(self):
        self.card()
        done = self.refused("note", self.bm, card="c1", topic="diagnosis", text="Regarde.")
        self.assertIn("SUP_BM_ACTS=off", done.reason)
        self.assertEqual(self.call("look", self.bm, card="c1").code, 0)
        self.assertEqual(self.call("memo", self.bm, text="calme").code, 0)

    def test_a_task_master_is_never_held_by_it(self):
        self.card()
        self.assertEqual(self.call("note", card="c1", topic="diagnosis", text="Regarde.").code, 0)

    def test_under_talk_a_message_is_a_file_of_the_task_master_s_inbox_from_the_board_master(self):
        self.acts = "talk"
        self.build()
        done = self.call("message", self.bm, to="tm-self-1", text="Regarde c1 avant de l'escalader.")
        self.assertEqual(done.code, 0, done)
        [f] = self.inbox("tm-self-1")
        self.assertIn("from: boardmaster", f.read_text())
        self.assertIn("Regarde c1 avant de l'escalader.", f.read_text())
        self.assertEqual(self.results()[-1], ("message", "ok"))
        self.card()
        self.assertIn("SUP_BM_ACTS=talk", self.refused("retry", self.bm, card="c1").reason)

    def test_a_message_to_new_is_2_to_an_unknown_task_master_3_and_a_task_master_has_none(self):
        self.acts = "talk"
        self.build()
        self.assertEqual(self.call("message", self.bm, to="new", text="x").code, 2)
        self.assertIn("tm-self-9", self.refused("message", self.bm, to="tm-self-9", text="x").reason)
        self.assertIn("Board Master", self.refused("message", to="tm-self-2", text="x").reason)
        self.assertEqual(self.inbox("tm-self-2"), [])

    def test_the_fifth_message_of_a_day_is_refused(self):
        self.acts = "talk"
        self.build()
        for n in range(4):
            self.assertEqual(self.call("message", self.bm, to="tm-self-1", text=f"m{n}").code, 0)
        self.assertIn("4 per day", self.refused("message", self.bm, to="tm-self-1", text="m4").reason)


class ProductBoard(Verbs):
    """An Inklyne card (journal context "inklyne") is held by tm-inklyne-1: a product card, its Board Master is boardmaster-inklyne."""
    acts = "talk"

    def setUp(self):
        super().setUp()
        self.put("runtime/supervision/tm/tm-inklyne-1.json",
                 {"id": "tm-inklyne-1", "board": "inklyne", "created_at": "2026-11-01T09:00:00+01:00",
                  "slots": [{"card": "i1", "assigned_at": "2026-11-01T09:00:00+01:00"}], "failures": 0})
        self.ink = self.caller("S-ink", "tm-inklyne-1")
        self.line("i1", "armed", "engine", mode="orchestrated", idea="x", context="inklyne")
        self.line("i1", "answer", "director", verdict="go")
        self.run = self.svc.open("card-i1", "run the card")

    def test_its_task_master_looks_at_it(self):
        self.assertEqual(self.call("look", self.ink, card="i1").code, 0)

    def test_rebase_and_reland_are_refused_on_it(self):
        self.put("runtime/land/improve-i1", "4 " + "a" * 40 + " 0\n")
        told = self.home / "runtime/tell"
        for verb in ("rebase", "reland"):
            self.assertIn("product card", self.refused(verb, self.ink, card="i1").reason)
        self.assertFalse(told.exists())
        self.assertTrue((self.home / "runtime/land/improve-i1").exists())

    def test_its_task_master_escalates_to_the_inklyne_board_master_not_the_self_one(self):
        self.assertEqual(self.call("escalate", self.ink, text="i1 bloquée").code, 0)
        self.assertEqual(len(list((self.home / "runtime/supervision/inbox/boardmaster-inklyne").glob("*.md"))), 1)
        self.assertFalse((self.home / "runtime/supervision/inbox/boardmaster").exists())

    def test_a_task_master_of_a_board_without_a_board_master_cannot_escalate(self):
        self.registry("tm-tempo-1", "t1")
        tempo = self.caller("S-tempo", "tm-tempo-1")
        self.assertIn("no Board Master for board tempo", self.refused("escalate", tempo, text="t1 bloquée").reason)
        self.assertFalse((self.home / "runtime/supervision/inbox/boardmaster").exists())

    def test_the_board_master_holds_the_self_board_only(self):
        self.assertIn("custody", self.refused("look", self.bm, card="i1").reason)
        self.assertIn("tm-inklyne-1", self.refused("message", self.bm, to="tm-inklyne-1", text="x").reason)


class InklyneBoardMaster(ProductBoard):
    """boardmaster-inklyne holds the Inklyne board only (a card whose journal context is inklyne), as boardmaster holds the self one:
    look, note, reassign on i1, message to tm-inklyne-N, a report of its own (board-inklyne.json), the day cap of its own."""
    acts = "on"

    def setUp(self):
        super().setUp()
        self.bmi = self.caller("S-bmi", "boardmaster-inklyne")

    def test_it_looks_notes_and_reassigns_an_inklyne_card_and_signs_its_own_name(self):
        self.assertEqual(self.call("look", self.bmi, card="i1").code, 0)
        self.assertEqual(self.call("note", self.bmi, card="i1", topic="flag", text="x").code, 0)
        self.assertEqual(json.loads((self.home / "memory/log/cards/i1.jsonl").read_text().splitlines()[-1])["by"], "boardmaster-inklyne")
        self.assertEqual(self.call("reassign", self.bmi, card="i1", to="new").code, 0)

    def test_a_self_card_is_not_in_its_custody_and_a_self_task_master_is_not_its_to_message(self):
        self.card("c1")
        self.assertIn("custody", self.refused("look", self.bmi, card="c1").reason)
        self.assertIn("custody", self.refused("reassign", self.bmi, card="c1", to="new").reason)
        self.assertIn("tm-self-1", self.refused("message", self.bmi, to="tm-self-1", text="x").reason)
        self.assertEqual(self.call("message", self.bmi, to="tm-inklyne-1", text="x").code, 0)

    def test_the_self_board_master_stays_out_of_the_inklyne_card(self):
        self.assertIn("custody", self.refused("reassign", self.bm, card="i1", to="new").reason)

    def test_its_report_is_board_inklyne_json_and_board_json_is_untouched(self):
        self.put("runtime/supervision/board.json", {"last_digest": "abc"})
        self.assertEqual(self.call("report", self.bmi, text="1 carte Inklyne.").code, 0)
        self.assertEqual(json.loads((self.home / "runtime/supervision/board-inklyne.json").read_text())["report"], "1 carte Inklyne.")
        self.assertEqual(json.loads((self.home / "runtime/supervision/board.json").read_text()), {"last_digest": "abc"})

    def test_an_aside_is_held_by_its_own_day_cap(self):
        self.build(runtime.SUP_CONF + 'SUP_BM_ACTS="on" SUP_BM_INKLYNE_DAY_USD="0.4" SUP_ASIDE_USD="0.5"\n')
        self.assertIn("would pass the cap", self.refused("aside", self.bmi, card="i1", text="pourquoi ?").reason)


class Propose(Verbs):
    """SUP-13 slice 6: `propose -- <idea json>` (the Board Master, SUP_BM_ACTS on, 2 a day): {idea, cause, evidence, expected_effect},
    the evidence >= 2 incident episodes of that cause in the last 7 days and no open Board Master card on it; the idea goes
    through the injected `ideas` port (ProposalFlow.idea, orchestrated, source boardmaster) and one line of
    memory/log/supervision/proposals.jsonl."""

    def setUp(self):
        super().setUp()
        self.proposed = []

    def ideas(self, text):
        self.proposed.append(text)
        pid = f"2026-11-03-d{len(self.proposed)}"
        self.line(pid, "armed", "engine", mode="orchestrated", idea=text[:100], context="", source="boardmaster")
        return pid

    def verbs(self, environ=None, **kw):
        kw.setdefault("ideas", self.ideas)
        return super().verbs(environ, **kw)

    def incident(self, episode, cause="run-silent", ts="2026-11-03T10:00:00+01:00"):
        p = self.home / f"memory/log/events/{ts[:10]}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as fh:
            fh.write(json.dumps({"ts": ts, "kind": "incident.card", "v": 2, "episode": episode, "board": "self", "card": "c9",
                                 "cause": cause, "detail": "", "step": "build", "since": ts, "until": ts, "duration_s": 600,
                                 "detected_by": "tick", "remedies": [], "outcome": "cleared"}) + "\n")
        return episode

    def doc(self, *evidence, cause="run-silent"):
        return json.dumps({"idea": f"Borner bin/test ({cause})", "cause": cause, "evidence": list(evidence),
                           "expected_effect": "Plus de run figé sur bin/test."})

    def proposals(self):
        p = self.home / "memory/log/supervision/proposals.jsonl"
        return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []

    def test_two_episodes_of_the_cause_in_7_days_make_a_proposal_through_the_port(self):
        a, b = self.incident("c9:run-silent:1"), self.incident("c9:run-silent:2", ts="2026-10-28T10:00:00+01:00")
        done = self.call("propose", self.bm, text=self.doc(a, b))
        self.assertEqual(done.code, 0, done)
        [text] = self.proposed
        self.assertIn("Borner bin/test (run-silent)", text)
        self.assertIn("c9:run-silent:1, c9:run-silent:2", text)
        self.assertIn("Plus de run figé sur bin/test.", text)
        [line] = self.proposals()
        self.assertEqual({k: line[k] for k in ("card", "cause", "episodes", "title")},
                         {"card": "2026-11-03-d1", "cause": "run-silent", "episodes": [a, b], "title": "Borner bin/test (run-silent)"})
        self.assertEqual(self.results()[-1], ("propose", "ok"))

    def test_the_inklyne_board_master_proposes_to_the_self_board_s_ideas_like_the_board_master(self):
        bmi = self.caller("S-bmi", "boardmaster-inklyne")
        a, b = self.incident("c9:run-silent:1"), self.incident("c9:run-silent:2")
        self.assertEqual(self.call("propose", bmi, text=self.doc(a, b)).code, 0)
        self.assertEqual(len(self.proposed), 1)

    def test_invented_or_foreign_evidence_is_dropped_from_the_idea_and_the_line(self):
        a, b = self.incident("c9:run-silent:1"), self.incident("c9:run-silent:2")
        other = self.incident("c9:blocked:1", "blocked")
        done = self.call("propose", self.bm, text=self.doc(a, "c9:run-silent:invented", b, other, a))
        self.assertEqual(done.code, 0, done)
        [text] = self.proposed
        self.assertIn("épisodes d'incident : c9:run-silent:1, c9:run-silent:2.", text)
        self.assertNotIn("invented", text)
        self.assertNotIn("c9:blocked:1", text)
        self.assertEqual(self.proposals()[0]["episodes"], [a, b])

    def test_citing_one_episode_is_3_one_refused_line_and_the_port_untouched(self):
        a = self.incident("c9:run-silent:1")
        self.assertIn("2 at least", self.refused("propose", self.bm, text=self.doc(a)).reason)
        self.assertEqual(self.proposed, [])

    def test_mixed_causes_or_episodes_older_than_7_days_are_3(self):
        a, b = self.incident("c9:run-silent:1"), self.incident("c9:blocked:1", "blocked")
        old = self.incident("c9:run-silent:0", ts="2026-10-26T10:00:00+01:00")
        self.refused("propose", self.bm, text=self.doc(a, b))
        self.refused("propose", self.bm, text=self.doc(a, old))
        self.refused("propose", self.bm, text=self.doc(a, "c9:run-silent:unknown"))
        self.assertEqual(self.proposed, [])

    def test_an_open_board_master_card_on_the_cause_holds_a_second_one(self):
        a, b = self.incident("c9:run-silent:1"), self.incident("c9:run-silent:2")
        self.assertEqual(self.call("propose", self.bm, text=self.doc(a, b)).code, 0)
        self.assertIn("2026-11-03-d1", self.refused("propose", self.bm, text=self.doc(a, b)).reason)
        self.line("2026-11-03-d1", "answer", "director", verdict="close")     # closed: the cause is free again
        self.assertEqual(self.call("propose", self.bm, text=self.doc(a, b)).code, 0)

    def test_the_third_of_a_paris_day_is_refused(self):
        for cause in ("run-silent", "blocked", "land-stuck"):
            self.incident(f"c9:{cause}:1", cause)
            self.incident(f"c9:{cause}:2", cause)
        for cause in ("run-silent", "blocked"):
            self.assertEqual(self.call("propose", self.bm, text=self.doc(f"c9:{cause}:1", f"c9:{cause}:2", cause=cause)).code, 0)
        self.assertIn("2 per day", self.refused("propose", self.bm, text=self.doc("c9:land-stuck:1", "c9:land-stuck:2",
                                                                                     cause="land-stuck")).reason)

    def test_no_improve_pause_a_task_master_or_acts_below_on_refuse_it(self):
        a, b = self.incident("c9:run-silent:1"), self.incident("c9:run-silent:2")
        self.put("operating/PAUSE", "pause\n")
        self.assertIn("PAUSE", self.refused("propose", self.bm, text=self.doc(a, b)).reason)
        (self.home / "operating/PAUSE").unlink()
        self.put("operating/NO_IMPROVE", "pause\n")
        self.assertIn("NO_IMPROVE", self.refused("propose", self.bm, text=self.doc(a, b)).reason)
        (self.home / "operating/NO_IMPROVE").unlink()
        self.assertIn("Board Master", self.refused("propose", text=self.doc(a, b)).reason)
        self.acts = "talk"
        self.build()
        self.assertIn("SUP_BM_ACTS=talk", self.refused("propose", self.bm, text=self.doc(a, b)).reason)
        self.assertEqual(self.proposed, [])

    def test_a_port_that_refuses_is_3(self):
        a, b = self.incident("c9:run-silent:1"), self.incident("c9:run-silent:2")

        def refusing(text):
            raise ValueError("idée déjà déposée à l'instant")
        done = self.verbs(self.bm, ideas=refusing).call(Call("propose", text=self.doc(a, b)))
        self.assertEqual(done.code, 3)
        self.assertIn("déjà déposée", done.reason)
        self.assertEqual((self.proposals(), self.results()[-1][1]), ([], "refused"))


class Postmortem(Verbs):
    """SUP-17: `supervise postmortem -- <json>`: a task-master judges its own retired instance's report, the Board Master the
    roll-up waiting at `facts`; once each, one per wake; a retired instance's memo is refused (its `## Retired` table stays)."""
    PM = "memory/log/supervision/postmortems"
    J = json.dumps({"worked": [{"text": "c31 landed clean", "evidence": ["c31"]}]})

    def setUp(self):
        super().setUp()
        at = "2026-11-02T09:00:00+01:00"
        self.put("runtime/supervision/tm/tm-self-3.json", {
            "id": "tm-self-3", "board": "self", "created_at": at, "retired_at": at, "failures": 0,
            "slots": [{"card": f"c3{k}", "assigned_at": at, "ended_at": at, "outcome": "landed"} for k in range(1, 6)]})
        self.put("memory/log/supervision/tm-self-3.md", "notes\n\n## Retired x\n\n| card |\n")
        self.tm3 = self.caller("S-tm3", "tm-self-3")
        from guildery.service.postmortems import Postmortems
        self.pms = Postmortems(self.home, self.store, Conf.load(self.home, {}, now=NOW.timestamp()), journals=lambda: {},
                               runs=lambda: [], clock=lambda: self.now)
        self.pms.record_facts("tm-self-3")

    def doc(self, id):
        return json.loads((self.home / self.PM / f"{id}.json").read_text())

    def test_the_retired_task_master_judges_its_own_report_once(self):
        done = self.call("postmortem", self.tm3, text=self.J)
        self.assertEqual(done.code, 0, done)
        d = self.doc("tm-self-3")
        self.assertEqual((d["status"], d["judgment"]["by"], d["judgment"]["run"], d["judgment"]["worked"]),
                         ("judged", "tm-self-3", "S-tm3", [{"text": "c31 landed clean", "evidence": ["c31"]}]))
        self.assertEqual(self.results(), [("postmortem", "ok")])
        self.refused("postmortem", self.tm3, text=self.J)                              # one per wake
        self.refused("postmortem", self.caller("S-tm3b", "tm-self-3"), text=self.J)     # judged already

    def test_a_live_instance_or_invented_evidence_is_refused(self):
        self.refused("postmortem", self.tm, text=self.J)
        self.refused("postmortem", self.tm3, text=json.dumps({"worked": [{"text": "x", "evidence": ["zz"]}]}))
        self.assertEqual(self.doc("tm-self-3")["status"], "facts")

    def test_a_judgment_that_is_no_json_is_2(self):
        self.assertEqual(self.call("postmortem", self.tm3, text="{nope").code, 2)

    def test_the_board_master_judges_only_a_roll_up_waiting_at_facts(self):
        self.refused("postmortem", self.bm, text=self.J)
        self.put(f"{self.PM}/bm-1.json", {"v": 1, "kind": "bm", "id": "bm-1", "covers": ["tm-self-3"], "status": "facts",
                                          "facts_at": "2026-11-03T09:00:00+01:00", "sealed_at": None, "recurring": [],
                                          "suggestions": [], "proposals": [], "metrics": {}, "judgment": None,
                                          "index": {"causes": [], "outcomes": [], "period": [None, None]}})
        done = self.call("postmortem", self.bm, text=json.dumps({"lessons": [{"text": "tm-self-3 was calm", "evidence": ["tm-self-3"]}]}))
        self.assertEqual(done.code, 0, done)
        self.assertEqual(self.doc("bm-1")["status"], "judged")

    def test_a_retired_instance_s_memo_is_refused_and_its_retired_table_stays(self):
        self.refused("memo", self.tm3, text="wipe")
        self.assertIn("## Retired", (self.home / "memory/log/supervision/tm-self-3.md").read_text())


class PostmortemActsOff(Postmortem):
    acts = "off"

    def test_the_board_master_s_postmortem_passes_with_its_acts_off(self):
        self.put(f"{self.PM}/bm-1.json", {"v": 1, "kind": "bm", "id": "bm-1", "covers": ["tm-self-3"], "status": "facts",
                                          "facts_at": "2026-11-03T09:00:00+01:00", "sealed_at": None, "recurring": [],
                                          "suggestions": [], "proposals": [], "metrics": {}, "judgment": None,
                                          "index": {"causes": [], "outcomes": [], "period": [None, None]}})
        done = self.call("postmortem", self.bm, text=json.dumps({"lessons": [{"text": "ok", "evidence": ["tm-self-3"]}]}))
        self.assertEqual(done.code, 0, done)


if __name__ == "__main__":
    import unittest
    unittest.main()
