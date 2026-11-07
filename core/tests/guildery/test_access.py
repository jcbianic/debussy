"""api.access: admission of a request (host, csrf, remote devices, the cut, the login level) and the login's session, on a throwaway home."""
import hashlib
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.api import access as api  # noqa: E402
from guildery.api.access import Allowed, Refused, Request, Rules, Session, admit, login_refusal  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402

CONF = '''LAN_NET="192.168.1.0/24"
REMOTE_DEVICES="phone=192.168.27.66"
CONSOLE_HOSTS="desk.example, other.example"
STACK_HOST=""
CONSOLE_SESSION_H="2"
CONSOLE2_PORT="3150"
'''
VPN, LAN, HOST = "192.168.27.99", "192.168.1.42", "127.0.0.1:3150"
PW = "correct horse battery"


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self):
        return self.t


class Case(unittest.TestCase):
    def setUp(self):
        patch = unittest.mock.patch.object(api, "PBKDF2_ROUNDS", 1000)   # the hash's cost is not what is tested
        patch.start()
        self.addCleanup(patch.stop)
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        (self.home / "guildery.conf").write_text(CONF)
        (self.home / "operating").mkdir()
        (self.home / "runtime").mkdir()
        self.state = StateStore(self.home)
        self.rules = self.build()
        self.clock = Clock()
        self.session = Session(self.rules, self.state, self.clock)

    def build(self, **kw):
        return Rules.from_state(Settings.load(self.home, {"HOME": str(self.home)}), self.state, self.home,
                                hostname="mac", lan_ip="192.168.1.5", **kw)

    def ask(self, ip, host=HOST, **kw):
        return admit(Request(ip, host, **kw), self.rules, self.session)

    def register(self, user="director", pw=PW, secret="ab" * 32):
        salt = "cd" * 16
        digest = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), api.PBKDF2_ROUNDS).hex()
        self.state.write("runtime/console.auth", json.dumps({"user": user, "salt": salt, "hash": digest, "secret": secret}), private=True)


class Login(Case):
    def test_a_cookie_is_valid_until_it_expires_and_not_for_longer_than_the_session(self):
        self.register()
        c = self.session.cookie()
        self.assertTrue(self.session.valid(c))
        self.assertEqual(self.ask(LAN, session=c).login, "ok")
        user, exp, sig = c.split(".")
        self.assertEqual(int(exp) - int(self.clock.t), 2 * 3600)   # CONSOLE_SESSION_H
        for bad in (f"{user}.{exp}.{'0' * 64}", f"{user}.{int(exp) + 1}.{sig}", f"x.{exp}.{sig}", "n.importe.quoi", "", None):
            self.assertFalse(self.session.valid(bad), bad)
        self.clock.t += 2 * 3600 + 1
        self.assertFalse(self.session.valid(c))

    def test_a_new_secret_logs_every_device_out(self):
        self.register()
        c = self.session.cookie()
        self.register(secret="ef" * 32)
        self.assertFalse(self.session.valid(c))

    def test_without_credentials_nothing_validates(self):
        self.assertIsNone(self.session.cookie())
        self.assertFalse(self.session.valid("a.9999999999.b"))
        self.state.write("runtime/console.auth", "{not json")
        self.assertIsNone(self.session.credentials())

    def test_five_failures_lock_the_address_for_the_window(self):
        self.register()
        self.assertEqual(self.session.login("director", PW, LAN), ("ok", 0))
        out = [self.session.login("director", "devine", VPN) for _ in range(5)]
        self.assertEqual(out, [("failed", 0)] * 4 + [("locked", 900)])
        self.assertEqual(self.session.login("director", PW, VPN), ("wait", 900))   # even the right one, no hash
        self.assertEqual(self.session.login("director", PW, LAN), ("ok", 0))        # per address
        self.clock.t += 901
        self.assertEqual(self.session.login("director", PW, VPN), ("ok", 0))
        self.assertIn("15 min", login_refusal(900))

    def test_a_success_clears_the_tries(self):
        self.register()
        for _ in range(4):
            self.session.login("director", "devine", VPN)
        self.assertEqual(self.session.login("director", PW, VPN), ("ok", 0))
        for _ in range(4):
            self.assertEqual(self.session.login("director", "devine", VPN), ("failed", 0))

    def test_parallel_tries_from_one_address_get_no_more_tries(self):
        import threading
        self.register()
        out = []
        threads = [threading.Thread(target=lambda: out.append(self.session.login("director", "devine", VPN))) for _ in range(20)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        self.assertEqual(sorted(k for k, _ in out), sorted(["failed"] * 4 + ["locked"] + ["wait"] * 15))

    def test_addresses_done_trying_are_forgotten(self):
        self.register()
        self.session.login("director", "devine", "10.0.0.1")
        self.clock.t += 901
        self.session.login("director", "devine", "10.0.0.2")
        self.assertEqual(set(self.session._tries), {"10.0.0.2"})


class SessionHours(unittest.TestCase):
    """CONSOLE_SESSION_H (proposal 2026-10-31-d11): a whole number of hours >= 1, anything else the default."""

    def test_a_whole_number_of_hours(self):
        self.assertEqual([api._session_hours(r) for r in ("6", " 12 ", "1")], [6, 12, 1])

    def test_anything_else_is_the_default(self):
        for raw in ("", "0", "-3", "1.5", "6h", "٣", None, 6):
            self.assertEqual(api._session_hours(raw), api.SESSION_H, raw)
        self.assertEqual(api.SESSION_H, 6)


class LoginWait(unittest.TestCase):
    """The login's cap (proposal 2026-11-01-d7): LOGIN_FAILS failed tries within LOGIN_WINDOW_S, sliding."""
    NOW = 1_800_000_000

    def test_four_failures_in_the_window_still_let_the_address_try(self):
        n = self.NOW
        self.assertEqual(api._login_wait([], n), 0)
        self.assertEqual(api._login_wait([n - 800, n - 600, n - 10, n], n), 0)

    def test_the_fifth_locks_until_the_oldest_leaves_the_window(self):
        n = self.NOW
        tries = [n - 600, n - 400, n - 200, n - 100, n]
        self.assertEqual(api._login_wait(tries, n), 300)
        self.assertEqual(api._login_wait(tries, n + 299.5), 1)   # never 0 while locked
        self.assertEqual(api._login_wait(tries, n + 300), 0)     # the oldest out: one more try
        self.assertEqual(api._login_wait([n] * 5, n), api.LOGIN_WINDOW_S)
        self.assertEqual((api.LOGIN_FAILS, api.LOGIN_WINDOW_S), (5, 900))

    def test_tries_outside_the_window_or_ahead_do_not_count(self):
        n = self.NOW
        self.assertEqual(api._login_wait([n - 900] * 4 + [n], n), 0)
        self.assertEqual(api._login_wait([n + 5] * 5, n), 0)


if __name__ == "__main__":
    unittest.main()
