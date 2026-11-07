"""The portal's HTTP (bin/stack-portal): the token gate, the page, the login redirect and its cookies, against a real
socket on loopback and a fake backend login. The rules are tests/guildery/test_stacks.py's."""
import http.client
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

from .support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.api.cli import stack_portal  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service._stack_layout import Config  # noqa: E402
from guildery.service.stack_portal import Portal  # noqa: E402


class PortalHttp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        d = home / "runtime/stacks/1-3-14"
        d.mkdir(parents=True)
        (d / "env").write_text("RELEASE=1.3.14\nFE_PORT=3200\nBE_PORT=8200\nDEBUG_SECRET=dbg\n")
        (d / "status.json").write_text('{"status": "up", "detail": "abc <b>", "at": "2026-11-03T10:00:00"}')
        (d / "deployed").write_text("a" * 40 + "\n")
        (d / "personas").write_text("app-fr|demo@x.com|App demo fr\n")
        cfg = Config(home=home, code=home, stacks=home / "runtime/stacks", logs=home / "runtime/logs", runtime=home / "runtime",
                     inklyne_dir=home / "inklyne", inklyne_repo="o/r", host="demo.lan")
        self.portal = Portal(cfg, store=StateStore(home), run=lambda argv, **kw: None, clock=lambda: datetime.now(timezone.utc),
                             post=lambda url, body, headers: {"access_token": "A", "refresh_token": "R"})
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), stack_portal.handler(self.portal))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def get(self, path, cookie=""):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=5)
        c.request("GET", path, headers={"Cookie": cookie} if cookie else {})
        r = c.getresponse()
        body = r.read().decode()
        return r, body

    def test_a_request_without_the_token_is_refused(self):
        self.assertEqual(self.get("/")[0].status, 403)
        self.assertEqual(self.get("/?t=wrong")[0].status, 403)

    def test_the_token_plants_a_cookie_then_the_page_lists_the_stacks_escaped(self):
        t = self.portal.token
        r, _ = self.get(f"/?t={t}")
        self.assertEqual((r.status, r.getheader("Location")), (303, "/"))
        self.assertIn(f"guildery_portal={t}; HttpOnly", r.getheader("Set-Cookie"))
        r, body = self.get("/", cookie=f"guildery_portal={t}")
        self.assertEqual(r.status, 200)
        self.assertIn("1.3.14", body)
        self.assertIn("abc &lt;b&gt;", body)
        self.assertIn('href="/open/1-3-14?as=app-fr"', body)
        self.assertIn("as=new", body)

    def test_opening_a_stack_plants_its_session_cookies_and_redirects_to_its_frontend(self):
        t = self.portal.token
        r, _ = self.get("/open/1-3-14?as=app-fr", cookie=f"guildery_portal={t}")
        self.assertEqual((r.status, r.getheader("Location").rsplit(":", 1)[1]), (303, "3200/"))
        cookies = r.headers.get_all("Set-Cookie")
        self.assertEqual(sorted(c.split("=")[0] for c in cookies), ["csrfToken", "guildery_stack", "inkAccessToken", "inkRefreshToken", "inkSession"])
        self.assertIn("inkAccessToken=A; HttpOnly", cookies[0] if cookies[0].startswith("inkAccess") else [c for c in cookies if c.startswith("inkAccess")][0])
        self.assertEqual(self.get("/open/9-9-9", cookie=f"guildery_portal={t}")[0].status, 404)
        self.assertEqual(self.get("/elsewhere", cookie=f"guildery_portal={t}")[0].status, 404)


if __name__ == "__main__":
    unittest.main()
