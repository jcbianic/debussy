"""bin/instance-new (proposal 2026-10-05-d27): an instance in one command, and
its --check (doctor, bin/test, one tick behind shims) finding no call that names
inklyne. The instance is cloned from this tree's HEAD into a throwaway folder;
inside an instance's own --check (INSTANCE_NEW_CHECK) these tests skip, so the
check does not recurse. --here (proposal 2026-10-06-d13, the console's
Installation page) configures a clone of this tree in place."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests import test_workflows as wf   # a module, so its TestCase is not collected here again
from tests.support import ROOT, ice
from roster import roster_path   # bin/lib/roster.py: the departments the instance's scripts read

import sys  # noqa: E402
sys.path.insert(0, str(ROOT / "src"))
from guildery.domain.policy import Policy  # noqa: E402

SCRIPT = ROOT / "bin/instance-new"
CONF_KEYS = ("INSTANCE_NAME", "PRODUCT_NAME", "PRODUCT_PITCH", "RELEASE_NOTES_URL",
             "INKLYNE_REPO", "INKLYNE_DIR", "MODULES_OFF", "STACK_BIND", "CONSOLE_BIND", "REVIEW_BIND")


def named_departments(w: dict) -> set:
    """Every department operating/workflows.json names (as tests/test_workflows.py counts them)."""
    named = {k["lead"] for k in w["threads"].values() if k["lead"] not in ("owner", "committee")}
    named |= {v for k in w["threads"].values() for v in k["voices"]}
    named |= {d for _, d, _ in w["roles"] if d}
    return named | set(w["topic_owners"]) | set(w["issue_gestures"].values())


# An instance's own tree already carries its « instance <Name> » commit (operating/NO_BUILD, an empty
# release pipeline): bin/instance-new run on it again has nothing to commit. These tests are the engine's.
IS_INSTANCE = (ROOT / "operating/NO_BUILD").exists() and subprocess.run(
    ["git", "-C", str(ROOT), "ls-files", "--error-unmatch", "operating/NO_BUILD"], capture_output=True).returncode == 0


# Tests that start a real doctor and a real tick (about 20 s each) run only when GUILDERY_SLOW is set (bin/test --slow).
SLOW = unittest.skipUnless(os.environ.get("GUILDERY_SLOW"), "slow: set GUILDERY_SLOW=1 (bin/test --slow)")


@unittest.skipIf(os.environ.get("INSTANCE_NEW_CHECK"), "inside an instance's --check")
@unittest.skipIf(IS_INSTANCE, "this tree is an instance (operating/NO_BUILD committed): the engine runs these")
@ice
class InstanceNew(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="guildery-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        stubs = self.tmp / "stubs"
        stubs.mkdir()
        for name in ("gh", "omp"):   # bin/doctor, when there is one, asks them: never the network
            (stubs / name).write_text("#!/bin/sh\nexit 0\n")
            (stubs / name).chmod(0o755)
        # bin/doctor's quota line (bin/usage check): a token and a reading, never the network.
        creds = self.tmp / "credentials.json"
        creds.write_text('{"claudeAiOauth": {"accessToken": "tok"}}')
        (stubs / "curl").write_text("#!/bin/sh\nnow=$(date -u +%s)\n"
                                    "printf '{\"five_hour\": {\"utilization\": 10, \"resets_at\": \"%s\"}, \"seven_day\": {\"utilization\": 10, \"resets_at\": \"%s\"}}'"
                                    " \"$(date -u -d @$((now + 7200)) +%FT%TZ)\" \"$(date -u -d @$((now + 259200)) +%FT%TZ)\"\n")
        (stubs / "curl").chmod(0o755)
        drop = ("GUILDERY_HOME", "GUILDERY_INSTANCE_CONF", *CONF_KEYS)
        self.env = {k: v for k, v in os.environ.items() if k not in drop}
        self.env.update(PATH=f"{stubs}:{os.environ['PATH']}", TMPDIR=str(self.tmp), CLAUDE_CREDENTIALS=str(creds),
                        GUILDERY_CACHE=str(self.tmp / "absent/cache"), SECRETS_FILE=str(self.tmp / "absent.env"),
                        GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.invalid",
                        GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.invalid",
                        GUILDERY_LAUNCHD_OFF="1")   # bin/launchd never loads an agent from a test

    def run_script(self, *args, env=None) -> subprocess.CompletedProcess:
        return subprocess.run([str(SCRIPT), *args], capture_output=True, text=True, env=env or self.env, timeout=600)

    def git(self, home: Path, *args) -> str:
        return subprocess.run(["git", "-C", str(home), *args], capture_output=True, text=True, check=True).stdout.strip()

    def new(self, *args) -> Path:
        home = self.tmp / "demo"
        r = self.run_script(str(home), "--name", "Demo", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return home

    def conf(self, home: Path, *more: str) -> dict:
        """The instance's guildery.conf sourced as its scripts source it."""
        names = (*CONF_KEYS, *more)
        script = f'. "{home}/guildery.conf"; ' + "; ".join(f'printf "%s\\0" "${k}"' for k in names)
        env = {k: v for k, v in self.env.items() if k != "GUILDERY_HOME"}
        out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env, check=True).stdout
        return dict(zip(names, out.split("\0")))

    def assert_instance_dir(self, home: Path, depts: bool = False):
        """instance/: its own repository, one commit, instance.conf and no auto objective (and, --depts given,
        its cut roster); the engine's clone tracks none of it and keeps its own operating/routines.json as
        upstream has it."""
        inst = home / "instance"
        self.assertEqual(self.git(inst, "log", "--format=%s"), "instance Demo")
        self.assertEqual(self.git(inst, "status", "--porcelain", "--ignored"), "")
        self.assertEqual(self.git(inst, "ls-files").split(),
                         ["departments/roster.json"] * depts + ["instance.conf", "operating/routines.json"])
        self.assertEqual(self.git(home, "ls-files", "instance", "instance.conf"), "")
        self.assertEqual(self.git(home, "status", "--porcelain", "--ignored", "instance"), "!! instance/")
        engine = json.loads((home / "operating/routines.json").read_text())
        self.assertEqual(json.loads((inst / "operating/routines.json").read_text()),
                         {"about": engine["about"], "routines": []})
        self.assertEqual(self.git(home, "diff", "--stat", "HEAD~1", "--", "operating/routines.json"), "")
        self.assertEqual(self.conf(home, "INSTANCE_DIR")["INSTANCE_DIR"], str(inst))

    def test_demo_instance_is_one_commit_and_its_check_finds_no_inklyne_call(self):
        home = self.new()
        # One commit on this tree's HEAD, on main, nothing left over; no origin, upstream push off.
        self.assertEqual(self.git(home, "log", "-1", "--format=%s%n%P"), f"instance Demo\n{self.git(ROOT, 'rev-parse', 'HEAD')}")
        self.assertEqual(self.git(home, "branch", "--show-current"), "main")
        self.assertEqual(self.git(home, "status", "--porcelain"), "")
        self.assertEqual(self.git(home, "remote"), "upstream")
        self.assertEqual(self.git(home, "remote", "get-url", "--push", "upstream"), "no-push")
        self.assertEqual(self.git(home, "config", "merge.ours.driver"), "true")
        # The instance's files.
        self.assertEqual(self.git(home, "ls-files", "operating/NO_BUILD", ".gitattributes").split(),
                         [".gitattributes", "operating/NO_BUILD"])
        self.assert_instance_dir(home)
        self.assertEqual(self.conf(home), {
            "INSTANCE_NAME": "Demo", "PRODUCT_NAME": "Demo", "PRODUCT_PITCH": "", "RELEASE_NOTES_URL": "",
            "INKLYNE_REPO": "", "INKLYNE_DIR": "", "MODULES_OFF": "verify stacks release-watch discord",
            "STACK_BIND": "127.0.0.1", "CONSOLE_BIND": "127.0.0.1", "REVIEW_BIND": "127.0.0.1"})
        owned = ["constitution.md", "norms/x.md", "departments/roster.json", "operating/prompts/governor.md",
                 "operating/workflows.json", "operating/pipeline.json"]
        attrs = self.git(home, "check-attr", "merge", "--", *owned, "bin/tick").splitlines()
        self.assertEqual(attrs, [f"{p}: merge: ours" for p in owned] + ["bin/tick: merge: unspecified"])
        pipeline = json.loads((home / "operating/pipeline.json").read_text())
        self.assertEqual(pipeline["release_steps"], [])
        self.assertEqual(pipeline["gates"], json.loads((ROOT / "operating/pipeline.json").read_text())["gates"])
        for f in ("departments/roster.json", "operating/workflows.json"):   # no --depts: as upstream
            self.assertEqual(json.loads((home / f).read_text()), json.loads((ROOT / f).read_text()), f)
        self.assertEqual(roster_path(home), home / "departments/roster.json")   # and the engine's is the one read

    @SLOW
    def test_demo_instance_check_runs_a_real_doctor_and_tick_and_finds_no_inklyne_call(self):
        home = self.new()
        # Its bin/test is not run here (it would be this whole suite again, most of its duration): see test_check_runs_the_instances_bin_test.
        r = self.run_script("--check", str(home), env={**self.env, "INSTANCE_CHECK_SKIP_TEST": "1"})
        self.assertIn("test: skipped", r.stdout)
        self.assertIn("tick: ok", r.stdout)
        self.assertRegex(r.stdout, re.compile(r"^calls: [1-9]", re.M))   # the shims saw the tick's calls
        self.assertRegex(r.stdout, re.compile(r"^    gh ", re.M))
        self.assertIn("calls naming inklyne: 0\n", r.stdout)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # The tick ran elsewhere: the doctor's quota reading is all the check left, beside instance/ untouched.
        self.assertEqual(self.git(home, "status", "--porcelain", "--ignored", "--untracked-files=all").splitlines(),
                         ["!! instance/", "!! runtime/usage.json"])
        self.assertEqual(self.git(home / "instance", "status", "--porcelain", "--ignored"), "")

    def test_check_runs_the_instances_bin_test(self):
        home = self.new()
        stub = home / "bin/test"   # stands for the instance's suite: the check runs it and reports its "Ran" line
        stub.write_text('#!/bin/sh\necho "Ran 7 tests in 0.1s"\n')
        stub.chmod(0o755)
        for name in ("doctor", "tick"):   # the check's own steps 1 and 3 (real ones: the slow test above); here they only have to pass
            (home / "bin" / name).write_text("#!/bin/sh\necho stub\nexit 0\n")
        r = self.run_script("--check", str(home))
        self.assertIn("doctor: ok", r.stdout)
        self.assertIn("tick: ok", r.stdout)
        self.assertIn("test: ok (Ran 7 tests in 0.1s)", r.stdout)
        stub.write_text("#!/bin/sh\necho boom\nexit 3\n")
        r = self.run_script("--check", str(home))
        self.assertIn("test: exit 3", r.stdout)
        self.assertIn("check: failed (test)", r.stdout)
        self.assertEqual(r.returncode, 1)

    def test_depts_keep_only_those_in_roster_and_workflows(self):
        # governor, ops and product, those of them this tree has (an instance may have cut them already)
        keep = {"governor"} | ({"ops", "product"} & wf.ROSTER)
        home = self.new("--depts", ",".join(sorted(keep)), "--repo", "acme/demo", "--product-dir", "/srv/demo")
        upstream_roster = json.loads((ROOT / "departments/roster.json").read_text())["departments"]
        roster = json.loads(roster_path(home).read_text())
        self.assertEqual(roster_path(home), home / "instance/departments/roster.json")
        self.assertEqual([d["id"] for d in roster["departments"]], [d["id"] for d in upstream_roster if d["id"] in keep])
        # The engine's roster stays the whole catalogue of models.
        self.assertEqual(json.loads((home / "departments/roster.json").read_text())["departments"], upstream_roster)
        self.assert_instance_dir(home, depts=True)
        w = json.loads((home / "operating/workflows.json").read_text())
        self.assertEqual(named_departments(w), keep)
        Policy.from_docs(w)   # still a file the rules take (a malformed one raises)
        # Item mappings survive; the rest is bin/instance-new's cut (tests/test_workflows.py cut).
        upstream = json.loads((ROOT / "operating/workflows.json").read_text())
        self.assertEqual([r[2] for r in w["roles"] if r[2]], [r[2] for r in upstream["roles"] if r[2]])
        self.assertEqual(w, wf.cut(upstream, keep))
        conf = self.conf(home)
        self.assertEqual((conf["INKLYNE_REPO"], conf["INKLYNE_DIR"]), ("acme/demo", "/srv/demo"))

    def test_refusals_leave_nothing(self):
        (self.tmp / "full").mkdir()
        (self.tmp / "full/x").write_text("")
        cases = {
            "no governor": ("--depts", "ops,product"),
            "unknown department": ("--depts", "governor,nope"),
            "quote in the name": ("--name", 'De"mo'),
            "repo not owner/name": ("--repo", "demo"),
        }
        for why, args in cases.items():
            with self.subTest(why):
                r = self.run_script(str(self.tmp / "demo"), "--name", "Demo", *args)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertFalse((self.tmp / "demo").exists())
        r = self.run_script(str(self.tmp / "full"), "--name", "Demo")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(os.listdir(self.tmp / "full"), ["x"])

    _src = _base = None   # per class: this tree as a repository, and one clone of it, made once (git clone is most of these tests' time)

    def source(self) -> Path:
        """This tree as a repository: its HEAD, plus its uncommitted and untracked files in one more
        commit, so that a clone of it runs the bin/instance-new under test."""
        cls = type(self)
        if cls._src is None:
            root = Path(tempfile.mkdtemp(prefix="guildery-test-src-"))
            cls.addClassCleanup(shutil.rmtree, root, True)
            src = root / "source"
            subprocess.run(["git", "clone", "-q", str(ROOT), str(src)], check=True, env=self.env)
            changed = self.git(ROOT, "ls-files", "-z", "-m", "-o", "--exclude-standard").split("\0")
            for f in filter(None, changed):
                if (ROOT / f).is_file():
                    (src / f).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(ROOT / f, src / f)
                else:
                    (src / f).unlink(missing_ok=True)
            if self.git(src, "status", "--porcelain"):
                subprocess.run(["git", "-C", str(src), "add", "-A"], check=True, env=self.env)
                subprocess.run(["git", "-C", str(src), "commit", "-q", "-m", "tree under test"], check=True, env=self.env)
            subprocess.run(["git", "clone", "-q", str(src), str(root / "base")], check=True, env=self.env)
            subprocess.run(["git", "-C", str(root / "base"), "gc", "-q"], check=True, env=self.env)   # few files to copy
            cls._src, cls._base = src, root / "base"
        return cls._src

    def clone(self, src: Path, name: str) -> Path:
        """A fresh clone of src (origin = src): a copy of the one clone made once, as git clone would leave it."""
        self.assertEqual(src, self.source())
        home = self.tmp / name
        # macOS: /bin/cp -c clones the files (copy-on-write), where a creation per file is what costs; elsewhere a plain copy.
        if subprocess.run(["/bin/cp", "-cR", str(type(self)._base), str(home)], capture_output=True).returncode != 0:
            shutil.rmtree(home, True)
            shutil.copytree(type(self)._base, home, symlinks=True)
        return home

    def here(self, home: Path, *args) -> subprocess.CompletedProcess:
        return subprocess.run([str(home / "bin/instance-new"), "--here", "--name", "Demo", *args],
                              capture_output=True, text=True, env=self.env, timeout=120)

    def test_here_configures_its_own_clone_once(self):
        src = self.source()
        home = self.clone(src, "fresh")
        events = home / "memory/log/events"
        events.mkdir(parents=True)
        # The Installation page's own event, written before its configure: still a fresh clone.
        (events / "2026-10-06.jsonl").write_text('{"ts": "2026-10-06T10:00:00+02:00", "kind": "install.doctor", "ok": true}\n')
        r = self.here(home, "--depts", "governor,ops,product", "--repo", "acme/demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.git(home, "log", "-1", "--format=%s%n%P"), f"instance Demo\n{self.git(src, 'rev-parse', 'HEAD')}")
        self.assertEqual(self.git(home, "status", "--porcelain"), "")
        # origin was the source: now upstream, push off, and no origin.
        self.assertEqual(self.git(home, "remote"), "upstream")
        self.assertEqual(self.git(home, "remote", "get-url", "upstream"), str(src))
        self.assertEqual(self.git(home, "remote", "get-url", "--push", "upstream"), "no-push")
        self.assertEqual(self.git(home, "config", "merge.ours.driver"), "true")
        self.assertEqual(self.git(home, "ls-files", "operating/NO_BUILD", ".gitattributes").split(),
                         [".gitattributes", "operating/NO_BUILD"])
        self.assert_instance_dir(home, depts=True)
        conf = self.conf(home)
        self.assertEqual((conf["INSTANCE_NAME"], conf["INKLYNE_REPO"], conf["INKLYNE_DIR"]), ("Demo", "acme/demo", ""))
        roster = json.loads(roster_path(home).read_text())
        self.assertEqual([d["id"] for d in roster["departments"]], ["governor", "product", "ops"])

        head = self.git(home, "rev-parse", "HEAD")
        r = self.here(home)   # installed now: never configured twice
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("already installed", r.stderr)
        self.assertEqual(self.git(home, "rev-parse", "HEAD"), head)

    def test_here_refuses_an_installed_or_modified_home_and_leaves_it(self):
        src = self.source()
        head = self.git(src, "rev-parse", "HEAD")
        cases = {
            "an event of its own (the Guildery)": ("memory/log/events/2026-10-01.jsonl",
                                                   '{"ts": "2026-10-01T09:00:00+02:00", "kind": "tick.ran"}\n', 1),
            "an instance/instance.conf": ("instance/instance.conf", 'INSTANCE_NAME="Other"\n', 1),
            "a tracked file modified": ("constitution.md", "\nedited\n", 1),
            "an untracked file": ("notes.txt", "draft\n", 1),
        }
        for i, (why, (rel, text, code)) in enumerate(cases.items()):
            with self.subTest(why):
                home = self.clone(src, f"refused-{i}")
                (home / rel).parent.mkdir(parents=True, exist_ok=True)
                with open(home / rel, "a") as f:
                    f.write(text)
                r = self.here(home)
                self.assertEqual(r.returncode, code, r.stderr)
                self.assertEqual(self.git(home, "rev-parse", "HEAD"), head)
                self.assertEqual(self.git(home, "remote"), "origin")
                self.assertFalse((home / "operating/NO_BUILD").exists())
        home = self.clone(src, "bad-input")
        r = self.here(home, "--repo", "demo")   # the same input checks as a new instance
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual((self.git(home, "status", "--porcelain"), self.git(home, "remote")), ("", "origin"))


if __name__ == "__main__":
    unittest.main()
