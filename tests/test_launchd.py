"""bin/launchd: the tick and the console as launchd agents on macOS, hermetic
(uname, launchctl and lsof stubbed first in PATH, the agents in a temp dir)."""
import os
import plistlib
import subprocess
import tempfile
import unittest
from pathlib import Path

from .support import ROOT

SCRIPT = ROOT / "bin/launchd"


class LaunchdTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(subprocess.run, ["rm", "-rf", str(self.tmp)])
        self.home, self.agents, stubs = self.tmp / "home", self.tmp / "agents", self.tmp / "stubs"
        self.calls = self.tmp / "calls.log"
        stubs.mkdir()
        self.home.mkdir()
        self.loaded = self.tmp / "loaded"
        self.loaded.mkdir()
        stub = {
            "uname": 'echo "${UNAME:-Darwin}"',
            "lsof": '[ -n "${PORT_HELD:-}" ]',
            # bootstrap marks the label loaded, bootout unmarks it, print says whether it is.
            "launchctl": f'echo "$*" >> "{self.calls}"\n'
                         f'case $1 in\n'
                         f'  bootstrap) l=$(basename "$3" .plist); touch "{self.loaded}/$l" ;;\n'
                         f'  bootout) rm -f "{self.loaded}/${{2##*/}}" ;;\n'
                         f'  print) [ -e "{self.loaded}/${{2##*/}}" ] ;;\n'
                         f'esac',
        }
        for name, body in stub.items():
            (stubs / name).write_text(f"#!/usr/bin/env bash\n{body}\n")
            (stubs / name).chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if k not in ("GUILDERY_LAUNCHD_OFF", "GUILDERY_INSTANCE_CONF")}
        self.env.update(PATH=f"{stubs}:{os.environ['PATH']}", GUILDERY_HOME=str(self.home),
                        LAUNCH_AGENTS_DIR=str(self.agents), GUILDERY_CACHE=str(self.tmp / "absent/cache"))

    def with_instance(self, name="mauricio"):
        (self.home / "instances" / name).mkdir(parents=True)
        (self.home / "instances" / name / "instance.conf").write_text("")

    def run_(self, *args, **env):
        return subprocess.run([str(SCRIPT), *args], capture_output=True, text=True, env={**self.env, **env}, timeout=60)

    def test_install_writes_and_loads_both_agents(self):
        r = self.run_("install")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        tick = plistlib.loads((self.agents / "app.guildery.tick.plist").read_bytes())
        console = plistlib.loads((self.agents / "app.guildery.console.plist").read_bytes())
        self.assertEqual(tick["Label"], "app.guildery.tick")
        self.assertEqual(tick["ProgramArguments"], [str(self.home / "bin/tick")])
        self.assertEqual(tick["StartInterval"], 60)
        self.assertEqual(tick["EnvironmentVariables"]["PATH"], self.env["PATH"])
        self.assertEqual(tick["StandardOutPath"], str(self.home / "runtime/logs/launchd.tick.log"))
        self.assertTrue(console["KeepAlive"])
        self.assertEqual(console["ProgramArguments"], [str(self.home / "bin/console")])
        self.assertIn("bootstrap gui/", self.calls.read_text())
        self.assertEqual(self.run_("status").returncode, 0)

    def test_console_skipped_when_a_hand_started_one_holds_the_port(self):
        r = self.run_("install", PORT_HELD="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("console: skipped", r.stdout)
        self.assertTrue((self.agents / "app.guildery.tick.plist").exists())
        self.assertFalse((self.agents / "app.guildery.console.plist").exists())
        self.assertEqual(self.run_("status", "console").returncode, 1)

    def test_uninstall_unloads_and_removes(self):
        self.run_("install", "tick")
        r = self.run_("uninstall", "tick")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.agents / "app.guildery.tick.plist").exists())
        self.assertEqual(self.run_("status", "tick").returncode, 1)

    def test_nothing_off_macos_or_when_off(self):
        for env in ({"UNAME": "Linux"}, {"GUILDERY_LAUNCHD_OFF": "1"}):
            r = self.run_("install", **env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("nothing done", r.stdout)
            self.assertFalse(self.agents.exists())

    def test_usage(self):
        self.assertEqual(self.run_("start").returncode, 2)
        self.assertEqual(self.run_("install", "compact").returncode, 2)

    def test_home_and_path_with_xml_and_sed_characters(self):
        r = self.run_("install", "tick", PATH=f"{self.env['PATH']}:/opt/a&b|c")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        tick = plistlib.loads((self.agents / "app.guildery.tick.plist").read_bytes())
        self.assertTrue(tick["EnvironmentVariables"]["PATH"].endswith(":/opt/a&b|c"))

    def test_v2_agents_rendered_with_their_launchers(self):
        r = self.run_("install", "tick", "gateway", "console2")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for name in ("gateway", "console2"):
            p = plistlib.loads((self.agents / f"app.guildery.{name}.plist").read_bytes())
            self.assertEqual(p["Label"], f"app.guildery.{name}")
            self.assertEqual(p["ProgramArguments"], [str(self.home / f"bin/{name}")])
            self.assertTrue(p["KeepAlive"])
            self.assertEqual(p["EnvironmentVariables"]["PATH"], self.env["PATH"])
            self.assertEqual(p["StandardOutPath"], str(self.home / f"runtime/logs/launchd.{name}.log"))
            self.assertNotIn("build", " ".join(p["ProgramArguments"]))  # never built at start
        self.assertEqual(self.run_("status", "tick", "gateway", "console2").returncode, 0)
        self.assertEqual(self.run_("uninstall", "gateway", "console2").returncode, 0)
        self.assertFalse((self.agents / "app.guildery.gateway.plist").exists())

    def test_plists_lint_when_plutil_exists(self):
        import shutil
        plutil = shutil.which("plutil", path=os.environ["PATH"])
        if not plutil:
            self.skipTest("no plutil")
        self.with_instance()
        self.run_("install", "tick", "console", "responder", "sync", "gateway", "console2", GUILDERY_INSTANCE="mauricio")
        for f in self.agents.glob("*.plist"):
            r = subprocess.run([plutil, "-lint", str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_instance_passed_to_every_agent_when_set(self):
        self.with_instance()
        every = ("tick", "gateway", "console2", "console", "responder", "sync")
        self.assertEqual(self.run_("install", *every, GUILDERY_INSTANCE="mauricio").returncode, 0)
        for name in every:
            env = plistlib.loads((self.agents / f"app.guildery.{name}.plist").read_bytes())["EnvironmentVariables"]
            self.assertEqual(env["GUILDERY_INSTANCE"], "mauricio", name)
            self.assertEqual(env["PATH"], self.env["PATH"])

    def test_no_instance_in_the_agents_when_unset(self):
        env = {k: v for k, v in self.env.items() if k != "GUILDERY_INSTANCE"}
        self.env = env
        self.assertEqual(self.run_("install", "tick", "gateway", "console2", "console", "responder", "sync").returncode, 0)
        for f in self.agents.glob("*.plist"):
            self.assertNotIn("GUILDERY_INSTANCE", f.read_text())
            self.assertNotIn("__INSTANCE_ENV__", f.read_text())

    def test_default_services_stay_tick_and_console(self):
        self.assertEqual(self.run_("install").returncode, 0)
        self.assertEqual(sorted(p.name for p in self.agents.glob("*.plist")),
                         ["app.guildery.console.plist", "app.guildery.tick.plist"])


if __name__ == "__main__":
    unittest.main()
