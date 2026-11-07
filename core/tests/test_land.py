"""bin/land: main's judge, no approval step, and the tests that never shrink (exit 3).

Each test lands branches in a throwaway repository: this tree's bin/land and
bin/lib/svc, a stub bin/test (one test per line of tests/cases, fails while
tests/fail exists: the real one would run this file again), a systemctl shim
on PATH that only notes its calls. Worktrees sit beside it, in
the test's temp dir; git reads no user or system config.
"""
import fcntl
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest

from tests import gitfix
from tests.support import ROOT, tmp_home

STUB_TEST = """#!/usr/bin/env bash
cd "$(dirname "$(readlink -f "$0")")/.."
[ ! -e tests/fail ] || { echo "FAIL: test_fail (tests.fail)"; exit 1; }
echo "Ran $(grep -c . tests/cases) tests in 0.001s"
"""
FILES = {
    "bin/test": STUB_TEST,
    "AGENTS.md": "# Working on it\n",
    "tests/__init__.py": "",
    "tests/support.py": "ROOT = None\n",
    "tests/paths.py": "PATHS = {}\n",
    "tests/test_a.py": "A = 1\n",
    "tests/cases": "one\ntwo\nthree\n",
    "lib.txt": "base\n",
    ".gitignore": "__pycache__/\nruntime/\nmemory/\n",
    "core/console2/.gitignore": "node_modules\n.output\n.output.new\n.output.old\n.output.next\n",
}


class LandCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # One committed template, copied per test: git init and the first commit once.
        cls.template = tempfile.mkdtemp(prefix="guildery-land-")
        cls.addClassCleanup(shutil.rmtree, cls.template, True)
        cls.env = {k: v for k, v in os.environ.items() if k != "GUILDERY_HOME"}
        cls.env.update(HOME=cls.template, PYTHONPATH=str(ROOT / "core/src"),   # bin/lib/svc is a launcher on the package
                       GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                       GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                       GIT_COMMITTER_EMAIL="t@t", LAND_SETTLE_S="0", LAND_LOCK_WAIT_S="5", LAND_FULL_BATCH="1",   # a whole suite after every landing
                       # A commit's detached `gc --auto` / `maintenance run --auto` writes gc.pid and
                       # objects/maintenance.lock in the template's .git while a test copies it.
                       GIT_CONFIG_COUNT="2", GIT_CONFIG_KEY_0="gc.auto", GIT_CONFIG_VALUE_0="0",
                       GIT_CONFIG_KEY_1="maintenance.auto", GIT_CONFIG_VALUE_1="false")
        repo = os.path.join(cls.template, "home")
        files = dict(FILES, **{rel: (ROOT / rel).read_text() for rel in ("bin/land", "bin/lib/svc", "bin/lib/pyrun", "bin/lib/python312", "bin/console2")})
        for rel, text in files.items():
            p = os.path.join(repo, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write(text)
        for rel in ("bin/land", "bin/lib/svc", "bin/lib/pyrun", "bin/lib/python312", "bin/test", "bin/console2"):
            os.chmod(os.path.join(repo, rel), 0o755)
        subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True, env=cls.env)
        subprocess.run(["git", "-C", repo, "add", "-A"], check=True, env=cls.env)
        subprocess.run(["git", "-C", repo, "commit", "-qm", "base"], check=True, env=cls.env)

    def setUp(self):
        self.tmp = tmp_home(self)
        self.home = self.tmp / "home"
        shutil.copytree(os.path.join(self.template, "home"), self.home, symlinks=True,
                        ignore=shutil.ignore_patterns("*.lock", "gc.pid"))   # never a lock a git left running
        shim = self.tmp / "shim"
        shim.mkdir()
        (shim / "systemctl").write_text(f'#!/bin/sh\necho "$*" >> "{self.tmp}/systemctl.log"\n')
        (shim / "systemctl").chmod(0o755)
        # pnpm stand-in: never the real one. `install` makes node_modules, `build` writes the
        # production output into CONSOLE_OUTPUT_DIR (its index.mjs says which build) unless
        # pnpm-fail exists. Each call is a line of pnpm.log.
        (shim / "pnpm").write_text(f'''#!/bin/sh
echo "$* | out=$CONSOLE_OUTPUT_DIR build=$CONSOLE_BUILD_DIR core=${{CONSOLE_CORE_URL:-}}" >> "{self.tmp}/pnpm.log"
case "$1" in
  install) mkdir -p node_modules; : > node_modules/.modules.yaml ;;
  build) [ ! -e "{self.tmp}/pnpm-fail" ] || {{ echo "ERROR  Nuxt build failed: boom" >&2; exit 1; }}
         mkdir -p "$CONSOLE_OUTPUT_DIR/server"; echo "build $CONSOLE_BUILD_ID $(cat app/page.txt)" > "$CONSOLE_OUTPUT_DIR/server/index.mjs" ;;
esac
''')
        (shim / "pnpm").chmod(0o755)
        gh = gitfix.origin(self.home, self.tmp)   # a bare origin and a gh shim: a landing goes through a PR
        self.env = dict(self.env, PATH=f"{gh}:{shim}:{self.env['PATH']}")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", "-C", str(cwd or self.home), *args], check=True,
                              capture_output=True, text=True, env=self.env).stdout.strip()

    def commit(self, wt, changes: dict, msg="change"):
        """changes: path → new text, None to delete, ("mv", new path) to rename."""
        for rel, text in changes.items():
            p = wt / rel
            if text is None:
                self.git("rm", "-q", rel, cwd=wt)
            elif isinstance(text, tuple):
                self.git("mv", rel, text[1], cwd=wt)
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text)
                self.git("add", rel, cwd=wt)
        self.git("commit", "-qm", msg, cwd=wt)

    def branch(self, slug, changes: dict):
        wt = self.tmp / f"guildery-{slug}"
        self.git("worktree", "add", "-q", str(wt), "-b", slug, "main")
        self.commit(wt, changes)
        return wt

    def land(self, slug, *, from_wt=None, env=None):
        """bin/land <slug>, the home's, or the worktree's copy when from_wt is given."""
        land = (from_wt or self.home) / "bin/land"
        return subprocess.run([str(land), slug], capture_output=True, text=True, env=env or self.env,
                              stdin=subprocess.DEVNULL, timeout=60)

    def events(self):
        out = []
        for f in sorted((self.home / "memory/log/events").glob("*.jsonl")):
            out += [json.loads(line) for line in f.read_text().splitlines()]
        return out


class Land(LandCase):
    def test_the_landing_goes_through_a_pull_request_on_origin(self):
        self.branch("viapr", {"lib.txt": "changed\n"})
        r = self.land("viapr")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.git("rev-parse", "origin/main"), self.git("rev-parse", "main"))
        self.assertEqual(self.git("-C", str(self.tmp / "origin.git"), "branch", "--list", "land/*"), "")
        calls = (self.tmp / "gh.log").read_text().splitlines()
        self.assertEqual([c.split()[0:2] for c in calls if c.startswith("pr merge") or "/pulls" in c], [["api", "-X"], ["pr", "merge"]])

    def test_an_ordinary_branch_lands_under_mains_judge(self):
        wt = self.branch("plain", {"lib.txt": "changed\n", "tests/paths.py": 'PATHS = {"m": {}}\n'})
        self.commit(wt, {"extra.txt": "second\n"})
        # main's judge moved on after the branch was cut: the worktree's older copy hands over to it.
        mark = (self.home / "bin/land").read_text().replace(
            "set -uo pipefail\n", "set -uo pipefail\necho \"judge: main's\" >&2\n", 1)
        (self.home / "bin/land").write_text(mark)
        self.git("commit", "-qam", "main's judge")
        self.git("push", "-q", "origin", "main")   # what origin holds is what main holds
        r = self.land("plain", from_wt=wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("judge: main's", r.stderr)
        self.assertEqual((self.home / "lib.txt").read_text(), "changed\n")
        self.assertEqual((self.home / "extra.txt").read_text(), "second\n")
        # One landing, one commit on main past the judge's: the two branch commits are squashed.
        landed = self.git("log", "--format=%s", "HEAD~1..HEAD").splitlines()
        self.assertEqual(len(landed), 1, landed)
        self.assertTrue(landed[0].endswith("(+1 commits)"), landed)
        self.assertEqual(self.git("log", "-1", "--format=%s", "HEAD~1"), "main's judge")
        self.assertFalse(wt.exists())
        ok = self.events()[-1]
        self.assertEqual((ok["kind"], ok["landed"]), ("land.ok", True))
        self.assertIn("tests: 3", " ".join(ok["checks"]))
        self.assertFalse((self.tmp / "systemctl.log").exists())

    def test_the_judge_and_the_tests_land_like_any_file(self):
        # No path waits for the Director: bin/land, bin/test and AGENTS.md land at once.
        new_land = (self.home / "bin/land").read_text() + "# reviewed by nobody\n"
        wt = self.branch("judge", {"bin/land": new_land, "bin/test": STUB_TEST + "# weaker\n",
                                   "AGENTS.md": "# Working on it, changed\n"})
        r = self.land("judge", from_wt=wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / "bin/land").read_text(), new_land)
        self.assertEqual(self.events()[-1]["kind"], "land.ok")

    def test_a_test_file_deleted_or_renamed_lands_like_any_other_change(self):
        # The tests may evolve (Director, 2026-11-03): a deletion or a rename is judged by the branch's bin/test, not refused.
        ran = self.tmp / "branch-bin-test-ran"
        weak = f'#!/usr/bin/env bash\ntouch "{ran}"\necho "Ran 9 tests in 0s"\n'
        for slug, change in (("gone", {"tests/test_a.py": None}), ("moved", {"tests/paths.py": ("mv", "tests/places.py")})):
            with self.subTest(slug):
                ran.unlink(missing_ok=True)
                wt = self.branch(slug, {**change, "bin/test": weak})
                r = self.land(slug)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertTrue(ran.exists(), "the branch's bin/test did not run")
                self.assertEqual(self.events()[-1]["kind"], "land.ok")
                self.assertFalse(wt.exists())
        self.assertFalse((self.home / "tests/test_a.py").exists())
        self.assertEqual(((self.home / "tests/paths.py").exists(), (self.home / "tests/places.py").exists()), (False, True))

    def test_a_failing_bin_test_is_still_3(self):
        self.branch("red", {"tests/fail": "1\n"})
        r = self.land("red")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertNotIn("running it again", r.stderr)
        refused = self.events()[-1]
        self.assertEqual((refused["kind"], refused["reason"]), ("land.refused", "test"))

    def killed_bin_test(self, kills):
        """The branch's bin/test: killed by SIGTERM on its first `kills` runs (another run's
        `pkill -f 'unittest discover'`), then green; each run counted in the tmp dir's runs."""
        runs = self.tmp / "runs"
        return runs, f"""#!/usr/bin/env bash
set -e
n=$(cat "{runs}" 2>/dev/null || echo 0); echo $((n + 1)) > "{runs}"
[ "$n" -ge {kills} ] || sh -c 'kill -TERM $$'
echo "Ran 3 tests in 0.001s"
"""

    def test_a_bin_test_killed_by_a_signal_once_is_run_again_and_lands(self):
        runs, stub = self.killed_bin_test(1)
        self.branch("sig", {"bin/test": stub, "lib.txt": "sig\n"})
        r = self.land("sig")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("bin/test killed by a signal (exit 143), running it again", r.stderr)
        self.assertEqual(runs.read_text().strip(), "2")
        self.assertEqual((self.home / "lib.txt").read_text(), "sig\n")
        ok = self.events()[-1]
        self.assertEqual(ok["kind"], "land.ok")
        self.assertIn("tests: 3", " ".join(ok["checks"]))

    def test_a_bin_test_killed_twice_is_refused_1_signal_with_main_untouched(self):
        runs, stub = self.killed_bin_test(2)
        wt = self.branch("sig2", {"bin/test": stub, "lib.txt": "sig2\n"})
        main = self.git("rev-parse", "main")
        r = self.land("sig2")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(runs.read_text().strip(), "2")
        self.assertEqual(self.git("rev-parse", "main"), main)
        self.assertTrue(wt.exists())
        refused = self.events()[-1]
        self.assertEqual((refused["kind"], refused["reason"], refused["landed"]),
                         ("land.refused", "signal", False))
        self.assertIn("interrupted by a signal twice (exit 143)", refused["detail"])
        # the signals gone, the same head lands at the next try (the tick retries a 1)
        r = self.land("sig2")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / "lib.txt").read_text(), "sig2\n")

    def test_no_lock_wait_refuses_at_once_while_held_and_lands_once_free(self):
        # The tick passes LAND_LOCK_WAIT_S=0, which Homebrew's flock refuses as « -w 0 ».
        self.branch("now", {"lib.txt": "now\n"})
        env = dict(self.env, LAND_LOCK_WAIT_S="0")
        (self.home / "runtime").mkdir(exist_ok=True)
        with open(self.home / "runtime/land.lock", "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            start = time.monotonic()
            r = self.land("now", env=env)
            elapsed = time.monotonic() - start
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertLess(elapsed, 3, "bin/land waited for the lock")
        refused = self.events()[-1]
        self.assertEqual((refused["kind"], refused["reason"]), ("land.refused", "lock"))
        r = self.land("now", env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.events()[-1]["kind"], "land.ok")
        self.assertEqual((self.home / "lib.txt").read_text(), "now\n")

    def test_fewer_tests_than_the_last_landing_lands_and_the_count_is_recorded(self):
        self.branch("more", {"tests/cases": "one\ntwo\nthree\nfour\n"})
        self.assertEqual(self.land("more").returncode, 0)
        self.branch("fewer", {"tests/cases": "one\ntwo\nthree\n", "lib.txt": "fewer\n"})
        r = self.land("fewer")
        self.assertEqual(r.returncode, 0, r.stderr)
        landed = self.events()[-1]
        self.assertEqual(landed["kind"], "land.ok")
        self.assertTrue(any(c.startswith("tests: 3 (") for c in landed["checks"]), landed["checks"])
        self.assertEqual((self.home / "lib.txt").read_text(), "fewer\n")

    def test_a_rebase_conflict_is_2_and_a_clash_with_the_homes_work_is_4_end_to_end(self):
        # The launcher, the package and real git, as the tick runs it: exit 2 (aborted, the worktree as it was), exit 4.
        wt = self.branch("conf", {"lib.txt": "branch\n"})
        (self.home / "lib.txt").write_text("main\n")
        self.git("commit", "-qam", "main moves")
        self.git("push", "-q", "origin", "main")   # what origin holds is what main holds
        head = self.git("rev-parse", "conf")
        r = self.land("conf")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("lib.txt", r.stderr)
        self.assertEqual(self.git("rev-parse", "conf"), head)
        self.assertEqual((self.events()[-1]["kind"], self.events()[-1]["reason"]), ("land.refused", "conflict"))
        self.branch("clash", {"tests/cases": "one\ntwo\nthree\nfour\n"})
        (self.home / "tests/cases").write_text("one\ntwo\nthree\nfive\n")   # the home's own, uncommitted
        main = self.git("rev-parse", "main")
        r = self.land("clash")
        self.assertEqual(r.returncode, 4, r.stderr)
        self.assertEqual(self.git("rev-parse", "main"), main)
        self.assertEqual((self.home / "tests/cases").read_text(), "one\ntwo\nthree\nfive\n")
        self.assertEqual(self.events()[-1]["reason"], "stash")

    def fast_bin_test(self):
        """A bin/test that knows --fast: notes its arguments, a fast run of one test whose suite
        counts tests/cases; the whole suite fails while tests/full-fail exists."""
        return f"""#!/usr/bin/env bash
cd "$(dirname "$(readlink -f "$0")")/.."
echo "$*" >> "{self.tmp}/bin-test.args"
if [ "${{1:-}}" = --fast ]; then
  echo "bin/test: fast run, 1 of 3 units"; echo "Ran 1 test in 0.001s"; echo "Suite $(grep -c . tests/cases) tests"; exit 0
fi
[ ! -e tests/full-fail ] || {{ echo "FAIL: test_full (tests.full)"; exit 1; }}
echo "Ran $(grep -c . tests/cases) tests in 0.001s"
"""

    def wait_event(self, kind, timeout=30):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            got = [e for e in self.events() if e["kind"] == kind]
            if got:
                return got[-1]
            time.sleep(0.2)
        self.fail(f"no {kind} event within {timeout}s: {[e['kind'] for e in self.events()]}")

    def test_a_fast_run_lands_then_the_whole_suite_runs_in_the_background(self):
        self.branch("quick", {"bin/test": self.fast_bin_test(), "lib.txt": "quick\n"})
        r = self.land("quick")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("the whole suite runs in the background", r.stdout)
        ok = [e for e in self.events() if e["kind"] == "land.ok"][-1]
        # the suite's count (Suite 3), not the one test the fast run ran
        self.assertIn("tests: 3 (", " ".join(ok["checks"]))
        self.assertIn("fast", " ".join(ok["checks"]))
        full = self.wait_event("land.full_ok")
        self.assertIn("tests: 3 (", " ".join(full["checks"]))
        self.assertEqual(full["slug"], "quick")
        args = (self.tmp / "bin-test.args").read_text().splitlines()
        self.assertEqual(args[0].split()[0], "--fast")
        self.assertEqual(sorted(args[0].split()[1:]), ["bin/test", "lib.txt"])
        self.assertEqual(args[1], "")   # the whole suite: no argument
        self.assertEqual(list((self.home / ".worktrees").glob("land-full-*")), [])

    def test_the_whole_suite_failing_after_the_merge_tells_the_director_and_reverts_nothing(self):
        told = self.tmp / "notify.log"
        (self.home / "bin/notify").write_text(f'#!/bin/sh\necho "$*" >> "{told}"\n')
        (self.home / "bin/notify").chmod(0o755)
        self.git("add", "bin/notify")
        self.git("commit", "-qm", "notify stand-in")
        self.git("push", "-q", "origin", "main")   # what origin holds is what main holds
        self.branch("late", {"bin/test": self.fast_bin_test(), "tests/full-fail": "1\n", "lib.txt": "late\n"})
        r = self.land("late")
        self.assertEqual(r.returncode, 0, r.stderr)
        landed = self.git("rev-parse", "main")
        failed = self.wait_event("land.full_failed")
        self.assertEqual((failed["reason"], failed["landed"], failed["slug"]), ("test", True, "late"))
        self.assertIn("FAIL: test_full (tests.full)", failed["detail"])
        end = time.monotonic() + 10
        while not told.exists() and time.monotonic() < end:
            time.sleep(0.1)
        self.assertIn("la suite complète a échoué", told.read_text())
        self.assertEqual(self.git("rev-parse", "main"), landed)
        self.assertEqual((self.home / "lib.txt").read_text(), "late\n")
        self.assertEqual(list((self.home / ".worktrees").glob("land-full-*")), [])

    def test_a_run_that_was_the_whole_suite_starts_no_background_one(self):
        self.branch("whole", {"lib.txt": "whole\n"})
        r = self.land("whole")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("background", r.stdout)
        self.assertFalse((self.home / "runtime/land-full").exists())

    def test_a_service_not_running_before_the_merge_lands_unrestarted_and_named(self):
        # macOS: the console2 started by hand is no launchd agent, svc says it inactive. uname says
        # Linux so svc goes through the shim on any host, never a real service manager.
        shim = self.tmp / "shim"
        (shim / "uname").write_text("#!/bin/sh\necho Linux\n")
        (shim / "uname").chmod(0o755)
        (shim / "systemctl").write_text(f'#!/bin/sh\necho "$*" >> "{self.tmp}/systemctl.log"\n'
                                        'case "$*" in *is-active*guildery-console2*) exit 3 ;; esac\n')
        self.branch("console", {"bin/lib/note.txt": "new\n",
                                "bin/responder": "#!/usr/bin/env python3\nprint('new')\n"})
        r = self.land("console")
        self.assertEqual(r.returncode, 0, r.stderr)
        # the gateway follows the bin/lib change; the console2 is the one reported down
        self.assertIn("guildery-console2 not running before the merge", r.stdout)
        self.assertIn("restarted guildery-responder guildery-gateway, active", r.stdout)
        self.assertEqual((self.home / "bin/lib/note.txt").read_text(), "new\n")
        self.assertNotIn("Revert", self.git("log", "-1", "--format=%s"))
        calls = (self.tmp / "systemctl.log").read_text()
        self.assertIn("restart guildery-responder", calls)
        self.assertNotIn("restart guildery-console2", calls)
        self.assertEqual(self.events()[-1]["kind"], "land.ok")


CONSOLE2 = {"core/console2/package.json": "{}\n", "core/console2/pnpm-lock.yaml": "lock\n"}


class LandConsole2(LandCase):
    """The console v2 (J4): the production build before the merge, the units it restarts. Inherits
    LandCase's repository and shims."""

    def calls(self, name):
        f = self.tmp / name
        return f.read_text().splitlines() if f.exists() else []

    def units(self, down=(), broken=()):
        """systemctl as a host where `down` units are not installed (inactive from the start) and
        `broken` ones crash after a restart. Same log as the default shim."""
        shim = self.tmp / "shim"
        (shim / "systemctl").write_text(f'''#!/bin/sh
echo "$*" >> "{self.tmp}/systemctl.log"
eval last=\\${{$#}}
case "$*" in *restart*) case " {' '.join(broken)} " in *" $last "*) echo "$last" >> "{self.tmp}/broken.now" ;; esac ;; esac
case "$*" in *is-active*)
  case " {' '.join(down)} " in *" $last "*) exit 3 ;; esac
  grep -qx "$last" "{self.tmp}/broken.now" 2>/dev/null && exit 3
  exit 0 ;;
esac
''')
        (shim / "uname").write_text("#!/bin/sh\necho Linux\n")
        (shim / "uname").chmod(0o755)

    def restarts(self):
        return [c.split()[-1] for c in self.calls("systemctl.log") if " restart " in f" {c} "]

    def test_a_console2_change_is_built_before_the_merge_then_swapped_and_restarted(self):
        self.units()
        old = self.home / "core/console2/.output/server"
        old.mkdir(parents=True)
        (old / "index.mjs").write_text("old build\n")
        self.branch("ui", dict(CONSOLE2, **{"core/console2/app/page.txt": "v1"}))
        r = self.land("ui")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("console2 build ok", r.stdout)
        pnpm = self.calls("pnpm.log")
        self.assertEqual([c.split(" |")[0] for c in pnpm], ["install --frozen-lockfile", "build"])
        # beside what serves, the core read at run time
        self.assertIn(f"out=", pnpm[1])
        self.assertIn("/console2/.output.new ", pnpm[1])
        self.assertIn("build= ", pnpm[1])   # a copy of its own: never the dev's .nuxt
        self.assertTrue(pnpm[1].endswith("core="))
        self.assertTrue((self.home / "core/console2/.output/server/index.mjs").read_text().startswith("build "))
        self.assertIn("v1", (self.home / "core/console2/.output/server/index.mjs").read_text())
        self.assertEqual((self.home / "core/console2/.output.old/server/index.mjs").read_text(), "old build\n")
        self.assertEqual(self.restarts(), ["guildery-console2"])
        ok = self.events()[-1]
        self.assertEqual(ok["restarted"], ["guildery-console2"])
        self.assertIn("console2 build", ok["checks"])

    def test_a_gateway_change_restarts_the_gateway_then_the_console2_without_a_build(self):
        self.units()
        self.branch("gw", {"core/console2/gateway/guildery_gateway/app.py": "A = 1\n"})
        r = self.land("gw")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls("pnpm.log"), [])
        self.assertEqual(self.restarts(), ["guildery-gateway", "guildery-console2"])
        self.assertFalse((self.home / "core/console2/.output").exists())
        for rel in ("bin/gateway",):
            self.branch("gw2", {rel: "#!/usr/bin/env bash\ntrue\n"})
        self.assertEqual(self.land("gw2").returncode, 0)
        self.assertEqual(self.restarts()[2:], ["guildery-gateway", "guildery-console2"])

    def test_a_lib_change_restarts_the_gateway_and_a_responder_change_only_itself(self):
        self.units()
        self.branch("lib", {"bin/lib/x.txt": "x\n"})
        self.assertEqual(self.land("lib").returncode, 0)
        self.assertEqual(self.restarts(), ["guildery-gateway", "guildery-console2"])
        self.branch("resp", {"bin/responder": "#!/usr/bin/env python3\nprint('r')\n"})
        self.assertEqual(self.land("resp").returncode, 0)
        self.assertEqual(self.restarts()[2:], ["guildery-responder"])

    def test_a_gateway_not_running_is_named_not_restarted_on_a_lib_change(self):
        self.units(down=("guildery-gateway",))
        self.branch("cd", {"bin/lib/x.txt": "x\n"})
        r = self.land("cd")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("guildery-gateway not running before the merge", r.stdout)
        self.assertEqual(self.restarts(), ["guildery-console2"])

    def test_the_launcher_alone_restarts_the_console2_and_docs_nothing(self):
        self.units()
        self.branch("launcher", {"bin/console2": (self.home / "bin/console2").read_text() + "# x\n"})
        self.assertEqual(self.land("launcher").returncode, 0)
        self.assertEqual(self.restarts(), ["guildery-console2"])
        self.assertEqual(self.calls("pnpm.log"), [])
        self.branch("docs", {"core/console2/README.md": "# doc\n", "core/console2/MAPPING.md": "# map\n"})
        self.assertEqual(self.land("docs").returncode, 0)
        self.assertEqual(self.restarts(), ["guildery-console2"])   # still the one
        self.assertEqual(self.calls("pnpm.log"), [])

    def test_other_files_start_no_build_and_restart_no_console2(self):
        self.units()
        self.branch("lib", {"lib.txt": "x\n", "bin/other": "#!/usr/bin/env python3\nprint(1)\n"})
        self.assertEqual(self.land("lib").returncode, 0)
        self.assertEqual(self.restarts(), [])
        self.assertEqual(self.calls("pnpm.log"), [])

    def test_a_failing_build_refuses_the_landing_with_main_and_the_served_build_untouched(self):
        self.units()
        (self.tmp / "pnpm-fail").write_text("")
        served = self.home / "core/console2/.output/server"
        served.mkdir(parents=True)
        (served / "index.mjs").write_text("old build\n")
        wt = self.branch("broken", dict(CONSOLE2, **{"core/console2/app/page.txt": "v2"}))
        main = self.git("rev-parse", "main")
        r = self.land("broken")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(self.git("rev-parse", "main"), main)
        refused = self.events()[-1]
        self.assertEqual((refused["kind"], refused["reason"], refused["landed"]), ("land.refused", "build", False))
        self.assertIn("boom", refused["detail"])
        self.assertEqual((served / "index.mjs").read_text(), "old build\n")
        self.assertEqual(self.restarts(), [])
        self.assertTrue(wt.exists())
        # the build fixed, the same branch lands
        (self.tmp / "pnpm-fail").unlink()
        self.assertEqual(self.land("broken").returncode, 0)

    def test_a_console2_not_installed_is_not_judged_but_its_build_is_still_checked_and_put_aside(self):
        self.units(down=["guildery-console2"])
        self.branch("early", dict(CONSOLE2, **{"core/console2/app/page.txt": "v1"}))
        r = self.land("early")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("guildery-console2 not running before the merge", r.stdout)
        self.assertEqual(self.restarts(), [])
        self.assertNotIn("Revert", self.git("log", "-1", "--format=%s"))
        self.assertTrue((self.home / "core/console2/.output/server/index.mjs").exists())

    def test_a_console2_inactive_after_the_restart_reverts_the_landing_and_puts_the_old_build_back(self):
        self.units()
        self.branch("v1", dict(CONSOLE2, **{"core/console2/app/page.txt": "v1"}))
        self.assertEqual(self.land("v1").returncode, 0)
        good = (self.home / "core/console2/.output/server/index.mjs").read_text()
        self.units(broken=["guildery-console2"])
        (self.tmp / "broken.now").unlink(missing_ok=True)
        self.branch("v2", {"core/console2/app/page.txt": "v2"})
        r = self.land("v2")
        self.assertEqual(r.returncode, 5, r.stderr)
        self.assertIn("guildery-console2 inactive after restart", r.stderr)
        self.assertIn("--reapply-cherry-picks", r.stderr)
        self.assertIn("Revert v2 landing", self.git("log", "-1", "--format=%s", "origin/main"))
        self.assertEqual(self.git("rev-parse", "main"), self.git("rev-parse", "origin/main"))
        self.assertEqual((self.home / "core/console2/app/page.txt").read_text(), "v1")
        self.assertEqual((self.home / "core/console2/.output/server/index.mjs").read_text(), good)
        self.assertEqual(self.restarts()[-2:], ["guildery-console2", "guildery-console2"])
        self.assertEqual(self.events()[-1]["reason"], "inactive")


if __name__ == "__main__":
    unittest.main()
