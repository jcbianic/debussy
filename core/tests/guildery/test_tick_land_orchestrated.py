"""Step 2c land for an orchestrated card: its branch improve-<id> is landed once its journal says `ready` and no run of card-<id> goes,
the proof and validation gates, what bin/land says told to its session and not mailed to the governor. The Beat fixture of test_heartbeat."""
import json
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.service._tick_land import _allowed  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.supervision import Supervision  # noqa: E402
from tests.guildery import test_heartbeat as hb  # noqa: E402
from tests.guildery.test_heartbeat import HEAD, NOW, FakeGit  # noqa: E402

CID = "2026-11-03-d1"
SLUG = f"improve-{CID}"
BRANCH = f"{CID}-g2-a-title"   # what card_journal.build cuts for a context card: <id>-<tag>-<title slug>, in <INKLYNE_DIR>/.worktrees/
MOVED = "b" * 40
TEST = ["bash", "-c", "set -e; make test"]
TEMPO = {"id": "tempo", "label": "Tempo", "status": "wired", "repo": {"github": "libon/Libon-Tempo"},
         "branches": {"from": "staging", "pr_target": "staging", "production": "main", "tag": "g2"},
         "never": ["git push vers staging", "git push vers main", "gh pr merge"], "test": TEST}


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

    def ready(self, context="", worktree=None, branch=SLUG):
        self.line("armed", "engine", mode="orchestrated", idea="x", context=context)
        self.line("frame", file="f", title="t", questions=[])
        self.line("answer", "director", verdict="go")
        self.line("build", worktree=worktree or f".worktrees/{SLUG}", branch=branch)
        self.line("ready")

    def run_of_card(self, status="done", id="r1"):
        self.session(id, f"card-{CID}", "", NOW - timedelta(hours=2), status=status)

    def told(self):
        return [launch.prompt_file.read_text() for launch, _ in self.agent.launches]

    def proposal(self, **proposal):
        self.put("memory/log/proposals/x.json", {"proposals": [{"id": CID, **proposal}]})
        self.put("core/etc/proofs.json", {"version": 1, "types": []})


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

    def test_a_ready_card_of_a_context_is_never_landed(self):
        self.ready(context="tempo")
        self.run_of_card("done")
        self.proposal(proof={"types": ["capture"]})   # not even a proof mail
        self.land()
        self.assertEqual((self.runs, self.mails(), self.told(), self.notices), ([], {}, [], []))

    def test_the_same_card_without_a_context_still_lands(self):
        self.ready()
        self.run_of_card("done")
        self.land()
        self.assertEqual(len(self.runs), 1)

    def test_a_branch_with_a_done_improve_run_and_no_journal_is_not_landed(self):
        """The classic « latest improve run done » path is retired: only a journal that says ready lands a branch."""
        self.session("r9", SLUG, "", NOW - timedelta(hours=2), status="done")
        self.land()
        self.assertEqual((self.runs, self.mails()), ([], {}))
        self.line("armed", "engine", mode="classic", idea="x", context="")   # a classic line is a fault: no card either
        self.land()
        self.assertEqual(self.runs, [])

    def test_an_improve_session_at_work_does_not_hold_a_ready_journal_back(self):
        """A ready journal and no run of card-<id> going: landed whatever an improve-<id> record says."""
        self.ready()
        self.session("r9", SLUG, "", NOW - timedelta(hours=1), status="running")
        self.land()
        self.assertEqual(len(self.runs), 1)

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


class Delivered(Orchestrated):
    """Step 2c pr: a ready card that has a context is rebased on the context's pr_target, tested, its branch alone pushed and its PR
    opened (never merged), in the worktree the build made, <INKLYNE_DIR>/.worktrees/<id>-<tag>-<slug>; while the context is not wired it
    says why in one log line."""
    URL = "https://github.com/libon/Libon-Tempo/pull/12"
    RUN = True   # a run of card-<id> to tell

    def setUp(self):
        super().setUp()
        self.inklyne = self.home / "inklyne"
        self.wt = self.inklyne / ".worktrees" / BRANCH
        self.where = []   # (cwd, timeout) of each command
        self.answer = lambda argv: (0, f"Creating pull request\n{self.URL}\n") if argv[:3] == ["gh", "pr", "create"] else (0, "")
        self.product = FakeGit()   # the product checkout's branches: the card's head
        self.product.heads[BRANCH] = HEAD
        self.context()
        self.ready(context="tempo", worktree=str(self.wt), branch=BRANCH)
        if self.RUN:
            self.run_of_card()

    def context(self, **change):
        doc = {k: v for k, v in {**TEMPO, **change}.items() if v is not None}
        self.put("contexts/tempo.json", doc)

    def beat(self, inklyne=True, conf="", **kw):
        h = super().beat(**{"conf": f'INKLYNE_DIR="{self.inklyne if inklyne else ""}"\n' + conf, **kw})
        run = h._ports.run

        def run_where(argv, extra=None, cwd=None, timeout=None):
            self.where.append((cwd, timeout))
            self.run_answer = self.answer(argv)
            return run(argv, extra)
        h._ports.run = run_where
        h._ports.inklyne = self.product
        return h

    def pr(self, **kw):
        h = self.beat(**kw)
        h.step("pr")
        return h

    def argvs(self):
        return [a for a, _ in self.runs]

    def logged(self):
        return [line for line in self.log() if line.startswith("pr:")]

    def no_push(self):
        self.assertFalse([a for a in self.argvs() if a[:2] in (["git", "push"], ["gh", "pr"])], self.argvs())

    def fails(self, *words):
        default = self.answer
        self.answer = lambda argv: (1, "boom\n") if argv[:len(words)] == list(words) else default(argv)

    def state(self):
        return (self.home / f"runtime/pr/{CID}").read_text().strip()

    def settle(self):
        """The run a tell resumed is over again."""
        for f in (self.home / "runtime/sessions").glob("*.json"):
            f.write_text(json.dumps({**json.loads(f.read_text()), "status": "done"}))


class Inert(Delivered):
    def test_an_unwired_context_says_why_in_one_line_and_calls_nothing(self):
        for why, kwargs, change in (
                ("INKLYNE_DIR is empty", {"inklyne": False}, {}),
                ("declared-not-wired", {}, {"status": "declared-not-wired"}),
                ("no test", {}, {"test": None}),
                ("no branch tag", {}, {"branches": {"pr_target": "staging", "production": "main"}}),
                ("no pr_target", {}, {"branches": {"production": "main"}}),
                ("pr_target is production", {}, {"branches": {"pr_target": "main", "production": "main"}}),
                ("no repo", {}, {"repo": None}),
                ("no such context", {}, {"id": "other", "status": "declared-not-wired"})):
            with self.subTest(why=why):
                self.setUp()
                self.context(**change)
                if change.get("id") == "other":
                    (self.home / "contexts/tempo.json").rename(self.home / "contexts/other.json")
                self.pr(**kwargs)
                self.assertEqual(len(self.logged()), 1, self.log())
                self.assertEqual((self.runs, self.mails(), self.told(), self.notices), ([], {}, [], []))

    def test_a_build_line_that_names_no_product_branch_of_the_card_waits_with_one_line_and_calls_nothing(self):
        for branch in (SLUG, CID, "staging", f"{CID}-g2-", f"{CID}-g2-a/b", f"{CID}-g2-a.b", f"{CID}-g3-a-title", f"{CID}-g2-" + "a" * 100, None):
            with self.subTest(branch=branch):
                (self.home / f"memory/log/cards/{CID}.jsonl").unlink()
                if branch is None:   # a journal whose ready card was never built
                    self.line("armed", "engine", mode="orchestrated", idea="x", context="tempo")
                    self.line("answer", "director", verdict="go")
                    self.line("ready")
                else:
                    self.ready(context="tempo", worktree=str(self.wt), branch=branch)
                self.pr()
                self.assertEqual((len(self.logged()), self.runs), (1, []), self.log())
                self.assertIn("branch", self.logged()[0])
                self.setUp()

    def test_the_same_reason_is_logged_once_not_at_each_pass(self):
        self.context(status="declared-not-wired")
        self.pr()
        self.pr()
        self.assertEqual(len(self.logged()), 1)

    def test_a_card_not_ready_with_a_run_going_or_without_a_context_is_left_alone(self):
        self.context(status="declared-not-wired")   # it would say why, were the card taken
        self.put("runtime/sessions/r1.json", {**self.record("r1"), "status": "running"})
        self.pr()   # ready, but its run goes
        self.put("runtime/sessions/r1.json", {**self.record("r1"), "status": "done"})
        journal = self.home / f"memory/log/cards/{CID}.jsonl"
        journal.unlink()
        self.line("armed", "engine", mode="orchestrated", idea="x", context="tempo")
        self.line("answer", "director", verdict="go")
        self.pr()   # armed, Go, not ready
        journal.unlink()
        self.ready()
        self.pr()   # ready, but of no context
        self.assertEqual((self.logged(), self.runs), ([], []))

    def test_followup_and_the_switches_skip_the_step(self):
        self.pr(dry=True, followup=True)
        self.assertEqual(self.dry_lines(), ["2c pr: skipped (--followup)"])
        for flag in ("NO_BUILD", "NO_IMPROVE"):
            with self.subTest(flag=flag):
                self.out.truncate(0)
                self.out.seek(0)
                self.put(f"operating/{flag}", "motif\n")
                self.pr(dry=True)
                self.assertEqual(self.dry_lines(), [f"2c pr: skipped (operating/{flag})"])
                (self.home / f"operating/{flag}").unlink()
        self.assertEqual(self.runs, [])


class Opened(Delivered):
    PUSH = ["git", "push", "origin", f"refs/heads/{BRANCH}:refs/heads/{BRANCH}"]

    def test_a_ready_card_pushes_only_its_branch_and_opens_a_pr_to_staging(self):
        self.pr()
        self.assertEqual(self.argvs()[:4], [["git", "fetch", "origin", "staging"], ["git", "rebase", "origin/staging"], TEST, self.PUSH])
        [create] = self.argvs()[4:]
        self.assertEqual(create[:9], ["gh", "pr", "create", "--repo", "libon/Libon-Tempo", "--base", "staging", "--head", BRANCH])
        self.assertEqual((create[9], create[11]), ("--title", "--body"))
        self.assertTrue(create[10] and create[12], create)
        self.assertFalse([a for a in self.argvs() if "merge" in a])
        self.assertEqual([c for c, _ in self.where], [self.wt] * 5)
        self.assertEqual([t for _, t in self.where], [300, 300, 1800, 300, 300])   # a delay at most for each command
        self.assertEqual((self.home / f"runtime/pr/{CID}").read_text().strip(), f"open {CID} {self.URL}")
        [text] = self.told()
        self.assertIn(self.URL, text)
        self.pr()
        self.assertEqual((len(self.runs), len(self.told())), (5, 1))   # a second pass: no call, no new word

    def test_a_refusal_of_the_guard_is_a_log_line_and_no_call(self):
        for refused, kept in ((["git fetch"], 0), (["gh pr merge", "bash -c"], 2), (["git rebase"], 1)):
            with self.subTest(never=refused):
                self.setUp()
                self.context(never=refused)
                self.pr()
                self.assertEqual(len(self.runs), kept)
                self.assertFalse([a for a in self.argvs() if a[:2] in (["git", "push"], ["gh", "pr"])])
                self.assertEqual(len(self.logged()), 1, self.log())

    def test_the_real_tempo_context_lets_only_the_card_branch_out(self):
        """The context file the engine ships and the guard say the same: the card's branch and its PR to staging, no push to staging or
        main, no merge (only its status is set to wired, which is the activation's)."""
        real = json.loads((ROOT / "instance/mauricio/contexts/tempo.json").read_text())
        self.put("contexts/tempo.json", {**real, "status": "wired", "branches": {**real["branches"], "tag": "g2"}})
        self.pr()
        self.assertEqual([a[:2] for a in self.argvs()], [["git", "fetch"], ["git", "rebase"], ["bash", "-c"], ["git", "push"], ["gh", "pr"]], self.log())
        self.assertEqual(self.argvs()[3], self.PUSH)
        self.assertEqual(self.argvs()[4][3:9], ["--repo", "libon/Libon-Tempo", "--base", "staging", "--head", BRANCH])
        c = {"base": "staging", "production": "main", "repo": "libon/Libon-Tempo", "test": real["test"], "never": real["never"]}
        for refused in (["git", "push", "origin", "refs/heads/staging:refs/heads/staging"], ["git", "push", "origin", "refs/heads/main:refs/heads/main"],
                        ["git", "push", "origin", f"refs/heads/{BRANCH}:refs/heads/staging"], ["git", "push", "origin", f"refs/heads/{CID}:refs/heads/{CID}"],
                        ["git", "push"], ["gh", "pr", "merge", "12"],
                        ["gh", "pr", "merge", "12", "--admin"]):
            with self.subTest(refused=refused):
                self.assertFalse(_allowed(refused, BRANCH, c), refused)
        self.assertTrue(_allowed(self.PUSH, BRANCH, c))
        self.assertEqual(real["push_allow"], {"branch": "<id>-<tag>-<slug>", "base": "branches.pr_target"})

    def test_a_failing_command_stops_the_delivery_before_any_push(self):
        self.answer = lambda argv: (1, "boom\n")
        self.pr()
        self.assertEqual(self.argvs(), [["git", "fetch", "origin", "staging"]])
        self.assertEqual(len(self.logged()), 1, self.log())


class Blank(Delivered):
    def snapshot(self):
        return {str(f): f.read_bytes() for f in self.home.rglob("*") if f.is_file()}

    def test_the_dry_run_names_the_acts_and_runs_nothing_nor_writes_anything(self):
        h = self.beat(dry=True)
        before = self.snapshot()
        h.step("pr")
        wt = f"inklyne/.worktrees/{BRANCH}"   # the dry run says paths from the home
        lines = self.dry_lines()
        self.assertEqual(lines[0][:7], "2c pr: ", lines)
        self.assertEqual([line for line in lines[1:] if not line.startswith("    act: ")], [])   # acts only
        self.assertEqual(lines[1:], [f"    act: cd {wt} && git fetch origin staging", f"    act: cd {wt} && git rebase origin/staging",
                                     f"    act: cd {wt} && bash -c set -e; make test",
                                     f"    act: cd {wt} && git push origin refs/heads/{BRANCH}:refs/heads/{BRANCH}",
                                     f"    act: cd {wt} && gh pr create --repo libon/Libon-Tempo --base staging --head {BRANCH}"])
        self.assertEqual((self.runs, self.where, self.snapshot()), ([], [], before))

    def test_the_dry_run_leaves_a_card_whose_pr_is_open(self):
        self.put(f"runtime/pr/{CID}", f"open {CID} {self.URL}\n")
        self.pr(dry=True)
        self.assertEqual(len(self.dry_lines()), 1)


class Failed(Delivered):
    """A delivery that fails after the fetch is told once per head of the branch (runtime/pr/<id> = `<kind> <head>`), never pushed after it."""

    def test_a_red_test_pushes_nothing_and_tells_once_per_head(self):
        self.fails(*TEST)
        self.pr()
        self.assertEqual(self.argvs(), [["git", "fetch", "origin", "staging"], ["git", "rebase", "origin/staging"], TEST])
        self.no_push()
        self.assertEqual(self.state(), f"test {HEAD}")
        [text] = self.told()
        self.assertIn("tests", text)
        self.assertIn("red", text)
        self.settle()
        self.pr()
        self.assertEqual((len(self.runs), len(self.told())), (3, 1))   # the same head: no call, no new word
        self.product.heads[BRANCH] = MOVED   # the card committed a fix
        self.settle()
        self.pr()
        self.assertEqual((len(self.runs), len(self.told())), (6, 2))
        self.no_push()
        self.assertEqual(self.state(), f"test {MOVED}")

    def test_a_rebase_conflict_aborts_and_tells_the_card_once(self):
        self.fails("git", "rebase", "origin/staging")
        self.pr()
        self.assertEqual(self.argvs(), [["git", "fetch", "origin", "staging"], ["git", "rebase", "origin/staging"], ["git", "rebase", "--abort"]])
        self.assertEqual(self.state(), f"conflict {HEAD}")
        [text] = self.told()
        self.assertIn("conflict", text)
        self.settle()
        self.pr()
        self.assertEqual((len(self.runs), len(self.told())), (3, 1))

    def test_a_push_or_gh_failure_is_told_once_per_head(self):
        for kind, words, count in (("push", ["git", "push"], 4), ("gh", ["gh", "pr", "create"], 5)):
            with self.subTest(kind=kind):
                self.setUp()
                self.fails(*words)
                self.pr()
                self.assertEqual((len(self.runs), self.state(), len(self.told())), (count, f"{kind} {HEAD}", 1))
                self.settle()
                self.pr()
                self.assertEqual((len(self.runs), len(self.told())), (count, 1))   # no loop of attempts on the same head

    def test_a_gh_that_prints_no_url_is_a_failure(self):
        self.answer = lambda argv: (0, "done\n") if argv[:2] == ["gh", "pr"] else (0, "")
        self.pr()
        self.assertEqual((self.state(), len(self.told())), (f"gh {HEAD}", 1))

    def test_a_gh_output_that_mentions_https_without_a_url_word_is_a_failure_not_an_exception(self):
        self.answer = lambda argv: (0, "see (https://github.com/libon/Libon-Tempo/pull/12)\n") if argv[:2] == ["gh", "pr"] else (0, "")
        self.pr()   # no IndexError after the PR is open
        self.assertEqual((self.state(), len(self.told())), (f"gh {HEAD}", 1))
        self.settle()
        self.pr()
        self.assertEqual((len([a for a in self.argvs() if a[:2] == ["gh", "pr"]]), len(self.told())), (1, 1))   # no new attempt on the same head

    def test_a_gh_output_over_several_lines_keeps_the_last_url(self):
        out = f"Warning: 1 uncommitted change\n{self.URL}\n"
        self.answer = lambda argv: (0, out) if argv[:2] == ["gh", "pr"] else (0, "")
        self.pr()
        self.assertEqual(self.state(), f"open {CID} {self.URL}")

    def test_an_unreadable_head_waits_with_one_line(self):
        del self.product.heads[BRANCH]
        self.pr()
        self.assertEqual((self.runs, len(self.logged())), ([], 1))


class NoRun(Delivered):
    """No run of card-<id> to tell: the failure goes up as bin/land's do (_tick_escalate: the governor, or the Board Master)."""
    RUN = False

    def test_the_failure_is_mailed_to_the_governor_once_per_head(self):
        self.fails(*TEST)
        self.pr()
        self.pr()
        self.assertEqual(self.told(), [])
        self.assertEqual(list(self.mails()), [f"pr-{CID}-{HEAD[:12]}.md"])
        self.assertIn("tests", next(iter(self.mails().values())))

    def test_a_board_without_a_board_master_goes_to_the_governor_even_when_the_boardmaster_holds_the_escalations(self):
        self.fails(*TEST)
        h = self.beat(conf='SUP_BM="on" SUP_BM_ACTS="talk"\n')
        h._ports.supervision = Supervision(self.home, self.store, self.svc._settings, h._ports.cards, self.svc, clock=lambda: self.now)
        h.step("pr")
        inbox = sorted((self.home / "runtime/supervision/inbox/boardmaster").glob("*.md"))
        self.assertEqual((list(self.mails()), len(inbox)), ([f"pr-{CID}-{HEAD[:12]}.md"], 0))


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

    def test_c14_the_landing_of_a_rebased_card_drains_card_id_and_leaves_its_rebase_session_alone(self):
        """docs/operating/session-module.md § 17.1: after a card-rebase-<id> moved the head, the landing tells card-<id> and closes it as
        a drain (`delivered`); card-rebase-<id> is not told, not stopped, and no identity of it is closed."""
        self.ready()
        self.run_of_card()
        self.run_answer = (2, "bin/land: refused (conflict)\n")
        self.land()
        [rebase] = self.rebases()
        self.rebase_ends()
        self.git_.heads[SLUG], self.git_.ahead["b" * 40] = "b" * 40, 1
        self.run_answer = (0, "bin/land: landed\n")
        self.land()
        launches = [l for l, _ in self.agent.launches]
        self.assertEqual([self.record(l.id)["role"] for l in launches], [f"card-rebase-{CID}", f"card-{CID}"])
        self.assertIn("landed (exit 0)", launches[-1].prompt_file.read_text())
        self.assertEqual(self.record(launches[-1].id)["resumed_from"], "r1")
        doc = json.loads((self.home / f"memory/log/identities/card-{CID}.json").read_text())
        self.assertEqual((doc["state"], doc["closing"]["reason"]), ("closing", "delivered"))
        self.assertEqual((self.record(rebase.id)["status"], self.agent.stopped), ("done", []))
        idents = self.home / "memory/log/identities"
        self.assertEqual(sorted(p.name for p in idents.rglob(f"card-rebase-{CID}*")), [])
        self.assertFalse((self.home / f"runtime/land.rebase/{SLUG}").exists())

    def test_a_landing_removes_the_rebase_state(self):
        self.ready()
        self.run_of_card()
        self.put(f"runtime/land.rebase/{SLUG}", f"1 {'b' * 40}\n")
        self.land()
        self.assertFalse((self.home / f"runtime/land.rebase/{SLUG}").exists())


class Closure(Orchestrated):
    """Slice 1 of docs/operating/session-module.md (C5): the landing is told to card-<id> through Identities, then its session closes
    as a drain: the run that carries « landed » ends, and the next cards step finds it closed for good."""

    def closed(self):
        p = self.home / f"memory/log/identities/closed/card-{CID}.json"
        return json.loads(p.read_text()) if p.exists() else None

    def test_c5_a_landing_closes_the_session_once_its_last_turn_is_over(self):
        self.ready()
        self.run_of_card()
        self.land()
        [(resume, _)] = self.agent.launches
        self.assertIn("landed (exit 0)", resume.prompt_file.read_text())
        doc = json.loads((self.home / f"memory/log/identities/card-{CID}.json").read_text())
        self.assertEqual((doc["state"], doc["closing"]["reason"], doc["closing"]["note"]), ("closing", "delivered", f"bin/land {SLUG} ok"))
        self.agent.finish(resume.id, result="updated")
        self.svc.wait(resume.id)
        self.put("core/prompts/orchestrator.md", "You run card {{CARD_ID}}.\n")
        self.beat().step("cards")
        self.assertEqual(self.closed()["closed"]["reason"], "delivered")
        self.assertIn(f"cards: {CID} closed (delivered)", self.log())
        self.assertEqual(len(self.agent.launches), 1)

    def test_what_land_says_to_a_closed_session_is_escalated_not_told(self):
        self.ready()
        self.run_of_card()
        self.put(f"memory/log/identities/closed/card-{CID}.json",
                 {"v": 1, "name": f"card-{CID}", "role": f"card-{CID}", "thread": "", "state": "closed", "created_at": "x", "created_by": "tick",
                  "charter": {}, "keys": [], "lineage": [], "closing": None,
                  "closed": {"at": "2026-11-03T12:00:00+01:00", "by": "tick", "reason": "abandoned", "note": ""}})
        self.run_answer = (2, "bin/land: refused (conflict)\n")
        self.land()
        self.assertEqual(self.told(), [])
        self.assertEqual(list(self.mails()), [f"land-{SLUG}.md"])


CLOSED_DOC = {"v": 1, "name": f"card-{CID}", "role": f"card-{CID}", "thread": "", "state": "closed", "created_at": "x", "created_by": "tick",
              "charter": {}, "keys": [], "lineage": [], "closing": None,
              "closed": {"at": "2026-11-03T12:00:00+01:00", "by": "tick", "reason": "abandoned", "note": ""}}


class ContextClosure(Delivered):
    """Slice 1 beside main's step pr (a context card, Tempo): what the step says goes to card-<id> through Identities, a PR opened
    is not a delivery (the session stays open: the Director merges on GitHub, nothing closes it `delivered`), and a closed
    session is never resumed for it: the word goes up as land's do."""

    def ident(self, closed=False):
        p = self.home / "memory/log/identities" / ("closed" if closed else "") / f"card-{CID}.json"
        return json.loads(p.read_text()) if p.exists() else None

    def test_c17_the_open_pr_is_told_through_the_identity_and_closes_nothing(self):
        self.pr()
        [text] = self.told()
        self.assertIn(self.URL, text)
        self.assertEqual((self.ident()["state"], self.ident()["closing"], self.ident(closed=True)), ("open", None, None))
        self.settle()
        self.land()                                   # step land: a context card is neither landed nor closed there
        self.assertEqual((self.ident()["state"], len(self.told())), ("open", 1))

    def test_c17_a_failure_for_a_closed_session_is_escalated_not_told(self):
        self.put(f"memory/log/identities/closed/card-{CID}.json", CLOSED_DOC)
        self.fails(*TEST)
        self.pr()
        self.assertEqual(self.told(), [])
        self.assertEqual(list(self.mails()), [f"pr-{CID}-{HEAD[:12]}.md"])

    def test_c17_the_open_pr_for_a_closed_session_is_escalated_not_told(self):
        self.put(f"memory/log/identities/closed/card-{CID}.json", CLOSED_DOC)
        self.pr()
        self.assertEqual(self.told(), [])
        self.assertEqual(list(self.mails()), [f"pr-{CID}.md"])
        self.assertIn(self.URL, self.mails()[f"pr-{CID}.md"])


class Routed(Orchestrated):
    """SUP-14: with SUP_BM on and SUP_BM_ACTS talk, what bin/land or the gates say about an orchestrated card with no run of
    card-<id> is one message in the Board Master's inbox, no governor mail; the hold keeps its path."""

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

    def test_a_hold_keeps_the_governor_mail(self):
        self.ready()
        self.put(f"runtime/land.hold/{SLUG}", "")
        self.land()
        self.assertIn(f"held-{SLUG}.md", list(self.mails()))
        self.assertEqual(self.bm_inbox(), [])


if __name__ == "__main__":
    unittest.main()
