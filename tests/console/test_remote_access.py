"""bin/console's remote access (class Remote), on a throwaway home (proposal 2026-10-31-d11): an authorised device gets
in at any hour, without any opening; the Director's cut (operating/REMOTE_HOLD: Discord `REMOTE OFF` or « Couper »)
refuses every remote device until `REMOTE ON` or « Rouvrir »; a remote peer can cut but never lift a cut (« Rouvrir »
stays LAN-only, Security's ask of 2026-10-16). The switches are written as bin/responder writes them."""
import http.client
import json
import threading
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")
PHONE, STRANGER = "10.8.0.2", "203.0.113.9"


@ice
class RemoteAccess(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        op, rt = self.home / "operating", self.home / "runtime"
        for name, value in (("LOG", self.home / "memory/log"), ("HOME", self.home), ("RUNTIME", rt),
                            ("REMOTE_HOLD", op / "REMOTE_HOLD"), ("REMOTE_STATE", rt / "remote.json"),
                            ("DEVICES_FILE", op / "remote-devices.json"),
                            ("_devices", (None, {}, {PHONE: "tel"})),
                            ("client", lambda ip: (ip, not ip.startswith(("127.", "192.168.1."))))):
            p = mock.patch.object(CONSOLE, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.hold = op / "REMOTE_HOLD"
        self.restart()

    def restart(self):
        """A console (re)started: a new Remote over runtime/remote.json."""
        self.remote = CONSOLE.Remote()
        p = mock.patch.object(CONSOLE, "REMOTE", self.remote)
        p.start()
        self.addCleanup(p.stop)

    # bin/responder (operating/prompts/responder.md item 3)
    def remote_off(self):
        self.hold.write_text("remote off by Director via Discord 2026-11-02T22:00:00+01:00\n")

    def remote_on(self):
        self.hold.unlink(missing_ok=True)

    def events(self, kind: str) -> list[dict]:
        return [e for f in sorted((self.home / "memory/log/events").glob("*.jsonl"))
                for e in map(json.loads, f.read_text().splitlines()) if e["kind"] == kind]

    def test_an_authorised_device_gets_in_without_any_opening(self):
        for hour in (3, 9, 14, 23):   # no window, no idle closing: the clock plays no part
            with mock.patch.object(CONSOLE.time, "time", return_value=1_800_000_000 + hour * 3600):
                self.assertEqual(self.remote.admit(PHONE), "")
        self.assertTrue(self.remote.allowed(PHONE))
        self.assertFalse((self.home / "operating/REMOTE_ON").exists())
        self.remote.flush()
        self.restart()   # across a restart: still in, its last request kept
        self.assertEqual(self.remote.admit(PHONE), "")
        self.assertIn("tel", self.remote.last)
        self.assertTrue(self.remote.view()["on"])
        self.assertEqual(self.events("remote.refused"), [])

    def test_an_unknown_device_is_refused_and_grouped_by_minute(self):
        with mock.patch.object(CONSOLE.time, "time", return_value=1_800_000_000):
            self.assertEqual(self.remote.admit(STRANGER), "unknown")
            self.assertEqual(self.remote.admit(STRANGER), "unknown")
        self.assertFalse(self.remote.allowed(STRANGER))
        self.assertEqual([(e["ip"], e["reason"], e["count"]) for e in self.events("remote.refused")], [(STRANGER, "unknown", 1)])
        with mock.patch.object(CONSOLE.time, "time", return_value=1_800_000_061):
            self.remote.flush()   # the second refusal of that minute, in the next event
        self.assertEqual([e["count"] for e in self.events("remote.refused")], [1, 1])
        self.assertEqual(self.remote.view()["unknown"][0]["count"], 2)

    def test_remote_off_cuts_every_device_until_remote_on(self):
        self.assertEqual(self.remote.admit(PHONE), "")
        self.remote_off()
        self.assertEqual(self.remote.admit(PHONE), "closed")   # at once, before any pass
        self.assertFalse(self.remote.allowed(PHONE))   # an open stream ends
        self.assertEqual(self.remote.admit("192.168.1.10"), "")   # the LAN is never cut
        self.remote.flush()
        self.assertEqual([(e["by"], e["text"][:21]) for e in self.events("remote.cut")], [("discord", "remote off by Directo")])
        self.restart()   # across a restart: the same cut, not logged again
        self.remote.flush()
        self.assertEqual(len(self.events("remote.cut")), 1)
        v = self.remote.view()
        self.assertEqual((v["on"], v["cut"]["by"]), (False, "discord"))
        self.assertEqual(self.events("remote.refused")[0]["reason"], "closed")
        self.remote_on()
        self.assertEqual(self.remote.admit(PHONE), "")
        self.remote.flush()
        self.assertEqual([e["by"] for e in self.events("remote.reopen")], ["discord"])
        self.assertIsNone(self.remote.view()["cut"])

    def test_rouvrir_lifts_a_cut_and_nothing_else(self):
        self.remote.reopen("192.168.1.10")   # not cut: no file, no event
        self.assertFalse(self.hold.exists())
        self.assertEqual(self.events("remote.reopen"), [])
        self.remote.cut("console", "192.168.1.10")
        self.assertEqual(self.remote.admit(PHONE), "closed")
        self.assertEqual(self.remote.view()["cut"]["by"], "console")
        self.remote.reopen("192.168.1.10")
        self.assertFalse(self.hold.exists())
        self.assertEqual(self.remote.admit(PHONE), "")
        self.assertEqual([(e["by"], e["src"]) for e in self.events("remote.cut")], [("console", "192.168.1.10")])
        self.assertEqual([(e["by"], e["src"]) for e in self.events("remote.reopen")], [("console", "192.168.1.10")])

    def test_state_saved_before_this_proposal_reads(self):
        (self.home / "runtime/remote.json").write_text(json.dumps(
            {"since": 1_799_000_000, "open_at": 1_799_000_000, "last": {"tel": 1_799_000_100},
             "refused": {STRANGER: {"count": 3, "last": "2026-10-30T10:00"}}, "recent": [], "hold": None, "held": "x"}))
        self.restart()
        self.assertEqual((self.remote.last, self.remote.refused[STRANGER]["count"]), ({"tel": 1_799_000_100}, 3))
        self.remote.dirty = True
        self.remote.flush()
        self.assertEqual(set(json.loads((self.home / "runtime/remote.json").read_text())), {"last", "refused", "recent", "hold"})

    # Over HTTP: the peer is the one the patched client() says (BIND 127.0.0.1: the loopback needs no login).
    def serve(self, peer):
        srv = CONSOLE.Server(("127.0.0.1", 0), CONSOLE.Handler)
        self.port = srv.server_address[1]
        self.peer = peer
        for name, value in (("HOSTS", frozenset({f"127.0.0.1:{self.port}"})), ("BIND", "127.0.0.1"), ("SCHEME", "http"),
                            ("client", lambda ip: (self.peer, self.peer != "127.0.0.1" and not self.peer.startswith("192.168.1.")))):
            p = mock.patch.object(CONSOLE, name, value)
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

    def test_remote_device_can_cut_but_never_lift_a_cut(self):
        self.serve(PHONE)
        code, res = self.post("/api/remote/open", {})   # the access open: « Rouvrir » is still LAN-only
        self.assertEqual(code, 403, res)
        self.assertIn("LAN", res["error"])
        code, res = self.post("/api/remote/close", {})   # « Couper » from the phone
        self.assertEqual(code, 200, res)
        self.assertTrue(self.hold.exists())
        self.assertEqual(res["remote"]["cut"]["by"], "console")
        self.assertEqual(self.events("remote.cut")[-1]["src"], PHONE)
        held = (self.hold.read_bytes(), self.hold.stat().st_mtime_ns)
        code, res = self.post("/api/remote/open", {})   # cut: refused before anything, the cut kept
        self.assertEqual((code, res["remote"]), (403, "closed"), res)
        self.assertIn("Accès distant coupé", res["error"])
        self.assertEqual((self.hold.read_bytes(), self.hold.stat().st_mtime_ns), held)
        self.assertEqual(self.events("remote.reopen"), [])
        self.peer = "192.168.1.10"   # « Rouvrir » from the desktop
        code, res = self.post("/api/remote/open", {})
        self.assertEqual(code, 200, res)
        self.assertFalse(self.hold.exists())
        self.assertTrue(res["remote"]["on"])
        self.assertEqual([e["src"] for e in self.events("remote.reopen")], ["192.168.1.10"])

    def test_the_delay_and_the_window_are_gone(self):
        self.serve("192.168.1.10")
        for body in ({"idle_min": 60}, {"window": {"start": "00:00", "end": "23:59", "days": [1, 2, 3, 4, 5, 6, 7]}}):
            with self.subTest(body=body):
                self.assertEqual(self.post("/api/remote/settings", body)[0], 404)
        self.assertFalse((self.home / "operating/remote.json").exists())
        self.assertNotIn("window", self.remote.view())


if __name__ == "__main__":
    unittest.main()
