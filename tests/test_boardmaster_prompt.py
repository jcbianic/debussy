"""operating/prompts/boardmaster.md, the Board Master's role prompt (SUP-13, design § 11, § 8.2, § 8.4): what its wake's prompt
starts with. Its rules, and its verbs exactly the Board Master's (the caps' RULES and the brief's list), none of the task-master's
run gestures."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guildery.domain.supervise_caps import BM, RULES  # noqa: E402
from guildery.service import supervision  # noqa: E402

PROMPT = ROOT / "operating/prompts/boardmaster.md"


class BoardmasterPrompt(unittest.TestCase):
    def setUp(self):
        self.text = PROMPT.read_text()

    def test_a_wake_s_prompt_starts_with_this_file(self):
        self.assertEqual(ROOT / supervision.ROLE_PROMPTS["boardmaster"], PROMPT)

    def test_it_says_the_rules_the_board_master_keeps(self):
        for needle in ("End with `supervise memo`", "operating/NO_IMPROVE", "≥ 2", "2 per day", "SUP_BM_ACTS", "never stop",
                       "tell-director", "never answer for the Director", "do nothing", "exit 3", "## The board"):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.text)

    def test_its_verbs_are_exactly_the_board_master_s(self):
        named = set(re.findall(r"supervise ([a-z-]+)", self.text))
        self.assertEqual(named, {v for v, r in RULES.items() if BM in r.who})
        self.assertEqual(named, set(re.findall(r"supervise ([a-z-]+)", supervision._VERBS["boardmaster"])))

    def test_no_run_gesture_of_a_task_master_and_no_template_token(self):
        for verb in ("stop", "grant", "nudge", "rebase", "escalate"):
            self.assertNotIn(f"supervise {verb}", self.text)
        self.assertNotIn("{{", self.text)


if __name__ == "__main__":
    unittest.main()
