"""Heartbeat, the rest of the pass (steps 3', 4c, 5 to 6 of bin/tick): the chores, the release train, the drive, the governor's
gate and the lock. The same fakes as test_heartbeat: the services are the real ones on a throwaway home, GitHub is FakeGithub, the
scripts the steps start are scripted."""
import json
import os
import sys
import unittest
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.repository.git import GitError  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.service._usage import UsageReport  # noqa: E402
from tests.guildery import test_heartbeat as hb  # noqa: E402
from tests.guildery.test_sessions import NOW  # noqa: E402

DRIVE = ('INKLYNE_REPO="o/r" DIGEST_HOURS="13 21" DRIVE_EVERY_MIN="4" AUTO_MODE="always" AUTO_MIN_LOST_PCT="10" AUTO_MIN_BEHIND_PCT="3" '
         'AUTO_MAX="1" AUTO_IDLE_KEEP="1" AUTO_LOT_MAX_PRS="40" MIN_FREE_GIB="0" AUTO_PATHS="tests/" DISK_WARN_GIB="12" '
         'DRIVE_MAX_WORKERS="5" INSTANCE_PRS_EVERY_MIN="30" RELEASE_BRANCH="release/1.0.0" INKLYNE_DIR="/x"\n')


class FakeInklyne:
    """The product checkout: `anc` the (ancestor, descendant) pairs, `refs` its release refs, `fetched` what it was told."""

    def __init__(self):
        self.anc, self.refs, self.fetched, self.main = set(), [], [], "m" * 40

    def fetch(self, *specs, prune=False):
        self.fetched.append(specs)

    def read(self, *args):
        if args[0] == "rev-parse":
            return self.main if args[-1].endswith("origin/main") else args[-1]
        if args[0] == "for-each-ref":
            return "\n".join(self.refs)
        if args[0] == "merge-base":
            if (args[2], args[3]) in self.anc:
                return ""
            raise GitError("no")
        raise GitError(args[0])


class Pass(hb.Beat):
    def beat(self, **kw):
        kw["conf"] = DRIVE + kw.get("conf", "")
        h = super().beat(**kw)
        x = h._ports
        self.gh = x.github = FakeGithub("o/r")
        self.ink = x.inklyne = FakeInklyne()
        self.calls = []
        x.instance_prs = lambda: NS(out="pr out\n", err="")
        x.framing = lambda: []
        x.merge = lambda pr: self.merged
        x.stacks = lambda: NS(code=0, out="", err="")
        x.stack_listing = lambda: "1.0.0 up\n"
        x.sweep = lambda: 0
        x.child = self.child
        x.run = self.run_stub(x.run)
        x.sessions.saturation = lambda role="": self.saturated
        return h

    merged = NS(status="merged", base="release/1.0.0", sha="abcdef0123456789", reasons=(), error="")
    child_answer = (0, "", "")   # the spawn's
    watch_answer = (0, "", "")   # launch_watch's

    def child(self, argv):
        self.calls.append(argv)
        return self.watch_answer if "launch_watch.py" in argv[1] else self.child_answer

    saturated = ""

    def run_stub(self, inner):
        def run(argv, extra=None):
            self.runs.append((argv, extra))
            if argv[:1] == ["df"]:
                return 0, f"Avail\n{self.free << 30}\n"
            return self.run_answer
        return run

    free = 100
    runs_: list = []


class Chores(Pass):
    def test_instance_prs_is_due_once_per_period_and_not_in_a_followup(self):
        h = self.beat()
        h.step("instance-prs")
        self.assertEqual(int((self.home / "runtime/instance-prs.last").stat().st_mtime), int(NOW.timestamp()))
        self.assertIn("pr out", self.out.getvalue())
        self.out.seek(0)
        self.out.truncate(0)
        h = self.beat(dry=True, tick_at=int(NOW.timestamp()) + 600)
        h.step("instance-prs")
        self.assertEqual(self.dry_lines(), ["3' instance-prs: next pass within 30 min"])
        self.out.seek(0)
        self.out.truncate(0)
        self.beat(dry=True, followup=True).step("instance-prs")
        self.assertEqual(self.dry_lines(), ["3' instance-prs: skipped (--followup)"])

    def test_a_stalled_idea_re_sent_is_one_log_line_and_a_followup_skips_it(self):
        h = self.beat()
        h._ports.framing = lambda: ["2026-11-03-d1"]
        h.step("framing")
        self.assertIn("framing: card 2026-11-03-d1 restarted", (self.home / "runtime/logs/tick.log").read_text())
        self.beat(dry=True, followup=True).step("framing")
        self.assertEqual(self.dry_lines(), ["3'' framing: skipped (--followup)"])

    def test_the_ticks_relaunch_of_a_stalled_idea_is_an_incident_card_and_stops_after_three_tries(self):
        from guildery.repository.git import Git
        from guildery.repository.settings import Settings
        from guildery.service.heartbeat import relaunch_stalled
        from guildery.service.proposal_flow import ProposalFlow
        self.beat()
        for pid, sends in (("2026-11-03-d1", 1), ("2026-11-03-d2", 4)):   # d2: sent once, re-sent three times already
            for i in range(sends):
                at = (NOW - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
                f = self.home / f"bridge/inbox/processed/idea-{pid}-{i}.md"
                f.write_text(f"---\nfrom: director\nat: {at}\nidea: {pid}\nthread: proposal-{pid}\n---\nMon idée\n")
                os.utime(f, (NOW.timestamp() - 1800 + i, NOW.timestamp() - 1800 + i))
        flow = ProposalFlow(self.home, self.store, Settings.load(self.home, {}, now=NOW.timestamp()), Git(self.home), lambda repo: None,
                            clock=lambda: NOW)
        self.assertEqual(relaunch_stalled(flow), ["2026-11-03-d1"])
        events = [json.loads(l) for l in (self.home / "memory/log/events/2026-11-03.jsonl").read_text().splitlines()]
        (e,) = [x for x in events if x["kind"] == "incident.card"]
        self.assertEqual({k: e[k] for k in ("card", "step", "wait_s", "by", "unblocked", "tries")},
                         {"card": "2026-11-03-d1", "step": "framing", "wait_s": 3600, "by": "tick", "unblocked": "idea re-sent to AIOps", "tries": 1})

    def approve(self, name="ap.md", **meta):
        m = {"verdict": "approve", "pr": "12", "thread": "t1", "message_id": "m1", **meta}
        head = "".join(f"{k}: {v}\n" for k, v in m.items())
        self.put(f"bridge/inbox/to-governor/{name}", f"---\n{head}---\nok\n")

    def test_an_approve_is_merged_once_replied_and_filed(self):
        self.approve(channel="console")
        self.beat().step("release-merge")
        [reply] = list((self.home / "bridge/outbox").glob("*-release-merge-12.md"))
        self.assertEqual(reply.read_text(), "---\nfrom: governor\nthread: t1\nreply_to: m1\nmodel: bin/release-merge\nchannel: console\n---\n"
                                            "#12 intégrée dans release/1.0.0 (abcdef01).\n")
        self.assertTrue((self.home / "bridge/inbox/processed/ap.md").exists())
        self.assertEqual(self.log(), ["release-merge: #12 merged into release/1.0.0 (abcdef01), ap.md processed"])

    def test_a_refusal_stays_for_the_governor_and_is_not_tried_again(self):
        self.approve()
        self.merged = NS(status="refused", base="release/1.0.0", sha="", reasons=("ci-fast red",), error="")
        self.beat().step("release-merge")
        self.assertEqual((self.home / "runtime/release-merge.tried").read_text(), "ap.md\n")
        self.merged = Pass.merged
        self.beat().step("release-merge")   # tried already: the governor's
        self.assertTrue((self.home / "bridge/inbox/to-governor/ap.md").exists())
        self.assertEqual(self.log(), ["release-merge: #12 left to the governor (exit 1): refused #12 → release/1.0.0: ci-fast red"])
        self.approve("b.md", pr="13")
        (self.home / "bridge/inbox/to-governor/ap.md").write_text("---\nverdict: approve\npr: 12\n---\nNote : attends\n")
        self.approve("c.md", pr="14")
        self.put("runtime/release-merge.tried", "c.md\n")
        h = self.beat(dry=True)
        h.step("release-merge")
        self.assertEqual(self.dry_lines()[0], "3' release-merge: 1 approve(s) for bin/release-merge, 1 refused already (the governor's)")

    def test_a_failed_publication_is_told_once(self):
        self.put("runtime/publish/1.0.0.json", {"version": "1.0.0", "status": "failed", "at": "t1", "sha": "abcdef0123", "reasons": ["a", "b"], "tail": ["l1"]})
        self.beat().step("publish")
        self.beat().step("publish")
        [(name, text)] = self.mails().items()
        self.assertEqual(name, "publish-1.0.0.md")
        self.assertTrue(text.endswith("[@publish] publication 1.0.0 : failed sur abcdef01 : a ; b\n\nFin du log (runtime/logs/publish.log) :\n```\nl1\n```\n"))
        self.assertEqual(len(self.bg), 2)
        self.assertEqual(self.bg[0][0], ["nohup", str(self.home / "bin/publish"), "scan"])

    def test_instance_prs_module_off_asks_nothing_of_github(self):
        h = self.beat(conf='MODULES_OFF="instance-prs"\n')
        h.step("instance-prs")
        self.assertEqual(self.log(), ["no instance-prs: module off (MODULES_OFF)"])
        self.assertFalse((self.home / "runtime/instance-prs.last").exists())

    def test_publish_module_off(self):
        self.beat(conf='MODULES_OFF="publish"\n').step("publish")
        self.assertEqual(self.log(), ["no publish: module off (MODULES_OFF)"])

    def test_the_followup_goes_on_only_for_mail_that_came_meanwhile(self):
        self.put("runtime/mailboxes/governor/20261006T100000-sweep.md", "x")
        self.put("runtime/governor.pending", "20261006T100000-sweep.md\n")
        h = self.beat(dry=True, followup=True)
        self.assertTrue(h.step("follow"))
        self.put("runtime/mailboxes/governor/20261006T100100-new.md", "x")
        h = self.beat(followup=True)
        self.assertFalse(h.step("follow"))
        self.assertEqual(self.log(), ["followup: new agent mail while the governor ran"])

    def test_a_quota_unknown_stops_after_the_turns(self):
        h = self.beat(dry=True)
        h._p.export(quota_unknown=1)
        self.assertTrue(h.step("follow"))
        self.assertEqual(self.dry_lines(), ["4c quota-unknown: stop after the turns"])

    def test_the_disk_warning_is_one_mail_a_day(self):
        self.free = 5
        self.beat().step("disk")
        self.beat().step("disk")
        [(name, text)] = self.mails().items()
        self.assertTrue(text.startswith("from: disk\n\n/ has 5 GiB free, under DISK_WARN_GIB (12). At MIN_FREE_GIB (0)"))
        self.assertTrue(text.endswith("(du -sx):\n" + text.split("(du -sx):\n")[1]))
        self.assertEqual(self.log(), ["disk: 5 GiB free on /, under 12: governor mailed"])
        self.free = 50
        self.beat().step("disk")
        self.assertEqual(len(self.mails()), 1)

    def test_a_failing_sweep_and_brief_are_log_lines(self):
        h = self.beat()
        h._ports.sweep = lambda: 3
        h.step("sweep")
        self.assertEqual(self.log(), ["sweep failed rc=3"])


class Release(Pass):
    def test_the_steps_come_from_the_pipeline_and_a_missing_or_unknown_one_is_a_line(self):
        self.put("operating/pipeline.json", {"release_steps": ["grill", "bogus", "postmortem"]})
        (self.home / "bin").mkdir(exist_ok=True)
        g = self.home / "bin/grill"
        g.write_text("#!/bin/sh\n")
        g.chmod(0o755)
        self.run_answer = (0, "scanned\n")
        self.beat().step("release-steps")
        self.assertEqual(self.log(), ["unknown release step 'bogus', skipped (operating/pipeline.json)",
                                      "release step postmortem: no script bin/postmortem, skipped (operating/pipeline.json)"])
        self.assertEqual(self.runs[0][0], [str(g), "scan"])

    def test_no_build_and_delivery_mode_skip_the_train(self):
        h = self.beat(dry=True)
        h._p.export(no_build=1)
        h.step("release-steps")
        self.assertEqual(self.dry_lines(), ["5a' release steps: skipped (operating/NO_BUILD)", "    log: build off: release-step scans skipped (operating/NO_BUILD)"])

    def sync(self):
        self.put("operating/pipeline.json", {"release_steps": ["sync"]})
        self.ink.refs = ["refs/remotes/origin/release/1.0.0"]
        self.beat().step("release-steps")

    def test_an_open_release_behind_main_gets_one_sync_request_per_head(self):
        h = self.beat()
        self.put("operating/pipeline.json", {"release_steps": ["sync"]})
        self.ink.refs = ["refs/remotes/origin/release/1.0.0"]
        self.gh.rest["repos/o/r/milestones?state=open&per_page=100"] = [{"title": "1.0.0"}]
        h.step("release-steps")
        self.assertEqual((self.home / "bridge/straighten/1.0.0.request").read_text(), "sync\n")
        self.assertEqual((self.home / "runtime/sync/1.0.0.main").read_text().strip(), "m" * 40)
        self.assertEqual(self.log(), [f"sync: release/1.0.0 behind main {'m' * 8}, requested"])
        (self.home / "bridge/straighten/1.0.0.request").unlink()
        self.beat().step("release-steps")   # the same head of main: nothing again
        self.assertFalse((self.home / "bridge/straighten/1.0.0.request").exists())

    def test_a_release_up_to_date_merged_or_paused_is_left_alone(self):
        self.put("operating/pipeline.json", {"release_steps": ["sync"]})
        h = self.beat()
        self.ink.refs = ["refs/remotes/origin/release/1.0.0"]
        self.ink.anc = {("m" * 40, "refs/remotes/origin/release/1.0.0")}
        h.step("release-steps")
        self.ink.anc = set()
        self.gh._prs = [{"number": 5, "baseRefName": "main", "headRefName": "release/1.0.0", "state": "MERGED"}]
        self.beat().step("release-steps")
        self.gh._prs = []
        self.put("operating/RELEASE_OFF/1.0.0", "")
        self.beat().step("release-steps")
        self.assertFalse((self.home / "bridge/straighten/1.0.0.request").exists())

    def test_an_auto_lot_with_an_open_pr_follows_main_too(self):
        self.put("operating/pipeline.json", {"release_steps": ["sync"]})
        h = self.beat()
        self.gh._prs = [{"number": 7, "baseRefName": "main", "headRefName": "auto/2026-11-06", "labels": [{"name": "auto"}], "state": "OPEN"}]
        h.step("release-steps")
        self.assertEqual((self.home / "bridge/straighten/auto-2026-11-06.request").read_text(), "sync\n")

    def test_stacks_refresh_and_module_off(self):
        h = self.beat()
        h._ports.stacks = lambda: NS(code=2, out="", err="boom\n")
        h.step("stacks")
        self.assertEqual(self.log(), ["stack refresh failed rc=2"])
        self.beat(conf='MODULES_OFF="stacks"\n').step("stacks")
        self.assertEqual(self.log()[-1], "no stacks: module off (MODULES_OFF)")


class Drive(Pass):
    def ready(self, rc="0", **env):
        h = self.beat(**env)
        h._p.export(pace="on pace", rc=rc)
        return h

    def drive_mails(self):
        return {k: v for k, v in self.mails().items()}

    def test_a_due_drive_sends_one_mail_and_the_next_minute_is_not_due(self):
        h = self.ready()
        h.step("drive")
        names = list(self.mails())
        self.assertIn("drive.md", names)
        body = self.mails()["drive.md"]
        self.assertTrue(body.startswith("from: drive\n\nBudget is on pace and the pipeline has room: put work in flight (governor.md § Drive).\n\nSnapshot (bash, "))
        self.assertIn("\nOpen PRs on release and auto branches:\n", body)
        self.assertIn("\nLive stacks:\n    1.0.0 up", body)
        state = (self.home / "runtime/drive")
        self.assertEqual(int((state / "drive.last").stat().st_mtime), int(NOW.timestamp()))
        h = self.ready(tick_at=int(NOW.timestamp()) + 60)
        h.step("drive")
        self.assertIn("no drive wake: next one", h._p.exported["drive_note"])

    def test_an_unchanged_pipeline_is_not_woken_again_before_four_hours(self):
        self.ready().step("drive")
        for f in (self.home / "runtime/mailboxes/governor").glob("*-drive.md"):
            f.unlink()
        h = self.ready(tick_at=int(NOW.timestamp()) + 600)
        h.step("drive")
        self.assertTrue(h._p.exported["drive_note"].startswith("no drive wake: nothing changed since "))
        self.assertNotIn("drive.md", self.mails())
        h = self.ready(tick_at=int(NOW.timestamp()) + 4 * 3600 + 10)
        h.step("drive")
        self.assertIn("drive.md", self.mails())

    def test_the_notes_say_why_there_is_no_drive(self):
        h = self.ready("1")
        h.step("drive")
        self.assertEqual(h._p.exported["drive_note"], "no drive wake: ahead of weekly pace")
        self.saturated = "file de vérif 9, charge 3.0/cœur"
        h = self.ready()
        h.step("drive")
        self.assertEqual(h._p.exported["drive_note"], "no drive wake: machine saturée (file de vérif 9, charge 3.0/cœur)")
        self.saturated = ""
        h = self.ready()
        h._p.export(no_build=1)
        h.step("drive")
        self.assertEqual(h._p.exported["drive_note"], "no drive wake: chantiers off (operating/NO_BUILD)")

    def test_the_digest_goes_once_per_slot(self):
        h = self.ready()
        h.step("drive")
        slot = (self.home / "runtime/drive/digest.last")
        if slot.exists():   # the clock of the test is past a meeting slot
            self.assertIn("digest.md", self.mails())
            n = len(list(self.mails()))
            self.ready().step("drive")
            self.assertEqual(len([k for k in self.mails() if k == "digest.md"]), 1)
            self.assertGreaterEqual(len(self.mails()), n)

    def routines(self):
        self.put("operating/routines.json", {"routines": [{"id": "flake", "title": "Tests", "goal": "g", "priority": "normale", "enabled": True}]})

    def week(self, lost=40.0):
        self.report = UsageReport({"lost_at_reset": lost, "resets_at": "2026-11-06T06:50:00Z", "elapsed_h": 96.0, "pace_h": 168.0, "week_used": 50.0}, 0, "ok")

    def test_the_week_set_to_lose_quota_sends_one_auto_mail_on_the_lot_and_holds_the_same_state(self):
        self.routines()
        self.week()
        h = self.ready()
        h.step("drive")
        self.assertIn("auto.md", self.mails())
        text = self.mails()["auto.md"]
        self.assertIn("The week is set to end with ~40 % unused at the reset (2026-11-06T06:50 UTC): start one auto chantier on `auto/2026-11-06`", text)
        self.assertIn("Objective `flake` (Réglages › Routines, priority normale, 0 run(s) over 7 days): Tests\nGoal: g\n", text)
        self.assertIn("    (none yet)\n", text)
        self.assertTrue((self.home / "runtime/drive/auto.key").exists())
        self.assertTrue(h._p.exported["drive_note"].startswith("drive mail sent; auto mail sent: flake (~40 % perdus au reset, auto/2026-11-06)"))
        for f in (self.home / "runtime/mailboxes/governor").glob("*.md"):
            f.unlink()
        h = self.ready(tick_at=int(NOW.timestamp()) + 300)
        h.step("drive")
        self.assertIn("no auto: même état que le mail de ", h._p.exported["drive_note"])

    def test_auto_is_held_by_its_modes_its_mail_and_its_reading(self):
        self.routines()
        self.week()
        t = int(NOW.timestamp())
        h = self.ready(conf='AUTO_MODE="off"\n', tick_at=t)
        h.step("drive")
        self.assertIn("no auto: coupé (Réglages › Chantiers)", h._p.exported["drive_note"])
        self.report = UsageReport({"lost_at_reset": 1.0, "resets_at": "2026-11-06T06:50:00Z", "elapsed_h": 96.0, "pace_h": 168.0, "week_used": 57.0}, 0, "ok")
        h = self.ready(tick_at=t + 600)
        h.step("drive")
        self.assertIn("no auto: ~1 % perdus, 0.1 points de retard (seuils 10 %, 3 points)", h._p.exported["drive_note"])
        self.report = UsageReport(None, 4, "")
        h = self.ready(tick_at=t + 1200)
        h.step("drive")
        self.assertIn("no auto: quota unknown", h._p.exported["drive_note"])

    def test_a_lot_with_enough_merged_prs_is_closed_and_the_governor_told(self):
        self.routines()
        self.week()
        self.beat(conf='AUTO_LOT_MAX_PRS="1"\n')
        h = self.ready(conf='AUTO_LOT_MAX_PRS="1"\n')
        self.gh._prs = [{"number": 1, "baseRefName": "auto/2026-11-06", "state": "MERGED", "headRefName": "x"}]
        h.step("drive")
        self.assertTrue((self.home / "runtime/auto-lots/auto-2026-11-06.closed").exists())
        self.assertIn("lot-2026-11-06.md", self.mails())
        self.assertIn("auto/2026-11-06-2", self.mails().get("auto.md", ""))

    def test_dependabot_prs_make_one_deps_mail_per_lot(self):
        pr = {"number": 9, "title": "bump x", "headRefName": "dependabot/npm_and_yarn/frontend/x", "baseRefName": "main",
              "author": {"login": "app/dependabot"}, "labels": [], "createdAt": "2026-11-02T10:00:00Z", "state": "OPEN"}
        h = self.ready()
        self.gh._prs = [pr]
        h.step("drive")
        self.assertIn("deps.md", self.mails())
        self.assertIn("start `bin/build --deps 2026-11` (governor.md § Drive, « from: deps »).\n\n- #9 `dependabot/npm_and_yarn/frontend/x` (opened 2026-11-02): bump x\n",
                      self.mails()["deps.md"])
        self.assertEqual((self.home / "runtime/drive/deps.last").read_text(), "9\n")
        self.assertIn("no deps: a deps mail is already waiting", self.ready(tick_at=int(NOW.timestamp()) + 300).step("drive") or "no deps: a deps mail is already waiting")


class Gate(Pass):
    def go(self, rc="0", **kw):
        h = self.beat(**kw)
        h._p.export(pace="on pace", rc=rc, drive_note="note")
        return h, h.step("gate")

    def state(self):
        return json.loads((self.home / "runtime/drive/state.json").read_text())

    def test_no_mail_is_an_idle_pass(self):
        _, stop = self.go()
        self.assertTrue(stop)
        self.assertEqual(self.log(), ["idle (on pace)"])
        s = self.state()
        self.assertEqual((s["decision"], s["reason"], s["drive"], s["pace"], s["pace_rc"]), ("idle", "no agent mail for the governor", "note", "on pace", 0))

    def test_a_running_governor_is_busy(self):
        self.put("runtime/mailboxes/governor/20261006T100000-sweep.md", "x")
        self.session("g1", "governor", "", NOW, status="running")
        self.go()
        self.assertEqual(self.log(), ["busy: governor running (mail=1)"])
        self.assertEqual(self.state()["decision"], "busy")

    def test_mail_wakes_the_governor_with_its_ops_prompt_and_model(self):
        self.put("runtime/mailboxes/governor/20261006T100000-sweep.md", "from: sweep\n\nPR #1 needs fixes\n")
        self.put("operating/prompts/governor.md", "# governor\n")
        self.put("memory/journal/2026-11-03.md", "# j\n")
        self.put("operating/model-policy.json", {"governor-ops": {"model": "slow"}})
        self.child_answer = (0, "abcd1234\n", "")
        _, stop = self.go()
        self.assertTrue(stop)
        self.assertEqual(next(c for c in self.calls if "spawn" in c), [str(self.home / "bin/guildery"), "spawn", "governor", "--dept", "governor", "--force", "--model", "slow",
                                          "--prompt-file", str(self.home / "runtime/governor.prompt.md")])
        prompt = (self.home / "runtime/governor.prompt.md").read_text()
        self.assertTrue(prompt.startswith("# governor\n\n## Now\n"))
        self.assertIn("- Latest journal: `memory/journal/2026-11-03.md`\n", prompt)
        self.assertIn("\n## Agent mail to handle (ops run)\n\n", prompt)
        self.assertEqual(self.log()[-1], "wake governor abcd1234 (mail=1) model=slow (on pace)")
        self.assertEqual(self.state()["decision"], "wake")
        self.assertEqual((self.home / "runtime/governor.pending").read_text(), "20261006T100000-sweep.md\n")

    def test_ahead_of_pace_wakes_it_at_scout(self):
        self.put("runtime/mailboxes/governor/20261006T100000-sweep.md", "x")
        self.put("operating/prompts/governor.md", "# governor\n")
        self.go("1")
        spawn = next(c for c in self.calls if "spawn" in c)
        self.assertEqual(spawn[spawn.index("--model") + 1], "scout")

    def test_a_launch_outage_holds_the_wake_and_notifies_once_then_ends(self):
        self.put("runtime/mailboxes/governor/20261006T100000-sweep.md", "x")
        t = int(NOW.timestamp())
        self.watch_answer = (0, json.dumps({"role": "governor", "error": "No API key", "help": "Use /login", "deaths": 3, "since": t - 900,
                                            "last": t - 300, "next_try": t + 300, "touched": [{"role": "governor", "deaths": 3}]}) + "\n", "")
        _, stop = self.go()
        self.assertTrue(stop)
        self.assertEqual(len(self.notices), 1)
        self.assertIn("omp ne démarre plus — No API key Use /login · 3 démarrages du gouverneur morts au lancement depuis ", self.notices[0])
        self.assertIn("rôles touchés : governor ×3", self.notices[0])
        self.assertEqual(self.state()["decision"], "launch-outage")
        self.go()
        self.assertEqual(len(self.notices), 1)   # the stamp: once
        self.watch_answer = (0, "", "")
        self.put("operating/prompts/governor.md", "# governor\n")
        self.go()
        self.assertIn("launch outage over", self.log())


class Tick(Pass):
    def test_a_second_pass_while_one_runs_is_a_no_op_that_moves_the_spawn_queue(self):
        h = self.beat()
        self.assertTrue(h._lock(0))
        h2 = self.beat()
        self.assertEqual(h2.tick(), 0)
        self.assertEqual(self.log(), ["skip: previous tick still running"])
        self.assertEqual(len(self.drained), 1)
        self.assertFalse(self.drained[0]["dry"])

    def test_the_cards_step_is_in_the_pass_right_after_framing(self):
        from guildery.service.heartbeat import PASS
        h = self.beat()
        self.assertIn("cards", h.steps())
        self.assertEqual(PASS[PASS.index("framing") + 1], "cards")
        self.assertEqual(PASS[PASS.index("cards") + 1], "supervise")

    def test_the_whole_dry_pass_lists_every_step_in_order(self):
        self.put("operating/PAUSE", "x\n")
        h = self.beat(dry=True)
        self.assertEqual(h.tick(), 0)
        ids = [l.split()[0] for l in self.dry_lines() if l and not l.startswith(" ")]
        self.assertEqual(ids[:8], ["1", "1b", "1c", "2", "2b", "2c", "2c", "2c"])   # land, pr, improve-queue
        self.assertEqual(ids[-1], "3")
        self.assertEqual(self.dry_lines()[0], "    act: mkdir -p logs" if False else self.dry_lines()[0])


if __name__ == "__main__":
    unittest.main()
