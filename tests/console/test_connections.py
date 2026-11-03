"""bin/console's Réglages › Connexions (proposals 2026-10-07-d3, 2026-10-08-d11), on fake claude and omp put first
on the PATH: the state read on the tab (the accounts by their email, in clear), a login under a pseudo-terminal whose
authorisation URL goes back to the page and whose code goes to the CLI's input, Claude Code's logout, a login killed
past its delay, the POSTs refused to a remote device; and no URL, code nor email in /api/state, an event or a log."""
import http.client
import json
import os
import time
import threading
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")
URL = "https://claude.example/oauth/authorize?code=true&client_id=abc&state=S3CR3T-STATE"
OMP_URL = "https://claude.example/oauth/authorize?client_id=omp&state=OMP-S3CR3T"
CODE, OMP_CODE = "GOOD-C0DE#S3CR3T-STATE", "OMP-GOOD-C0DE"
EMAIL, OMP_EMAIL, OMP_ID = "director.secret@example.com", "jc.omp-secret@lab.example", "acct-5d-secret"
SECRETS = (URL, "S3CR3T-STATE", CODE, OMP_URL, OMP_CODE, "OMP-S3CR3T", EMAIL, "director.secret", OMP_EMAIL,
           "omp-secret", OMP_ID)

# Claude Code: its URL in a terminal hyperlink (OSC 8) with colours around, the prompt on the same line as the
# answer; logged in = the file claude.in; a wrong code exits 1.
CLAUDE = r"""#!/usr/bin/env bash
echo "$*" >> "$FAKE_DIR/claude.calls"
case "$1 $2" in
  "auth status")
    if [ -f "$FAKE_DIR/claude.in" ]; then
      echo '{"loggedIn":true,"authMethod":"claude.ai","apiProvider":"firstParty","email":"@EMAIL@","orgId":"org-1","orgName":"Secret Org","subscriptionType":"max"}'
    else echo '{"loggedIn":false,"authMethod":"none","apiProvider":"firstParty"}'; exit 1; fi ;;
  "auth login")
    [ -n "$FAKE_NO_URL" ] && { echo "Error: unexpected login flow"; exit 3; }
    printf '\033[1mOpening browser to sign in…\033[0m\r\n'
    printf 'If the browser did not open, visit: \033]8;;@URL@\a\033[36m@URL@\033[39m\033]8;;\a\r\n'
    printf 'Paste code here if prompted > '
    read -r code
    if [ "$code" = "@CODE@" ]; then touch "$FAKE_DIR/claude.in"; echo "Login successful."; exit 0; fi
    echo "OAuth error: invalid code"; exit 1 ;;
  "auth logout") rm -f "$FAKE_DIR/claude.in"; echo "Successfully logged out from your Anthropic account."; exit 0 ;;
esac
exit 2
""".replace("@EMAIL@", EMAIL).replace("@URL@", URL).replace("@CODE@", CODE)

# omp: one account, a second one (no email: its accountId) once a login went through; the URL in plain text;
# masked emails under --redact, which the console must not pass.
OMP = r"""#!/usr/bin/env bash
echo "$*" >> "$FAKE_DIR/omp.calls"
acct() { echo "{\"provider\":\"anthropic\",\"metadata\":{\"email\":\"$1\",\"accountId\":\"$2\"},\"limits\":[
  {\"id\":\"anthropic:5h\",\"window\":{\"id\":\"5h\",\"resetsAt\":1791412799576},\"scope\":{\"provider\":\"anthropic\"},\"amount\":{\"usedFraction\":$3}},
  {\"id\":\"anthropic:7d\",\"window\":{\"id\":\"7d\",\"resetsAt\":1791485999657},\"scope\":{\"provider\":\"anthropic\"},\"amount\":{\"usedFraction\":$4}},
  {\"id\":\"anthropic:7d:fable\",\"window\":{\"id\":\"7d\"},\"scope\":{\"tier\":\"fable\"},\"amount\":{\"usedFraction\":0.99}}]}"; }
redact() { case " $* " in *" --redact "*) echo "$2" ;; *) echo "$1" ;; esac; }
case "$1" in
  usage)
    if [ -f "$FAKE_DIR/omp.second" ]; then two=",$(acct '' "$(redact @ID@ '5d*' "$@")" 0.02 0.15)"; fi
    echo "{\"generatedAt\":1,\"reports\":[$(acct "$(redact @OMP_EMAIL@ 'jc*@l*' "$@")" '54*' 0 0.75)$two]}" ;;
  login)
    echo "Open this URL in your browser:"; echo "@URL@"
    printf 'Paste the authorization code (or full redirect URL): '
    read -r code
    [ "$code" = "@CODE@" ] && { touch "$FAKE_DIR/omp.second"; echo "Logged in to anthropic"; exit 0; }
    echo "Login failed"; exit 1 ;;
esac
""".replace("@URL@", OMP_URL).replace("@CODE@", OMP_CODE).replace("@OMP_EMAIL@", OMP_EMAIL).replace("@ID@", OMP_ID)


@ice
class Connections(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.fake = self.home / "fakebin"
        self.fake.mkdir()
        for name, body in (("claude", CLAUDE), ("omp", OMP)):
            (self.fake / name).write_text(body)
            (self.fake / name).chmod(0o755)
        (self.fake / "claude.in").touch()   # Claude Code logged in at the start
        self.refresh = mock.Mock()
        p = mock.patch.dict(os.environ, {"PATH": f"{self.fake}:{os.environ['PATH']}", "FAKE_DIR": str(self.fake)})
        p.start()
        self.addCleanup(p.stop)
        for name, value in (("LOG", self.home / "memory/log"), ("HOME", self.home), ("RUNTIME", self.home / "runtime"),
                            ("refresh_pace", self.refresh), ("CONN_URL_WAIT_S", 10), ("CONN_CODE_WAIT_S", 10)):
            p = mock.patch.object(CONSOLE, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(lambda: CONSOLE.CONN["login"] and CONSOLE.CONN["login"].end("abandoned"))
        self.serve()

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

    def request(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        self.addCleanup(c.close)
        c.request(method, path, None if body is None else json.dumps(body),
                  {"Host": f"127.0.0.1:{self.port}", "Origin": f"http://127.0.0.1:{self.port}", "X-Guildery": "1",
                   "Content-Type": "application/json"})
        r = c.getresponse()
        return r.status, json.loads(r.read() or b"{}")

    def events(self) -> list[dict]:
        return [json.loads(x) for f in sorted((self.home / "memory/log/events").glob("*.jsonl")) for x in f.read_text().splitlines()]

    def calls(self, name: str) -> list[str]:
        f = self.fake / f"{name}.calls"
        return f.read_text().splitlines() if f.exists() else []

    def assert_no_secret_written(self):
        """No URL, code nor email in /api/state nor anywhere under the home but the fakes: events, UX log, runtime."""
        with mock.patch.object(CONSOLE, "STATE", CONSOLE.State()):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
            self.addCleanup(c.close)
            c.request("GET", "/api/state", None, {"Host": f"127.0.0.1:{self.port}"})
            r = c.getresponse()
            state = r.read().decode()
        self.assertEqual(r.status, 200, state)
        self.assertIn('"quota"', state)
        for s in SECRETS:
            self.assertNotIn(s, state, f"{s!r} in /api/state")
        for f in self.home.rglob("*"):
            if f.is_file() and self.fake not in f.parents:
                text = f.read_text(errors="replace")
                for s in SECRETS:
                    self.assertNotIn(s, text, f"{s!r} in {f.relative_to(self.home)}")

    def test_state_shows_the_accounts_in_clear_and_keeps_omp_accounts_week_and_window(self):
        code, st = self.request("GET", "/api/connections")
        self.assertEqual(code, 200, st)
        self.assertEqual(st["claude"], {"logged_in": True, "method": "claude.ai", "provider": "firstParty",
                                        "subscription": "max", "account": EMAIL})
        self.assertNotIn("Secret Org", json.dumps(st))
        self.assertEqual([(a["account"], a["week"], a["five_hour"]) for a in st["omp"]["accounts"]], [(OMP_EMAIL, 75, 0)])
        self.assertTrue(st["omp"]["accounts"][0]["week_resets"].startswith("2026-10-"))
        self.assertIsNone(st["login"])
        self.assertEqual(self.calls("omp"), ["usage -p anthropic --json"])
        self.assert_no_secret_written()

    def test_claude_login_url_then_code_then_logout(self):
        code, res = self.request("POST", "/api/connections/claude/login", {})
        self.assertEqual(code, 200, res)
        self.assertEqual(res["url"], URL)   # the hyperlink's target, colours and all stripped
        code, st = self.request("GET", "/api/connections")
        self.assertEqual(st["login"]["engine"], "claude")
        self.assertNotIn(URL, json.dumps(st))   # the waiting login without its URL
        code, res = self.request("POST", "/api/connections/claude/login/code", {"code": f"  {CODE} "})
        self.assertEqual(code, 200, res)
        self.assertTrue(res["ok"], res)
        self.assertTrue(res["status"]["claude"]["logged_in"])
        self.assertIsNone(res["status"]["login"])
        self.refresh.assert_called_once_with(force=True)   # the gauge follows the account
        code, res = self.request("POST", "/api/connections/claude/logout", {})
        self.assertEqual(code, 200, res)
        self.assertTrue(res["ok"], res)
        self.assertFalse(res["status"]["claude"]["logged_in"])
        self.assertEqual(self.refresh.call_count, 2)
        self.assertEqual([(e["kind"], e["engine"], e["result"]) for e in self.events()],
                         [("connection.login", "claude", "ok"), ("connection.logout", "claude", "ok")])
        self.assertEqual([set(e) for e in self.events()], [{"ts", "kind", "engine", "result"}] * 2)
        self.assertIn("auth login", self.calls("claude"))
        self.assert_no_secret_written()

    def test_omp_login_adds_an_account_and_a_wrong_code_fails(self):
        code, res = self.request("POST", "/api/connections/omp/login", {})
        self.assertEqual((code, res["url"]), (200, OMP_URL), res)
        code, res = self.request("POST", "/api/connections/omp/login/code", {"code": OMP_CODE})
        self.assertTrue(res["ok"], res)
        self.assertEqual([a["account"] for a in res["status"]["omp"]["accounts"]], [OMP_EMAIL, OMP_ID])
        self.refresh.assert_not_called()   # omp's accounts are not the gauge's
        self.request("POST", "/api/connections/omp/login", {})
        code, res = self.request("POST", "/api/connections/omp/login/code", {"code": "WRONG-C0DE"})
        self.assertEqual(code, 200, res)
        self.assertFalse(res["ok"])
        self.assertIn("Login failed", res["out"])
        self.assertNotIn("WRONG-C0DE", res["out"])   # the terminal's echo, masked
        self.assertEqual([e["result"] for e in self.events()], ["ok", "failed"])
        code, res = self.request("POST", "/api/connections/omp/logout", {})
        self.assertEqual(code, 404, res)   # no omp logout
        self.assert_no_secret_written()

    def test_no_url_shows_the_output_and_a_new_login_ends_the_previous(self):
        with mock.patch.dict(os.environ, {"FAKE_NO_URL": "1"}):
            code, res = self.request("POST", "/api/connections/claude/login", {})
        self.assertEqual(code, 200, res)
        self.assertFalse(res["ok"])
        self.assertIn("URL d'autorisation introuvable", res["error"])
        self.assertIn("unexpected login flow", res["out"])
        self.request("POST", "/api/connections/claude/login", {})
        first = CONSOLE.CONN["login"]
        code, res = self.request("POST", "/api/connections/omp/login", {})
        self.assertEqual(res["url"], OMP_URL)
        self.assertIsNotNone(first.p.poll())   # the claude one killed
        code, res = self.request("POST", "/api/connections/claude/login/code", {"code": CODE})
        self.assertEqual(code, 409, res)   # the login waiting is omp's
        self.assertEqual([e["result"] for e in self.events()], ["no_url", "abandoned"])

    def test_a_login_left_waiting_is_killed_after_its_delay(self):
        with mock.patch.object(CONSOLE, "CONN_TIMEOUT_S", 1):
            code, res = self.request("POST", "/api/connections/claude/login", {})
            self.assertEqual(code, 200, res)
            lg = CONSOLE.CONN["login"]
            # The timer's thread runs end() whole: `ended` flips before the kill and the event, so wait on the thread.
            lg.timer.join(30)
        self.assertFalse(lg.timer.is_alive())
        self.assertIsNotNone(lg.p.poll())
        self.assertIsNone(CONSOLE.CONN["login"])
        self.assertEqual([e["result"] for e in self.events()], ["timeout"])
        code, res = self.request("POST", "/api/connections/claude/login/code", {"code": CODE})
        self.assertEqual(code, 409, res)
        for bad in ("", "a\nb", "x" * 5000):
            with self.subTest(code=bad):
                self.assertEqual(self.request("POST", "/api/connections/claude/login/code", {"code": bad})[0], 400)

    def test_remote_device_sees_the_state_but_cannot_act(self):
        for target, name, value in ((CONSOLE, "client", lambda ip: (ip, True)), (CONSOLE.REMOTE, "admit", lambda ip: "")):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        code, st = self.request("GET", "/api/connections")
        self.assertEqual(code, 200, st)
        for path in ("/api/connections/claude/login", "/api/connections/omp/login", "/api/connections/claude/login/code",
                     "/api/connections/claude/logout"):
            with self.subTest(path=path):
                code, res = self.request("POST", path, {"code": CODE})
                self.assertEqual(code, 403, res)
                self.assertIn("LAN", res["error"])
        self.assertEqual([c for c in self.calls("claude") if c != "auth status --json"], [])
        self.assertEqual([c for c in self.calls("omp") if not c.startswith("usage")], [])
        self.assertEqual(self.events(), [])
        self.assertTrue((self.fake / "claude.in").exists())


if __name__ == "__main__":
    unittest.main()
