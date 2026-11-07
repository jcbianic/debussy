"""core/etc/improvement-themes.json (proposal 2026-10-06-d7): the theme of a
board card, its framing's > the file's `assign` > none (« À classer »), as
guildery.service.proposal_flow gives the board its cards."""
import json
import sys
import unittest

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from tests.guildery.test_proposal_flow import Case  # noqa: E402  (a ProposalFlow on a throwaway home)


class TrackedFile(unittest.TestCase):
    def test_every_assign_names_a_listed_theme(self):
        doc = json.loads((ROOT / "core/etc/improvement-themes.json").read_text())
        ids = [t["id"] for t in doc["themes"]]
        self.assertEqual(len(set(ids)), len(ids), ids)
        self.assertTrue(all(isinstance(t.get("label"), str) and t["label"].strip() for t in doc["themes"]))
        self.assertLessEqual(set(doc["assign"].values()), set(ids))


class CardTheme(Case):
    def setUp(self):
        super().setUp()
        self.put("core/etc/improvement-themes.json", {
            "themes": [{"id": "voice", "label": "Voix", "scope": "x"}, {"id": "board", "label": "Tableau", "scope": "y"}],
            "assign": {"a": "voice", "b": "voice", "c": "gone", "e": ["voice"]}})

    def card_themes(self, framed: dict[str, object]) -> dict[str, str]:
        props = [{"id": pid, "title": pid, **({} if th is None else {"theme": th})} for pid, th in framed.items()]
        self.put("memory/log/proposals/t.json", {"framed_at": "2026-10-06", "source": "director", "proposals": props})
        return {pid: self.card(pid)["theme"] for pid in framed}

    def test_framing_then_assign_then_none(self):
        self.assertEqual(self.card_themes({"a": "board", "b": None, "d": None}),
                         {"a": "board", "b": "voice", "d": ""})

    def test_unknown_theme_id_falls_to_unfiled(self):
        self.assertEqual(self.card_themes({"b": "gone", "c": None, "d": "gone", "e": None, "f": ["board"]}),
                         {"b": "voice", "c": "", "d": "", "e": "", "f": ""})

    def test_absent_or_invalid_file_files_nothing(self):
        for content in (None, "", "{", "[]", json.dumps({"themes": "voice", "assign": {"a": "voice"}})):
            with self.subTest(content=content):
                f = self.home / "core/etc/improvement-themes.json"
                if content is None:
                    f.unlink(missing_ok=True)
                else:
                    f.write_text(content)
                self.assertEqual(self.card_themes({"a": "voice"}), {"a": ""})


if __name__ == "__main__":
    unittest.main()
