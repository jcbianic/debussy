"""Heartbeat (bin/tick's ported steps): what each step reads and writes, its tick.log lines, its mails, and the dry run's
lines. Fakes: the services are the real ones on a throwaway home (FakeAgent, FakeChannel); git, the scripts the steps start,
the quota and the notices are scripted. No subprocess, no clock, no sleep."""
import io
import json
import os
import sys
import time
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.channel_fake import FakeChannel  # noqa: E402
from guildery.repository.git import GitError  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import PARIS  # noqa: E402
from guildery.service._tick_pass import Pass, Ports  # noqa: E402
from guildery.service._usage import UsageReport  # noqa: E402
from guildery.service.card_journal import CardJournal  # noqa: E402
from guildery.service.converse import ConverseError, Spawned, Turn  # noqa: E402
from guildery.service.heartbeat import STOP, Heartbeat  # noqa: E402
from guildery.service.identities import Identities  # noqa: E402
from guildery.service.talk import Talk  # noqa: E402
from tests.guildery.test_sessions import CONF, NOW, Case  # noqa: E402

ROSTER = {"departments": [{"id": "governor", "name": "Maestro"}, {"id": "product", "name": "Produit"}, {"id": "qa", "name": "QA"}]}
HEAD = "a" * 40


class FakeGit:
    """The home's repository: its improve-* branches (slug -> head), how far each is ahead of main, its patch id."""

    def __init__(self):
        self.heads: dict[str, str] = {}
        self.ahead: dict[str, int] = {}
        self.patch = "p1"

    def read(self, *args: str) -> str:
        if args[0] == "for-each-ref":
            return "\n".join(f"{s} {h}" for s, h in self.heads.items())
        if args[0] == "rev-list":
            return str(self.ahead.get(args[2].split("..")[1], 0))
        if args[0] == "rev-parse":
            slug = args[-1].removeprefix("refs/heads/")
            if slug not in self.heads:
                raise GitError("no ref")
            return self.heads[slug]
        if args[0] == "patch-id":
            return self.patch
        raise GitError(args[0])


class FakeConverse:
    def __init__(self):
        self.turns, self.committees, self.rc, self.err = [], [], 0, ""

    def turn(self, agent, thread):
        self.turns.append((agent, thread))
        if agent == "ghost":
            raise ConverseError("unknown agent: ghost", 2)
        return Turn(True, self.rc, "0123abcd-1111\n" if self.rc == 0 else "", self.err)

    def current(self, subject):
        return subject

    def history(self, thread, last=12):
        return f"(history of {thread}, {last})\n"

    def pending(self):
        return "(pending)\n"

    def committee(self, path):
        self.committees.append(Path(path).name)
        return Spawned(0, "cafe0000\n", "")


BASE = CONF + 'GOVERNOR_TURNS_MAX="3" SWEEP_MIN_INTERVAL_MIN="5" DRIVE_EVERY_MIN="4"\n'


class Beat(Case):
    def session(self, id, role, thread, started, **kw):
        rec = {"id": id, "role": role, "agent": "claude", "model": "claude-sonnet-5-5", "status": "done", "started_at": started.astimezone(PARIS).isoformat(timespec="seconds"),
               "session": id, "cwd": "/x", "title": "t", "scope": {}, "worker": False, "pid": 1, "transcript": None, **kw}
        if thread:
            rec["thread"] = thread
        self.put(f"runtime/sessions/{id}.json", rec)

    def setUp(self):
        super().setUp()
        self.out = io.StringIO()
        self.git_ = FakeGit()
        self.conv = FakeConverse()
        self.due_runs = []
        self.runs, self.bg, self.notices, self.verified, self.woken, self.drained = [], [], [], [], [], []
        self.run_answer, self.notify_ok, self.report = (0, "landed\n"), True, UsageReport({"x": 1}, 0, "10 % utilisés")
        self.verify_rc = 0
        self.put("departments/roster.json", ROSTER)
        for d in ("bridge/inbox/processed", "bridge/outbox/sent", "runtime/mailboxes/governor", "runtime/logs"):
            (self.home / d).mkdir(parents=True, exist_ok=True)

    # the service under test, on the throwaway home
    def beat(self, *, dry=False, followup=False, conf: str = "", tick_at: int | None = None) -> Heartbeat:
        self.build(BASE + conf)
        settings = Settings.load(self.home, {}, now=NOW.timestamp())
        self.channel, self.push = FakeChannel(), FakeChannel()
        talk = Talk(self.store, settings, self.svc, self.channel, home=self.home, push=self.push, clock=lambda: self.now)
        p = Pass(home=self.home, code=self.home, bin_dir=self.home / "bin", settings=settings, store=self.store, out=self.out,
                 tick_at=int(NOW.timestamp()) if tick_at is None else tick_at, dry=dry, followup=followup, clock=lambda: self.now)
        self.pass_ = p

        def run(argv, extra=None):
            if argv[1:] == ["--due"]:      # step 2c's `bin/land --due`, before any landing: counted apart
                self.due_runs.append(argv)
                return 0, ""
            self.runs.append((argv, extra))
            return self.run_answer

        def verify(task):
            self.verified.append(task)
            return self.verify_rc

        def notify(text):
            self.notices.append(text)
            return self.notify_ok

        def wake(department, thread, session, text):
            self.woken.append((department, thread, session, text))
            return ""

        ports = Ports(sessions=self.svc, talk=talk, converse=self.conv, git=self.git_, run=run,
                      background=lambda argv, log: self.bg.append((argv, log)), verify=verify, notify=notify,
                      usage=lambda: self.report, wake=wake, drain=lambda **kw: self.drained.append(kw))
        ports.identities = Identities(self.svc, self.store, settings, home=self.home, clock=lambda: self.now)
        return Heartbeat(p, ports)

    def log(self) -> list[str]:
        p = self.home / "runtime/logs/tick.log"
        lines = p.read_text().splitlines() if p.exists() else []
        return [line.split(" ", 1)[1] for line in lines if line[:4].isdigit()]   # a line a child wrote has no stamp

    def dry_lines(self) -> list[str]:
        return self.out.getvalue().splitlines()

    def mails(self) -> dict[str, str]:
        return {p.name.split("-", 1)[1]: p.read_text() for p in sorted((self.home / "runtime/mailboxes/governor").glob("*.md"))}


class Reconcile(Beat):
    def test_a_session_whose_process_died_is_lost_and_said(self):
        self.put("runtime/sessions/s1.json", {"id": "s1", "role": "dept-qa", "status": "running", "started_at": "2026-11-03T10:00:00+01:00",
                                              "pid": 99999, "cwd": "/x", "agent": "claude", "model": "m", "title": "t", "session": "s1"})
        self.beat().step("reconcile")
        self.assertEqual(self.log(), ["lost s1"])
        self.assertEqual(self.record("s1")["status"], "lost")

    def test_the_dry_run_names_the_act(self):
        self.beat(dry=True).step("reconcile")
        self.assertEqual(self.dry_lines(), ["1 reconcile: always", "    act: bin/guildery reconcile"])


class Observe(Beat):
    CONF = 'SWEEP_MIN_INTERVAL_MIN="5"\n'

    def test_the_pr_pass_is_due_when_the_stamp_is_missing_or_old(self):
        hb = self.beat(conf=self.CONF)
        hb.step("observe")
        self.assertEqual(self.bg[0][0], ["nohup", str(self.home / "bin/observe")])
        stamp = self.home / "runtime/observe-gh.last"
        self.assertEqual(int(stamp.stat().st_mtime), int(NOW.timestamp()))
        hb = self.beat(conf=self.CONF, tick_at=int(NOW.timestamp()) + 60)   # one minute later: files only
        hb.step("observe")
        self.assertEqual(self.bg[1][0], ["nohup", str(self.home / "bin/observe"), "--no-gh"])
        hb = self.beat(conf=self.CONF, tick_at=int(NOW.timestamp()) + 300)
        hb.step("observe")
        self.assertEqual(self.bg[2][0], ["nohup", str(self.home / "bin/observe")])

    def test_the_dry_run_touches_and_starts_nothing(self):
        self.beat(dry=True, conf=self.CONF).step("observe")
        self.assertEqual(self.dry_lines(), ["1b observe: files and PRs (the PR pass is due, every 5 min)",
                                            "    act: touch -d @<tick> runtime/observe-gh.last", f"    act: nohup bin/observe &"])
        self.assertEqual((self.bg, (self.home / "runtime/observe-gh.last").exists()), ([], False))


class Verify(Beat):
    def test_the_three_jobs_run_and_a_failure_is_one_line(self):
        self.verify_rc = 1
        self.beat().step("verify")
        self.assertEqual(self.verified, ["kick", "import-full", "auto-scan"])
        self.assertEqual(self.log(), ["verify kick failed (see verify.log)", "verify import-full failed (see verify.log)",
                                      "verify auto-scan failed (see verify.log)"])

    def test_the_module_off_runs_nothing(self):
        self.beat(conf='MODULES_OFF="verify"\n').step("verify")
        self.assertEqual((self.verified, self.log()), ([], ["no verify: module off (MODULES_OFF)"]))


class Route(Beat):
    def test_the_director_message_goes_to_its_box_and_is_logged(self):
        self.put("bridge/inbox/hello.md", "---\nfrom: director\nto: product\nthread: dept-product\n---\nBonjour\n")
        self.beat().step("route")
        self.assertTrue((self.home / "bridge/inbox/to-product/hello.md").exists())
        self.assertEqual(self.log(), ["routed hello.md → product"])

    def test_the_dry_run_lists_the_acts_and_moves_nothing(self):
        self.put("bridge/inbox/hello.md", "---\nfrom: director\nto: product\nthread: dept-product\n---\nBonjour\n")
        self.beat(dry=True).step("route")
        self.assertEqual(self.dry_lines(), ["2 route: each bridge/inbox/*.md to its agent's box", "    act: mkdir -p bridge/inbox/to-product",
                                            "    act: mv bridge/inbox/hello.md bridge/inbox/to-product/", "    log: routed hello.md → product"])
        self.assertTrue((self.home / "bridge/inbox/hello.md").exists())


class Flush(Beat):
    def reply(self, name, **meta):
        head = "".join(f"{k}: {v}\n" for k, v in meta.items())
        self.put(f"bridge/outbox/{name}", f"---\n{head}---\nOK\n")
        os.utime(self.home / f"bridge/outbox/{name}", (NOW.timestamp(), NOW.timestamp()))

    def test_a_console_reply_is_filed_and_a_discord_one_sent(self):
        self.reply("a.md", **{"from": "governor", "thread": "dept-governor", "channel": "console"})
        self.reply("b.md", **{"from": "governor", "thread": "dept-governor"})
        self.beat().step("flush")
        self.assertEqual(sorted(p.name for p in (self.home / "bridge/outbox/sent").glob("*.md")), ["a.md", "b.md"])
        self.assertEqual(len(self.channel.sent), 1)
        self.assertEqual(sorted(self.log()), ["filed a.md (console thread)", "sent b.md"])

    def test_discord_module_off_is_said_and_the_reply_filed(self):
        self.reply("b.md", **{"from": "governor", "thread": "dept-governor"})
        self.beat(conf='MODULES_OFF="discord"\n').step("flush")
        self.assertEqual(self.log(), ["no discord: module off (MODULES_OFF)", "filed b.md (discord off)"])
        self.assertEqual((len(self.channel.sent), len(self.push.sent)), (0, 1))

    def test_an_objection_wakes_product_from_the_voices_session_and_a_refusal_is_logged(self):
        self.session("s-voice", "dept-qa", "scope-1.0.0", NOW - timedelta(hours=1), scope={"dept": "qa"})
        self.reply("v.md", **{"from": "qa", "thread": "scope-1.0.0", "objection": "yes", "channel": "console"})
        self.beat().step("flush")
        self.assertEqual(self.woken, [("product", "scope-1.0.0", "s-voice", "qa conteste ta proposition (sa réponse est dans le fil) : tour de synthèse.")])
        self.assertIn("objection: qa in scope-1.0.0, product woken", self.log())

    def test_the_dry_run_shows_the_wake_and_the_sends_but_sends_nothing(self):
        self.session("s-voice", "dept-qa", "scope-1.0.0", NOW - timedelta(hours=1), scope={"dept": "qa"})
        self.reply("v.md", **{"from": "qa", "thread": "scope-1.0.0", "objection": "yes", "channel": "console"})
        self.reply("b.md", **{"from": "governor", "thread": "dept-governor"})
        self.beat(dry=True).step("flush")
        text = self.out.getvalue()
        self.assertIn("    act: env GUILDERY_SESSION_ID=s-voice bin/guildery send product --thread scope-1.0.0 qa conteste", text)
        self.assertIn("    act: bin/notify\n    act: mv bridge/outbox/b.md bridge/outbox/sent/\n    log: sent b.md", text)
        self.assertEqual((self.woken, self.channel.sent, len(list((self.home / "bridge/outbox").glob("*.md")))), ([], [], 2))


class Land(Beat):
    SLUG = "improve-2026-11-03-d1"

    def setUp(self):
        super().setUp()
        self.git_.heads[self.SLUG], self.git_.ahead[HEAD] = HEAD, 1
        self.n = 0
        self.ready(self.SLUG)

    def beat(self, **kw):
        h = super().beat(**kw)
        h._ports.cards = CardJournal(self.home, self.store, self.svc._settings, self.git_, clock=lambda: self.now)
        return h

    def ready(self, slug):
        """The journal of improve-<id>'s card says ready: the only thing that lands a branch."""
        path = self.home / f"memory/log/cards/{slug.removeprefix('improve-')}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        for kind, sender, fields in (("armed", "engine", {"mode": "orchestrated", "idea": "x", "context": ""}),
                                     ("frame", "orchestrator", {"file": "f", "title": "t", "questions": []}),
                                     ("answer", "director", {"verdict": "go"}),
                                     ("build", "orchestrator", {"worktree": f".worktrees/{slug}", "branch": slug}), ("ready", "orchestrator", {})):
            self.n += 1
            at = (self.now + timedelta(seconds=self.n)).isoformat(timespec="seconds")
            with open(path, "a") as fh:
                fh.write(json.dumps({"at": at, "from": sender, "kind": kind, **fields}) + "\n")

    def land(self, **kw):
        hb = self.beat(**kw)
        hb.step("land")
        return hb

    def test_every_pass_asks_for_the_whole_suite_due_except_a_dry_run_or_a_followup(self):
        self.land()
        self.assertEqual(self.due_runs, [[str(self.home / "bin/land"), "--due"]])
        self.land(dry=True)
        self.land(followup=True)
        self.assertEqual(len(self.due_runs), 1)

    def test_a_ready_branch_ahead_of_main_lands_with_no_lock_wait_and_leaves_no_state(self):
        self.put(f"runtime/land/{self.SLUG}", f"3 {'b' * 40} 2\n")
        self.land()
        self.assertEqual(self.runs, [([str(self.home / "bin/land"), self.SLUG], {"LAND_LOCK_WAIT_S": "0"})])
        self.assertFalse((self.home / f"runtime/land/{self.SLUG}").exists())
        self.assertEqual(self.log()[-1], f"land: 1 landed ({self.SLUG} exit 0), 0 more ready")
        self.assertIn("    landed", (self.home / "runtime/logs/tick.log").read_text())

    def test_a_refusal_is_one_mail_per_head_and_exit_1_is_retried(self):
        self.run_answer = (2, "bin/land: refused (conflict)\nmore\n")
        self.land()
        self.assertEqual((self.home / f"runtime/land/{self.SLUG}").read_text(), f"2 {HEAD} 0\n")
        [(name, text)] = self.mails().items()
        self.assertEqual(name, f"land-{self.SLUG}.md")
        self.assertEqual(text, f"from: land\n\n`bin/land {self.SLUG}` refused, exit 2, at {HEAD[:12]}: bin/land: refused (conflict)\n\n"
                               "Rebase or fix the branch in its worktree and commit: the tick leaves this head alone until the branch moves, then lands the new one.\n")
        self.land()   # same head: left alone
        self.assertEqual(len(self.runs), 1)
        (self.home / f"runtime/land/{self.SLUG}").write_text(f"1 {HEAD}\n")   # exit 1: tried again
        self.land()
        self.assertEqual(len(self.runs), 2)
        self.assertEqual(len(self.mails()), 1)

    def test_exit_3_is_retried_twice_on_the_same_head_before_the_governor_is_mailed(self):
        self.run_answer = (3, "bin/land: refused (tests failed)\n")
        self.land()
        self.land()
        self.assertEqual(self.mails(), {})   # two runs, still no mail
        self.assertEqual((self.home / f"runtime/land/{self.SLUG}").read_text(), f"3 {HEAD} 1\n")
        self.land()
        self.assertEqual(len(self.runs), 3)
        self.assertEqual((self.home / f"runtime/land/{self.SLUG}").read_text(), f"3 {HEAD} 2\n")
        self.assertEqual(list(self.mails()), [f"land-{self.SLUG}.md"])
        self.land()   # retries spent: left alone until the branch moves
        self.assertEqual(len(self.runs), 3)

    def test_exit_4_is_one_notice_to_the_director_not_a_mail(self):
        self.run_answer = (4, "bin/land: home dirty\n")
        self.land()
        self.assertEqual(len(self.notices), 1)
        self.assertIn("refusé, code 4 : bin/land: home dirty", self.notices[0])
        self.assertEqual(self.mails(), {})

    def test_a_branch_is_left_alone_while_its_card_runs_or_when_it_is_not_ahead(self):
        self.session("r2", f"card-{self.SLUG.removeprefix('improve-')}", "", NOW - timedelta(hours=1), status="running")
        self.land()
        self.put("runtime/sessions/r2.json", {**self.record("r2"), "status": "done"})
        self.git_.ahead[HEAD] = 0
        self.land()
        self.assertEqual(self.runs, [])

    def test_a_done_improve_run_with_no_journal_is_not_landed(self):
        other = "improve-2026-11-03-d9"
        self.git_.heads[other], self.git_.ahead["d" * 40] = "d" * 40, 1
        self.session("r8", other, "", NOW - timedelta(hours=2), status="done")
        self.land()
        self.assertEqual([argv[1] for argv, _ in self.runs], [self.SLUG])
        self.assertNotIn(f"land: {other} next, 0 more ready", self.log())

    def test_a_held_branch_mails_the_governor_once_per_head(self):
        self.put(f"runtime/land.hold/{self.SLUG}", "")
        self.land()
        self.land()
        self.assertEqual(self.runs, [])
        [(name, text)] = self.mails().items()
        self.assertEqual(name, f"held-{self.SLUG}.md")
        self.assertIn(f"{self.SLUG} is done, held for your review at {HEAD[:12]}", text)
        self.assertEqual((self.home / f"runtime/land.hold/{self.SLUG}").read_text().strip(), HEAD)

    def card(self, **proposal):
        self.put("memory/log/proposals/x.json", {"proposals": [{"id": self.SLUG.removeprefix("improve-"), **proposal}]})
        self.put("core/etc/proofs.json", {"version": 1, "types": []})

    def test_a_card_that_asks_for_a_proof_waits_for_it_with_one_mail(self):
        self.card(proof={"types": ["capture"]})
        self.land()
        self.land()
        self.assertEqual(self.runs, [])
        self.assertEqual(list(self.mails()), [f"proof-{self.SLUG}.md"])
        self.assertIn("land: improve-2026-11-03-d1 waits for its proof, notified", self.log())
        self.put(f"bridge/review/{self.SLUG}.md", "# preuve\n")
        self.land()
        self.assertEqual(len(self.runs), 1)

    def test_a_ux_card_lands_once_validated_whatever_changed_after(self):
        self.card(kind="ux")
        self.put(f"bridge/review/{self.SLUG}.md", "# preuve\n")
        self.land()
        self.assertEqual((self.runs, self.log()), ([], [f"land: {self.SLUG} waits for the Director's validation (À valider)"]))
        self.land()
        self.assertEqual(len(self.log()), 1)   # once per head
        self.put(f"runtime/land.valid/{self.SLUG}", "an older patch\n")   # a rebase since changed the patch id: still validated
        self.land()
        self.assertEqual(len(self.runs), 1)

    def test_the_longest_waiting_goes_first_and_the_others_are_counted(self):
        other = "improve-2026-11-03-d2"
        self.git_.heads[other], self.git_.ahead["c" * 40] = "c" * 40, 1
        self.ready(other)
        self.put(f"runtime/land/{self.SLUG}", f"1 {'b' * 40}\n")
        os.utime(self.home / f"runtime/land/{self.SLUG}", (NOW.timestamp(), NOW.timestamp()))
        self.land()
        self.assertEqual(self.runs[0][0][1], other)   # never tried (0) before the one refused with exit 1
        self.assertIn(f"land: 1 landed ({other} exit 0), 1 more ready", self.log())

    def test_followup_and_no_improve_skip_it_with_their_step_line(self):
        self.land(followup=True)
        self.put("operating/NO_IMPROVE", "Debussy\n")
        hb = self.land(dry=True)
        self.assertEqual((self.runs, self.dry_lines()), ([], ["2c land: skipped (operating/NO_IMPROVE)"]))
        self.assertFalse((self.home / "runtime/land.hold").exists())
        _ = hb

    def test_the_dry_run_names_the_branch_it_would_land(self):
        self.beat(dry=True).step("land")
        self.assertEqual(self.dry_lines(), ["2c land: the longest-waiting ready improve-* branch", "    act: mkdir -p runtime/land",
                                            f"    act: bin/land {self.SLUG}", f"    log: land: {self.SLUG} next, 0 more ready"])
        self.assertEqual(self.runs, [])


class Pause(Beat):
    def test_the_kill_switch_ends_the_pass_and_writes_the_factory_view(self):
        self.put("operating/PAUSE", "Director: pause\n")
        self.assertTrue(self.beat().step("pause"))
        self.assertEqual(self.log(), ["paused"])
        state = json.loads((self.home / "runtime/drive/state.json").read_text())
        self.assertEqual((state["decision"], state["reason"], state["pace_rc"], state["workers"], state["mail"]), ("paused", "Director: pause", None, 0, 0))
        self.assertEqual(state["budget"], {"week": {"mode": "normal", "until": ""}, "five_hour": {"mode": "normal", "until": ""}})

    def test_the_hard_stop_file_ends_it_too_and_no_switch_goes_on(self):
        self.put("runtime/quota.hardstop", "quota hard-stop: 96 %\n")
        self.assertTrue(self.beat().step("pause"))
        self.assertEqual(self.log(), ["stopped: quota hard-stop"])
        os.remove(self.home / "runtime/quota.hardstop")
        hb = self.beat(dry=True)
        self.assertFalse(hb.step("pause"))
        self.assertEqual(self.dry_lines(), ["3 pause: no operating/PAUSE"])

    def test_no_build_is_told_to_the_bash_that_follows(self):
        self.put("operating/NO_BUILD", "")
        hb = self.beat()
        hb.step("build")
        self.assertEqual(hb.exports(), "no_build=1\n")


class Quota(Beat):
    def quota(self, rc: int, summary="12 % utilisés", **kw):
        self.report = UsageReport({"x": 1} if rc != 4 else None, rc, summary)
        hb = self.beat(**kw)
        return hb, hb.step("quota")

    def test_on_pace_goes_on_and_tells_its_figures(self):
        hb, stop = self.quota(0)
        self.assertFalse(stop)
        self.assertEqual(hb.exports(), "pace='12 % utilisés'\nrc=0\n")

    def test_the_weekly_cap_writes_the_hard_stop_notifies_and_ends_the_pass(self):
        _, stop = self.quota(3, "96 % utilisés\nfetch failed")
        self.assertTrue(stop)
        self.assertEqual((self.home / "runtime/quota.hardstop").read_text(), "quota hard-stop: 96 % utilisés · fetch failed\n")
        self.assertIn("⛔ Guildery stopped — weekly quota ≥ 95%", self.notices[0])
        self.assertEqual(self.log(), ["hard-stop 96 % utilisés · fetch failed"])
        self.assertEqual(json.loads((self.home / "runtime/drive/state.json").read_text())["decision"], "hard-stop")

    def test_the_five_hour_window_holds(self):
        _, stop = self.quota(2)
        self.assertTrue(stop)
        self.assertEqual(self.log(), ["hold: 5h window over its hold threshold (12 % utilisés)"])

    def test_an_unknown_quota_stops_and_notifies_once_an_hour(self):
        _, stop = self.quota(4, "quota unknown (x)")
        self.assertTrue(stop)
        self.assertEqual(len(self.notices), 1)
        _, stop = self.quota(4, "quota unknown (x)", tick_at=int(NOW.timestamp()) + 1800)
        self.assertTrue(stop)
        self.assertEqual(len(self.notices), 1)
        _, stop = self.quota(4, "quota unknown (x)", tick_at=int(NOW.timestamp()) + 3700)
        self.assertEqual(len(self.notices), 2)

    def test_an_unknown_quota_with_an_allow_list_goes_on_to_the_turns_only(self):
        hb, stop = self.quota(4, "quota unknown (x)", conf='QUOTA_UNKNOWN_ALLOW="thread"\n')
        self.assertFalse(stop)
        self.assertIn("quota_unknown=1\n", hb.exports())
        state = json.loads((self.home / "runtime/drive/state.json").read_text())
        self.assertTrue(state["reason"].endswith("; allowed: thread"))

    def test_a_notice_that_fails_is_a_log_line_not_a_crash(self):
        self.notify_ok = False
        self.quota(3)
        self.assertIn("hard-stop: notify failed", self.log())


class Dispatch(Beat):
    def box(self, agent, name, thread, age=0):
        p = self.put(f"bridge/inbox/to-{agent}/{name}.md", f"---\nthread: {thread}\n---\nhi\n")
        t = (NOW - timedelta(seconds=age)).timestamp()
        os.utime(self.home / f"bridge/inbox/to-{agent}/{name}.md", (t, t))
        return p

    def test_a_department_gets_one_turn_on_its_oldest_thread_and_does_not_get_it_twice(self):
        self.box("product", "a", "dept-product", 120)
        self.box("product", "b", "scope-1.0.0", 60)
        self.beat().step("dispatch")
        self.assertEqual(self.conv.turns, [("product", "dept-product")])
        seen = (self.home / "runtime/to-product.spawned").read_text().splitlines()
        self.assertEqual(seen, [str(self.home / "bridge/inbox/to-product/a.md")])
        self.assertEqual(self.log(), ["converse product dept-product → 0123abcd-1111"])
        self.beat().step("dispatch")   # a is seen: b's turn
        self.assertEqual(self.conv.turns[-1], ("product", "scope-1.0.0"))

    def test_a_running_session_of_the_department_holds_its_turn(self):
        self.box("product", "a", "dept-product")
        self.session("s1", "dept-product", "dept-product", NOW, status="running")
        self.beat().step("dispatch")
        self.assertEqual(self.conv.turns, [])

    def test_the_governor_gets_a_turn_per_thread_up_to_the_cap_and_none_during_its_ops_wake(self):
        for i, th in enumerate(("t1", "t2", "t3", "t4")):
            self.box("governor", th, f"issue-{i}", 100 - i)
        self.beat(conf='GOVERNOR_TURNS_MAX="2"\n').step("dispatch")
        self.assertEqual([t for _, t in self.conv.turns], ["issue-0", "issue-1"])
        self.session("ops", "governor", "", NOW, status="running")   # the ops wake: no thread
        self.conv.turns.clear()
        self.beat(conf='GOVERNOR_TURNS_MAX="2"\n').step("dispatch")
        self.assertEqual(self.conv.turns, [])

    def test_a_thread_already_running_is_skipped_and_counts_against_the_cap(self):
        self.box("governor", "t1", "issue-0", 100)
        self.box("governor", "t2", "issue-1", 90)
        self.session("s1", "governor", "issue-0", NOW, status="running")
        self.beat(conf='GOVERNOR_TURNS_MAX="2"\n').step("dispatch")
        self.assertEqual([t for _, t in self.conv.turns], ["issue-1"])

    def test_a_failed_turn_is_one_line_and_the_messages_are_still_marked_seen(self):
        self.box("product", "a", "dept-product")
        self.conv.rc, self.conv.err = 1, "boom\n"
        self.beat().step("dispatch")
        self.assertEqual(self.log(), ["converse product dept-product failed rc=1"])
        self.assertIn("boom", (self.home / "runtime/logs/tick.log").read_text())
        self.assertTrue((self.home / "runtime/to-product.spawned").read_text().strip())

    def test_a_committee_runs_one_convocation_at_a_time(self):
        self.box("committee", "c1", "x", 100)
        self.box("committee", "c2", "x", 50)
        self.beat().step("dispatch")
        self.assertEqual(self.conv.committees, ["c1.md"])
        self.assertEqual(self.log(), ["committee c1.md → cafe0000"])

    def test_the_dry_run_lists_the_turns_with_their_acts(self):
        self.box("governor", "t1", "dept-governor")
        self.beat(dry=True).step("dispatch")
        self.assertEqual(self.dry_lines(), [
            "4b dispatch: per department, one turn on its oldest waiting message; governor, up to 3 on distinct threads",
            "    act: touch runtime/to-governor.spawned", "    act: bin/converse governor dept-governor", "    log: converse governor dept-governor → ",
            "    act: write runtime/to-governor.spawned.tmp", "    act: mv runtime/to-governor.spawned.tmp runtime/to-governor.spawned"])
        self.assertEqual((self.conv.turns, (self.home / "runtime/to-governor.spawned").exists()), ([], False))


class Spawn(Beat):
    def test_the_drain_runs_under_the_quota_of_this_pass_and_a_dry_run_numbers_its_lines(self):
        self.report = UsageReport({"x": 1}, 1, "ahead")
        hb = self.beat()
        hb.step("quota")
        hb.step("spawn-queue")
        self.assertEqual(self.drained[0]["usage_rc"](), 1)
        hb = self.beat(dry=True)
        hb.step("spawn-queue")
        self.drained[1]["say"]("spawn-queue: empty")
        self.drained[1]["say"]("    act: x")
        self.assertEqual(self.dry_lines(), ["4 spawn-queue: empty", "    act: x"])


class Run(Beat):
    def test_a_step_that_crashes_is_a_log_line_and_the_next_one_runs(self):
        hb = self.beat()
        self.git_.read = None   # land crashes on its first git read... and verify still runs
        self.session("r1", "improve-x", "", NOW, status="done")
        self.git_.heads["improve-x"] = HEAD
        self.assertFalse(hb.run(["land", "verify"]))
        self.assertTrue(self.log()[0].startswith("land step failed: "))
        self.assertEqual(self.verified, ["kick", "import-full", "auto-scan"])

    def test_the_run_stops_at_the_first_step_that_ends_the_pass(self):
        self.put("operating/PAUSE", "x\n")
        hb = self.beat()
        self.assertTrue(hb.run(["pause", "build", "verify"]))
        self.assertEqual(self.verified, [])

    def test_the_step_clock_tells_a_slow_step_at_the_next_one(self):
        hb = self.beat()
        hb.step("route")
        clock = self.home / "runtime/tick.step"
        clock.write_text(f"{int(time.time()) - 100}\t2 route\n")
        hb.step("flush")   # starting the next step settles the previous one: the stamp is far in the past
        self.assertTrue(any(line.startswith("step 2 route ") for line in self.log()))

    def test_an_unknown_step_is_an_error(self):
        with self.assertRaises(KeyError):
            self.beat().step("nope")

    def test_the_cli_exits_10_when_a_step_ends_the_pass_and_writes_the_exports(self):
        from guildery.api.cli import tick
        self.put("operating/PAUSE", "x\n")
        ctl = self.home / "ctl"
        rc = tick.main(["run=pause", f"ctl={ctl}"], home=self.home, heartbeat=self.beat())
        self.assertEqual((rc, STOP), (STOP, 10))
        self.assertEqual(tick.main(["run=nope"], home=self.home, heartbeat=self.beat()), 2)
        self.assertEqual(tick.main(["--bad"], home=self.home, heartbeat=self.beat()), 2)


if __name__ == "__main__":
    unittest.main()
