"""bin/tls end to end: the launcher, pyrun's `module:` form and the certificate it signs (names loopback, CONSOLE_HOSTS).
Moved from test_console2_service: the certificate is the VPN extension's."""
import os
import shutil
import subprocess
import unittest

from tests.support import ROOT, tmp_home


@unittest.skipUnless(shutil.which("openssl"), "openssl absent")
class TlsNames(unittest.TestCase):
    def test_the_certificate_names_loopback_and_console_hosts(self):
        tmp = tmp_home(self)
        (tmp / "bin").mkdir()
        (tmp / "bin/lib").mkdir()
        for name, src in (("tls", ROOT / "extensions/vpn/tls"), ("lib/pyrun", ROOT / "bin/lib/pyrun"),
                          ("lib/python312", ROOT / "bin/lib/python312")):   # the launcher, and what it runs through
            (tmp / "bin" / name).write_text(src.read_text())
            (tmp / "bin" / name).chmod(0o755)
        (tmp / "guildery.conf").write_text(
            f'GUILDERY_HOME="{tmp}"\nSTACK_HOST=""\nCONSOLE_PORT=8905\n'
            f'CONSOLE_TLS_CERT="{tmp}/runtime/tls/console.crt"\nCONSOLE_TLS_KEY="{tmp}/runtime/tls/console.key"\n')
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CONSOLE", "GUILDERY"))}
        env["CONSOLE_HOSTS"] = "vpn.example, 10.9.0.2"
        env["PYTHONPATH"] = f'{ROOT / "core/src"}:{ROOT / "extensions/vpn/src"}'
        r = subprocess.run([str(tmp / "bin/tls")], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = subprocess.run(["openssl", "x509", "-noout", "-text", "-in", f"{tmp}/runtime/tls/console.crt"],
                              capture_output=True, text=True).stdout
        for want in ("IP Address:127.0.0.1", "DNS:vpn.example", "IP Address:10.9.0.2", "DNS:localhost"):
            self.assertIn(want, text)
        self.assertIn("guildery-console2", r.stdout)


if __name__ == "__main__":
    unittest.main()
