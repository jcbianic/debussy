"""An improve-* in Claude Code's cloud (workers.json improve_where): the worktree and branch made and pushed, the session started from
them, its report read on origin by the watcher, the tell that follows a landing's rebase. Real git (a bare origin, the home as a clone,
a second clone for the cloud VM): what the service does to branches is the point, a fake would only repeat it."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from guildery.repository.git import Git  # noqa: E402
from guildery.service.sessions import SessionError  # noqa: E402

from tests.guildery.test_sessions import CONF, Case  # noqa: E402

ROLE = "improve-2026-11-03-d1"
SLUG = "2026-11-03-d1"


def sh(cwd, *args):
    p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    assert p.returncode == 0, (args, p.stderr)
    return p.stdout.strip()


class ImproveCase(Case):
    def setUp(self):
        env = mock.patch.dict(os.environ, {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                                           "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"})
        env.start()
        self.addCleanup(env.stop)
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.origin = self.tmp / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True)
        sh(self.home, "init", "-q", "-b", "main")
        sh(self.home, "remote", "add", "origin", str(self.origin))
        (self.home / ".gitignore").write_text("runtime/\n.worktrees/\nbridge/review/*\n")
        (self.home / "a.txt").write_text("a\n")
        sh(self.home, "add", ".gitignore", "a.txt")
        sh(self.home, "commit", "-qm", "init")
        sh(self.home, "push", "-q", "origin", "main")
        self.svc._git = lambda cwd: Git(cwd)
        self.build(CONF + 'CLOUD_POLL_S="120" CLOUD_TIMEOUT_S="600"\n')
        self.svc._git = lambda cwd: Git(cwd)
        self.wt = self.home / ".worktrees" / ROLE

    def where(self, value="cloud"):
        self.put("operating/workers.json", {"pool": 6, "improve": 2, "improve_where": value})

    def start(self, prompt="Apply the card."):
        return self.svc.open(ROLE, prompt, items=("proposal-" + SLUG,), dept="ops")

    def vm(self):
        """The cloud VM: its own clone, on the branch it was started on."""
        d = self.tmp / "vm"
        if not d.exists():
            subprocess.run(["git", "clone", "-q", str(self.origin), str(d)], check=True)
            sh(d, "checkout", "-q", ROLE)
        return d

    def vm_commits(self, name="b.txt"):
        d = self.vm()
        (d / name).write_text("change\n")
        sh(d, "add", name)
        sh(d, "commit", "-qm", f"add {name}")
        sh(d, "push", "-q", "origin", ROLE)
        return sh(d, "rev-parse", "HEAD")

    def vm_reports(self, first="done", files=None):
        """What the TAIL tells the session to do, as it would."""
        out = self.tmp / "report"
        out.mkdir(exist_ok=True)
        (out / "report.md").write_text(first + "\nWhat changed.\n")
        for name, data in (files or {}).items():
            (out / name).write_bytes(data)
        subprocess.run(["git", "init", "-q", "-b", f"report/{ROLE}"], cwd=out, check=True)
        sh(out, "add", "-A")
        sh(out, "commit", "-qm", "report")
        sh(out, "push", "-q", str(self.origin), f"HEAD:refs/heads/report/{ROLE}")

    def remote(self, ref):
        return subprocess.run(["git", "-C", str(self.origin), "rev-parse", "-q", "--verify", ref], capture_output=True, text=True).stdout.strip()


class Setting(ImproveCase):
    """One setting, easy to flip: `guildery improve-where [local|cloud]` and `operating/workers.json` by hand say the same thing."""

    def cli(self, *args):
        import io
        from guildery.api.cli import guildery as cli
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(list(args), home=ROOT, environ={}, out=out, err=err, sessions=self.svc)
        return code, out.getvalue(), err.getvalue()

    def test_absent_means_local_and_it_is_flipped_both_ways_keeping_the_rest_of_the_file(self):
        self.assertEqual(self.cli("improve-where"), (0, "local\n", ""))
        self.put("operating/workers.json", {"pool": 6, "improve": 2, "build": {"where": "cloud"}, "by": "director via console"})
        self.assertEqual(self.cli("improve-where", "cloud"), (0, "cloud\n", ""))
        doc = json.loads((self.home / "operating/workers.json").read_text())
        self.assertEqual((doc["improve_where"], doc["pool"], doc["build"], doc["by"]), ("cloud", 6, {"where": "cloud"}, "director via console"))
        self.assertEqual(self.cli("improve-where"), (0, "cloud\n", ""))   # read back from the file
        self.assertEqual(self.cli("improve-where", "local"), (0, "local\n", ""))
        self.assertEqual(json.loads((self.home / "operating/workers.json").read_text())["improve_where"], "local")

    def test_another_value_is_refused_and_the_file_untouched(self):
        self.where("cloud")
        before = (self.home / "operating/workers.json").read_text()
        code, out, err = self.cli("improve-where", "Cloud")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("local or cloud", err)
        self.assertEqual((self.home / "operating/workers.json").read_text(), before)

    def test_card_mode_reads_orchestrated_when_absent_with_the_prompt_and_classic_without(self):
        self.assertEqual(self.cli("card-mode"), (0, "classic\n", ""))
        self.put("operating/prompts/orchestrator.md", "orchestrator\n")
        self.assertEqual(self.cli("card-mode"), (0, "orchestrated\n", ""))
        self.put("operating/workers.json", {"pool": 6, "improve_where": "cloud"})
        self.assertEqual(self.cli("card-mode", "orchestrated"), (0, "orchestrated\n", ""))
        doc = json.loads((self.home / "operating/workers.json").read_text())
        self.assertEqual((doc["card_mode"], doc["pool"], doc["improve_where"]), ("orchestrated", 6, "cloud"))
        self.assertEqual(self.cli("card-mode"), (0, "orchestrated\n", ""))
        self.assertEqual(self.cli("card-mode", "classic"), (0, "classic\n", ""))
        self.assertEqual(self.cli("card-mode"), (0, "classic\n", ""))

    def test_card_mode_refuses_another_value(self):
        code, out, err = self.cli("card-mode", "x")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("card_mode", err)
        self.assertEqual(self.cli("card-mode", "a", "b")[0], 1)

    def test_a_stray_value_in_the_file_reads_local(self):
        self.where("elsewhere")
        self.assertEqual(self.cli("improve-where"), (0, "local\n", ""))

    def test_flipping_applies_to_the_next_spawn_only(self):
        self.where("cloud")
        s = self.start()
        self.cli("improve-where", "local")
        self.assertEqual(self.record(s.id)["where"], "cloud")   # the started one stays in the cloud
        self.svc.open("improve-2026-11-03-d2", "x", items=("proposal-x",), force=True)
        self.assertEqual((len(self.agent.cloud_launches), len(self.agent.launches)), (1, 1))


class Start(ImproveCase):
    def test_the_setting_off_or_absent_keeps_it_on_the_machine(self):
        self.start()
        self.where("local")
        self.svc.open("improve-2026-11-03-d2", "x", items=("proposal-x",), force=True)
        self.assertEqual((len(self.agent.launches), self.agent.cloud_launches), (2, []))
        self.assertFalse(self.wt.exists())

    def test_the_setting_on_makes_the_worktree_pushes_the_branch_and_starts_the_cloud_session(self):
        self.where()
        s = self.start()
        r = self.record(s.id)
        self.assertEqual((r["agent"], r["status"], r["where"], r["cwd"], r["cloud_open"]), ("claude-cloud", "running", "cloud", str(self.wt), True))
        self.assertEqual(sh(self.wt, "branch", "--show-current"), ROLE)
        self.assertEqual(self.remote(f"refs/heads/{ROLE}"), sh(self.home, "rev-parse", "main"))   # the branch, from main
        self.assertEqual(r["branch_sync"], self.remote(f"refs/heads/{ROLE}"))
        [(rid, cwd, prompt)] = self.agent.cloud_launches
        self.assertEqual((rid, cwd), (s.id, str(self.wt)))
        self.assertTrue(prompt.startswith("Apply the card.\n"))
        self.assertIn("## En cloud (improve-2026-11-03-d1)", prompt)
        self.assertIn(f"HEAD:refs/heads/report/{ROLE}", prompt)
        self.assertNotIn("<slug>", prompt)
        self.assertEqual((self.agent.launches, self.agent.watchers), ([], [s.id]))   # nothing runs here but the watcher
        self.assertEqual(self.remote("refs/heads/main"), sh(self.home, "rev-parse", "main"))   # main untouched on origin

    def test_the_branch_carries_the_homes_unsynced_commits_but_main_is_not_pushed(self):
        self.where()
        (self.home / "c.txt").write_text("c\n")
        sh(self.home, "add", "c.txt")
        sh(self.home, "commit", "-qm", "unsynced")
        head = sh(self.home, "rev-parse", "main")
        self.start()
        self.assertEqual(self.remote(f"refs/heads/{ROLE}"), head)
        self.assertNotEqual(self.remote("refs/heads/main"), head)

    def test_it_keeps_its_place_in_the_improve_pool_under_the_watchers_pid(self):
        self.where()
        s = self.start()
        marks = sorted(p.name for p in (self.home / "runtime/pool/improve").glob("*") if p.name.isdigit())
        self.assertEqual(marks, [str(self.record(s.id)["pid"])])

    def test_a_branch_that_cannot_be_pushed_starts_nothing(self):
        self.where()
        sh(self.home, "remote", "set-url", "origin", str(self.tmp / "nowhere.git"))
        with self.assertRaises(SessionError) as c:
            self.start()
        self.assertIn("not launched in the cloud", str(c.exception))
        self.assertEqual((self.agent.cloud_launches, list((self.home / "runtime/sessions").glob("*.json"))), ([], []))

    def test_a_resume_of_a_cloud_record_is_refused_and_asks_for_a_tell(self):
        self.where()
        s = self.start()
        with self.assertRaises(SessionError) as c:
            self.svc.open(ROLE, "go on", resume=s.id, force=True)
        self.assertEqual(c.exception.code, 2)
        self.assertIn(f"guildery tell {s.id}", str(c.exception))


class Watch(ImproveCase):
    def run_watch(self):
        self.where()
        s = self.start()
        self.svc.control.cloudwatch(s.id)
        return s, self.record(s.id)

    def test_a_done_report_brings_the_branch_and_the_proof_home_and_the_record_ends_done(self):
        self.where()
        s = self.start()
        head = self.vm_commits()
        self.vm_reports("done", {f"improve-{SLUG}.md": b"# proof\n", f"improve-{SLUG}-avant.png": b"\x89PNG\x00\xff", "other.md": b"no"})
        self.svc.control.cloudwatch(s.id)
        r = self.record(s.id)
        self.assertEqual((r["status"], r["cloud_open"], r["result"].splitlines()[0]), ("done", False, "done"))
        self.assertEqual(sh(self.wt, "rev-parse", "HEAD"), head)   # what bin/land takes
        review = self.home / "bridge/review"
        self.assertEqual((review / f"improve-{SLUG}.md").read_bytes(), b"# proof\n")
        self.assertEqual((review / f"improve-{SLUG}-avant.png").read_bytes(), b"\x89PNG\x00\xff")   # binary kept
        self.assertFalse((review / "other.md").exists())   # only the card's own proof comes home
        self.assertEqual(self.remote(f"refs/heads/report/{ROLE}"), "")   # read once, then gone
        self.assertEqual(r["branch_sync"], head)

    def test_a_blocked_report_fails_the_record_with_its_words_and_changes_nothing_here(self):
        self.where()
        s = self.start()
        self.vm_commits()
        before = sh(self.wt, "rev-parse", "HEAD")
        self.vm_reports("BLOCKED: needs the Director's decision.")
        self.svc.control.cloudwatch(s.id)
        r = self.record(s.id)
        self.assertEqual((r["status"], r["cloud_open"]), ("failed", False))
        self.assertTrue(r["result"].startswith("BLOCKED: needs the Director's decision."))
        self.assertEqual(sh(self.wt, "rev-parse", "HEAD"), before)

    def test_a_branch_that_cannot_follow_origin_fails_it_rather_than_landing_something_else(self):
        self.where()
        s = self.start()
        self.vm_commits()
        (self.wt / "local.txt").write_text("l\n")
        sh(self.wt, "add", "local.txt")
        sh(self.wt, "commit", "-qm", "local only")
        self.vm_reports("done")
        self.svc.control.cloudwatch(s.id)
        r = self.record(s.id)
        self.assertEqual(r["status"], "failed")
        self.assertIn("have diverged", r["result"])

    def test_no_report_before_the_timeout_fails_it_and_tells_the_governor_the_url(self):
        self.svc._sleep = lambda n: setattr(self, "now", self.now + timedelta(seconds=n))
        s, r = self.run_watch()
        self.assertEqual(r["status"], "failed")
        self.assertIn(f"Aucun rapport report/{ROLE} après 10 min", r["result"])
        self.assertTrue(r["cloud_open"])   # the session may still be working
        [mail] = (self.home / "runtime/mailboxes/governor").glob("*-cloud-open-*.md")
        self.assertIn("délai de 10 min sans rapport", mail.read_text())

    def test_a_record_stopped_meanwhile_ends_the_watch_untouched(self):
        self.where()
        s = self.start()
        self.svc.stop(s.id)
        self.vm_reports("done")
        self.svc.control.cloudwatch(s.id)
        self.assertEqual(self.record(s.id)["status"], "stopped")


class Tell(ImproveCase):
    def ended(self):
        self.where()
        s = self.start()
        self.vm_commits()
        self.vm_reports("done")
        self.svc.control.cloudwatch(s.id)
        return s

    def land_rebases(self):
        """bin/land: main moved, the branch is rebased on it in its worktree."""
        (self.home / "m.txt").write_text("m\n")
        sh(self.home, "add", "m.txt")
        sh(self.home, "commit", "-qm", "main moved")
        sh(self.wt, "rebase", "-q", "main")
        return sh(self.wt, "rev-parse", "HEAD")

    def test_a_tell_after_the_landing_rebased_pushes_the_branch_with_a_lease_and_runs_the_record_again(self):
        s = self.ended()
        rebased = self.land_rebases()
        told = self.svc.tell(s.id, "Fix the failing test.")
        self.assertEqual(told.outcome, "queued")
        self.assertEqual(self.remote(f"refs/heads/{ROLE}"), rebased)
        [(session, text)] = self.agent.cloud_sent
        self.assertIn("git fetch origin && git reset --hard origin/improve-2026-11-03-d1", text)
        self.assertTrue(text.endswith("Fix the failing test.\n"))
        r = self.record(s.id)
        self.assertEqual((r["status"], r["cloud_open"], r["branch_sync"]), ("running", True, rebased))
        self.assertNotIn("ended_at", r)
        self.assertEqual(self.agent.watchers, [s.id, s.id])   # its end is watched again

    def test_a_tell_with_nothing_rebased_pushes_nothing_and_adds_nothing_to_the_message(self):
        s = self.ended()
        before = self.remote(f"refs/heads/{ROLE}")
        self.svc.tell(s.id, "Another look.")
        self.assertEqual(self.remote(f"refs/heads/{ROLE}"), before)
        self.assertNotIn("reset --hard", self.agent.cloud_sent[0][1])

    def test_a_session_that_pushed_since_is_not_overwritten_and_nothing_is_sent(self):
        s = self.ended()
        self.land_rebases()
        theirs = self.vm_commits("late.txt")
        with self.assertRaises(SessionError) as c:
            self.svc.tell(s.id, "x")
        self.assertEqual(c.exception.code, 4)
        self.assertIn("not overwritten", str(c.exception))
        self.assertEqual((self.remote(f"refs/heads/{ROLE}"), self.agent.cloud_sent), (theirs, []))
        self.assertEqual(self.record(s.id)["status"], "done")

    def test_a_tell_while_it_still_runs_keeps_its_watcher(self):
        self.where()
        s = self.start()
        self.svc.tell(s.id, "Also this.")
        self.assertEqual(self.agent.watchers, [s.id])


if __name__ == "__main__":
    unittest.main()
