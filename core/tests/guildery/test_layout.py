"""layout: the instance's own files are looked for in the instance, then the home, then the Guildery's own instance."""
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.domain import layout  # noqa: E402


def touch(p: Path) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("x")
    return p


class Where(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)

    def test_what_the_instance_does_not_own_is_the_homes(self):
        self.assertEqual(layout.where(self.home, "core/etc/model-policy.json", {}), self.home / "core/etc/model-policy.json")
        self.assertFalse(layout.owned("core/etc/model-policy.json"))
        self.assertTrue(layout.owned("departments/ops/charter.md"))

    def test_a_home_without_instances_keeps_its_files_where_they_are(self):
        want = touch(self.home / "norms/L5-quality.md")
        self.assertEqual(layout.where(self.home, "norms/L5-quality.md", {}), want)
        self.assertEqual(layout.where(self.home, "constitution.md", {}), self.home / "constitution.md")   # absent: where it would go

    def test_the_chosen_instance_wins_over_the_home_and_the_guilderys(self):
        mine = touch(self.home / "instance/acme/instance.conf").parent
        touch(mine / "norms/L5-quality.md")
        touch(self.home / "norms/L5-quality.md")
        touch(self.home / "instance/guildery/norms/L5-quality.md")
        self.assertEqual(layout.where(self.home, "norms/L5-quality.md", {"GUILDERY_INSTANCE": "acme"}), mine / "norms/L5-quality.md")
        self.assertEqual(layout.where(self.home, "norms/L5-quality.md", {"INSTANCE_DIR": str(mine)}), mine / "norms/L5-quality.md")

    def test_with_no_instance_chosen_the_guilderys_own_is_the_default(self):
        g = touch(self.home / "instance/guildery/departments/roster.json")
        self.assertEqual(layout.where(self.home, "departments/roster.json", {}), g)
        # a file that exists nowhere is to be written in the Guildery's instance, as the repository has one
        self.assertEqual(layout.where(self.home, "operating/auto-mode.json", {}), self.home / "instance/guildery/operating/auto-mode.json")

    def test_a_chosen_instance_without_the_file_falls_back_then_writes_in_itself(self):
        mine = touch(self.home / "instance/acme/instance.conf").parent
        g = touch(self.home / "instance/guildery/norms/L2-priorities.md")
        env = {"GUILDERY_INSTANCE": "acme"}
        self.assertEqual(layout.where(self.home, "norms/L2-priorities.md", env), g)
        self.assertEqual(layout.where(self.home, "operating/release-priorities.json", env), mine / "operating/release-priorities.json")


if __name__ == "__main__":
    unittest.main()
