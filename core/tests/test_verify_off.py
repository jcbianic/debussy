"""Répétitions à l'arrêt (operating/NO_VERIFY, proposal 2026-10-08-d10): bin/verify's
worker takes no request while the file exists, the run in its slot finishing, and
drains the queue once it is gone; guildery.conf's machine_saturation stops counting
the queue's depth meanwhile (a stopped queue uses no CPU), load and CPU wait still guard."""
import json
import os
import subprocess
import sys
import time
import unittest
from datetime import datetime

from tests.support import ROOT, tmp_home


class VerifyOff(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.v = self.home / "runtime/verify"
        (self.v / "waiting").mkdir(parents=True, exist_ok=True)
        self.off = self.home / "operating/NO_VERIFY"
        self.env = {**os.environ, "GUILDERY_HOME": str(self.home), "GUILDERY_SESSION_ID": "test",
                    "GUILDERY_CACHE": str(self.home / "absent/cache"), "SECRETS_FILE": str(self.home / "absent.env")}

    def queue(self, pr: int) -> str:
        """A ci-fast request on an absent worktree: once taken, it answers `stale` at once."""
        rid = f"{time.time_ns()}-pr{pr}-00000000"
        (self.v / "queue" / f"{rid}.json").write_text(json.dumps({
            "id": rid, "pr": pr, "branch": "b", "worktree": str(self.home / "absent"), "sha": "0" * 40,
            "mode": "fast", "requester": "test", "requested_at": datetime.now().astimezone().isoformat()}))
        return rid

    def worker(self) -> subprocess.Popen:
        return subprocess.Popen([sys.executable, str(ROOT / "bin/verify"), "worker"], env=self.env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def done(self, w: subprocess.Popen) -> None:
        out, _ = w.communicate(timeout=60)
        self.assertEqual(w.returncode, 0, out)

    def queued(self) -> list[str]:
        return sorted(p.stem for p in (self.v / "queue").glob("*.json"))

    def answer(self, rid: str) -> dict | None:
        p = self.v / "results" / f"{rid}.json"
        return json.loads(p.read_text()) if p.exists() else None

    def test_takes_nothing_while_off_then_drains_once_on(self):
        a, b = self.queue(1), self.queue(2)
        self.off.write_text("répétitions off by test\n")
        self.done(self.worker())
        self.assertEqual(self.queued(), [a, b])
        self.assertIsNone(self.answer(a))
        self.assertFalse((self.v / "current.json").exists())

        self.off.unlink()
        self.done(self.worker())
        self.assertEqual(self.queued(), [])
        self.assertEqual([self.answer(a)["status"], self.answer(b)["status"]], ["stale", "stale"])

    def test_run_in_the_slot_finishes_the_next_waits(self):
        a, b = self.queue(1), self.queue(2)
        # A targeted run « waiting » for the test Postgres holds the first ci-fast in the slot.
        holder = subprocess.Popen(["sleep", "600"])
        self.addCleanup(holder.wait)
        self.addCleanup(holder.kill)
        (self.v / "waiting" / str(holder.pid)).touch()
        w = self.worker()
        self.addCleanup(lambda: w.poll() is None and (w.kill(), w.communicate()))
        cur = self.v / "current.json"
        for _ in range(300):
            if cur.exists() and json.loads(cur.read_text() or "{}").get("id") == a:
                break
            time.sleep(0.1)
        else:
            self.fail(f"the worker never took {a}")
        self.off.write_text("répétitions off by test\n")   # stopped while a runs
        holder.kill(), holder.wait()   # its marker's pid gone: a goes on
        self.done(w)
        self.assertEqual(self.answer(a)["status"], "stale")   # the run in the slot finished
        self.assertEqual(self.queued(), [b])                   # the next one waits
        self.assertIsNone(self.answer(b))


class SaturationOff(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        for i in range(3):
            (self.home / f"runtime/verify/queue/{i}.json").write_text("{}")

    def saturation(self, load_max: str = "1000", role: str = "") -> str:
        env = {**os.environ, "GUILDERY_HOME": str(self.home),
               "GUILDERY_CACHE": str(self.home / "absent/cache"), "SECRETS_FILE": str(self.home / "absent.env")}
        # Queue max 1 (3 waiting), load out of reach unless load_max says otherwise, CPU wait ≤ 100.
        script = (f'. "{ROOT}/guildery.conf" >/dev/null 2>&1\n'
                  f'DRIVE_VERIFY_QUEUE_MAX=1 DRIVE_LOAD_PER_CORE_MAX={load_max} DRIVE_CPU_WAIT_MAX=100\n'
                  f'machine_saturation {role}')
        return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, check=True).stdout

    def test_queue_depth_counts_while_on(self):
        self.assertTrue(self.saturation().startswith("file de vérif 3,"), self.saturation())

    def test_queue_depth_ignored_while_off(self):
        (self.home / "operating/NO_VERIFY").write_text("off\n")
        self.assertEqual(self.saturation(), "")

    def test_load_still_guards_while_off(self):
        (self.home / "operating/NO_VERIFY").write_text("off\n")
        self.assertTrue(self.saturation(load_max="x").startswith("file de vérif à l'arrêt,"), self.saturation(load_max="x"))

    def test_queue_depth_ignored_for_a_verify_free_role(self):
        # improve-2026-10-28-p1-1: a shaper never asks the queue for a run (VERIFY_FREE_ROLES).
        for i in range(3, 6):
            (self.home / f"runtime/verify/queue/{i}.json").write_text("{}")   # 6 waiting > max 1
        self.assertEqual(self.saturation(role="shaper-1.5.1-8"), "")
        self.assertTrue(self.saturation(role="build-2971").startswith("file de vérif 6,"),
                        self.saturation(role="build-2971"))
        # The load still guards it (an unreadable ceiling counts as over).
        self.assertTrue(self.saturation(load_max="x", role="shaper-1.5.1-8").startswith("file de vérif ignorée (shaper),"),
                        self.saturation(load_max="x", role="shaper-1.5.1-8"))


if __name__ == "__main__":
    unittest.main()
