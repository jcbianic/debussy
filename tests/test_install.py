"""bin/console's Installation (proposal 2026-10-06-d13): the marker that tells an
installed instance (the Guildery: its events) from a fresh clone, configure
answered 409 on an installed one without running anything, and the
/api/install/ routes and /api/instance refused to a remote device. The
« Instance » form (proposal 2026-10-06-d40): POST /api/instance rewrites the
changed keys of $INSTANCE_DIR/instance.conf only, keeps its other lines, commits it in instance/'s repository,
and refuses a bad value without touching anything."""
import http.client
import json
import os
import subprocess
import threading
import time
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")


def stub(path, body: str):
    """An executable script at `path` that records its call next to itself, then runs `body`."""
    path.write_text(f'#!/usr/bin/env bash\necho "$@" >> "{path}.calls"\n{body}\n')
    path.chmod(0o755)
    return path


@ice
class Install(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "bin").mkdir()
        self.events = self.home / "memory/log/events"
        self.doctor = stub(self.home / "bin/doctor", 'printf "ok       jq\\nmissing  flock: brew install flock\\n1 missing\\n"; exit 1')
        self.new = stub(self.home / "bin/instance-new", "exit 0")
        self.restart = mock.Mock()
        for name, value in (("INSTANCE_CONF", self.home / "instance/instance.conf"), ("LOG", self.home / "memory/log"),
                            ("INSTALL_RESULTS", self.home / "runtime/install.json"), ("DOCTOR", self.doctor),
                            ("INSTANCE_NEW", self.new), ("restart_console", self.restart)):
            p = mock.patch.object(CONSOLE, name, value)
            p.start()
            self.addCleanup(p.stop)

    def kinds(self) -> list[str]:
        return [json.loads(x)["kind"] for f in sorted(self.events.glob("*.jsonl")) for x in f.read_text().splitlines()]

    def serve(self):
        srv = CONSOLE.Server(("127.0.0.1", 0), CONSOLE.Handler)
        self.port = srv.server_address[1]
        for name, value in (("HOSTS", frozenset({f"127.0.0.1:{self.port}"})), ("BIND", "127.0.0.1"), ("SCHEME", "http")):
            p = mock.patch.object(CONSOLE, name, value)
            p.start()
            self.addCleanup(p.stop)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

    def post(self, path: str, body: dict) -> tuple[int, dict]:
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        self.addCleanup(c.close)
        c.request("POST", path, json.dumps(body), {"Host": f"127.0.0.1:{self.port}", "Origin": f"http://127.0.0.1:{self.port}",
                                                   "X-Guildery": "1", "Content-Type": "application/json"})
        r = c.getresponse()
        return r.status, json.loads(r.read() or b"{}")

    def test_marker_is_the_conf_or_an_event_other_than_the_pages_own(self):
        self.assertFalse(CONSOLE.installed())   # a fresh clone: no instance/instance.conf, no event
        CONSOLE.log_event("install.doctor", ok=False)   # the page's own, before its configure
        self.assertFalse(CONSOLE.installed())
        (self.events / "2026-10-01.jsonl").write_text('{"ts": "2026-10-01T09:00:00+02:00", "kind": "tick.ran"}\n')
        self.assertTrue(CONSOLE.installed())   # an instance that ran: the Guildery
        (self.events / "2026-10-01.jsonl").unlink()
        (self.home / "instance").mkdir()
        (self.home / "instance/instance.conf").write_text('INSTANCE_NAME="Demo"\nINKLYNE_REPO=""   # none yet\n')
        self.assertTrue(CONSOLE.installed())
        self.assertEqual(CONSOLE.instance_conf(), {"INSTANCE_NAME": "Demo", "INKLYNE_REPO": ""})

    def test_doctor_from_loopback_keeps_its_lines_and_leaves_the_clone_not_installed(self):
        self.serve()
        code, res = self.post("/api/install/doctor", {})
        self.assertEqual(code, 200, res)
        self.assertEqual(res["doctor"]["rows"], [{"ok": True, "name": "jq", "hint": ""},
                                                 {"ok": False, "name": "flock", "hint": "brew install flock"}])
        self.assertFalse(res["doctor"]["ok"])
        self.assertEqual(self.kinds(), ["install.doctor"])
        self.assertFalse(CONSOLE.installed())   # configure still open after it
        self.assertEqual(CONSOLE.install_results()["doctor"]["rows"], res["doctor"]["rows"])   # kept across the re-exec

    def test_configure_on_an_installed_instance_is_409_and_runs_nothing(self):
        self.serve()
        (self.events / "2026-10-01.jsonl").write_text('{"ts": "2026-10-01T09:00:00+02:00", "kind": "tick.ran"}\n')
        code, res = self.post("/api/install/configure", {"name": "Demo"})
        self.assertEqual(code, 409, res)
        self.assertFalse((self.home / "bin/instance-new.calls").exists())
        self.assertNotIn("install.configure", self.kinds())
        self.restart.assert_not_called()
        self.assertFalse((self.home / "instance/instance.conf").exists())

    def wait_restart(self):
        for _ in range(100):   # the handler starts it after its answer
            if self.restart.called:
                return
            time.sleep(0.02)
        self.fail("restart_console not called")

    def keep_lock_clean(self):
        """A save that wrote keeps INSTALL_LOCK until the re-exec, mocked here: released after the test."""
        def release():
            CONSOLE.INSTALL["busy"] = None
            if CONSOLE.INSTALL_LOCK.locked():
                CONSOLE.INSTALL_LOCK.release()
        self.addCleanup(release)

    def git(self, *args) -> str:
        return subprocess.run(["git", "-C", str(self.home / "instance"), *args], check=True, capture_output=True, text=True).stdout

    def test_instance_save_on_an_instance_rewrites_the_keys_sent_keeps_the_rest_and_commits(self):
        self.serve()
        self.keep_lock_clean()
        p = mock.patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                                         "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                                         "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
        p.start()
        self.addCleanup(p.stop)
        conf = self.home / "instance/instance.conf"   # as bin/instance-new writes it, in instance/'s own repository
        conf.parent.mkdir()
        conf.write_text('# Demo: this instance of the engine\nINSTANCE_NAME="Demo"\nPRODUCT_NAME="Demo"\nPRODUCT_PITCH=""\n'
                        'INKLYNE_REPO=""   # none yet\nINKLYNE_DIR=""    # none yet\n'
                        'MODULES_OFF="verify stacks release-watch discord"\n')
        self.git("init", "-q", "-b", "main")
        (conf.parent / "other.txt").write_text("a\n")
        self.git("add", "instance.conf", "other.txt")
        self.git("commit", "-q", "-m", "instance Demo")
        (conf.parent / "other.txt").write_text("b\n")   # someone else's uncommitted change: not in the commit
        code, res = self.post("/api/instance", {"INSTANCE_NAME": " Démo 2 ", "PRODUCT_NAME": "Demo",
                                                "INKLYNE_REPO": "acme/prod", "MODULES_OFF": ["discord", "verify"]})
        self.assertEqual(code, 200, res)
        self.assertEqual(res["changed"], ["INSTANCE_NAME", "INKLYNE_REPO", "MODULES_OFF"])   # PRODUCT_NAME: unchanged
        self.assertTrue(res["committed"])
        self.assertEqual(conf.read_text(), '# Demo: this instance of the engine\nINSTANCE_NAME="Démo 2"\nPRODUCT_NAME="Demo"\n'
                         'PRODUCT_PITCH=""\nINKLYNE_REPO="acme/prod"\nINKLYNE_DIR=""    # none yet\n'
                         'MODULES_OFF="verify discord"\n')
        self.assertEqual(self.git("log", "-1", "--format=%s", "--name-only").split(), ["instance:", "réglages", "instance.conf"])
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=no").split(), ["M", "other.txt"])
        ev = [json.loads(x) for f in self.events.glob("*.jsonl") for x in f.read_text().splitlines()]
        self.assertEqual([(e["kind"], e["keys"]) for e in ev], [("instance.configure", res["changed"])])
        self.assertNotIn("acme", json.dumps(ev))   # the keys, never a value
        self.wait_restart()

    def test_instance_save_on_the_guildery_writes_only_what_changed(self):
        self.serve()
        self.keep_lock_clean()
        p = mock.patch.dict(CONSOLE.C, {"INSTANCE_NAME": "Guildery", "PRODUCT_NAME": "Inklyne", "MODULES_OFF": ""})
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(CONSOLE, "INSTANCE_CONF", self.home / "instance.conf")   # no instance/: INSTANCE_DIR is the home
        p.start()
        self.addCleanup(p.stop)
        code, res = self.post("/api/instance", {"PRODUCT_NAME": "Autre"})
        self.assertEqual(code, 409, res)   # not installed yet: step 2's configure first
        self.assertFalse((self.home / "instance.conf").exists())
        (self.events / "2026-10-01.jsonl").write_text('{"ts": "2026-10-01T09:00:00+02:00", "kind": "tick.ran"}\n')
        code, res = self.post("/api/instance", {"INSTANCE_NAME": "Guildery", "MODULES_OFF": "", "PRODUCT_NAME": "Autre"})
        self.assertEqual(code, 200, res)
        self.assertEqual(res["changed"], ["PRODUCT_NAME"])
        self.assertIsNone(res["committed"])   # not tracked: no commit
        self.assertEqual(CONSOLE.instance_conf(), {"PRODUCT_NAME": "Autre"})   # guildery.conf keeps the rest
        self.wait_restart()

    def test_instance_save_refuses_a_bad_value_and_touches_nothing(self):
        self.serve()
        conf = self.home / "instance/instance.conf"
        conf.parent.mkdir()
        conf.write_text('INSTANCE_NAME="Demo"\nINKLYNE_REPO=""\n')
        for body in ({"PRODUCT_PITCH": 'dit "bonjour"'}, {"PRODUCT_PITCH": "a $(id)"}, {"INSTANCE_TAGLINE": "a\nb"},
                     {"INKLYNE_REPO": "acme"}, {"INKLYNE_REPO": "acme/prod/x"}, {"MODULES_OFF": ["verify", "voice"]},
                     {"INKLYNE_DIR": str(self.home / "absent")}, {"INKLYNE_DIR": "relative"}, {"INSTANCE_NAME": " "},
                     {"INSTANCE_NAME": "Demo 2", "CONSOLE_PORT": "80"}):
            with self.subTest(body=body):
                code, res = self.post("/api/instance", body)
                self.assertEqual(code, 400, res)   # a 409 would be the lock left held by the previous one
        self.assertEqual(conf.read_text(), 'INSTANCE_NAME="Demo"\nINKLYNE_REPO=""\n')
        self.assertEqual(self.kinds(), [])
        self.restart.assert_not_called()

    def test_install_routes_are_refused_off_the_lan(self):
        self.serve()
        # The connection seen as a remote device admitted by the remote access (open, authorised).
        for target, name, value in ((CONSOLE, "client", lambda ip: (ip, True)), (CONSOLE.REMOTE, "admit", lambda ip: "")):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        for path in ("/api/install/doctor", "/api/install/configure", "/api/install/check", "/api/instance"):
            with self.subTest(path=path):
                code, res = self.post(path, {"name": "Demo"})
                self.assertEqual(code, 403, res)
                self.assertIn("LAN", res["error"])
        self.assertFalse((self.home / "bin/doctor.calls").exists())
        self.assertFalse((self.home / "bin/instance-new.calls").exists())
        self.assertEqual(self.kinds(), [])
        self.assertFalse((self.home / "instance/instance.conf").exists())
        self.restart.assert_not_called()


if __name__ == "__main__":
    unittest.main()
