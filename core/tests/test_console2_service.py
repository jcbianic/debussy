"""J4: the console v2 as a service. The two units (guildery-gateway, guildery-console2) are
well formed and in the spirit of guildery-tick.service; bin/console2 serves the production
build, loopback unless the Director opens it, and never builds at start. node and pnpm are
stand-ins that record their environment: nothing is started, nothing installed."""
import configparser
import fcntl
import json
import os
import re
import shutil
import subprocess
import unittest

from tests.support import ROOT, tmp_home

UNITS = ROOT / "core/ops/systemd"


def unit(name):
    cp = configparser.ConfigParser(strict=False, interpolation=None)
    cp.optionxform = str
    cp.read_string((UNITS / name).read_text())
    return cp


class Units(unittest.TestCase):
    def test_both_units_are_always_on_and_restart_slowly_enough_for_bin_land_to_see_a_crash(self):
        for name in ("guildery-gateway.service", "guildery-console2.service"):
            with self.subTest(name):
                u = unit(name)
                self.assertEqual(u["Service"]["Restart"], "always")
                # LAND_SETTLE_S is 3 s: a crash at start is still « activating (auto-restart) » then
                self.assertGreater(int(u["Service"]["RestartSec"]), 3)
                self.assertEqual(u["Install"]["WantedBy"], "default.target")
                exe = u["Service"]["ExecStart"]
                self.assertNotIn(" ", exe, "no argument: bin/ holds the options")
                self.assertTrue((ROOT / "bin" / os.path.basename(exe)).is_file())
                self.assertEqual(os.path.dirname(exe), os.path.dirname(unit("guildery-tick.service")["Service"]["ExecStart"]))
                self.assertNotIn("Type", u["Service"], "a simple service: bin/land judges is-active")
                for bad in ("ExecStartPre", "TimeoutStartSec"):
                    self.assertNotIn(bad, u["Service"], "no slow start: a long « activating » reverts the landing")

    def test_the_console2_follows_the_gateway(self):
        u = unit("guildery-console2.service")
        self.assertEqual(u["Unit"]["After"], "guildery-gateway.service")
        self.assertEqual(u["Unit"]["Wants"], "guildery-gateway.service")
        self.assertEqual(u["Service"]["ExecStart"].rsplit("/", 1)[1], "console2")

    def test_no_unit_names_a_port_or_an_address_the_conf_owns(self):
        for name in ("guildery-gateway.service", "guildery-console2.service"):
            text = (UNITS / name).read_text()
            self.assertNotRegex(text, r"0\.0\.0\.0|CONSOLE2_BIND=|NITRO_HOST")

    def test_the_conf_listens_on_the_network_by_default_the_access_being_filtered(self):
        out = subprocess.run(["bash", "-c", f'. "{ROOT}/guildery.conf"; echo "$CONSOLE2_BIND $CONSOLE2_PORT"'],
                             capture_output=True, text=True, env={k: v for k, v in os.environ.items()
                                                                  if k not in ("CONSOLE2_BIND", "CONSOLE2_PORT")})
        self.assertEqual(out.stdout.split(), ["0.0.0.0", "3150"])   # filtered per request: core/console2/MAPPING.md § 17


class Launcher(unittest.TestCase):
    def setUp(self):
        self.tmp = tmp_home(self)
        # a tree of its own: bin/console2 resolves its checkout from where it lives
        (self.tmp / "bin").mkdir()
        (self.tmp / "bin/console2").write_text((ROOT / "bin/console2").read_text())
        (self.tmp / "bin/console2").chmod(0o755)
        (self.tmp / "core/console2").mkdir(parents=True)
        (self.tmp / "core/console2/package.json").write_text("{}\n")
        (self.tmp / "core/console2/pnpm-lock.yaml").write_text("lock\n")
        subprocess.run(["git", "init", "-q", str(self.tmp)], check=True)   # the build copies what git sees
        shim = self.tmp / "shim"
        shim.mkdir()
        for name in ("node", "pnpm"):
            (shim / name).write_text(f'#!/bin/sh\n{{ echo "{name} $*"; env | grep -E "^(NITRO_|NUXT_|CONSOLE_)"; true; }} >> "{self.tmp}/{name}.log"\n')
            (shim / name).chmod(0o755)
        self.env = {k: v for k, v in os.environ.items()
                    if not re.match(r"(CONSOLE|NITRO|NUXT|GATEWAY|GUILDERY)", k)}
        self.env["PATH"] = f"{shim}:{os.environ['PATH']}"

    def run_console2(self, *args, **env):
        return subprocess.run([str(self.tmp / "bin/console2"), *args], capture_output=True, text=True,
                              env=dict(self.env, **env), stdin=subprocess.DEVNULL, timeout=30)

    def build_present(self):
        (self.tmp / "core/console2/.output/server").mkdir(parents=True)
        (self.tmp / "core/console2/.output/server/index.mjs").write_text("")

    def test_without_a_build_it_refuses_at_once_and_builds_nothing(self):
        r = self.run_console2()
        self.assertEqual(r.returncode, 1)
        self.assertIn("pas de build", r.stderr)
        self.assertFalse((self.tmp / "pnpm.log").exists())
        self.assertFalse((self.tmp / "node.log").exists())

    def test_it_serves_the_build_on_loopback_towards_the_gateway(self):
        self.build_present()
        r = self.run_console2()
        self.assertEqual(r.returncode, 0, r.stderr)
        log = (self.tmp / "node.log").read_text()
        self.assertIn(f"node {self.tmp}/core/console2/.output/server/index.mjs", log)
        for want in ("NITRO_HOST=127.0.0.1", "NITRO_PORT=3150", "NUXT_CORE_URL=http://127.0.0.1:8910"):
            self.assertIn(want, log)
        self.assertEqual(r.stderr, "")
        self.assertFalse((self.tmp / "pnpm.log").exists(), "serving never builds")

    def test_opening_it_to_the_lan_is_explicit_and_said(self):
        self.build_present()
        r = self.run_console2(CONSOLE2_BIND="0.0.0.0", CONSOLE2_PORT="3999", GATEWAY_PORT="8911")
        self.assertEqual(r.returncode, 0, r.stderr)
        log = (self.tmp / "node.log").read_text()
        for want in ("NITRO_HOST=0.0.0.0", "NITRO_PORT=3999", "NUXT_CORE_URL=http://127.0.0.1:8911"):
            self.assertIn(want, log)
        self.assertIn("accès filtré par IP/appareil", r.stderr)
        self.assertNotIn("SANS login", r.stderr)

    def test_build_goes_beside_the_served_output_and_the_dev_workdir(self):
        self.build_present()
        r = self.run_console2("build")
        self.assertEqual(r.returncode, 1)   # the stand-in builds nothing: no .output.new, said so
        self.assertIn(".output.new/server/index.mjs", r.stderr)
        log = (self.tmp / "pnpm.log").read_text()
        self.assertIn("pnpm install --frozen-lockfile", log)
        self.assertIn("pnpm build", log)
        self.assertNotIn("CONSOLE_BUILD_DIR", log)   # a copy of its own, not the dev's .nuxt
        self.assertIn(f"CONSOLE_OUTPUT_DIR={self.tmp}/core/console2/.output.new", log)
        self.assertNotIn("CONSOLE_CORE_URL", log)
        self.assertTrue((self.tmp / "core/console2/.output/server/index.mjs").exists(), "the served build is untouched")

    def test_an_unknown_command_is_a_usage_error(self):
        self.assertEqual(self.run_console2("dev").returncode, 2)

class Rebuild(unittest.TestCase):
    """bin/console2 rebuild: build, swap like bin/land's put_build, say it in runtime/console2-build.json."""

    run_console2 = Launcher.run_console2   # the same stand-in tree, not its tests
    build_present = Launcher.build_present

    def setUp(self):
        Launcher.setUp(self)
        env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        subprocess.run(["git", "-C", str(self.tmp), "commit", "-q", "--allow-empty", "-m", "c"],
                       check=True, env=dict(os.environ, **env))
        self.sha = subprocess.run(["git", "-C", str(self.tmp), "rev-parse", "--short", "HEAD"],
                                  capture_output=True, text=True, check=True).stdout.strip()

    def good_pnpm(self):
        (self.tmp / "shim/pnpm").write_text(
            '#!/bin/sh\ncase "$1" in build) mkdir -p "$CONSOLE_OUTPUT_DIR/server" && echo new > "$CONSOLE_OUTPUT_DIR/server/index.mjs";; esac\n')

    def state(self):
        return json.loads((self.tmp / "runtime/console2-build.json").read_text())

    def served(self):
        return (self.tmp / "core/console2/.output/server/index.mjs").read_bytes()

    @unittest.skipUnless(shutil.which("flock"), "flock(1) missing")
    def test_a_good_build_replaces_the_output_and_keeps_the_old_one_beside(self):
        self.build_present()
        self.good_pnpm()
        r = self.run_console2("rebuild")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.served(), b"new\n")
        self.assertTrue((self.tmp / "core/console2/.output.old/server/index.mjs").exists())
        self.assertFalse((self.tmp / "core/console2/.output.new").exists())
        st = self.state()
        self.assertEqual((st["state"], st["sha"]), ("ok", self.sha))
        self.assertTrue(st["at"])

    @unittest.skipUnless(shutil.which("flock"), "flock(1) missing")
    def test_a_build_that_produces_nothing_leaves_the_output_untouched_and_says_why_briefly(self):
        self.build_present()
        (self.tmp / "core/console2/.output/server/index.mjs").write_bytes(b"old\x00bytes")
        r = self.run_console2("rebuild")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.served(), b"old\x00bytes")
        self.assertFalse((self.tmp / "core/console2/.output.old").exists())
        self.assertFalse((self.tmp / "core/console2/.output.new").exists())
        st = self.state()
        self.assertEqual((st["state"], st["sha"]), ("failed", self.sha))
        self.assertTrue(0 < len(st["error"]) < 120)
        self.assertNotIn("pnpm install", st["error"])   # never the raw output of pnpm

    @unittest.skipUnless(shutil.which("flock"), "flock(1) missing")
    def test_a_held_lock_refuses_at_once_and_builds_nothing(self):
        self.build_present()
        (self.tmp / "runtime").mkdir(exist_ok=True)
        with open(self.tmp / "runtime/console2-build.lock", "w") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            r = self.run_console2("rebuild")
        self.assertEqual(r.returncode, 75)
        self.assertFalse((self.tmp / "pnpm.log").exists())
        self.assertTrue((self.tmp / "core/console2/.output/server/index.mjs").exists())
        self.assertFalse((self.tmp / "core/console2/.output.old").exists())

    @unittest.skipUnless(shutil.which("flock"), "flock(1) missing")
    def test_without_pnpm_it_fails_with_the_output_intact(self):
        self.build_present()
        tools = self.tmp / "tools"
        tools.mkdir()
        for name in ("env", "bash", "git", "tar", "mktemp", "flock", "date", "mkdir", "mv", "rm", "dirname",
                     "readlink", "cat", "grep", "tr", "sed"):
            if shutil.which(name):
                (tools / name).symlink_to(shutil.which(name))
        r = self.run_console2("rebuild", PATH=str(tools))
        self.assertEqual(r.returncode, 1)
        self.assertTrue((self.tmp / "core/console2/.output/server/index.mjs").exists())
        self.assertFalse((self.tmp / "core/console2/.output.old").exists())
        self.assertEqual(self.state()["state"], "failed")


class Https(unittest.TestCase):
    """H1: HTTPS is a switch (CONSOLE2_TLS, off as delivered); the PEM goes to node's environment, never to stderr."""
    setUp = Launcher.setUp
    run_console2 = Launcher.run_console2
    build_present = Launcher.build_present
    CERT = "-----BEGIN CERTIFICATE-----\nFAKECERT\n-----END CERTIFICATE-----"
    KEY = "-----BEGIN PRIVATE KEY-----\nFAKEKEY\n-----END PRIVATE KEY-----"

    def pem(self, cert=True, key=True):
        (self.tmp / "tls").mkdir(exist_ok=True)
        if cert:
            (self.tmp / "tls/c.crt").write_text(self.CERT + "\n")
        if key:
            (self.tmp / "tls/c.key").write_text(self.KEY + "\n")
        (self.tmp / "core/console2/.output/server").mkdir(parents=True, exist_ok=True)
        (self.tmp / "core/console2/.output/server/index.mjs").write_text("")
        return dict(CONSOLE_TLS_CERT=str(self.tmp / "tls/c.crt"), CONSOLE_TLS_KEY=str(self.tmp / "tls/c.key"))

    def node_env(self):
        return (self.tmp / "node.log").read_text()

    def test_off_is_the_default_even_with_pem_files_and_inherited_values_are_dropped(self):
        env = self.pem()
        r = self.run_console2(NITRO_SSL_CERT="x", NITRO_SSL_KEY="y", **env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("NITRO_SSL", self.node_env())
        self.assertEqual(r.stderr, "")

    def test_the_conf_ships_it_off(self):
        out = subprocess.run(["bash", "-c", f'. "{ROOT}/guildery.conf"; echo "$CONSOLE2_TLS"'], capture_output=True, text=True,
                             env={k: v for k, v in os.environ.items() if k != "CONSOLE2_TLS"})
        self.assertEqual(out.stdout.strip(), "off")

    def test_on_gives_node_both_variables_and_never_shows_them(self):
        r = self.run_console2(CONSOLE2_TLS="on", **self.pem())
        self.assertEqual(r.returncode, 0, r.stderr)
        log = self.node_env()
        self.assertIn("NITRO_SSL_CERT=-----BEGIN CERTIFICATE-----", log)
        self.assertIn("NITRO_SSL_KEY=-----BEGIN PRIVATE KEY-----", log)
        self.assertIn("https", r.stderr)
        self.assertNotIn("FAKE", r.stderr)

    def test_on_with_a_missing_or_unreadable_pem_refuses_and_never_serves_in_clear(self):
        for kw in (dict(key=False), dict(cert=False)):
            with self.subTest(kw):
                for f in (self.tmp / "tls/c.crt", self.tmp / "tls/c.key"):
                    f.unlink(missing_ok=True)
                env = self.pem(**kw)
                r = self.run_console2(CONSOLE2_TLS="on", **env)
                self.assertEqual(r.returncode, 1)
                self.assertFalse((self.tmp / "node.log").exists())
                self.assertNotIn("FAKE", r.stderr)
        env = self.pem()
        (self.tmp / "tls/c.key").write_text("not a pem\n")
        self.assertEqual(self.run_console2(CONSOLE2_TLS="on", **env).returncode, 1)
        (self.tmp / "tls/c.key").write_text("")
        self.assertEqual(self.run_console2(CONSOLE2_TLS="on", **env).returncode, 1)
        self.assertFalse((self.tmp / "node.log").exists())

    def test_auto_with_a_single_file_sets_neither_and_warns(self):
        r = self.run_console2(CONSOLE2_TLS="auto", NITRO_SSL_CERT="inherited", **self.pem(key=False))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("NITRO_SSL", self.node_env())
        self.assertIn("http", r.stderr)

    def test_auto_with_both_files_serves_https(self):
        r = self.run_console2(CONSOLE2_TLS="auto", **self.pem())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("NITRO_SSL_CERT=", self.node_env())
        self.assertIn("NITRO_SSL_KEY=", self.node_env())

    def test_an_unknown_mode_refuses(self):
        self.build_present()
        self.assertEqual(self.run_console2(CONSOLE2_TLS="yes").returncode, 1)
        self.assertFalse((self.tmp / "node.log").exists())


@unittest.skipUnless(shutil.which("openssl"), "openssl absent")
class TlsNames(unittest.TestCase):
    def test_the_certificate_names_loopback_and_console_hosts(self):
        tmp = tmp_home(self)
        (tmp / "bin").mkdir()
        (tmp / "bin/lib").mkdir()
        for name in ("tls", "lib/pyrun", "lib/python312"):   # the launcher, and what it runs through
            (tmp / "bin" / name).write_text((ROOT / "bin" / name).read_text())
            (tmp / "bin" / name).chmod(0o755)
        (tmp / "guildery.conf").write_text(
            f'GUILDERY_HOME="{tmp}"\nSTACK_HOST=""\nCONSOLE_PORT=8905\n'
            f'CONSOLE_TLS_CERT="{tmp}/runtime/tls/console.crt"\nCONSOLE_TLS_KEY="{tmp}/runtime/tls/console.key"\n')
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CONSOLE", "GUILDERY"))}
        env["CONSOLE_HOSTS"] = "vpn.example, 10.9.0.2"
        env["PYTHONPATH"] = str(ROOT / "core/src")
        r = subprocess.run([str(tmp / "bin/tls")], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = subprocess.run(["openssl", "x509", "-noout", "-text", "-in", f"{tmp}/runtime/tls/console.crt"],
                              capture_output=True, text=True).stdout
        for want in ("IP Address:127.0.0.1", "DNS:vpn.example", "IP Address:10.9.0.2", "DNS:localhost"):
            self.assertIn(want, text)
        self.assertIn("guildery-console2", r.stdout)


if __name__ == "__main__":
    unittest.main()
