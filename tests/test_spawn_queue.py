"""The start queue is first come, first served (proposal 2026-10-27-d3): while
runtime/spawn-queue/ holds an entry, a direct `guildery spawn` of a chantier goes
to its tail (exit 3), gate open or not; --force and a release-manager-* start
directly. bin/spawn-drain then starts one entry per call, the oldest, while the
gate is open; a start closes it (SPAWN_GAP_S); PAUSE holds the queue. Real
bin/guildery spawn in a throwaway home, claude stubbed: no session starts."""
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


class SpawnQueue(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        (h / "departments/roster.json").write_text('{"departments": []}\n')
        # The host's load and CPU wait never hold here.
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
                        INKLYNE_DIR=str(h / "absent/inklyne"))
        self.queue = h / "runtime/spawn-queue"
        # A chantier started a minute ago: review-7's start waits in the queue.
        self.last_start(60)
        r = self.spawn("review-7")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(self.waiting(), ["review-7"])
        self.last_start(600)   # SPAWN_GAP_S 180 passed: the gate is open
        self.addCleanup(self.runners_end)

    def run_bin(self, name: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([str(ROOT / "bin" / name), *args], env=self.env, capture_output=True, text=True,
                              timeout=60)

    def spawn(self, role: str, *opts: str) -> subprocess.CompletedProcess:
        return self.run_bin("guildery", "spawn", role, *opts, "--", f"Travail de {role}.")

    def last_start(self, ago: int) -> None:
        """The newest chantier record started `ago` seconds ago (written now: spawn_gate reads it)."""
        (self.home / "runtime/sessions" / f"{OTHER}.json").write_text(json.dumps(
            {"id": OTHER, "role": "build-6", "status": "done", "worker": True, "started_at": iso(time.time() - ago)}))

    def records(self) -> list:
        return [json.loads(p.read_text()) for p in (self.home / "runtime/sessions").glob("*.json")]

    def started(self) -> list:
        return sorted(r["role"] for r in self.records() if r["id"] != OTHER)

    def waiting(self) -> list:
        """The queue's roles, oldest first (the order bin/spawn-drain takes them in)."""
        return [json.loads(p.read_text())["role"] for p in sorted(self.queue.glob("*.json"))]

    def runners_end(self) -> None:
        """The stubbed sessions' runners finish before the home goes."""
        for _ in range(150):
            if all(r["status"] != "running" for r in self.records()):
                return
            time.sleep(0.1)

    def test_a_direct_start_takes_the_tail_of_a_non_empty_queue_with_the_gate_open(self):
        time.sleep(1)   # entries are stamped to the second: the newcomer's sorts after
        r = self.spawn("build-8", "--item", "issue-8")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("file de démarrage non vide (1 en attente avant lui)", r.stderr)
        self.assertEqual(self.started(), [])
        self.assertEqual(self.waiting(), ["review-7", "build-8"])
        entry = json.loads(sorted(self.queue.glob("*.json"))[-1].read_text())
        self.assertEqual(entry["args"], ["--item", "issue-8"])

    def test_the_drain_starts_one_per_call_oldest_first_while_the_gate_is_open(self):
        time.sleep(1)
        self.assertEqual(self.spawn("build-8").returncode, 3)
        self.assertEqual(self.run_bin("spawn-drain").returncode, 0)
        self.assertEqual(self.started(), ["review-7"])
        self.assertEqual(self.waiting(), ["build-8"])
        # review-7's start closed the gate (SPAWN_GAP_S): build-8 stays.
        self.assertEqual(self.run_bin("spawn-drain").returncode, 0)
        self.assertEqual(self.started(), ["review-7"])
        self.assertEqual(self.waiting(), ["build-8"])

    def test_pause_holds_the_queue(self):
        (self.home / "operating/PAUSE").write_text("pause\n")
        self.assertEqual(self.run_bin("spawn-drain").returncode, 0)
        self.assertEqual(self.started(), [])
        self.assertEqual(self.waiting(), ["review-7"])

    def test_a_release_manager_starts_past_a_non_empty_queue(self):
        r = self.spawn("release-manager-1.5.1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.started(), ["release-manager-1.5.1"])
        self.assertEqual(self.waiting(), ["review-7"])

    def test_force_starts_past_a_non_empty_queue(self):
        r = self.spawn("build-8", "--force")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.started(), ["build-8"])
        self.assertEqual(self.waiting(), ["review-7"])

    def test_an_empty_queue_and_an_open_gate_start_directly(self):
        for p in self.queue.iterdir():
            p.unlink()
        r = self.spawn("build-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.started(), ["build-8"])


if __name__ == "__main__":
    unittest.main()
