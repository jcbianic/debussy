"""The engine on a machine without the Linux tools (macOS): bin/doctor names what is
missing, and each fallback of the session path (bin/guildery spawn and reconcile,
bin/lib/factory.py, bin/lib/host.py) works when, and only when, the Linux source
is gone. A missing tool is a PATH without it (stub dirs); a missing /proc is a
module's path pointed at nothing.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.support import ROOT, tmp_home
import factory
import host

BASH = shutil.which("bash")


def stub(d: Path, name: str, body: str = "exit 0") -> None:
    p = d / name
    p.write_text(f"#!/bin/sh\n{body}\n")
    p.chmod(0o755)


def farm(d: Path, without: set) -> Path:
    """Every executable of today's PATH, linked into d, but `without`."""
    d.mkdir()
    for p in os.environ["PATH"].split(os.pathsep):
        try:
            entries = list(os.scandir(p))
        except OSError:
            continue
        for e in entries:
            if e.name not in without and not (d / e.name).exists() and os.access(e.path, os.X_OK) and not e.is_dir():
                (d / e.name).symlink_to(e.path)
    return d


class Doctor(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.bin = self.home / "path"
        self.bin.mkdir()
        for name in ("bash", "date", "stat", "nproc"):
            (self.bin / name).symlink_to(shutil.which(name))
        (self.bin / "python3").symlink_to(sys.executable)
        for name in ("flock", "jq", "git", "gh", "node", "omp", "setsid"):
            stub(self.bin, name)

    def doctor(self):
        return subprocess.run([BASH, str(ROOT / "bin/doctor")], capture_output=True, text=True,
                              env={"PATH": str(self.bin), "HOME": str(self.home)})

    def test_all_there(self):
        r = self.doctor()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("missing", r.stdout)

    def test_flock_missing(self):
        (self.bin / "flock").unlink()
        r = self.doctor()
        self.assertEqual(r.returncode, 1)
        self.assertEqual([l for l in r.stdout.splitlines() if l.startswith("missing")],
                         ["missing  flock: brew install flock"])


class Guildery(unittest.TestCase):
    """bin/guildery in a throwaway home, its PATH a farm of today's tools."""

    def setUp(self):
        self.home = tmp_home(self)
        self.env = {**os.environ, "GUILDERY_HOME": str(self.home), "SECRETS_FILE": str(self.home / "no-secrets.env"),
                    "GUILDERY_CACHE": str(self.home / "cache"), "CLAUDE_CREDENTIALS": str(self.home / "none.json"),
                    "PI_CODING_AGENT_DIR": str(self.home / "omp"), "TZ": "UTC"}

    def run_guildery(self, path: Path, *args):
        return subprocess.run([str(ROOT / "bin/guildery"), *args], capture_output=True, text=True,
                              env={**self.env, "PATH": str(path)}, timeout=60)

    def test_spawn_own_session(self):
        """The runner leads its own session (stop kills its group), with setsid and, without it, through perl."""
        for without in (set(), {"setsid"}):
            with self.subTest(without=without):
                path = farm(self.home / f"path-{len(without)}", without | {"omp", "curl", "gh"})
                sid = self.home / f"omp-{len(without)}.sid"
                stub(path, "omp", f'ps -o sid= -p $$ | tr -d " " > "{sid}"')
                r = self.run_guildery(path, "spawn", "doctor-check", "--force-unknown", "--", "nothing")
                self.assertEqual(r.returncode, 0, r.stderr)
                rec = self.home / "runtime/sessions" / f"{r.stdout.strip()}.json"
                for _ in range(150):
                    if json.loads(rec.read_text())["status"] != "running":
                        break
                    time.sleep(0.1)
                s = json.loads(rec.read_text())
                self.assertEqual(s["status"], "done")
                self.assertEqual(sid.read_text().strip(), str(s["pid"]))

    def lost(self, path: Path) -> str:
        dead = subprocess.Popen(["true"])
        dead.wait()
        rec = self.home / "runtime/sessions/0123abcd-0000-4000-8000-0123456789ab.json"
        rec.write_text(json.dumps({"id": rec.stem, "role": "x", "status": "running", "pid": dead.pid,
                                   "started_at": "2001-01-01T00:00:00+00:00"}))
        r = self.run_guildery(path, "reconcile")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(rec.read_text())["lost_cause"]

    def test_reboot_without_uptime_s(self):
        path = farm(self.home / "path-mac", {"uptime", "sysctl"})
        stub(path, "uptime", 'echo "uptime: illegal option -- s" >&2; exit 1')
        stub(path, "sysctl", 'echo "{ sec = 1759700000, usec = 12 } Sun Oct  5 21:33:20 2025"')
        self.assertTrue(self.lost(path).startswith("host rebooted at 2025-10-05 21:33:20 after the start"))

    def test_reboot_with_uptime_s(self):
        path = farm(self.home / "path-linux", {"sysctl"})
        stub(path, "sysctl", "exit 1")
        boot = subprocess.run(["uptime", "-s"], capture_output=True, text=True, check=True, env=self.env).stdout.strip()
        self.assertTrue(self.lost(path).startswith(f"host rebooted at {boot} after the start"))


class NoProc(unittest.TestCase):
    """factory without /proc: ps, the readings the same as /proc's."""

    def setUp(self):
        self.home = tmp_home(self)
        p = mock.patch.object(factory, "PROC", self.home / "no-proc")
        p.start()
        self.addCleanup(p.stop)

    def test_cmdline_and_start(self):
        pid = os.getpid()
        argv = [a for a in Path(f"/proc/{pid}/cmdline").read_bytes().decode().split("\0") if a]
        self.assertEqual(factory._cmdline(pid), " ".join(argv).split())
        with mock.patch.object(factory, "PROC", Path("/proc")):
            exact = factory._proc_start(pid)
        self.assertLess(abs(factory._proc_start(pid) - exact), 1.01)

    def test_omp_processes(self):
        (self.home / "omp").symlink_to(shutil.which("sleep"))
        p = subprocess.Popen([str(self.home / "omp"), "30"])
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        found = [(pid, tr) for pid, _, tr in factory._omp_processes() if pid == p.pid]
        self.assertEqual(found, [(p.pid, None)])
        self.assertIsNone(factory._proc_start(999_999_999))


class Darwin(unittest.TestCase):
    """host on macOS: CPU and disks read, the rest « indisponible », nothing raised."""

    def test_measures(self):
        none = Path("/nonexistent-guildery")
        with mock.patch.object(host, "DARWIN", True), mock.patch.object(host, "read", lambda p: ""), \
                mock.patch.object(host, "HWMON", none), mock.patch.object(host.shutil, "which", lambda n: None), \
                mock.patch.object(host._host_exposure, "__defaults__", ((none / "tcp", none / "tcp6"),)), \
                mock.patch.dict(host._HOST, {"at": 0.0, "v": None}):
            by = {m["key"]: m for m in host.host()["measures"]}
        self.assertAlmostEqual(by["cpu"]["load"], os.getloadavg()[0], delta=1)
        self.assertIn("disk_root", by)
        self.assertEqual({k: m["value"] for k, m in by.items() if m["value"] == "indisponible"},
                         dict.fromkeys(("mem", "temps", "temp_gpu", "exposure"), "indisponible"))
