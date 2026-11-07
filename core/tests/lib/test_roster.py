"""bin/lib/roster.py and guildery.conf's ROSTER (guildery#29): an instance's own
departments/ (under INSTANCE_DIR) win over the engine's, the catalogue of models;
without them every reader gets the engine's, as before."""
import os
import shutil
import subprocess
import unittest
from unittest import mock

from tests.support import ROOT, tmp_home
from roster import charter_path, roster_path


class Roster(unittest.TestCase):
    def setUp(self):
        self.chosen = ""
        self.home = h = tmp_home(self)
        (h / "departments/roster.json").write_text('{"departments": [{"id": "governor"}]}\n')
        (h / "departments/ops").mkdir()
        (h / "departments/ops/charter.md").write_text("# engine\n")
        shutil.copy(ROOT / "guildery.conf", h / "guildery.conf")

    def shell_roster(self) -> str:
        """ROSTER as the shell scripts get it, guildery.conf sourced in this home."""
        env = {k: v for k, v in os.environ.items() if k not in ("GUILDERY_HOME", "GUILDERY_INSTANCE_CONF", "GUILDERY_INSTANCE", "INSTANCE_DIR")}
        env.update(GUILDERY_INSTANCE=self.chosen, SECRETS_FILE=str(self.home / "no-secrets.env"), GUILDERY_CACHE=str(self.home / "cache"))
        return subprocess.run(["bash", "-c", f'. "{self.home}/guildery.conf"; printf %s "$ROSTER"'],
                              capture_output=True, text=True, check=True, env=env).stdout

    def instance(self, conf=True):
        inst = self.home / "instance/demo"
        (inst / "departments/ops").mkdir(parents=True)
        if conf:
            (inst / "instance.conf").write_text('INSTANCE_NAME="Demo"\n')
            self.chosen = "demo"   # GUILDERY_INSTANCE=demo: guildery.conf resolves it and exports INSTANCE_DIR
            p = mock.patch.dict(os.environ, {"INSTANCE_DIR": str(inst)})
            p.start()
            self.addCleanup(p.stop)
        return inst

    def test_without_an_instance_definition_the_engine_s(self):
        engine = self.home / "departments/roster.json"
        self.assertEqual((roster_path(self.home), self.shell_roster()), (engine, str(engine)))
        self.instance()   # an instance, but no roster of its own: still the engine's
        self.assertEqual((roster_path(self.home), self.shell_roster()), (engine, str(engine)))

    def test_the_instance_s_roster_wins(self):
        mine = self.instance() / "departments/roster.json"
        mine.write_text('{"departments": [{"id": "governor"}, {"id": "craft"}]}\n')
        self.assertEqual((roster_path(self.home), self.shell_roster()), (mine, str(mine)))

    def test_a_folder_without_instance_conf_is_not_the_instance_s(self):
        (self.instance(conf=False) / "departments/roster.json").write_text('{"departments": []}\n')
        engine = self.home / "departments/roster.json"
        self.assertEqual((roster_path(self.home), self.shell_roster()), (engine, str(engine)))

    def test_the_instance_s_charter_wins_else_the_model(self):
        inst = self.instance()
        self.assertEqual(charter_path(self.home, "ops").read_text(), "# engine\n")
        (inst / "departments/ops/charter.md").write_text("# instance\n")
        self.assertEqual(charter_path(self.home, "ops").read_text(), "# instance\n")
        self.assertEqual(charter_path(self.home, "qa"), self.home / "departments/qa/charter.md")   # none anywhere


if __name__ == "__main__":
    unittest.main()
