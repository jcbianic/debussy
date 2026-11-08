"""Tls: the authority and the certificate's names, at the service tier: a fake openssl that writes the files it is asked for."""
import stat
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path[:0] = [str(ROOT / "core/src"), str(ROOT / "extensions/vpn/src")]

from guildery_vpn.tls import Tls, TlsError  # noqa: E402


class Fake:
    """`run`: openssl writes -keyout/-out files; `ip` answers a LAN address (or is absent: 127)."""

    def __init__(self, ip="192.168.1.20", fail=None):
        self.ip, self.fail, self.argvs = ip, fail, []

    def __call__(self, argv):
        self.argvs.append(argv)
        if argv[0] == "ip":
            return (0, f"1.1.1.1 via 192.168.1.1 dev eth0 src {self.ip} uid 0\n", "") if self.ip else (127, "", "")
        if argv[0] == "openssl":
            if self.fail and argv[1] == self.fail:
                return 1, "", "boom: bad\n"
            if argv[1] == "x509" and "-enddate" in argv:
                return 0, "notAfter=Nov  3 12:00:00 2027 GMT\n", ""
            for flag in ("-keyout", "-out"):
                if flag in argv:
                    Path(argv[argv.index(flag) + 1]).write_text(f"{argv[1]} {flag}\n")
            return 0, "", ""
        return 127, "", ""


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.run_ = Fake()

    def tls(self, **kw):
        return Tls(self.root / "tls", self.root / "out/console.crt", self.root / "out/console.key", run=self.run_,
                   hostname="box", **kw)

    def sans(self):
        ext = [a for a in self.run_.argvs if a[:2] == ["openssl", "x509"] and "-extfile" in a]
        return ext


class Issue(Case):
    def test_first_run_makes_the_authority_then_the_certificate(self):
        r = self.tls().issue()
        self.assertEqual((r.ca_created, r.issued, r.expires), (True, True, "Nov  3 12:00:00 2027 GMT"))
        self.assertEqual(r.san, "DNS:box,DNS:box.local,DNS:localhost,IP:192.168.1.20,IP:127.0.0.1")
        self.assertTrue((self.root / "tls/ca.key").exists() and (self.root / "tls/ca.crt").exists())
        self.assertTrue((self.root / "out/console.crt").exists() and (self.root / "out/console.key").exists())
        self.assertEqual(stat.S_IMODE((self.root / "tls/ca.crt").stat().st_mode), 0o644)
        ca = next(a for a in self.run_.argvs if a[:2] == ["openssl", "req"] and "-x509" in a)
        self.assertEqual((ca[ca.index("-days") + 1], ca[ca.index("-subj") + 1]), ("3650", "/CN=Guildery local CA (box)"))

    def test_a_second_run_keeps_everything_and_renew_signs_again(self):
        self.tls().issue()
        n = len(self.run_.argvs)
        r = self.tls().issue()
        self.assertEqual((r.ca_created, r.issued), (False, False))
        self.assertEqual([a[1] for a in self.run_.argvs[n:] if a[0] == "openssl"], ["x509"])   # the end date only
        r = self.tls().issue(renew=True)
        self.assertEqual((r.ca_created, r.issued), (False, True))

    def test_the_names_add_stack_host_and_console_hosts_once(self):
        r = self.tls(stack_host="10.0.0.9", console_hosts="a.example, 192.168.1.20 b.example,a.example").issue()
        self.assertEqual(r.san, "DNS:box,DNS:box.local,DNS:localhost,IP:192.168.1.20,IP:10.0.0.9,IP:127.0.0.1,DNS:a.example,DNS:b.example")
        self.assertEqual(r.url, "http://10.0.0.9:8905/ca.crt")
        self.assertIn("DNS:mac.lan", self.tls(stack_host="mac.lan").issue().san)

    def test_without_iproute2_the_interface_route_names_is_asked(self):
        calls = []

        def run(argv):
            calls.append(argv[0])
            if argv[0] == "route":
                return 0, "   interface: en0\n", ""
            if argv[0] == "ipconfig":
                return 0, "172.16.0.4\n", ""
            return Fake(ip=None)(argv)
        self.run_ = run
        self.assertIn("IP:172.16.0.4", self.tls().issue().san)

    def test_a_failed_openssl_says_why_and_a_half_made_authority_is_refused(self):
        self.run_ = Fake(fail="req")
        with self.assertRaisesRegex(TlsError, "boom: bad"):
            self.tls().issue()
        self.run_ = Fake()
        (self.root / "tls").mkdir(exist_ok=True)
        (self.root / "tls/ca.key").write_text("k")
        with self.assertRaisesRegex(TlsError, "sans ca.crt"):
            self.tls().issue()


if __name__ == "__main__":
    unittest.main()
