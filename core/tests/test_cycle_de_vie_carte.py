"""departments/ops/cycle-de-vie-carte.md says what the tick does with a stopped orchestrated run: resumed once by a retry that
names it (« Relancer », a supervisor's `retry` or `stop`), never on its own (review 2 Q5, after round 1's SUP-3)."""
import unittest

from tests.support import ROOT


class StoppedRun(unittest.TestCase):
    def setUp(self):
        self.text = " ".join((ROOT / "instance/guildery/departments/ops/cycle-de-vie-carte.md").read_text().split())

    def test_a_stopped_run_is_resumed_once_by_a_retry_that_names_it(self):
        self.assertNotIn("un run `stopped` n'est jamais relancé", self.text)
        self.assertIn("un run `stopped` n'est jamais repris tout seul : il l'est une fois par un `.retry` qui le nomme "
                      "(« Relancer », le `retry` ou le `stop` d'un superviseur)", self.text)


def _words(path):
    return " ".join((ROOT / path).read_text().split())


class OneOrchestratedPath(unittest.TestCase):
    """The classic cards' code is retired (Director, 2026-11-06): the prompts and the skill no longer describe it."""

    def test_the_governor_no_longer_applies_a_go_nor_queues_nor_judges_a_scope(self):
        text = _words("core/prompts/governor.md")
        for gone in ("spawn improve-<id> --item proposal-", "scope_verdict", "improve-queue", "An idea that reaches you",
                     "card_mode", "classic", "AWAITING-VERDICT"):
            self.assertNotIn(gone, text)

    def test_the_card_journal_skill_names_no_classic_refusal(self):
        self.assertNotIn("classic", _words(".claude/skills/card-journal/SKILL.md"))

    def test_the_charter_no_longer_frames_the_ideas_of_the_board(self):
        text = _words("instance/guildery/departments/ops/charter.md")
        for gone in ("card_mode", "classic", "A message `to: ops`, `thread: proposal-<id>`, `idea: <id>`"):
            self.assertNotIn(gone, text)
        self.assertIn("An idea of the board never reaches AIOps", text)

    def test_a_retro_or_production_proposal_go_arms_a_card(self):
        for path in ("core/prompts/compact-weekly.md", "core/prompts/production-analyst.md"):
            text = _words(path)
            self.assertNotIn("the governor has", text)
            self.assertIn("a Go arms an orchestrated card", text)


class OneOrchestratedPathDocs(unittest.TestCase):
    """The docs say « un seul chemin, orchestré ; contextes de production refusés ; archives en lecture seule »."""

    def test_the_card_lifecycle_has_no_card_mode_nor_classic_path(self):
        text = _words("instance/guildery/departments/ops/cycle-de-vie-carte.md")
        for gone in ("card-mode", "card_mode", "classic", "improve-queue", "FRAMING_AUTO_TRIES"):
            self.assertNotIn(gone, text.lower() if gone == "classic" else text)

    def test_the_card_lifecycle_names_the_single_path_the_refusal_and_the_archive(self):
        text = _words("instance/guildery/departments/ops/cycle-de-vie-carte.md")
        self.assertIn("un seul chemin, orchestré", text)
        self.assertIn("ce board n'a pas encore de chemin orchestré", text)
        self.assertIn("archives en lecture seule", text)

    def test_the_plumbing_docs_no_longer_know_the_card_mode_nor_the_improve_queue(self):
        for path in ("docs/operating/architecture.md", "docs/operating/runtime.md", "instance/guildery/departments/ops/plomberie.md"):
            text = _words(path)
            for gone in ("improve-queue", "card-mode", "card_mode", "board_mode"):
                self.assertNotIn(gone, text, path)

    def test_the_console_mapping_no_longer_names_the_classic_write_side(self):
        text = _words("core/console2/MAPPING.md")
        self.assertNotIn("_write_inbox", text)


if __name__ == "__main__":
    unittest.main()
