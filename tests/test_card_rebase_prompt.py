"""operating/prompts/card-rebase.md, the prompt of the short session `card-rebase-<id>` the tick opens when bin/land refuses an
orchestrated card's branch on a rebase conflict (exit 2): what it does in the worktree, and what it never does."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guildery.service import _tick_land  # noqa: E402

PROMPT = ROOT / "operating/prompts/card-rebase.md"


class CardRebasePrompt(unittest.TestCase):
    def setUp(self):
        self.text = PROMPT.read_text()

    def test_it_is_the_file_the_tick_reads(self):
        self.assertEqual(ROOT / _tick_land.REBASE_PROMPT, PROMPT)

    def test_it_says_what_to_do_in_the_worktree(self):
        for needle in ("{{WORKTREE}}", "{{BRANCH}}", "{{REFUSAL}}", "git rebase main", "bin/test --fast", "git rebase --abort",
                       "main wins", "UNRESOLVED:"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text)

    def test_it_says_what_it_never_does(self):
        for needle in ("never run `bin/land`", "no `bin/guildery card`", "never `reset`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text)


if __name__ == "__main__":
    unittest.main()
