"""bin/converse gives every agent its charter at the first turn of a
conversation, the governor included (departments/governor/charter.md, AIR
2026-10-08): the instance's when it has one, else the engine's model. Only a
department also gets its roster row; the governor's prompt stays governor.md.
In-process through the command's entry, the session module on a FakeAgent."""
import contextlib
import io
import unittest

import tests.guildery.test_converse as tc
from guildery.api.cli import converse as cli


class ConverseCharter(tc.Case):
    def setUp(self):
        super().setUp()
        self.put("departments/roster.json", {"departments": [{"id": "governor", "name": "Maestro"}, {"id": "tech", "name": "Tech"}]})
        for dept in ("governor", "tech"):
            self.put(f"departments/{dept}/charter.md", f"# Charte — {dept} (engine)\n")

    def first_turn(self, agent: str) -> str:
        self.msg(f"bridge/inbox/to-{agent}/20261008T170000-director.md", {"from": "director", "thread": f"dept-{agent}"}, "bonjour")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(cli.main([agent, f"dept-{agent}"], converse=self.cv, home=self.home), 0, err.getvalue())
        return (self.home / "runtime" / f"converse-{agent}.prompt.md").read_text()

    def test_the_governor_gets_its_charter_not_a_department_row(self):
        prompt = self.first_turn("governor")
        self.assertTrue(prompt.startswith("PROMPT governor\n"))
        self.assertIn("\n## Charter\n# Charte — governor (engine)\n", prompt)
        self.assertNotIn("## Your department", prompt)
        self.assertNotIn("## Signals", prompt)

    def test_a_department_gets_its_row_then_its_charter(self):
        prompt = self.first_turn("tech")
        self.assertTrue(prompt.startswith("PROMPT department\n"))
        self.assertLess(prompt.index("## Your department"), prompt.index("\n## Charter\n# Charte — tech (engine)\n"))
        self.assertLess(prompt.index("## Charter"), prompt.index("## Signals"))

    def test_the_instance_s_governor_charter_wins(self):
        inst = self.home / "instance/demo"
        (inst / "departments/governor").mkdir(parents=True)
        (inst / "departments/governor/charter.md").write_text("# Charte — governor (instance)\n")
        self.cv._instance = inst   # the instance's folder (INSTANCE_DIR), where the charter is read from first
        prompt = self.first_turn("governor")
        self.assertIn("# Charte — governor (instance)\n", prompt)
        self.assertNotIn("(engine)", prompt)

    def test_the_text_told_to_the_session_is_that_prompt(self):
        prompt = self.first_turn("governor")
        ((_, _, _, text),) = self.told()
        self.assertIn(prompt.rstrip("\n"), text)


if __name__ == "__main__":
    unittest.main()
