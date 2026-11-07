"""Stacks and Portal at the service tier: a fake git, GitHub, host and `run`, a throwaway home, no process, no wait."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.command import Answer  # noqa: E402
from guildery.repository.git import GitError  # noqa: E402
from guildery.repository.github import GithubError  # noqa: E402
from guildery.repository.host_fake import FakeHost  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service._stack_layout import Config  # noqa: E402
from guildery.service.stack_portal import Portal, PortalError  # noqa: E402
from guildery.service.stacks import Stacks  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)
OLD, TIP = "a" * 40, "b" * 40
REL = "1.3.14"
UNIT = "guildery-stack@1-3-14.service"


class FakeGit:
    """origin's release heads (`heads`), the branches that are ancestors of main, and what was asked of the checkout."""

    def __init__(self):
        self.heads, self.ancestors, self.calls, self.no_branch, self.subject = {}, set(), [], set(), "Add the thing"

    def fetch(self, *refspecs, prune=False):
        self.calls.append(("fetch", refspecs, prune))
        if any(r in self.no_branch for r in refspecs):
            raise GitError("no such branch", 128, "fatal")

    def read(self, *args):
        self.calls.append(args)
        if args[0] == "rev-parse":
            return self.heads[args[1].rsplit("/", 1)[1]]
        if args[0] == "for-each-ref":
            return "\n".join(f"origin/release/{r}" for r in self.heads)
        if args[0] == "merge-base":
            if args[2].removeprefix("origin/release/") in self.ancestors or args[1].removeprefix("origin/release/") in self.ancestors:
                return ""
            raise GitError("not ancestor", 1)
        if args[0] == "log":
            return self.subject
        raise AssertionError(args)

    def worktree(self, path, rev, *, branch=False, scrub=False):
        self.calls.append(("drop", str(path)) if rev is None else ("worktree", str(path), rev, scrub))
        return Path(path)


class FakeGithub:
    def __init__(self):
        self.milestones, self.merged, self.down = None, set(), False

    def api(self, path, **kw):
        if self.down:
            raise GithubError("down")
        return [{"title": m} for m in (self.milestones or [])]

    def prs(self, *, head=None, **kw):
        if self.down:
            raise GithubError("down")
        return [{"number": 1}] if head in self.merged else []


class Run:
    """`run(argv, ...)`: records every call (argv, cwd, log); `fail` is a set of argv prefixes that exit 1; psql answers `exists`."""

    def __init__(self):
        self.calls, self.fail, self.exists = [], set(), True

    def __call__(self, argv, **kw):
        self.calls.append((list(argv), kw))
        if argv[0] == "psql" and "SELECT 1" in argv[-1]:
            return Answer(0, "1\n" if self.exists else "")
        if any(argv[:len(f)] == list(f) for f in self.fail):
            return Answer(1)
        if argv[0] == "ip":
            return Answer(0, "1.1.1.1 via 10.0.0.1 dev eth0 src 10.0.0.7 uid 0\n")
        return Answer(0)

    def argvs(self, name=None):
        return [a for a, _ in self.calls if name is None or a[0] == name]


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.product = self.home / "inklyne"
        self.cfg = Config(home=self.home, code=Path("/code"), stacks=self.home / "runtime/stacks", logs=self.home / "runtime/logs",
                          runtime=self.home / "runtime", product_dir=self.product, product_repo="owner/inklyne", host="demo.lan",
                          fe_base=3200, be_base=8200, pg="postgresql://pg/x")
        self.git, self.gh, self.run, self.host, self.told, self.healthy = FakeGit(), FakeGithub(), Run(), FakeHost(), [], [True]
        self.store = StateStore(self.home, clock=lambda: NOW)

    def stacks(self, in_unit=True, **kw):
        health = lambda url, strict: self.healthy[0]   # noqa: E731
        return Stacks(self.cfg, git=self.git, github=self.gh, store=self.store, host=self.host, run=self.run, tell=self.told.append,
                      health=health, supervise=lambda specs, log: 1, clock=lambda: NOW, sleep=lambda s: None, pid=77,
                      environ={"GUILDERY_STACK_UNIT": "x"} if in_unit else {}, cgroup=lambda: "", git_at=lambda p: self.git, **kw)

    def portal(self, **kw):
        return Portal(self.cfg, store=self.store, run=self.run, clock=lambda: NOW, host=self.host, epoch=lambda: 1700000000, **kw)

    def stack_dir(self, rel=REL, deployed=None, **files):
        d = self.cfg.stacks / rel.replace(".", "-")
        d.mkdir(parents=True, exist_ok=True)
        (d / "env").write_text(f"RELEASE={rel}\nBRANCH=release/{rel}\nINDEX=0\nFE_PORT=3200\nBE_PORT=8200\nDB=live_{rel.replace('.', '_')}\n"
                               f"WORKTREE={self.product}/.claude/worktrees/live-{rel.replace('.', '-')}\nSECRET_KEY=s\nDEBUG_SECRET=dbg\n")
        if deployed:
            (d / "deployed").write_text(deployed + "\n")
            (d / "attempted").write_text(deployed + "\n")
            (d / "status.json").write_text(json.dumps({"status": "up", "detail": "x", "at": "t"}))
        for name, text in files.items():
            (d / name).write_text(text)
        return d

    def release(self, rel, tip):
        self.git.heads[rel] = tip


class Refresh(Case):
    def deploys(self):
        r = self.stacks().refresh()
        self.assertEqual(r.code, 0)
        jobs = [a for a, _ in self.run.calls if a[0] == "systemd-run"]
        return jobs[0][jobs[0].index("_") + 2:] if jobs else []

    def test_a_never_deployed_release_is_deployed_and_one_behind_waits(self):
        self.release("1.4.0", TIP)
        self.release(REL, TIP)
        self.stack_dir(deployed=OLD)
        self.assertEqual(self.deploys(), ["1.4.0"])
        self.assertIn(("fetch", ("main", "+refs/heads/release/*:refs/remotes/origin/release/*"), True), self.git.calls)

    def test_behind_is_redeployed_only_when_wanted_or_the_final_ci_is_asked_on_the_tip(self):
        self.release(REL, TIP)
        d = self.stack_dir(deployed=OLD)
        self.assertEqual(self.deploys(), [])
        v = self.home / "runtime/verify"
        (v / "results").mkdir(parents=True)
        (v / "results" / f"1-release-{REL}-{OLD[:8]}.json").write_text("{}")   # a make ci on another commit
        self.assertEqual(self.deploys(), [])
        (d / "want").write_text("2026-11-03T12:00:00+01:00\n")
        self.assertEqual(self.deploys(), [REL])

    def test_the_final_ci_queued_running_or_answered_on_the_tip(self):
        self.release(REL, TIP)
        self.stack_dir(deployed=OLD)
        v = self.home / "runtime/verify"
        for kind in ("queue", "results"):
            (v / kind).mkdir(parents=True, exist_ok=True)
            f = v / kind / f"9-release-{REL}-{TIP[:8]}.json"
            f.write_text("{}")
            self.assertEqual(self.deploys(), [REL], kind)
            f.unlink()
            self.run.calls.clear()
        (v / "current.json").write_text(json.dumps({"release": REL, "sha": TIP}))
        self.assertEqual(self.deploys(), [REL])

    def test_a_tip_that_failed_is_not_retried_even_wanted_and_a_current_stack_drops_its_want(self):
        d = self.stack_dir(deployed=OLD, want="x\n")
        self.release(REL, TIP)
        (d / "attempted").write_text(TIP + "\n")
        (d / "status.json").write_text(json.dumps({"status": "failed"}))
        self.assertEqual(self.deploys(), [])
        (d / "deployed").write_text(TIP + "\n")
        self.deploys()
        self.assertFalse((d / "want").exists())

    def test_a_merged_release_loses_its_stack_and_a_just_cut_one_stays(self):
        self.release("1.5.0", TIP)       # an ancestor of main, its milestone still open: just cut
        self.release("1.2.0", TIP)       # an ancestor, no open milestone: merged
        self.release("1.6.0", TIP)       # squash-merged: a merged release PR
        self.git.ancestors, self.gh.milestones, self.gh.merged = {"1.5.0", "1.2.0"}, ["1.5.0"], {"release/1.6.0"}
        self.stack_dir("1.2.0", deployed=TIP)
        (self.product / ".claude/worktrees/live-1-2-0").mkdir(parents=True)
        self.assertEqual(self.deploys(), ["1.5.0"])
        self.assertEqual([c for c in self.git.calls if c[0] == "drop"], [("drop", str(self.product / ".claude/worktrees/live-1-2-0"))])
        self.assertFalse((self.cfg.stacks / "1-2-0").exists())
        self.assertIn("Live stack 1.2.0 removed", self.told[0])
        self.assertTrue(self.told[0].startswith("---\nping: false\n---\n"))

    def test_without_github_ancestry_alone_is_not_merged_when_no_milestone_is_known(self):
        self.gh.down = True
        self.release("1.5.0", TIP)
        self.git.ancestors = {"1.5.0"}
        self.assertEqual(self.deploys(), ["1.5.0"])   # gh unavailable: keep it

    def test_a_deploy_running_holds_the_refresh_back(self):
        self.release("1.4.0", TIP)
        with self.store.lock(self.cfg.stacks / "build.lock") as held:
            self.assertTrue(held)
            self.assertEqual(self.deploys(), [])
        self.assertEqual(self.deploys(), ["1.4.0"])

    def test_the_deploy_job_runs_in_a_unit_of_its_own_and_its_start_failing_is_logged(self):
        self.release("1.4.0", TIP)
        self.stacks().refresh()
        [job] = self.run.argvs("systemd-run")
        self.assertIn("--unit=guildery-stack-refresh-77", job)
        self.assertIn("--setenv=GUILDERY_STACK_UNIT=guildery-stack-refresh-77", job)
        self.assertEqual(job[-2:], ["/code/bin/stack", "1.4.0"])
        self.run.fail.add(("systemd-run",))
        self.stacks().refresh()
        self.assertIn("the deploy job did not start", (self.cfg.logs / "stack.log").read_text())


class Want(Case):
    def test_marks_a_stack_behind_answers_a_current_one_and_refuses_a_failed_tip(self):
        d = self.stack_dir(deployed=OLD)
        self.release(REL, TIP)
        r = self.stacks().want(REL)
        self.assertEqual((r.code, r.out), (0, f"{REL}: wanted; the next refresh deploys {TIP[:8]}\n"))
        self.assertTrue((d / "want").read_text().strip())
        (d / "deployed").write_text(TIP + "\n")
        self.assertEqual(self.stacks().want(f"release/{REL}").out, f"{REL}: already at {TIP[:8]}\n")
        (d / "deployed").write_text(OLD + "\n")
        (d / "attempted").write_text(TIP + "\n")
        (d / "status.json").write_text(json.dumps({"status": "failed"}))
        r = self.stacks().want(REL)
        self.assertEqual(r.code, 1)
        self.assertIn(f"deploying {TIP[:8]} failed", r.err)

    def test_no_stack_or_no_branch_is_a_refusal(self):
        self.assertIn("no stack yet", self.stacks().want(REL).err)
        self.stack_dir(deployed=OLD)
        self.git.no_branch.add(f"release/{REL}")
        self.assertEqual(self.stacks().want(REL).err, f"stack: {REL}: no branch release/{REL} on origin\n")


class Up(Case):
    def setUp(self):
        super().setUp()
        self.release(REL, TIP)
        wt = self.product / f".claude/worktrees/live-{REL.replace('.', '-')}"
        (wt / "frontend/.output").mkdir(parents=True)
        (wt / "frontend/.output/index.mjs").write_text("x")

    def test_a_first_deploy_allocates_ports_builds_seeds_and_serves(self):
        self.run.exists = False   # no database yet: created, migrated, seeded
        r = self.stacks().up(REL)
        d = self.cfg.stacks / "1-3-14"
        env = dict(l.split("=", 1) for l in (d / "env").read_text().splitlines())
        self.assertEqual((env["INDEX"], env["FE_PORT"], env["BE_PORT"], env["DB"]), ("0", "3200", "8200", "live_1_3_14"))
        self.assertEqual(len(env["SECRET_KEY"]), 40)
        self.assertEqual((r.code, r.out.split(" — ")[0]), (0, f"{REL}: up at {TIP[:8]}"))
        self.assertEqual((d / "deployed").read_text().strip(), TIP)
        self.assertEqual(json.loads((d / "status.json").read_text())["status"], "up")
        self.assertEqual(json.loads((d / "status.json").read_text())["detail"], f"{TIP[:8]} Add the thing")
        self.assertTrue((d / "output/index.mjs").exists())
        self.assertEqual((d / "personas").read_text().splitlines()[0], "app-fr|demo-app-fr@inklyne-demo.com|App demo fr")
        self.assertEqual(len((d / "personas").read_text().splitlines()), 4)
        self.assertIn(("worktree", str(self.product / ".claude/worktrees/live-1-3-14"), TIP, True), self.git.calls)
        self.assertEqual(self.host.calls, [("restart", (UNIT,), 0)])
        self.assertIn("is up at", self.told[0])
        self.assertTrue(any(a[:2] == ["nice", "-n"] for a in self.run.argvs()))

    def test_ports_and_index_go_to_the_first_free_one(self):
        self.stack_dir("1.0.0")   # INDEX=0 taken
        self.stacks().up(REL)
        self.assertIn("INDEX=1\nFE_PORT=3201\nBE_PORT=8201\n", (self.cfg.stacks / "1-3-14/env").read_text())

    def test_already_at_the_tip_and_running_is_a_noop(self):
        self.stack_dir(deployed=TIP)
        self.host.up.add(UNIT)
        r = self.stacks().up(REL)
        self.assertEqual((r.code, r.out), (0, f"{REL}: already at {TIP[:8]}\n"))
        self.assertEqual(self.run.calls, [])

    def test_a_step_failing_records_it_notifies_and_keeps_serving_the_previous_build(self):
        d = self.stack_dir(deployed=OLD)
        self.run.fail.add(("yarn", "install"))
        r = self.stacks().up(REL)
        self.assertEqual(r.code, 1)
        st = json.loads((d / "status.json").read_text())
        self.assertEqual((st["status"], st["detail"]), ("failed", f"frontend dependencies ({TIP[:8]})"))
        self.assertEqual((d / "deployed").read_text().strip(), OLD)
        self.assertIn(f'failed at "frontend dependencies". Still serving {OLD[:8]}.', self.told[0])
        self.assertIn("failed at frontend dependencies", (self.cfg.logs / "stack.log").read_text())

    def test_a_database_whose_migrations_no_longer_apply_is_recreated_a_fresh_one_fails(self):
        calls = []
        migrate = lambda a: a[:4] == ["uv", "run", "alembic", "upgrade"]   # noqa: E731
        orig = self.run.__call__

        class Flaky(Run):
            n = 0

            def __call__(s, argv, **kw):
                if migrate(argv):
                    s.n += 1
                    calls.append(argv)
                    if s.n == 1:
                        s.calls.append((argv, kw))
                        return Answer(1)
                return super().__call__(argv, **kw)
        self.run = Flaky()
        r = self.stacks().up(REL)
        self.assertEqual(r.code, 0)
        self.assertEqual(len(calls), 2)
        self.assertTrue(any("DROP DATABASE IF EXISTS live_1_3_14 WITH (FORCE)" in a[-1] for a in self.run.argvs("psql")))
        self.assertTrue((self.cfg.stacks / "1-3-14/personas").exists())   # recreated: fresh, so seeded
        # a fresh database that cannot migrate is a failure
        self.run = Run()
        self.run.exists = False
        self.run.fail.add(("uv", "run", "alembic"))
        self.stack_dir("1.9.0", deployed=None)
        self.release("1.9.0", TIP)
        self.assertEqual(self.stacks().up("1.9.0").code, 1)
        self.assertEqual(json.loads((self.cfg.stacks / "1-9-0/status.json").read_text())["detail"], f"migrations ({TIP[:8]})")

    def test_a_stack_that_never_answers_fails_at_start(self):
        self.healthy[0] = False
        r = self.stacks().up(REL)
        self.assertEqual(r.code, 1)
        self.assertIn("start (see", json.loads((self.cfg.stacks / "1-3-14/status.json").read_text())["detail"])

    def test_a_running_deploy_refuses_a_second_and_a_missing_branch_is_said(self):
        self.stack_dir()
        with self.store.lock(self.cfg.stacks / "1-3-14/lock", wait=False):
            r = self.stacks().up(REL)
        self.assertEqual((r.code, r.err), (1, f"stack: {REL}: a deploy is already running\n"))
        self.git.no_branch.add(f"release/{REL}")
        self.assertEqual(self.stacks().up(REL).err, f"stack: {REL}: no branch release/{REL} on origin\n")

    def test_a_want_older_than_the_deploy_is_answered_by_it(self):
        d = self.stack_dir(deployed=OLD, want="x\n")
        os.utime(d / "want", (1, 1))
        self.stacks().up(REL)
        self.assertFalse((d / "want").exists())

    def test_up_re_runs_itself_as_a_transient_unit_unless_it_is_in_one(self):
        r = self.stacks(in_unit=False).up(REL)
        self.assertEqual(r.code, 0)
        [call] = self.run.argvs("systemd-run")
        self.assertEqual(call[:3], ["systemd-run", "--user", "--quiet"])
        self.assertIn("--wait", call)
        self.assertIn("--unit=guildery-stack-up-77", call)
        self.assertEqual(call[-3:], ["/code/bin/stack", "up", REL])
        self.assertEqual(self.git.calls, [])   # nothing deployed by the caller itself


class RunUnit(Case):
    def test_the_units_command_runs_backend_and_frontend_until_one_dies(self):
        self.assertEqual(self.stacks().run("1-3-14").err, "stack: 1-3-14: not deployed (bin/stack up <release>)\n")
        d = self.stack_dir(deployed=TIP)
        (d / "output").mkdir()
        specs = []
        Stacks_ = self.stacks()
        Stacks_._supervise = lambda s, log: specs.extend(s) or 1
        self.assertEqual(Stacks_.run("1-3-14").code, 1)
        back, front = specs
        self.assertEqual(back["argv"][:4], ["uv", "run", "--no-sync", "uvicorn"])
        self.assertEqual(back["argv"][-2:], ["--port", "8200"])
        self.assertEqual(back["env"]["DATABASE_URL"], "postgresql://pg/x/live_1_3_14")
        self.assertEqual((front["argv"], front["env"]["NITRO_PORT"], front["env"]["NITRO_HOST"]), (["node", "server/index.mjs"], "3200", "0.0.0.0"))
        self.assertIn(f"start {TIP[:8]}", (d / "run.log").read_text())


class DownAndRemove(Case):
    def test_down_stops_the_unit_and_says_stopped_rm_drops_everything(self):
        d = self.stack_dir(deployed=TIP)
        (self.product / ".claude/worktrees/live-1-3-14").mkdir(parents=True)
        r = self.stacks().down(f"release/{REL}")
        self.assertEqual((r.out, self.run.argvs("systemctl")), (f"{REL}: stopped\n", [["systemctl", "--user", "stop", UNIT]]))
        self.assertEqual(json.loads((d / "status.json").read_text())["status"], "stopped")
        r = self.stacks().rm(REL)
        self.assertEqual((r.code, r.out), (0, f"{REL}: removed\n"))
        self.assertFalse(d.exists())
        self.assertTrue(any("DROP DATABASE IF EXISTS live_1_3_14 WITH (FORCE)" in a[-1] for a in self.run.argvs("psql")))
        self.assertEqual(self.stacks().rm(REL).err, f"stack: {REL}: no stack\n")


class Listing(Case):
    def test_listing_the_url_the_tunnel_and_a_stack_that_says_up_but_is_not(self):
        self.stack_dir(deployed=TIP)
        self.stack_dir("1.4.0")
        self.host.up.add(UNIT)
        p = self.portal()
        token = p.token
        lines = p.listing().splitlines()
        self.assertEqual(lines[0].split(), ["RELEASE", "STATUS", "COMMIT", "URL", "DETAIL"])
        self.assertEqual(lines[1].split()[:4], [REL, "up", TIP[:8], "http://demo.lan:3200"])
        self.assertEqual(lines[2].split()[:3], ["1.4.0", "new", "-"])
        self.assertEqual(lines[-1], f"portal: http://demo.lan:8903/?t={token}")
        self.host.up.clear()
        self.assertEqual(self.portal().listing().splitlines()[1].split()[1], "down")
        self.assertEqual(p.url(), f"http://demo.lan:8903/?t={token}")
        self.assertEqual(p.tunnel("me@box"), "ssh -N -L 8903:127.0.0.1:8903 -L 3200:127.0.0.1:3200 me@box")
        self.assertEqual(oct((self.cfg.stacks / "portal.token").stat().st_mode & 0o777), "0o600")


class Login(Case):
    def setUp(self):
        super().setUp()
        self.stack_dir(deployed=TIP, personas="app-fr|demo-app-fr@inklyne-demo.com|App demo fr\nbad line\n")
        self.posts = []

    def post(self, url, body, headers):
        self.posts.append((url, body, headers))
        return {"accessToken": "A", "refresh_token": "R"}

    def test_a_demo_owner_the_first_one_and_a_new_writer(self):
        p = self.portal(post=self.post)
        s = p.login("1-3-14", "app-fr")
        self.assertEqual((s.access, s.refresh, s.fe_port), ("A", "R", "3200"))
        self.assertEqual(self.posts[0][0], "http://127.0.0.1:8200/api/v1/debug/test-login")
        self.assertEqual(self.posts[0][1], {"email": "demo-app-fr@inklyne-demo.com", "name": "App demo fr"})
        self.assertEqual(self.posts[0][2]["X-Debug-Secret"], "dbg")
        p.login("1-3-14", "")
        self.assertEqual(self.posts[1][1]["email"], "demo-app-fr@inklyne-demo.com")
        p.login("1-3-14", "new")
        self.assertEqual(self.posts[2][1], {"email": "director+1700000000@inklyne-demo.com", "name": "New writer"})

    def test_refusals_carry_their_status(self):
        p = self.portal(post=self.post)
        for slug, persona, status in (("9-9-9", "", 404), ("1-3-14", "nobody", 404)):
            with self.assertRaises(PortalError) as e:
                p.login(slug, persona)
            self.assertEqual(e.exception.status, status)

        def down(url, body, headers):
            raise OSError("refused")
        with self.assertRaises(PortalError) as e:
            self.portal(post=down).login("1-3-14", "")
        self.assertEqual(e.exception.status, 502)
        self.assertIn("Stack 1.3.14 did not answer the login: refused", str(e.exception))

    def test_the_token_opens_the_portal_once_a_cookie_carries_it(self):
        p = self.portal()
        t = p.token
        self.assertEqual((p.admit(t), p.admit("", t), p.admit("x"), p.admit("", ""), p.admit("", "x")), ("set", "ok", "", "", ""))


if __name__ == "__main__":
    unittest.main()
