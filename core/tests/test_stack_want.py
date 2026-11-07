"""bin/stack refresh (proposal 2026-10-08-d12): a stack behind its branch keeps
serving its last build until the Director wants it (bin/stack want) or the
release's final make ci is asked on the branch tip; a release never deployed
is always deployed. git, gh and systemd-run are simulated: nothing builds."""
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from tests.support import ROOT, tmp_home

STACK = ROOT / "bin/stack"
OLD, TIP = "a" * 40, "b" * 40
REL = "1.3.14"

# git: the release heads are files under heads/, fetch answers, nothing is an
# ancestor of main. systemd-run: records the deploy job and runs nothing.
GIT = """#!/bin/sh
[ "$1" = -C ] && shift 2
case "$1" in
  fetch) exit 0 ;;
  for-each-ref) for f in "{s}"/heads/*; do echo "origin/release/${{f##*/}}"; done ;;
  merge-base) exit 1 ;;
  rev-parse) cat "{s}/heads/${{2##*/}}" ;;
  *) exit 1 ;;
esac
"""
SYSTEMD_RUN = """#!/bin/sh
echo "$*" >> "{s}/jobs"
"""


class StackRefresh(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "runtime/logs").mkdir(parents=True)
        self.stubs = s = Path(tempfile.mkdtemp(prefix="guildery-stack-stubs-"))
        self.addCleanup(shutil.rmtree, s, True)
        (s / "heads").mkdir()
        for name, body in (("git", GIT), ("systemd-run", SYSTEMD_RUN), ("gh", "#!/bin/sh\nexit 1\n")):
            (s / name).write_text(body.format(s=s))
            (s / name).chmod(0o755)
        self.env = {**os.environ, "GUILDERY_HOME": str(self.home), "PRODUCT_DIR": str(self.home / "inklyne"),
                    "SECRETS_FILE": str(self.home / "absent.env"), "PATH": f"{s}:{os.environ['PATH']}"}
        self.verify = self.home / "runtime/verify"

    def release(self, rel: str, tip: str, deployed: str | None = None, **files: str) -> Path:
        """origin/release/<rel> at `tip`; a stack deployed at `deployed` (none: never deployed)."""
        (self.stubs / "heads" / rel).write_text(tip + "\n")
        d = self.home / "runtime/stacks" / rel.replace(".", "-")
        if deployed:
            d.mkdir(parents=True)
            (d / "env").write_text(f"RELEASE={rel}\nBRANCH=release/{rel}\nINDEX=0\nWORKTREE={self.home}/inklyne/live\n")
            (d / "deployed").write_text(deployed + "\n")
            (d / "attempted").write_text(deployed + "\n")
            (d / "status.json").write_text(json.dumps({"status": "up"}))
        for name, text in files.items():
            (d / name).write_text(text)
        return d

    def stack(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([str(STACK), *args], env=self.env, capture_output=True, text=True, timeout=60)

    def refresh(self) -> list[str]:
        """The releases the refresh job would deploy ([] when it starts none)."""
        r = self.stack("refresh")
        self.assertEqual(r.returncode, 0, r.stderr)
        jobs, log = self.stubs / "jobs", self.home / "runtime/logs/stack.log"
        if "refresh: deploying" not in (log.read_text() if log.exists() else ""):
            self.assertFalse(jobs.exists(), "a deploy job started without its log line")
            return []
        for _ in range(100):   # the job is started in the background
            if jobs.exists() and jobs.read_text().endswith("\n"):
                break
            time.sleep(0.05)
        return jobs.read_text().split(str(STACK), 1)[1].split()

    def test_behind_without_want_nor_final_ci_keeps_its_build(self):
        self.release(REL, TIP, deployed=OLD)
        # A make ci of the release on another commit (the one deployed) is not one on the tip.
        (self.verify / f"results/1-release-{REL}-{OLD[:8]}.json").write_text("{}")
        (self.verify / "current.json").write_text(json.dumps({"release": REL, "sha": OLD}))
        self.assertEqual(self.refresh(), [])

    def test_behind_and_wanted_is_redeployed(self):
        self.release(REL, TIP, deployed=OLD, want="2026-10-08T16:00:00+02:00\n")
        self.assertEqual(self.refresh(), [REL])

    def test_behind_with_final_ci_asked_on_the_tip_is_redeployed(self):
        cases = {"queued": lambda: (self.verify / f"queue/1-release-{REL}-{TIP[:8]}.json").write_text("{}"),
                 "running": lambda: (self.verify / "current.json").write_text(json.dumps({"release": REL, "sha": TIP})),
                 "answered": lambda: (self.verify / f"results/1-release-{REL}-{TIP[:8]}.json").write_text("{}")}
        for name, ask in cases.items():
            with self.subTest(name):
                for p in [*self.verify.glob("*/*.json"), self.verify / "current.json", self.stubs / "jobs",
                          self.home / "runtime/logs/stack.log"]:
                    p.unlink(missing_ok=True)
                shutil.rmtree(self.home / "runtime/stacks", True)
                self.release(REL, TIP, deployed=OLD)
                ask()
                self.assertEqual(self.refresh(), [REL])

    def test_never_deployed_is_deployed_and_behind_one_waits(self):
        self.release("1.4.0", TIP)
        self.release(REL, TIP, deployed=OLD)
        self.assertEqual(self.refresh(), ["1.4.0"])

    def test_failed_tip_is_not_retried_even_wanted(self):
        d = self.release(REL, TIP, deployed=OLD, want="x\n")
        (d / "attempted").write_text(TIP + "\n")
        (d / "status.json").write_text(json.dumps({"status": "failed"}))
        self.assertEqual(self.refresh(), [])

    def test_want_marks_a_stack_behind_and_a_current_one_drops_it(self):
        d = self.release(REL, TIP, deployed=OLD)
        r = self.stack("want", REL)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((d / "want").read_text().strip())
        (d / "deployed").write_text(TIP + "\n")   # its deploy reached the tip
        r = self.stack("want", REL)
        self.assertIn("already at", r.stdout)
        self.assertEqual(self.refresh(), [])
        self.assertFalse((d / "want").exists(), "a want on a stack at the tip stays « demandée »")


if __name__ == "__main__":
    unittest.main()
