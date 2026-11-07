"""bin/spawn-drain (proposal 2026-10-27-p1-1): the oldest chantier waiting in
runtime/spawn-queue/ starts from bin/tick's « skip: previous tick still running »
branch too, while a long pass holds runtime/tick.lock, as soon as the gate is
open; it stays while SPAWN_GAP_S runs or the machine is saturated. A pass runs
the drain first, right after the quota. Real bin/guildery spawn in a throwaway
home, claude stubbed: no session starts."""
import fcntl
import json
import os
import subprocess
import time
import unittest

from tests.support import ROOT, tmp_home
from tests.test_doctor import farm, stub

OTHER = "0000aaaa-0000-4000-8000-000000000000"


def iso(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


class SpawnDrain(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        (h / "departments/roster.json").write_text('{"departments": []}\n')
        # The host's load and CPU wait never hold here: the verify queue alone saturates the machine.
        conf = h / "test.conf"
        conf.write_text('DRIVE_LOAD_PER_CORE_MAX="100000"\nDRIVE_CPU_WAIT_MAX="100"\n')
        now = time.time()
        (h / "runtime/usage.json").write_text(json.dumps({
            "fetched_at": int(now),
            "five_hour": {"utilization": 10, "resets_at": iso(now + 7200)},
            "seven_day": {"utilization": 10, "resets_at": iso(now + 3 * 86400)}}))
        self.path = farm(h / "path", {"omp", "claude", "curl", "gh", "systemctl"})
        stub(self.path, "claude")
        self.env = {k: v for k, v in os.environ.items() if k not in ("TICK_DRY_RUN", "MODULES_OFF")}
        self.env.update(GUILDERY_HOME=str(h), GUILDERY_INSTANCE_CONF=str(conf), PATH=str(self.path), TZ="UTC",
                        SECRETS_FILE=str(h / "absent.env"), GUILDERY_CACHE=str(h / "cache"),
                        CLAUDE_CREDENTIALS=str(h / "absent/credentials.json"), PI_CODING_AGENT_DIR=str(h / "omp"),
                        PRODUCT_DIR=str(h / "absent/inklyne"))
        self.queue = h / "runtime/spawn-queue"
        self.wt = h / "wt-7"
        self.wt.mkdir()
        # A chantier started a minute ago: review-7's start is held, into the queue.
        self.last_start(60)
        r = self.run_bin("guildery", "spawn", "review-7", "--cwd", str(self.wt), "--", "Relis la PR 7.")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(len(self.entries()), 1)

    def run_bin(self, name: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([str(ROOT / "bin" / name), *args], env=self.env, capture_output=True, text=True,
                              timeout=60)

    def last_start(self, ago: int) -> None:
        """The newest chantier record started `ago` seconds ago (written now: spawn_gate reads it)."""
        (self.home / "runtime/sessions" / f"{OTHER}.json").write_text(json.dumps(
            {"id": OTHER, "role": "build-6", "status": "done", "worker": True, "started_at": iso(time.time() - ago)}))

    def entries(self) -> list:
        return sorted(self.queue.glob("*.json"))

    def started(self) -> list:
        recs = [json.loads(p.read_text()) for p in (self.home / "runtime/sessions").glob("*.json")]
        return [r for r in recs if r["role"] == "review-7"]

    def tick_during_a_pass(self) -> str:
        """bin/tick while another pass holds runtime/tick.lock: its « skip » branch. Returns tick.log."""
        with open(self.home / "runtime/tick.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            r = self.run_bin("tick")
        self.assertEqual(r.returncode, 0, r.stderr)
        log = (self.home / "runtime/logs/tick.log").read_text()
        self.assertIn("skip: previous tick still running", log)
        return log

    def test_skip_branch_starts_the_oldest_once_the_gate_opens(self):
        self.last_start(600)   # SPAWN_GAP_S 180 passed
        log = self.tick_during_a_pass()
        self.assertEqual(self.entries(), [])
        self.assertEqual(list(self.queue.glob("*.prompt.md")), [])
        [rec] = self.started()
        self.assertEqual((rec["cwd"], rec["worker"]), (str(self.wt), True))
        self.assertIn(f"spawn-queue: review-7 démarré {rec['id'][:8]} après 0 min d'attente "
                      "(mis en attente pour : dernier chantier démarré il y a", log)
        for _ in range(150):   # the runner finishes before the home goes
            if json.loads((self.home / "runtime/sessions" / f"{rec['id']}.json").read_text())["status"] != "running":
                break
            time.sleep(0.1)
        # Neither lock outlives the drain: the next call can start the next entry.
        for name in ("spawn-drain.lock", "spawn-queue.lock"):
            with open(self.home / "runtime" / name, "a") as f:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def assert_held(self, log: str, why: str) -> None:
        self.assertEqual(len(self.entries()), 1)
        self.assertEqual(self.started(), [])
        self.assertNotIn("spawn-queue: review-7 démarré", log)
        held = self.run_bin("spawn-drain", "--dry-run").stdout
        self.assertTrue(held.startswith("spawn-queue: 1 waiting, review-7 held (0 min): " + why), held)

    def test_stays_while_spawn_gap_runs(self):
        log = self.tick_during_a_pass()   # the last start a minute ago
        self.assert_held(log, "dernier chantier démarré il y a ")

    def test_stays_while_the_machine_is_saturated(self):
        self.last_start(600)
        for i in range(5):   # DRIVE_VERIFY_QUEUE_MAX 4
            (self.home / f"runtime/verify/queue/{i}.json").write_text("{}")
        log = self.tick_during_a_pass()
        self.assert_held(log, "machine saturée (file de vérif 5")

    def test_a_pass_drains_right_after_the_quota(self):
        self.last_start(600)
        lines = self.run_bin("tick", "--dry-run").stdout.splitlines()
        at = lines.index("4 spawn-queue: 1 waiting, start the oldest, review-7 (0 min)")
        self.assertTrue(lines[at - 1].startswith("4 quota: usage check rc=0"), lines[at - 1])
        self.assertTrue(lines[at + 1].startswith("    act: bin/guildery spawn review-7 --cwd wt-7 --queued "), lines[at + 1])
        self.assertTrue(next(l for l in lines[at + 1:] if not l.startswith(" ")).startswith("4b "))
        self.assertEqual(len(self.entries()), 1)


if __name__ == "__main__":
    unittest.main()
