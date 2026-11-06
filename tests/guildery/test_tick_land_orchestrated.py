"""Step 2c land for an orchestrated card: its branch improve-<id> is landed once its journal says `ready` and no run of card-<id> goes,
the same gates as a classic one, what bin/land says told to its session and not mailed to the governor. The Beat fixture of test_heartbeat."""
import json
import sys
import unittest
from unittest import mock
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
    """Exit 2 on an orchestrated card: the tick opens a short session `card-rebase-<id>` in the card's worktree, the orchestrator
    is not woken. Without a worktree (or a prompt) the refusal is told to it as before."""

    def setUp(self):
        super().setUp()
        self.worktree = self.home / ".worktrees" / SLUG
        self.worktree.mkdir(parents=True)
        self.put("operating/prompts/card-rebase.md", "Rebase {{BRANCH}} in {{WORKTREE}}.\n\nbin/land said: {{REFUSAL}}\n")
        self.ready()
        self.run_of_card()
        self.run_answer = (2, "bin/land: refused (conflict)\n")

    def rebase_runs(self):
        return [r for r in self.svc.list(settle=False) if r.role.startswith("card-rebase-")]

    def test_an_exit_2_opens_card_rebase_in_the_worktree_and_tells_no_one(self):
        self.land()
        [run] = self.rebase_runs()
        self.assertEqual(run.role, f"card-rebase-{CID}")
        record = self.record(run.id)
        self.assertEqual((record["cwd"], record["budget_usd"]), (str(self.worktree), 3))
        self.assertEqual(self.mails(), {})
        [text] = self.told()   # the one launch is the short session's own prompt, nothing was told to the orchestrator
        self.assertIn(f"in {self.worktree}.", text)
        self.assertIn(f"Rebase {SLUG} in", text)
        self.assertIn("bin/land: refused (conflict)", text)
        self.assertNotIn("From bin/land, through the tick", text)
        self.assertEqual(self.agent.launches[0][0].id, run.id)
        self.assertEqual(json.loads((self.home / f"runtime/land.rebase/{SLUG}.json").read_text()),
                         {"tries": 1, "head": HEAD, "run": run.id, "err": "bin/land: refused (conflict)"})
        self.assertEqual((self.home / f"runtime/land/{SLUG}").read_text(), f"2 {HEAD} 0\n")

    def test_the_short_session_budget_is_the_conf_key(self):
        self.land(conf='CARD_REBASE_BUDGET_USD="1.5"\n')
        [run] = self.rebase_runs()
        self.assertEqual(self.record(run.id)["budget_usd"], 1.5)

    def test_without_a_worktree_the_orchestrator_is_told_as_before(self):
        self.worktree.rmdir()
        self.land()
        self.assertEqual(self.rebase_runs(), [])
        [text] = self.told()
        self.assertIn(f"`bin/land {SLUG}` refused, exit 2, at {HEAD[:12]}", text)
        self.assertFalse((self.home / f"runtime/land.rebase/{SLUG}.json").exists())

    def test_without_the_prompt_the_orchestrator_is_told_as_before(self):
        (self.home / "operating/prompts/card-rebase.md").unlink()
        self.land()
        self.assertEqual(self.rebase_runs(), [])
        self.assertEqual(len(self.told()), 1)

    def test_a_code_other_than_2_keeps_the_tell(self):
        self.run_answer = (5, "bin/land: service down\n")
        self.land()
        self.assertEqual(self.rebase_runs(), [])
        self.assertIn("refused, exit 5", self.told()[0])

    # -- the passes after the short session was opened

    def end_rebase(self, status="done"):
        [run] = self.rebase_runs()
        self.put(f"runtime/sessions/{run.id}.json", {**self.record(run.id), "status": status})
        return run

    def move_head(self, head="b" * 40):
        self.git_.heads[SLUG], self.git_.ahead[head] = head, 1

    def state(self):
        return json.loads((self.home / f"runtime/land.rebase/{SLUG}.json").read_text())

    def lands(self):
        return [argv for argv, _ in self.runs if argv[-1] == SLUG]

    def test_a_running_rebase_keeps_the_branch_and_tells_nothing(self):
        self.land()
        self.land()
        self.assertEqual((len(self.lands()), len(self.rebase_runs()), self.mails()), (1, 1, {}))
        self.assertEqual(len(self.told()), 1)   # the short session's own prompt, no tell

    def test_a_rebase_that_moved_the_head_is_landed_by_the_existing_rearm(self):
        self.land()
        self.end_rebase()
        self.move_head()
        self.run_answer = (0, "landed\n")
        self.land()
        self.assertEqual(len(self.lands()), 2)
        self.assertFalse((self.home / f"runtime/land.rebase/{SLUG}.json").exists())

    def test_a_rebase_that_left_the_head_is_told_with_the_short_session_failure(self):
        self.land()
        run = self.end_rebase()
        self.land()
        self.land()   # said once
        [_, text] = self.told()
        self.assertIn(f"card-rebase-{CID}", text)
        self.assertIn(run.id, text)
        self.assertIn("did not resolve", text)
        self.assertIn("bin/land: refused (conflict)", text)
        self.assertEqual(len(self.lands()), 1)

    def test_a_failed_short_session_at_the_same_head_is_told_too(self):
        self.land()
        self.end_rebase("failed")
        self.land()
        self.assertIn("did not resolve", self.told()[-1])

    def test_a_worktree_left_mid_rebase_is_aborted_then_told(self):
        self.land()
        self.end_rebase()
        gitdir = self.home / "gitdir-of-wt"
        (gitdir / "rebase-merge").mkdir(parents=True)
        (self.worktree / ".git").write_text(f"gitdir: {gitdir}\n")
        self.land()
        aborts = [argv for argv, _ in self.runs if "rebase" in argv]
        self.assertEqual(aborts, [["git", "-C", str(self.worktree), "rebase", "--abort"]])
        self.assertIn("did not resolve", self.told()[-1])

    def test_a_clean_worktree_is_not_aborted(self):
        self.land()
        self.end_rebase()
        (self.worktree / ".git").write_text(f"gitdir: {self.home / 'nowhere'}\n")
        self.land()
        self.assertEqual([argv for argv, _ in self.runs if "rebase" in argv], [])

    def test_two_tries_spent_go_straight_to_the_orchestrator(self):
        self.put(f"runtime/land.rebase/{SLUG}.json", {"tries": 2, "head": "c" * 40, "run": "old", "err": "x", "said": True})
        self.land()
        self.assertEqual(self.rebase_runs(), [])
        [text] = self.told()
        self.assertIn("2 tries spent", text)
        self.assertIn(f"`bin/land {SLUG}` refused, exit 2", text)

    def test_the_second_try_is_the_last_one(self):
        self.land()
        self.end_rebase()
        self.move_head()
        self.land()   # the refusal at the new head: the second short session
        self.assertEqual((len(self.rebase_runs()), self.state()["tries"], self.state()["head"]), (2, 2, "b" * 40))
        self.assertEqual(self.mails(), {})

    def test_a_held_spawn_opens_on_the_next_pass(self):
        self.put("operating/PAUSE", "")
        self.land()
        self.assertEqual((self.rebase_runs(), self.mails()), ([], {}))
        self.assertEqual(len(self.told()), 0)
        self.assertEqual(self.state(), {"tries": 1, "head": HEAD, "run": "", "err": "bin/land: refused (conflict)"})
        (self.home / "operating/PAUSE").unlink()
        self.land()
        [run] = self.rebase_runs()
        self.assertEqual(self.state(), {"tries": 1, "head": HEAD, "run": run.id, "err": "bin/land: refused (conflict)"})
        self.assertEqual(len(self.lands()), 1)
        self.assertEqual(len(self.told()), 1)   # the short session's prompt

    def test_a_branch_that_is_gone_drops_its_state(self):
        self.land()
        del self.git_.heads[SLUG]
        self.land()
        self.assertFalse((self.home / f"runtime/land.rebase/{SLUG}.json").exists())


    # -- the card's thread says the short session (run lines, event rebase)

    def rebase_lines(self):
        p = self.home / f"memory/log/cards/{CID}.jsonl"
        rows = [json.loads(line) for line in p.read_text().splitlines()]
        return [(r["from"], r["why"], r.get("run")) for r in rows if r["kind"] == "run" and r.get("event") == "rebase"]

    def test_the_rebase_is_said_in_the_journal_launched_then_resolved(self):
        self.land()
        run = self.end_rebase()
        self.assertEqual(self.rebase_lines(), [("engine", "lancé", run.id)])
        self.move_head()
        self.run_answer = (1, "bin/land: lock busy\n")   # not landed yet: the next pass sees the moved head again
        self.land()
        self.land()   # said once, whatever the number of passes before the landing
        self.assertEqual(self.rebase_lines(), [("engine", "lancé", run.id), ("engine", "résolu", run.id)])

    def test_the_rebase_handed_back_is_said_in_the_journal_once(self):
        self.land()
        run = self.end_rebase()
        self.land()
        self.land()
        self.assertEqual(self.rebase_lines(), [("engine", "lancé", run.id), ("engine", "rendu à l'orchestrateur", run.id)])

    def test_a_held_spawn_says_nothing_until_it_is_launched(self):
        self.put("operating/PAUSE", "")
        self.land()
        self.assertEqual(self.rebase_lines(), [])
        (self.home / "operating/PAUSE").unlink()
        self.land()
        [run] = self.rebase_runs()
        self.assertEqual(self.rebase_lines(), [("engine", "lancé", run.id)])

    def test_a_refused_journal_write_is_one_log_line_and_never_stops_the_landing(self):
        with mock.patch.object(CardJournal, "record", side_effect=RuntimeError("disk full")):
            self.land()
        self.assertEqual(len(self.rebase_runs()), 1)
        self.assertEqual(self.state()["tries"], 1)
        self.assertEqual(len([line for line in self.log() if "run line rebase not written" in line]), 1)
        self.assertEqual(self.log()[-1], f"land: 0 landed ({SLUG} exit 2), 0 more ready")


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
