"""bin/console's remote access (class Remote), on a throwaway home: a manual cut suspends the time window until the
next manual opening (improve-2026-10-17-g4, the Director's B of 17/10). The pass's clock is set (time.time), the
switches written as bin/responder writes them; a remote peer can neither re-arm nor widen the window (403)."""
import http.client
import json
import threading
import unittest
from datetime import datetime
from unittest import mock

from tests.support import load_script, tmp_home

CONSOLE = load_script("console")
PARIS = CONSOLE.PARIS
TUESDAY = {"start": "09:00", "end": "10:00", "days": [2]}


def paris(month, day, h, m=0):
    return datetime(2026, month, day, h, m, tzinfo=PARIS)   # 2026-11-03 is a Tuesday


class RemoteAccess(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        op, rt = self.home / "operating", self.home / "runtime"
        for name, value in (("LOG", self.home / "memory/log"), ("HOME", self.home), ("RUNTIME", rt),
                            ("REMOTE_ON", op / "REMOTE_ON"), ("REMOTE_HOLD", op / "REMOTE_HOLD"),
                            ("REMOTE_SETTINGS", op / "remote.json"), ("REMOTE_STATE", rt / "remote.json"),
                            ("DEVICES_FILE", op / "remote-devices.json"),
                            ("_devices", (None, {}, CONSOLE.CONF_DEVICES)),
                            ("_remote_cfg", (None, {"idle_min": CONSOLE.REMOTE_IDLE_CONF, "window": None}))):
            p = mock.patch.object(CONSOLE, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.on, self.hold, self.settings = op / "REMOTE_ON", op / "REMOTE_HOLD", op / "remote.json"
        self.restart()

    def restart(self):
        """A console (re)started: a new Remote over runtime/remote.json."""
        self.remote = CONSOLE.Remote()
        p = mock.patch.object(CONSOLE, "REMOTE", self.remote)
        p.start()
        self.addCleanup(p.stop)

    def tick(self, when: datetime):
        with mock.patch.object(CONSOLE.time, "time", return_value=when.timestamp()):
            self.remote.tick()

    def set_window(self, win):
        self.remote.configure({"window": win}, "192.168.1.10")

    # bin/responder (operating/prompts/responder.md item 3)
    def remote_off(self):
        self.hold.write_text("remote off by Director via Discord 2026-11-02T22:00:00+01:00\n")
        self.on.unlink(missing_ok=True)

    def remote_on(self):
        self.hold.unlink(missing_ok=True)
        self.on.write_text("remote on by Director via Discord 2026-11-03T09:30:00+01:00\n")

    def events(self, kind: str) -> list[dict]:
        return [e for f in sorted((self.home / "memory/log/events").glob("*.jsonl"))
                for e in map(json.loads, f.read_text().splitlines()) if e["kind"] == kind]

    def test_remote_off_door_closed_suspends_until_remote_on(self):
        self.set_window(TUESDAY)
        self.remote_off()   # the access already closed
        self.tick(paris(11, 3, 9))
        self.assertFalse(self.on.exists())
        self.assertEqual([(e["by"], e["text"][:21]) for e in self.events("remote.suspend")], [("discord", "remote off by Directo")])
        self.restart()   # across a restart: the same suspension, not logged again, no opening
        self.tick(paris(11, 10, 9))
        self.assertFalse(self.on.exists())
        self.assertEqual(len(self.events("remote.suspend")), 1)
        self.assertEqual(self.remote.view()["suspended"]["by"], "discord")
        self.set_window({"start": "09:00", "end": "11:00", "days": [2, 3]})   # edited from the LAN meanwhile
        self.tick(paris(11, 11, 9))
        self.tick(paris(11, 17, 10, 30))
        self.assertFalse(self.on.exists())
        self.remote_on()
        self.tick(paris(11, 17, 10, 40))
        self.assertTrue(self.on.exists())
        self.assertIsNone(self.remote.view()["suspended"])
        self.assertEqual([e["by"] for e in self.events("remote.rearm")], ["discord"])
        self.tick(paris(11, 17, 12))   # past the window and its idle delay: an idle closing, no suspension
        self.assertFalse(self.on.exists() or self.hold.exists())
        self.assertEqual(self.events("remote.close")[-1]["by"], "idle")
        self.tick(paris(11, 18, 9))   # armed: the next start opens
        self.assertEqual(self.on.read_text(), "plage horaire\n")
        self.assertEqual(self.events("remote.open")[-1]["src"], "window")

    def test_end_of_window_closing_does_not_suspend(self):
        self.set_window(TUESDAY)
        self.tick(paris(11, 3, 9))
        self.assertTrue(self.on.exists())
        self.tick(paris(11, 3, 10, 31))
        self.assertFalse(self.on.exists() or self.hold.exists())
        self.tick(paris(11, 10, 9))
        self.assertTrue(self.on.exists())
        self.assertEqual(self.events("remote.suspend"), [])

    def test_remote_on_removed_from_outside_suspends(self):
        self.set_window(TUESDAY)
        self.tick(paris(11, 3, 9))
        self.on.unlink()   # by hand, no REMOTE_HOLD
        self.tick(paris(11, 3, 9, 5))
        self.assertTrue(self.hold.exists())
        self.assertEqual([e["by"] for e in self.events("remote.close")], ["discord"])
        self.tick(paris(11, 10, 9))
        self.assertFalse(self.on.exists())

    def test_the_last_manual_gesture_wins_between_two_passes(self):
        self.set_window(TUESDAY)
        self.tick(paris(11, 3, 9))
        self.remote_off()
        self.remote_on()   # OFF then ON: armed, open
        self.tick(paris(11, 3, 9, 10))
        self.assertTrue(self.on.exists())
        self.assertFalse(self.hold.exists())
        self.assertIsNone(self.remote.view()["suspended"])
        self.remote_on()
        self.remote_off()   # ON then OFF: suspended, closed
        self.tick(paris(11, 3, 9, 20))
        self.assertFalse(self.on.exists())
        self.assertTrue(self.hold.exists())
        self.tick(paris(11, 10, 9))
        self.assertFalse(self.on.exists())

    def test_ouvrir_rearms_couper_suspends(self):
        self.set_window(TUESDAY)
        self.remote.close("console", "192.168.1.10")   # « Couper », the access closed
        self.assertEqual(self.remote.view()["suspended"]["by"], "console")
        self.tick(paris(11, 3, 9))
        self.assertFalse(self.on.exists())
        self.remote.open("192.168.1.10")   # « Ouvrir »
        self.assertFalse(self.hold.exists())
        self.assertEqual([(e["by"], e["src"]) for e in self.events("remote.rearm")], [("console", "192.168.1.10")])
        self.assertEqual([(e["by"], e.get("src")) for e in self.events("remote.suspend")], [("console", "192.168.1.10")])

    def test_old_state_with_held_reads(self):
        self.set_window(TUESDAY)
        (self.home / "runtime/remote.json").write_text(json.dumps(
            {"since": None, "open_at": None, "last": {}, "refused": {}, "recent": [], "held": "2026-11-03T09:00"}))
        self.restart()
        self.tick(paris(11, 3, 9, 30))   # the old per-occurrence hold is gone: the window opens
        self.assertTrue(self.on.exists())
        self.assertNotIn("held", json.loads((self.home / "runtime/remote.json").read_text()))

    # Over HTTP: a remote peer (client patched as in tests/console/test_connections.py).
    def serve(self):
        srv = CONSOLE.Server(("127.0.0.1", 0), CONSOLE.Handler)
        self.port = srv.server_address[1]
        for name, value in (("HOSTS", frozenset({f"127.0.0.1:{self.port}"})), ("BIND", "127.0.0.1"), ("SCHEME", "http"),
                            ("client", lambda ip: (ip, True))):
            p = mock.patch.object(CONSOLE, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(self.remote, "admit", lambda ip: "")   # an authorised device, the access open
        p.start()
        self.addCleanup(p.stop)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

    def post(self, path: str, body: dict) -> tuple[int, dict]:
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        self.addCleanup(c.close)
        c.request("POST", path, json.dumps(body),
                  {"Host": f"127.0.0.1:{self.port}", "Origin": f"http://127.0.0.1:{self.port}", "X-Guildery": "1",
                   "Content-Type": "application/json"})
        r = c.getresponse()
        return r.status, json.loads(r.read() or b"{}")

    def test_remote_device_can_cut_but_neither_rearm_nor_widen(self):
        self.set_window(TUESDAY)
        self.remote_off()
        self.remote.tick()
        self.serve()
        hold, settings = self.hold.read_bytes(), self.settings.read_bytes()
        hold_m = self.hold.stat().st_mtime_ns
        for path, body in (("/api/remote/open", {}),
                           ("/api/remote/settings", {"window": {"start": "00:00", "end": "23:59", "days": [1, 2, 3, 4, 5, 6, 7]}}),
                           ("/api/remote/settings", {"window": None})):
            with self.subTest(path=path, body=body):
                code, res = self.post(path, body)
                self.assertEqual(code, 403, res)
                self.assertIn("LAN", res["error"])
        self.assertEqual((self.hold.read_bytes(), self.hold.stat().st_mtime_ns, self.settings.read_bytes()),
                         (hold, hold_m, settings))
        self.assertFalse(self.on.exists())
        self.assertEqual(self.events("remote.rearm"), [])
        # « Couper » from the remote device, the access open and the window armed: closed and suspended.
        self.remote_on()
        self.remote.tick()
        code, res = self.post("/api/remote/close", {})
        self.assertEqual(code, 200, res)
        self.assertFalse(self.on.exists())
        self.assertTrue(self.hold.exists())
        self.assertEqual(res["remote"]["suspended"]["by"], "console")
        self.assertEqual(self.events("remote.suspend")[-1]["src"], "127.0.0.1")


if __name__ == "__main__":
    unittest.main()
