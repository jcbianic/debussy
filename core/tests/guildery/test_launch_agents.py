"""LaunchAgents: the plists rendered into a temp folder and loaded through a fake launchctl: no real agent, ever."""
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository import _launchd_render as plist  # noqa: E402
from guildery.service.launch_agents import LaunchAgents  # noqa: E402


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.loaded, self.calls, self.bootstrap_failures = set(), [], 0

    def run_(self, argv):
        self.calls.append(argv)
        verb, target = argv[1], argv[-1]
        if verb == "bootstrap":
            if self.bootstrap_failures > 0:
                self.bootstrap_failures -= 1
                return 5, "Bootstrap failed: 5: Input/output error\n"
            self.loaded.add(Path(target).stem)
        elif verb == "bootout":
            self.loaded.discard(target.rsplit("/", 1)[1])
        elif verb == "print":
            return (0 if target.rsplit("/", 1)[1] in self.loaded else 113), ""
        return 0, ""

    def agents(self, instance="", path="/usr/bin:/opt/a&b"):
        self.sleeps = []
        return LaunchAgents(templates=ROOT / "core/ops/launchd", agents=self.root / "agents", logs=self.root / "home/runtime/logs",
                            home=str(self.root / "home"), path=path, run=self.run_, instance=instance, uid=501,
                            sleep=self.sleeps.append)

    def plist(self, name):
        return plistlib.loads((self.root / "agents" / f"app.guildery.{name}.plist").read_bytes())


class Install(Case):
    def test_default_is_tick_gateway_and_console2_rendered_and_loaded(self):
        lines = self.agents().install()
        self.assertEqual([l.text for l in lines], [f"{s}: loaded (app.guildery.{s})" for s in ("tick", "gateway", "console2")])
        tick = self.plist("tick")
        self.assertEqual(tick["ProgramArguments"], [f"{self.root}/home/bin/tick"])
        self.assertEqual(tick["EnvironmentVariables"]["PATH"], "/usr/bin:/opt/a&b")   # XML-escaped in the file, plain once read
        self.assertEqual(tick["StandardOutPath"], f"{self.root}/home/runtime/logs/launchd.tick.log")
        self.assertTrue((self.root / "home/runtime/logs").is_dir())
        self.assertIn(["launchctl", "bootstrap", "gui/501", str(self.root / "agents/app.guildery.tick.plist")], self.calls)

    def test_reinstalling_unloads_the_old_agent_first_and_retries_the_bootstrap(self):
        self.agents().install(["tick"])
        self.calls.clear()
        self.bootstrap_failures = 3
        a = self.agents()
        [line] = a.install(["tick"])
        self.assertTrue(line.ok)
        self.assertEqual([c[1] for c in self.calls if c[0] == "launchctl"], ["bootout"] + ["bootstrap"] * 4)
        self.assertEqual(self.sleeps, [0.5] * 3)

    def test_a_bootstrap_that_never_succeeds_is_a_failure_with_launchctls_words(self):
        self.bootstrap_failures = 99
        a = self.agents()
        [line] = a.install(["tick"])
        self.assertFalse(line.ok)
        self.assertIn("tick: launchctl bootstrap failed (", line.text)
        self.assertIn("Input/output error", line.text)
        self.assertEqual(len(self.sleeps), 10)

    def test_the_instance_is_written_to_every_agent_when_given_and_never_otherwise(self):
        every = list(plist.SERVICES)
        self.agents(instance="mauricio").install(every)
        for name in every:
            self.assertEqual(self.plist(name)["EnvironmentVariables"]["GUILDERY_INSTANCE"], "mauricio", name)
        self.agents().install(every)
        for name in every:
            text = (self.root / f"agents/app.guildery.{name}.plist").read_text()
            self.assertNotIn("GUILDERY_INSTANCE", text)
            self.assertNotIn("__", text)


class UninstallAndStatus(Case):
    def test_uninstall_unloads_and_removes_and_status_follows(self):
        a = self.agents()
        a.install(["tick", "gateway"])
        self.assertEqual([l.ok for l in a.status(["tick", "gateway"])], [True, True])
        [line] = a.uninstall(["tick"])
        self.assertEqual(line.text, "tick: removed (app.guildery.tick)")
        self.assertFalse((self.root / "agents/app.guildery.tick.plist").exists())
        self.assertEqual([(l.text, l.ok) for l in a.status(["tick", "gateway"])],
                         [("tick: not loaded (app.guildery.tick)", False), ("gateway: loaded (app.guildery.gateway)", True)])

    def test_only_the_engines_services_are_known(self):
        self.assertTrue(all(LaunchAgents.known(s) for s in plist.SERVICES))
        self.assertFalse(LaunchAgents.known("compact"))
        self.assertFalse(LaunchAgents.known("console"))   # the v1 is unplugged: no agent


if __name__ == "__main__":
    unittest.main()
