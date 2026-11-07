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


class Admission(Case):
    def test_local_clients_are_allowed_and_need_the_login(self):
        for ip in ("127.0.0.1", "::1", "::ffff:127.0.0.1", LAN):
            self.assertEqual(self.ask(ip), Allowed(False, "required"), ip)

    def test_hosts_are_the_consoles_names_on_its_port(self):
        for host in ("127.0.0.1:3150", "LOCALHOST:3150", "[::1]:3150", "mac:3150", "mac.local:3150", "192.168.1.5:3150",
                     "desk.example:3150", "other.example:3150"):
            self.assertIsInstance(self.ask("127.0.0.1", host), Allowed, host)
        for host in ("evil.example:3150", "127.0.0.1:9999", "127.0.0.1", "", None, "localhost:3150evil", ":3150"):
            r = self.ask(LAN, host)
            self.assertEqual((r.code, r.reason), (403, "host"), host)
            self.assertIn("CONSOLE_HOSTS", r.message)
        self.assertIsInstance(admit(Request("127.0.0.1", "localhost:3151"), self.build(ports="3150 3151")), Allowed)

    def test_a_remote_client_must_be_an_authorised_device(self):
        r = self.ask(VPN)
        self.assertEqual((r.code, r.reason), (403, "unknown"))
        self.assertIn(f"Appareil non autorisé ({VPN})", r.message)
        self.state.write("operating/remote-devices.json", {VPN: "telephone"})
        self.assertEqual(self.ask(VPN), Allowed(True, "required", "telephone"))
        self.assertEqual(self.ask("192.168.27.66"), Allowed(True, "required", "phone"))   # REMOTE_DEVICES
        self.assertEqual(self.ask("pas-une-ip").reason, "unknown")

    def test_the_cut_refuses_every_device_but_not_the_lan(self):
        self.state.write("operating/remote-devices.json", {VPN: "telephone"})
        (self.home / "operating/REMOTE_HOLD").write_text("")   # an empty file is still a cut
        r = self.ask(VPN)
        self.assertEqual((r.reason, "Accès distant coupé" in r.message), ("closed", True))
        self.assertIsInstance(self.ask(LAN), Allowed)
        (self.home / "operating/REMOTE_HOLD").unlink()
        self.assertIsInstance(self.ask(VPN), Allowed)

    def test_modules_off_vpn_refuses_every_device_but_not_the_lan(self):
        self.state.write("operating/remote-devices.json", {VPN: "telephone"})
        (self.home / "guildery.conf").write_text(CONF + 'MODULES_OFF="vpn"\n')
        self.rules = self.build()
        self.assertEqual(self.ask(VPN).reason, "closed")
        self.assertIsInstance(self.ask(LAN), Allowed)
        (self.home / "guildery.conf").write_text(CONF + 'MODULES_OFF="discord"\n')
        self.rules = self.build()
        self.assertIsInstance(self.ask(VPN), Allowed)

    def test_a_listed_device_inside_the_lan_is_still_remote(self):
        (self.home / "guildery.conf").write_text(CONF.replace("192.168.27.66", "192.168.1.77"))
        self.assertEqual(self.build().client("192.168.1.77"), ("192.168.1.77", True))
        self.assertEqual(self.build().client(LAN), (LAN, False))

    def test_invalid_device_entries_are_skipped_and_an_unreadable_file_means_no_device(self):
        self.state.write("operating/remote-devices.json", {"127.0.0.1": "loop", LAN: "lan", "1.2.3.4": "ok", "5.6.7.8": " "})
        self.assertEqual(self.rules.devices(), {"1.2.3.4": "ok", "192.168.27.66": "phone"})
        self.state.write("operating/remote-devices.json", "not json")
        self.assertEqual(self.rules.devices(), {"192.168.27.66": "phone"})

    def test_refusal_is_the_device_rule_alone(self):
        self.assertIsNone(self.rules.refusal(LAN))
        self.assertEqual(self.rules.refusal(VPN).reason, "unknown")
        self.state.write("operating/remote-devices.json", {VPN: "telephone"})
        self.assertIsNone(self.rules.refusal(VPN))
        (self.home / "operating/REMOTE_HOLD").write_text("cut\n")
        self.assertEqual(self.rules.refusal(VPN).reason, "closed")

    def test_a_browser_write_is_refused_first(self):
        r = self.ask("127.0.0.1", "evil.example", origin="https://evil.example", write=True)
        self.assertEqual(r.reason, "csrf")
        self.assertIsInstance(self.ask("127.0.0.1", origin="https://x"), Allowed)   # a read may carry one

    def test_host_comes_before_the_device_and_the_device_before_the_login(self):
        self.assertEqual(self.ask(VPN, "evil.example:3150").reason, "host")
        self.assertEqual(self.ask(VPN).reason, "unknown")

    def test_loopback_is_exempt_only_when_the_console_listens_there(self):
        r = self.build(loopback_exempt=True)
        self.assertEqual(admit(Request("::ffff:127.0.0.1", HOST), r, self.session).login, "ok")
        self.assertEqual(admit(Request(LAN, HOST), r, self.session).login, "required")
        self.assertEqual(self.ask("127.0.0.1").login, "required")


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
