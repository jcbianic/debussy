"""Step 2c land for an orchestrated card: its branch improve-<id> is landed once its journal says `ready` and no run of card-<id> goes,
the same gates as a classic one, what bin/land says told to its session and not mailed to the governor. The Beat fixture of test_heartbeat."""
import json
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.supervision import Supervision  # noqa: E402
from tests.guildery import test_heartbeat as hb  # noqa: E402
from tests.guildery.test_heartbeat import HEAD, NOW  # noqa: E402

CID = "2026-11-03-d1"
SLUG = f"improve-{CID}"


class Orchestrated(hb.Beat):
    def setUp(self):
        super().setUp()
        self.git_.heads[SLUG], self.git_.ahead[HEAD] = HEAD, 1
        self.n = 0

    def beat(self, **kw):
        h = super().beat(**kw)
        h._ports.cards = CardJournal(self.home, self.store, self.svc._settings, self.git_, clock=lambda: self.now)
        return h

    def land(self, **kw):
        h = self.beat(**kw)
        h.step("land")
        return h

    def line(self, kind, sender="orchestrator", **f):
        self.n += 1
        at = (self.now + timedelta(seconds=self.n)).isoformat(timespec="seconds")
        p = self.home / f"memory/log/cards/{CID}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as fh:
            fh.write(json.dumps({"at": at, "from": sender, "kind": kind, **f}) + "\n")

    def ready(self):
        self.line("armed", "engine", mode="orchestrated", idea="x", context="")
        self.line("frame", file="f", title="t", questions=[])
        self.line("answer", "director", verdict="go")
        self.line("build", worktree=f".worktrees/{SLUG}", branch=SLUG)
        self.line("ready")

    def run_of_card(self, status="done", id="r1"):
        self.session(id, f"card-{CID}", "", NOW - timedelta(hours=2), status=status)

    def told(self):
        return [launch.prompt_file.read_text() for launch, _ in self.agent.launches]

    def proposal(self, **proposal):
        self.put("memory/log/proposals/x.json", {"proposals": [{"id": CID, **proposal}]})
        self.put("operating/proofs.json", {"version": 1, "types": []})


class Readiness(Orchestrated):
    def test_a_ready_journal_with_no_run_going_lands_with_no_improve_session_at_all(self):
        self.ready()
        self.run_of_card("done")
        self.land()
        self.assertEqual(self.runs, [([str(self.home / "bin/land"), SLUG], {"LAND_LOCK_WAIT_S": "0"})])
        self.assertEqual(self.log()[-1], f"land: 1 landed ({SLUG} exit 0), 0 more ready")

    def test_not_ready_or_a_run_going_or_not_ahead_is_left_alone(self):
        self.run_of_card("done")
        self.line("armed", "engine", mode="orchestrated", idea="x", context="")
        self.line("answer", "director", verdict="go")
        self.land()   # armed, Go, but not ready
        self.assertEqual(self.runs, [])
        self.ready()
        self.run_of_card("running", "r2")
        self.land()
        self.assertEqual(self.runs, [])
        self.put("runtime/sessions/r2.json", {**self.record("r2"), "status": "done"})
        self.git_.ahead[HEAD] = 0
        self.land()
        self.assertEqual(self.runs, [])

    def test_a_classic_improve_session_still_needs_its_own_done_run(self):
        self.session("r9", SLUG, "", NOW - timedelta(hours=2), status="failed")
        self.line("armed", "engine", mode="classic", idea="x", context="")
        self.land()
        self.assertEqual(self.runs, [])

    def test_a_ux_card_waits_for_the_validation_without_any_mail_or_tell(self):
        self.ready()
        self.run_of_card()
        self.proposal(kind="ux")
        self.put(f"bridge/review/{SLUG}.md", "# preuve\n")
        self.land()
        self.assertEqual((self.runs, self.mails(), self.told()), ([], {}, []))
        self.assertEqual(self.log()[-1], f"land: {SLUG} waits for the Director's validation (À valider)")
        self.put(f"runtime/land.valid/{SLUG}", "p1\n")
        self.land()
        self.assertEqual(len(self.runs), 1)


class Said(Orchestrated):
    def test_a_missing_proof_is_told_to_the_card_session_once_per_head_and_not_mailed(self):
        self.ready()
        self.run_of_card()
        self.proposal(proof={"types": ["capture"]})
        self.land()
        self.land()
        self.assertEqual((self.runs, self.mails()), ([], {}))
        [text] = self.told()
        self.assertIn("preuve manquante", text)
        self.assertIn(f"bin/guildery card {CID} proof", text)
        self.assertNotIn("improve session", text)
        self.assertEqual((self.home / f"runtime/land.proof/{SLUG}").read_text().strip(), HEAD)

    def test_a_missing_proof_without_any_card_run_is_mailed_to_the_governor(self):
        self.ready()
        self.proposal(proof={"types": ["capture"]})
        self.land()
        self.assertEqual(list(self.mails()), [f"proof-{SLUG}.md"])
        self.assertEqual(self.told(), [])

    def test_a_refusal_is_told_once_per_head_and_the_governor_hears_nothing(self):
        self.ready()
        self.run_of_card()
        self.run_answer = (2, "bin/land: refused (conflict)\n")
        self.land()
        self.land()   # same head: left alone
        self.assertEqual((len(self.runs), self.mails()), (1, {}))
        [text] = self.told()
        self.assertIn(f"`bin/land {SLUG}` refused, exit 2, at {HEAD[:12]}: bin/land: refused (conflict)", text)
        self.assertNotIn("governor.md", text)
        self.assertEqual((self.home / f"runtime/land/{SLUG}").read_text(), f"2 {HEAD} 0\n")

    def test_a_landing_is_told_to_the_session_and_its_state_cleaned(self):
        self.ready()
        self.run_of_card()
        self.put(f"runtime/land/{SLUG}", f"1 {'b' * 40}\n")
        self.land()
        [text] = self.told()
        self.assertIn(f"bin/land {SLUG} landed (exit 0): post your last `say update`", text)
        self.assertIn("\nEngine relay, not the Director", text)   # the tell's own header, sender engine
        self.assertNotIn("The Director wrote", text)
        self.assertFalse((self.home / f"runtime/land/{SLUG}").exists())
        self.assertEqual(self.mails(), {})

    def test_exit_4_and_a_hold_keep_their_path(self):
        self.ready()
        self.run_of_card()
        self.run_answer = (4, "bin/land: home dirty\n")
        self.land()
        self.assertEqual((len(self.notices), self.told()), (1, []))
        self.put(f"runtime/land.hold/{SLUG}", "")
        self.land()
        self.assertEqual(list(self.mails()), [f"held-{SLUG}.md"])


class Rebase(Orchestrated):
    """Exit 2 of an orchestrated card whose worktree exists: a short session card-rebase-<id> resolves it, nobody is woken."""

    def setUp(self):
        super().setUp()
        (self.home / ".worktrees" / SLUG).mkdir(parents=True)

    def test_a_conflict_opens_a_short_rebase_session_in_the_worktree_and_tells_nobody(self):
        self.ready()
        self.run_of_card()
        self.run_answer = (2, "bin/land: refused (conflict)\n")
        self.land()
        [(launch, _)] = self.agent.launches
        text = launch.prompt_file.read_text()
        self.assertIn("git rebase main", text)
        self.assertIn("bin/test --fast", text)
        self.assertNotIn("From bin/land", text)
        self.assertEqual(launch.cwd, str(self.home / ".worktrees" / SLUG))
        self.assertEqual((self.record(launch.id)["role"], self.record(launch.id)["budget_usd"]), (f"card-rebase-{CID}", 3))
        self.assertEqual(self.mails(), {})
        self.assertEqual((self.home / f"runtime/land.rebase/{SLUG}").read_text(), f"1 {HEAD}\n")

    def test_a_held_rebase_spawn_is_retried_next_pass(self):
        self.ready()
        self.run_of_card()
        self.run_answer = (2, "bin/land: refused (conflict)\n")
        self.land(conf='POOL_MAX="0"\n')
        self.assertEqual((self.agent.launches, self.mails(), self.told()), ([], {}, []))
        self.assertFalse((self.home / f"runtime/land/{SLUG}").exists())
        self.land()
        self.assertEqual(len(self.runs), 2)

    def test_a_running_rebase_session_holds_the_landing(self):
        self.ready()
        self.run_of_card()
        self.session("r2", f"card-rebase-{CID}", "", NOW - timedelta(minutes=1), status="running")
        self.land()
        self.assertEqual(self.runs, [])

    def rebase_ends(self):
        """The latest card-rebase run ends done, its branch head unchanged."""
        launch = [l for l, _ in self.agent.launches if self.record(l.id)["role"] == f"card-rebase-{CID}"][-1]
        self.put(f"runtime/sessions/{launch.id}.json", {**self.record(launch.id), "status": "done"})

    def lands(self):
        return [r for r, _ in self.runs if r[0].endswith("bin/land")]

    def rebases(self):
        return [l for l, _ in self.agent.launches if self.record(l.id)["role"] == f"card-rebase-{CID}"]

    def test_a_rebase_that_did_not_move_the_head_aborts_and_tells_the_card_once(self):
        self.ready()
        self.run_of_card()
        self.run_answer = (2, "bin/land: refused (conflict)\n")
        self.land()
        self.rebase_ends()
        self.land()
        self.land()
        wt = str(self.home / ".worktrees" / SLUG)
        argvs = [r for r, _ in self.runs]
        self.assertEqual(argvs.count(["git", "-C", wt, "rebase", "--abort"]), 1)
        self.assertFalse([a for a in argvs if "reset" in a])
        self.assertEqual(len([t for t in self.told() if "card-rebase-" in t and "exit 2" in t and "git rebase main" not in t]), 1)
        self.assertEqual((len(self.lands()), self.mails()), (1, {}))

    def test_a_moved_head_is_landed_again_then_a_second_conflict_reruns_once_then_tells(self):
        self.ready()
        self.run_of_card()
        self.run_answer = (2, "bin/land: refused (conflict)\n")
        self.land()
        self.rebase_ends()
        self.git_.heads[SLUG], self.git_.ahead["b" * 40] = "b" * 40, 1
        self.land()
        self.assertEqual((len(self.lands()), len(self.rebases())), (2, 2))
        self.assertEqual((self.home / f"runtime/land.rebase/{SLUG}").read_text(), f"2 {'b' * 40}\n")
        self.rebase_ends()
        self.git_.heads[SLUG], self.git_.ahead["c" * 40] = "c" * 40, 1
        self.land()
        self.assertEqual((len(self.lands()), len(self.rebases())), (3, 2))
        [text] = [t for t in self.told() if "are spent (2 tries)" in t]
        self.assertIn("exit 2", text)

    def test_a_landing_removes_the_rebase_state(self):
        self.ready()
        self.run_of_card()
        self.put(f"runtime/land.rebase/{SLUG}", f"1 {'b' * 40}\n")
        self.land()
        self.assertFalse((self.home / f"runtime/land.rebase/{SLUG}").exists())


class Routed(Orchestrated):
    """SUP-14: with SUP_BM on and SUP_BM_ACTS talk, what bin/land or the gates say about an orchestrated card with no run of
    card-<id> is one message in the Board Master's inbox, no governor mail; a classic card and the hold keep their path."""

    def beat(self, **kw):
        h = super().beat(**{"conf": 'SUP_BM="on" SUP_BM_ACTS="talk"\n', **kw})
        h._ports.supervision = Supervision(self.home, self.store, self.svc._settings, h._ports.cards, self.svc, clock=lambda: self.now)
        return h

    def bm_inbox(self):
        d = self.home / "runtime/supervision/inbox/boardmaster"
        return sorted(d.glob("*.md")) if d.is_dir() else []

    def test_a_missing_proof_without_any_card_run_goes_to_the_board_master_once(self):
        self.ready()
        self.proposal(proof={"types": ["capture"]})
        self.land()
        self.land()
        self.assertEqual((self.mails(), self.told()), ({}, []))
        [f] = self.bm_inbox()
        text = f.read_text()
        self.assertTrue(text.startswith("---\nfrom: land\n"), text)
        self.assertIn(f"[escalation land] card {CID} · key proof-{SLUG}", text)
        self.assertIn("preuve manquante", text)

    def test_a_refusal_without_any_card_run_goes_to_the_board_master(self):
        self.ready()
        self.run_answer = (2, "bin/land: refused (conflict)\n")
        self.land()
        self.assertEqual(self.mails(), {})
        [f] = self.bm_inbox()
        self.assertIn(f"key land-{SLUG}", f.read_text())

    def test_a_classic_card_and_a_hold_keep_the_governor_mail(self):
        self.session("r9", SLUG, "", NOW - timedelta(hours=2), status="done")
        self.proposal(proof={"types": ["capture"]})
        self.land()
        self.assertEqual(list(self.mails()), [f"proof-{SLUG}.md"])
        self.ready()
        self.put(f"runtime/land.hold/{SLUG}", "")
        self.land()
        self.assertIn(f"held-{SLUG}.md", list(self.mails()))
        self.assertEqual(self.bm_inbox(), [])


if __name__ == "__main__":
    unittest.main()
