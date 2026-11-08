"""bin/converse gives every agent its charter at the first turn of a
conversation, the governor included (departments/governor/charter.md, AIR
2026-10-08): the instance's when it has one, else the engine's model. Only a
department also gets its roster row; the governor's prompt stays governor.md."""
import json
import os
import shutil
import subprocess
import unittest

from tests.support import ROOT, tmp_home


class ConverseCharter(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        (h / "bin").mkdir()
        shutil.copy(ROOT / "bin/converse", h / "bin/converse")
        (h / "bin/lib").mkdir()
        for lib in ("pyrun", "python312"):   # bin/converse is a launcher: the package runs from src/
            shutil.copy(ROOT / "bin/lib" / lib, h / "bin/lib" / lib)
        shutil.copy(ROOT / "core/.python-version", h / ".python-version")
        (h / "src").symlink_to(ROOT / "core/src")
        shutil.copy(ROOT / "guildery.conf", h / "guildery.conf")
        for stub in ("guildery", "conversation"):   # no session started, no history to read
            (h / "bin" / stub).write_text("#!/usr/bin/env bash\nexit 0\n")
            (h / "bin" / stub).chmod(0o755)
        (h / "departments/roster.json").write_text(json.dumps({"departments": [
            {"id": "governor", "name": "Maestro"}, {"id": "qa", "name": "QA"}]}))
        for dept in ("governor", "qa"):
            (h / "departments" / dept).mkdir()
            (h / "departments" / dept / "charter.md").write_text(f"# Charte — {dept} (engine)\n")
        (h / "core/prompts").mkdir(parents=True, exist_ok=True)
        for p in ("governor", "department", "conversation"):
            (h / "core/prompts" / f"{p}.md").write_text(f"PROMPT {p}\n")
        (h / "memory/journal").mkdir(parents=True)
        (h / "memory/journal/2026-10-08.md").write_text("# journal\n")
        self.env = {k: v for k, v in os.environ.items() if k not in ("GUILDERY_HOME", "GUILDERY_INSTANCE_CONF")} | {
            "SECRETS_FILE": str(h / "absent.env"), "GUILDERY_CACHE": str(h / "absent/cache")}

    def first_turn(self, agent: str) -> str:
        box = self.home / "bridge/inbox" / f"to-{agent}"
        box.mkdir(parents=True, exist_ok=True)
        (box / "20261008T170000-director.md").write_text(f"---\nfrom: director\nthread: dept-{agent}\n---\nbonjour\n")
        r = subprocess.run([str(self.home / "bin/converse"), agent, f"dept-{agent}"],
                           env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return (self.home / "runtime" / f"converse-{agent}.prompt.md").read_text()

    def test_the_governor_gets_its_charter_not_a_department_row(self):
        prompt = self.first_turn("governor")
        self.assertTrue(prompt.startswith("PROMPT governor\n"))
        self.assertIn("\n## Charter\n# Charte — governor (engine)\n", prompt)
        self.assertNotIn("## Your department", prompt)
        self.assertNotIn("## Signals", prompt)

    def test_a_department_gets_its_row_then_its_charter(self):
        prompt = self.first_turn("qa")
        self.assertTrue(prompt.startswith("PROMPT department\n"))
        self.assertLess(prompt.index("## Your department"), prompt.index("\n## Charter\n# Charte — qa (engine)\n"))
        self.assertLess(prompt.index("## Charter"), prompt.index("## Signals"))

    def test_the_instance_s_governor_charter_wins(self):
        inst = self.home / "instance/demo"
        self.env["GUILDERY_INSTANCE"] = "demo"
        (inst / "departments/governor").mkdir(parents=True)
        (inst / "instance.conf").write_text('INSTANCE_NAME="Demo"\n')
        (inst / "departments/governor/charter.md").write_text("# Charte — governor (instance)\n")
        prompt = self.first_turn("governor")
        self.assertIn("# Charte — governor (instance)\n", prompt)
        self.assertNotIn("(engine)", prompt)


if __name__ == "__main__":
    unittest.main()
