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
    """bin/doctor with today's tools (gh, omp and security stubbed), its quota read from a fresh cache."""

    def setUp(self):
        self.home = tmp_home(self)
        self.bin = farm(self.home / "path", {"gh", "omp", "security", "curl", "python3"})
        (self.bin / "python3").symlink_to(sys.executable)
        for name in ("gh", "omp"):
            stub(self.bin, name)
        self.creds = self.home / "credentials.json"
        self.creds.write_text('{"claudeAiOauth": {"accessToken": "tok-file"}}')
        now = int(time.time())
        self.reading = json.dumps({"fetched_at": now, "five_hour": {"utilization": 10, "resets_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now + 7200))},
                                   "seven_day": {"utilization": 10, "resets_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now + 3 * 86400))}})
        (self.home / "runtime/usage.json").write_text(self.reading)

    def doctor(self):
        return subprocess.run([BASH, str(ROOT / "bin/doctor")], capture_output=True, text=True, timeout=60,
                              env={"PATH": str(self.bin), "HOME": str(self.home), "GUILDERY_HOME": str(self.home),
                                   "GUILDERY_CACHE": str(self.home / "cache"), "CLAUDE_CREDENTIALS": str(self.creds)})

    def missing(self, r) -> list:
        return [l for l in r.stdout.splitlines() if l.startswith("missing")]

    def test_all_there(self):
        r = self.doctor()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("missing", r.stdout)
        self.assertIn(f"ok       quota readable (credentials file {self.creds})\n", r.stdout)

    def test_flock_missing(self):
        (self.bin / "flock").unlink()
        r = self.doctor()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.missing(r), ["missing  flock: brew install flock"])

    def test_bsd_find_and_sed(self):
        """macOS's own find and sed: no --version, so no -printf nor GNU sed -i."""
        for name in ("find", "sed"):
            (self.bin / name).unlink()
            stub(self.bin, name, f'echo "{name}: illegal option -- -" >&2; exit 1')
        r = self.doctor()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.missing(r), [
            'missing  GNU find (find -printf): brew install findutils, then put "$(brew --prefix)/opt/findutils/libexec/gnubin" first in PATH',
            'missing  GNU sed (sed -i): brew install gnu-sed, then put "$(brew --prefix)/opt/gnu-sed/libexec/gnubin" first in PATH'])

    def test_quota_unknown(self):
        """No reading and no token: the quota line is missing, naming where it looked."""
        (self.home / "runtime/usage.json").unlink()
        self.creds.unlink()
        r = self.doctor()
        self.assertEqual(r.returncode, 1)
        self.assertEqual([l.split(":")[0] for l in self.missing(r)],
                         [f"missing  quota readable (neither {self.creds} nor a Keychain)"])

    def test_quota_from_keychain(self):
        """No credentials file (macOS): bin/usage takes the token from the Keychain, the same JSON."""
        (self.home / "runtime/usage.json").unlink()
        self.creds.unlink()
        stub(self.bin, "security", """[ "$*" = 'find-generic-password -s Claude Code-credentials -w' ] || exit 44
echo '{"claudeAiOauth": {"accessToken": "tok-keychain"}}'""")
        stub(self.bin, "curl", f"""case "$*" in *"Authorization: Bearer tok-keychain"*) ;; *) exit 22 ;; esac
cat <<'EOF'
{json.dumps({k: v for k, v in json.loads(self.reading).items() if k != "fetched_at"})}
EOF""")
        r = self.doctor()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("ok       quota readable (Keychain, Claude Code-credentials)\n", r.stdout)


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
                path = farm(self.home / f"path-{len(without)}", without | {"omp", "claude", "curl", "gh"})
                sid = self.home / f"claude-{len(without)}.sid"
                stub(path, "claude", f'python3 -c "import os; print(os.getsid(0))" > "{sid}"')   # macOS ps has no sid
                # --force: two chantier starts in a row, the second within SPAWN_GAP_S, whatever the host's load.
                r = self.run_guildery(path, "spawn", "doctor-check", "--force", "--force-unknown", "--", "nothing")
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

    @unittest.skipIf(subprocess.run(["uptime", "-s"], capture_output=True).returncode, "no uptime -s (macOS)")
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

    @unittest.skipUnless(Path("/proc/self").exists(), "no /proc to compare with (macOS)")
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
        found = [(pid, tr) for pid, _, tr, _ in factory._omp_processes() if pid == p.pid]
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
