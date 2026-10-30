"""J4: the console v2 as a service. The two units (guildery-gateway, guildery-console2) are
well formed and in the spirit of guildery-console.service; bin/console2 serves the production
build, loopback unless the Director opens it, and never builds at start. node and pnpm are
stand-ins that record their environment: nothing is started, nothing installed."""
import configparser
import os
import re
import subprocess
import unittest

from tests.support import ROOT, tmp_home

UNITS = ROOT / "ops/systemd"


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
                self.assertEqual(os.path.dirname(exe), os.path.dirname(unit("guildery-console.service")["Service"]["ExecStart"]))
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
        self.assertEqual(out.stdout.split(), ["0.0.0.0", "3150"])   # filtered per request: console2/MAPPING.md § 17


class Launcher(unittest.TestCase):
    def setUp(self):
        self.tmp = tmp_home(self)
        # a tree of its own: bin/console2 resolves its checkout from where it lives
        (self.tmp / "bin").mkdir()
        (self.tmp / "bin/console2").write_text((ROOT / "bin/console2").read_text())
        (self.tmp / "bin/console2").chmod(0o755)
        (self.tmp / "console2").mkdir()
        (self.tmp / "console2/package.json").write_text("{}\n")
        (self.tmp / "console2/pnpm-lock.yaml").write_text("lock\n")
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
        (self.tmp / "console2/.output/server").mkdir(parents=True)
        (self.tmp / "console2/.output/server/index.mjs").write_text("")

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
        self.assertIn(f"node {self.tmp}/console2/.output/server/index.mjs", log)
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
        self.assertIn(f"CONSOLE_OUTPUT_DIR={self.tmp}/console2/.output.new", log)
        self.assertNotIn("CONSOLE_CORE_URL", log)
        self.assertTrue((self.tmp / "console2/.output/server/index.mjs").exists(), "the served build is untouched")

    def test_an_unknown_command_is_a_usage_error(self):
        self.assertEqual(self.run_console2("dev").returncode, 2)


if __name__ == "__main__":
    unittest.main()
