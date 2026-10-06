"""bin/console's Installation (proposal 2026-10-06-d13): the marker that tells an
installed instance (the Guildery: its events) from a fresh clone, configure
answered 409 on an installed one without running anything, and the three
/api/install/ routes refused to a remote device."""
import http.client
import json
import threading
import unittest
from unittest import mock

from tests.support import load_script, tmp_home

CONSOLE = load_script("console")


def stub(path, body: str):
    """An executable script at `path` that records its call next to itself, then runs `body`."""
    path.write_text(f'#!/usr/bin/env bash\necho "$@" >> "{path}.calls"\n{body}\n')
    path.chmod(0o755)
    return path


class Install(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "bin").mkdir()
        self.events = self.home / "memory/log/events"
        self.doctor = stub(self.home / "bin/doctor", 'printf "ok       jq\\nmissing  flock: brew install flock\\n1 missing\\n"; exit 1')
        self.new = stub(self.home / "bin/instance-new", "exit 0")
        self.restart = mock.Mock()
        for name, value in (("INSTANCE_CONF", self.home / "instance.conf"), ("LOG", self.home / "memory/log"),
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
        self.assertFalse(CONSOLE.installed())   # a fresh clone: no instance.conf, no event
        CONSOLE.log_event("install.doctor", ok=False)   # the page's own, before its configure
        self.assertFalse(CONSOLE.installed())
        (self.events / "2026-10-01.jsonl").write_text('{"ts": "2026-10-01T09:00:00+02:00", "kind": "tick.ran"}\n')
        self.assertTrue(CONSOLE.installed())   # an instance that ran: the Guildery
        (self.events / "2026-10-01.jsonl").unlink()
        (self.home / "instance.conf").write_text('INSTANCE_NAME="Demo"\nINKLYNE_REPO=""   # none yet\n')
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
        self.assertFalse((self.home / "instance.conf").exists())

    def test_install_routes_are_refused_off_the_lan(self):
        self.serve()
        # The connection seen as a remote device admitted by the remote access (open, authorised).
        for target, name, value in ((CONSOLE, "client", lambda ip: (ip, True)), (CONSOLE.REMOTE, "admit", lambda ip: "")):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        for path in ("/api/install/doctor", "/api/install/configure", "/api/install/check"):
            with self.subTest(path=path):
                code, res = self.post(path, {"name": "Demo"})
                self.assertEqual(code, 403, res)
                self.assertIn("LAN", res["error"])
        self.assertFalse((self.home / "bin/doctor.calls").exists())
        self.assertFalse((self.home / "bin/instance-new.calls").exists())
        self.assertEqual(self.kinds(), [])
        self.restart.assert_not_called()


if __name__ == "__main__":
    unittest.main()
