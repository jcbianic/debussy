"""guildery.conf's module_on (proposal 2026-10-05-d12): which tick modules
MODULES_OFF switches off, read at the call."""
import os
import subprocess
import unittest

from tests.support import ROOT, tmp_home


class ModuleOn(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)

    def module_on(self, name: str, modules_off: str, after: str = "") -> int:
        """module_on <name>'s exit code, guildery.conf sourced with MODULES_OFF in
        the environment and `after` run between the source and the call."""
        env = {k: v for k, v in os.environ.items() if k != "MODULES_OFF"}
        env.update(GUILDERY_HOME=str(self.home), MODULES_OFF=modules_off,
                   GUILDERY_CACHE=str(self.home / "absent/cache"),   # parent missing: nothing created
                   SECRETS_FILE=str(self.home / "absent.env"))
        script = f'. "{ROOT}/guildery.conf" >/dev/null 2>&1; {after}\nmodule_on "$1"'
        return subprocess.run(["bash", "-c", script, "-", name], env=env).returncode

    def test_empty_list_switches_nothing_off(self):
        for name in ("verify", "release-watch", "stacks", "publish"):
            self.assertEqual(self.module_on(name, ""), 0, name)

    def test_listed_names_are_off(self):
        self.assertEqual(self.module_on("verify", "verify stacks"), 1)
        self.assertEqual(self.module_on("stacks", "verify stacks"), 1)
        self.assertEqual(self.module_on("release-watch", "verify stacks"), 0)

    def test_only_whole_names_match(self):
        self.assertEqual(self.module_on("stack", "verify stacks"), 0)
        self.assertEqual(self.module_on("release", "release-watch"), 0)
        self.assertEqual(self.module_on("watch", "release-watch"), 0)

    def test_unknown_name_switches_nothing_off(self):
        for name in ("verify", "release-watch", "stacks", "publish"):
            self.assertEqual(self.module_on(name, "nope verify-x"), 0, name)

    def test_tabs_and_newlines_separate_names(self):
        self.assertEqual(self.module_on("stacks", "verify\tstacks\npublish"), 1)
        self.assertEqual(self.module_on("publish", "verify\tstacks\npublish"), 1)

    def test_list_read_at_the_call(self):
        # An instance.conf assigning MODULES_OFF after guildery.conf counts.
        self.assertEqual(self.module_on("publish", "", after='MODULES_OFF="publish"'), 1)
        self.assertEqual(self.module_on("verify", "verify", after='MODULES_OFF=""'), 0)


if __name__ == "__main__":
    unittest.main()
