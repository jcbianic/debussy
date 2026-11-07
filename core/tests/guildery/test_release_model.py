"""guildery.domain.release_model: release names, pipeline steps, gates, board order."""
import json
import sys
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))
from guildery.domain import release_model as M  # noqa: E402


class ParseName(unittest.TestCase):
    def test_table(self):
        for name, kind, nature in [
            ("1.6.2", "version", "patch"), ("1.6.0", "version", "minor"), ("2.0.0", "version", "major"),
            ("patch-banniere", "provisional", "patch"), ("mineure-accueil", "provisional", "minor"),
            ("majeure-plan-2", "provisional", "major"), ("patch-ab", "provisional", "patch"),
            ("auto-2026-10-26", "lot", ""), ("auto-2026-10-26-2", "lot", ""),
            ("topic-pricing", "topic", ""), ("topic-a", "topic", ""),
        ]:
            with self.subTest(name=name):
                r = M.parse_name(name)
                self.assertEqual((r.kind, r.nature), (kind, nature))
                self.assertEqual(r.is_release, kind != "topic")

    def test_rejected(self):
        for name in ["", None, "--help", "v1.2.3", "1.2", "1.2.3.4", "1.2.3-rc", "patch-a", "patch--", "patch-" + "a" * 25,
                     "patch--ab", "Patch-ab", "minor-x1", "auto-2026-10", "topic-", "topic--x", "next", "release/1.2.3"]:
            with self.subTest(name=name):
                self.assertIsNone(M.parse_name(name))

    def test_fields(self):
        self.assertEqual(M.parse_name("1.6.2").number, (1, 6, 2))
        p = M.parse_name("mineure-plan-2")
        self.assertEqual((p.word, p.number), ("plan-2", None))
        self.assertEqual(M.parse_name("auto-2026-10-26-2").date, "2026-10-26-2")

    def test_word_length_bounds(self):
        self.assertIsNotNone(M.parse_name("patch-" + "a" * 24))
        self.assertIsNone(M.parse_name("patch-a"))

    def test_patterns_agree_with_parse_name(self):
        for name in ["1.2.3", "patch-ab", "auto-2026-10-26", "topic-x", "--help", "1.2"]:
            r = M.parse_name(name)
            self.assertEqual(bool(M.VERSION.fullmatch(name)), bool(r and r.is_release))


class ReleaseOfBranch(unittest.TestCase):
    def test_table(self):
        for ref, want in [("release/1.6.2", "1.6.2"), ("release/patch-banniere", "patch-banniere"),
                          ("refs/heads/release/mineure-x1", None), ("release/auto-2026-10-26", None),
                          ("auto/2026-10-26", None), ("release/1.6", None), ("release/1.6.2-x", None), ("main", None), ("", None)]:
            with self.subTest(ref=ref):
                r = M.release_of_branch(ref)
                self.assertEqual(r.name if r else None, want)



MERGED = {"merged_main": {"merged": True}}




if __name__ == "__main__":
    unittest.main()
