"""Every route of bin/console needs a session (proposal 2026-10-31-d11). A client off loopback without a valid cookie
gets 401 on /api/* and the login page elsewhere, from an authorised remote device (no opening any more: the login is
the guard) as from the LAN, and nothing behind the gate runs; an expired cookie, or one signed for longer than
CONSOLE_SESSION_H (the 90-day cookies issued before), is no cookie. The routes are read from bin/console's own source:
the paths do_GET and do_POST compare, and those of the act functions do_POST dispatches to, so a route added later is
covered without editing this file (a pattern or prefix route needs its sample in SAMPLES, a test says which). Not
covered, by design: PUBLIC_PATHS (the static files an installed app and the service worker fetch on their own, pinned
here) and POST /login (the form). A remote device gets 403 before the login on the LAN-only routes (« Rouvrir »,
devices, install, connections): no action either. The admission comes before the login on every route, POST /login
included (proposal 2026-11-01-d8): with a valid cookie, an unknown device (203.0.113.9), then the authorised phone
under a cut (operating/REMOTE_HOLD), gets 403 and nothing behind the gate runs."""
import ast
import hmac
import http.client
import http.cookies
import json
import re
import secrets
import shutil
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from tests.support import ROOT, load_script, ice

CONSOLE = load_script("console")
DISPATCH = ("act", "remote_act", "push_act", "install_act", "connection_act")
PUBLIC = {"/logo.png", "/favicon.ico", "/manifest.webmanifest", "/sw.js"}
# A pattern or prefix route (as bin/console writes it) → the paths it is tried with.
SAMPLES = {
    r"/[a-z][a-z0-9-]*\.(?:js|css)|/fonts/[a-z0-9-]+\.woff2": ["/app.js", "/style.css", "/fonts/inter-400.woff2"],
    r"/departments/[a-z]+\.png": ["/departments/tech.png"],
    "/departments/": ["/departments/tech.png"],
    "/skin-": ["/skin-atelier.css"],
    "/files/": ["/files/bridge/asks.md"],
    "/api/install/": ["/api/install/doctor", "/api/install/configure", "/api/install/check"],
    "/api/push/": ["/api/push/subscribe"],
    "/api/connections/": ["/api/connections/omp/login"],
    r"/api/connections/(claude|omp)/(login|login/code|logout)": [
        "/api/connections/claude/login", "/api/connections/claude/login/code", "/api/connections/claude/logout",
        "/api/connections/omp/login", "/api/connections/omp/login/code"],
}
PHONE, LAN = ("10.8.0.2", True), ("192.168.1.10", False)   # client(): (address, remote?)
UNKNOWN = ("203.0.113.9", True)   # a remote address that is no authorised device


def found() -> tuple[dict[str, set[str]], set[str]]:
    """{GET: paths, POST: paths} as bin/console's source writes them, and the patterns/prefixes among them."""
    tree = ast.parse((ROOT / "bin/console").read_text())
    scopes = {"GET": [], "POST": []}
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name in DISPATCH:
            scopes["POST"].append(n)
        elif isinstance(n, ast.ClassDef) and n.name == "Handler":
            for m in n.body:
                if isinstance(m, ast.FunctionDef) and m.name in ("do_GET", "do_POST"):
                    scopes["GET" if m.name == "do_GET" else "POST"].append(m)
    raw = {k: {c.value for f in fs for c in ast.walk(f) if isinstance(c, ast.Constant) and isinstance(c.value, str)
               and c.value.startswith("/")} | (set(CONSOLE.REMOTE_LAN_ONLY) if k == "POST" else set())
           for k, fs in scopes.items()}
    special = {p for ps in raw.values() for p in ps if set(p) & set("[]()|\\*+?") or (len(p) > 1 and p[-1] in "/-")}
    return raw, special


def routes() -> list[tuple[str, str]]:
    raw, special = found()
    out = set()
    for method, paths in raw.items():
        for p in paths:
            for q in SAMPLES.get(p, []) if p in special else [p]:
                if q not in PUBLIC and q != "/login":
                    out.add((method, q))
    return sorted(out)


def lan_only(path: str) -> bool:
    return path in CONSOLE.REMOTE_LAN_ONLY or path.startswith(("/api/install/", "/api/connections/")) or path == "/api/instance"


@ice
class RouteGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        home = Path(tempfile.mkdtemp(prefix="guildery-test-"))
        cls.addClassCleanup(shutil.rmtree, home, True)
        (home / "runtime").mkdir()
        cls.auth = {"user": "director", "salt": secrets.token_hex(16), "secret": secrets.token_hex(32)}
        cls.auth["hash"] = CONSOLE.pw_hash("correct horse", cls.auth["salt"])
        (home / "runtime/console.auth").write_text(json.dumps(cls.auth))
        cls.reached, cls.peer, cls.home, cls.notices = [], [PHONE], home, []
        reach = lambda name: lambda *a, **k: cls.reached.append(name) or {}   # noqa: E731
        srv = CONSOLE.Server(("127.0.0.1", 0), CONSOLE.Handler)
        cls.port = srv.server_address[1]
        patches = [(CONSOLE, "AUTH_FILE", home / "runtime/console.auth"), (CONSOLE, "LOG", home / "memory/log"),
                   (CONSOLE, "REMOTE_HOLD", home / "operating/REMOTE_HOLD"), (CONSOLE, "REMOTE_STATE", home / "runtime/remote.json"),
                   (CONSOLE, "DEVICES_FILE", home / "operating/remote-devices.json"),
                   (CONSOLE, "_devices", (None, {}, {PHONE[0]: "tel"})),
                   (CONSOLE, "STATE", types.SimpleNamespace(current=lambda: (1, b'{"state":1}'), bump=lambda: None)),
                   (CONSOLE, "client", lambda ip: cls.peer[0]),
                   (CONSOLE, "HOSTS", frozenset({f"127.0.0.1:{cls.port}"})), (CONSOLE, "SCHEME", "http"),
                   (CONSOLE, "BIND", "0.0.0.0"),   # the loopback needs a login too: the peer is never exempt
                   (CONSOLE, "notify_bg", cls.notices.append),   # bin/notify never runs from a test
                   *((CONSOLE, f, reach(f)) for f in (*DISPATCH, "push_cmd", "connections")),
                   *((CONSOLE.Handler, f, reach(f)) for f in ("stream", "upload", "imagery", "transcribe", "speak", "voice_warm"))]
        for target, name, value in patches:
            p = mock.patch.object(target, name, value)
            p.start()
            cls.addClassCleanup(p.stop)
        remote = CONSOLE.Remote()
        p = mock.patch.object(CONSOLE, "REMOTE", remote)
        p.start()
        cls.addClassCleanup(p.stop)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        cls.addClassCleanup(srv.server_close)
        cls.addClassCleanup(srv.shutdown)

    def setUp(self):
        self.reached.clear()
        self.peer[0] = PHONE
        self.notices.clear()
        p = mock.patch.object(CONSOLE, "LOGIN_TRIES", CONSOLE.RL.LoginTries())   # each test its own counter
        p.start()
        self.addCleanup(p.stop)

    def request(self, method: str, path: str, cookie: str = "", body: bytes = b"{}", ctype="application/json"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        self.addCleanup(c.close)
        h = {"Host": f"127.0.0.1:{self.port}"}
        if cookie:
            h["Cookie"] = f"{CONSOLE.COOKIE}={cookie}"
        if method == "POST":
            h |= {"Origin": f"http://127.0.0.1:{self.port}", "X-Guildery": "1", "Content-Type": ctype}
        c.request(method, path, body if method == "POST" else None, h)
        r = c.getresponse()
        return r.status, r.read(), r.headers

    def assert_guarded(self, method: str, path: str, cookie: str = ""):
        for peer in (PHONE, LAN):
            with self.subTest(peer=peer[0]):
                self.peer[0] = peer
                code, body, _ = self.request(method, path, cookie)
                if peer[1] and method == "POST" and lan_only(path):
                    self.assertEqual((code, json.loads(body)["error"]), (403, "Depuis le LAN seulement (console du desktop)."))
                elif urlpath_api(path):
                    self.assertEqual((code, body), (401, b'{"error":"login required"}'))
                else:
                    self.assertEqual(code, 200)
                    self.assertIn(b'<form method="post" action="/login">', body)
                self.assertEqual(self.reached, [])
        self.assert_admission(method, path)

    def assert_admission(self, method: str, path: str):
        """With a valid session, an unknown device, then the phone under a cut: 403 before the login, nothing run."""
        session = CONSOLE.session_cookie(self.auth)
        hold = self.home / "operating/REMOTE_HOLD"
        for why, peer in (("unknown", UNKNOWN), ("closed", PHONE)):
            with self.subTest(admission=why):
                self.peer[0] = peer
                if why == "closed":
                    hold.parent.mkdir(exist_ok=True)
                    hold.write_text("remote off by Director via Discord\n")
                try:
                    code, body, _ = self.request(method, path, session)
                finally:
                    hold.unlink(missing_ok=True)
                msg = CONSOLE.remote_refusal(why, peer[0])
                if urlpath_api(path):
                    self.assertEqual((code, json.loads(body)), (403, {"error": msg, "remote": why}))
                else:
                    self.assertEqual((code, body.decode()), (403, msg))
                self.assertEqual(self.reached, [])

    def cookie(self, exp: int) -> str:
        a = self.auth
        return f'{a["user"]}.{exp}.' + hmac.new(bytes.fromhex(a["secret"]), f'{a["user"]}.{exp}'.encode(), "sha256").hexdigest()

    def events(self, kind: str) -> list[dict]:
        return [e for f in sorted((self.home / "memory/log/events").glob("*.jsonl"))
                for e in map(json.loads, f.read_text().splitlines()) if e["kind"] == kind]

    def test_the_routes_are_read_from_the_source(self):
        raw, special = found()
        self.assertEqual(special - set(SAMPLES), set(), "a pattern or prefix route without a sample in SAMPLES")
        got = routes()
        for r in (("GET", "/"), ("GET", "/api/state"), ("GET", "/api/events"), ("POST", "/api/message"),
                  ("POST", "/api/remote/close"), ("POST", "/api/remote/device/remove"), ("POST", "/api/upload")):
            self.assertIn(r, got)
        self.assertGreater(len(got), 90)

    def test_public_paths_are_the_static_files_only(self):
        self.assertEqual(set(CONSOLE.PUBLIC_PATHS), PUBLIC)   # a route added here skips the login: review it
        self.assertEqual(self.request("GET", "/manifest.webmanifest")[0], 200)

    def test_a_valid_session_passes_the_guard(self):
        code, body, _ = self.request("GET", "/api/state", CONSOLE.session_cookie(self.auth))
        self.assertEqual(code, 200)
        self.assertIn(b'"client":{"remote":true}', body)

    def test_an_expired_cookie_is_no_session(self):
        for method, path in (("GET", "/"), ("GET", "/api/state"), ("POST", "/api/message")):
            with self.subTest(path=path):
                self.assert_guarded(method, path, self.cookie(int(time.time()) - 10))

    def test_a_cookie_issued_before_the_session_rule_is_refused(self):
        # Signed by the current secret, 90 days ahead (COOKIE_DAYS before 2026-10-31-d11): one new login, then 6 h.
        old = self.cookie(int(time.time()) + 90 * 86400)
        for method, path in (("GET", "/"), ("GET", "/api/state"), ("POST", "/api/message")):
            with self.subTest(path=path):
                self.assert_guarded(method, path, old)

    def test_a_cut_refuses_the_remote_device_before_the_login(self):
        (self.home / "operating").mkdir(exist_ok=True)
        hold = self.home / "operating/REMOTE_HOLD"
        hold.write_text("remote off by Director via Discord\n")
        self.addCleanup(hold.unlink, True)
        code, body, _ = self.request("GET", "/api/state", CONSOLE.session_cookie(self.auth))
        self.assertEqual((code, json.loads(body)["remote"]), (403, "closed"))
        self.peer[0] = ("203.0.113.9", True)
        code, body, _ = self.request("GET", "/")
        self.assertEqual(code, 403)
        self.assertIn("Appareil non autorisé (203.0.113.9)".encode(), body)

    def test_post_login_is_behind_the_admission(self):
        before = len(self.events("login.failed") + self.events("login.ok"))
        self.assert_admission("POST", "/login")
        self.assertEqual(len(self.events("login.failed") + self.events("login.ok")), before)   # the form never ran

    def test_login_gives_a_session_of_console_session_h_and_logs_it(self):
        with mock.patch.object(CONSOLE.time, "sleep", lambda s: None):
            code, _, h = self.request("POST", "/login", body=b"user=director&password=correct+horse",
                                      ctype="application/x-www-form-urlencoded")
            self.assertEqual(code, 303)
            c = http.cookies.SimpleCookie(h["Set-Cookie"])[CONSOLE.COOKIE]
            self.assertEqual(int(c["max-age"]), CONSOLE.SESSION_S)
            exp = int(c.value.split(".")[1])
            self.assertLessEqual(abs(exp - time.time() - CONSOLE.SESSION_S), 5)
            self.assertEqual(self.request("GET", "/api/state", c.value)[0], 200)
            self.peer[0] = LAN
            code, body, _ = self.request("POST", "/login", body=b"user=director&password=wrong-guess",
                                         ctype="application/x-www-form-urlencoded")
            self.assertEqual(code, 401)
        self.assertEqual([e["ip"] for e in self.events("login.ok")][-1:], [PHONE[0]])
        self.assertEqual([e["ip"] for e in self.events("login.failed")][-1:], [LAN[0]])
        text = "".join(f.read_text() for f in (self.home / "memory/log/events").glob("*.jsonl"))
        self.assertNotIn("wrong-guess", text)
        self.assertNotIn("correct horse", text)
        self.assertEqual(self.notices, ["---\nping: false\n---\nConsole : connexion distante depuis 10.8.0.2 (tel)."])

    def test_five_failed_logins_lock_the_address_then_429_without_hash(self):
        form = "application/x-www-form-urlencoded"
        hashed, real = [], CONSOLE.pw_hash
        with mock.patch.object(CONSOLE.time, "sleep", lambda s: None), \
                mock.patch.object(CONSOLE, "pw_hash", lambda pw, salt: hashed.append(1) or real(pw, salt)):
            for i in range(5):
                code, body, _ = self.request("POST", "/login", body=b"user=director&password=guess", ctype=form)
                self.assertEqual(code, 401)
            self.assertIn("réessaie dans 15 min".encode(), body)   # the 5th says so
            self.assertEqual(len(hashed), 5)
            for pw in (b"guess", b"correct+horse"):   # locked: even the right password, no hash, no cookie
                code, body, h = self.request("POST", "/login", body=b"user=director&password=" + pw, ctype=form)
                self.assertEqual(code, 429)
                self.assertTrue(895 <= int(h["Retry-After"]) <= 900, h["Retry-After"])
                self.assertIsNone(h["Set-Cookie"])
                self.assertIn("Trop d'essais ratés depuis cette adresse".encode(), body)
            self.assertEqual(len(hashed), 5)
            self.peer[0] = LAN   # counted per address: the LAN still logs in, and that clears only its own
            self.assertEqual(self.request("POST", "/login", body=b"user=director&password=correct+horse", ctype=form)[0], 303)
            self.peer[0] = PHONE
            self.assertEqual(self.request("POST", "/login", body=b"user=director&password=correct+horse", ctype=form)[0], 429)
        locked = self.events("login.locked")
        self.assertEqual([(e["ip"], e["fails"]) for e in locked][-1:], [(PHONE[0], 5)])
        self.assertEqual(len([e for e in locked if e["ip"] == PHONE[0]]), 1)   # set once, the 429s write nothing
        self.assertEqual(len(self.notices), 1)   # the lock (the LAN login.ok is not remote: no notice)
        self.assertIn("5 logins ratés en 15 min depuis 10.8.0.2", self.notices[0])
        self.assertNotIn("ping: false", self.notices[0])

    def test_parallel_logins_from_one_address_get_five_tries(self):
        form = "application/x-www-form-urlencoded"
        codes: list[int] = []
        nap = time.sleep
        with mock.patch.object(CONSOLE.time, "sleep", lambda s: nap(0.05)):
            threads = [threading.Thread(target=lambda: codes.append(
                self.request("POST", "/login", body=b"user=director&password=guess", ctype=form)[0])) for _ in range(12)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(sorted(codes), [401] * 5 + [429] * 7)


def urlpath_api(path: str) -> bool:
    return path.startswith("/api/")


def _route_test(method: str, path: str):
    def test(self):
        self.assert_guarded(method, path)
    return test


for _m, _p in routes():
    _name = f"test_{_m}_{re.sub(r'[^a-z0-9]+', '_', _p.lower()).strip('_') or 'root'}_needs_a_session"
    assert not hasattr(RouteGuard, _name), _name
    setattr(RouteGuard, _name, _route_test(_m, _p))


if __name__ == "__main__":
    unittest.main()
