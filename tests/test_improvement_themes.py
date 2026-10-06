"""operating/improvement-themes.json (proposal 2026-10-06-d7): the theme of a
board card, its framing's > the file's `assign` > none (« À classer »)."""
import json
import unittest
from unittest import mock

from tests.support import ROOT, load_script, tmp_home

CONSOLE = load_script("console")


class TrackedFile(unittest.TestCase):
    def test_every_assign_names_a_listed_theme(self):
        doc = json.loads((ROOT / "operating/improvement-themes.json").read_text())
        ids = [t["id"] for t in doc["themes"]]
        self.assertEqual(len(set(ids)), len(ids), ids)
        self.assertTrue(all(isinstance(t.get("label"), str) and t["label"].strip() for t in doc["themes"]))
        self.assertLessEqual(set(doc["assign"].values()), set(ids))


class CardTheme(unittest.TestCase):
    def setUp(self):
        home = tmp_home(self)
        self.themes = home / "operating/improvement-themes.json"
        self.proposals = home / "memory/log/proposals"
        self.proposals.mkdir(parents=True)
        for g, v in (("THEMES", self.themes), ("LOG", home / "memory/log")):
            p = mock.patch.object(CONSOLE, g, v)
            p.start()
            self.addCleanup(p.stop)
        self.themes.write_text(json.dumps({
            "themes": [{"id": "voice", "label": "Voix", "scope": "x"}, {"id": "board", "label": "Tableau", "scope": "y"}],
            "assign": {"a": "voice", "b": "voice", "c": "gone", "e": ["voice"]}}))

    def card_themes(self, framed: dict[str, object]) -> dict[str, str]:
        props = [{"id": pid, "title": pid, **({} if th is None else {"theme": th})} for pid, th in framed.items()]
        (self.proposals / "t.json").write_text(json.dumps({"framed_at": "2026-10-06", "source": "director", "proposals": props}))
        return {i["id"]: i["theme"] for i in CONSOLE.improvements([], [])}

    def test_framing_then_assign_then_none(self):
        self.assertEqual(self.card_themes({"a": "board", "b": None, "d": None}),
                         {"a": "board", "b": "voice", "d": ""})

    def test_unknown_theme_id_falls_to_unfiled(self):
        self.assertEqual(self.card_themes({"b": "gone", "c": None, "d": "gone", "e": None, "f": ["board"]}),
                         {"b": "voice", "c": "", "d": "", "e": "", "f": ""})

    def test_absent_or_invalid_file_files_nothing(self):
        for content in (None, "", "{", "[]", json.dumps({"themes": "voice", "assign": {"a": "voice"}})):
            with self.subTest(content=content):
                if content is None:
                    self.themes.unlink(missing_ok=True)
                else:
                    self.themes.write_text(content)
                self.assertEqual(self.card_themes({"a": "voice"}), {"a": ""})
                self.assertEqual(CONSOLE.read_themes(), ([], {}))


if __name__ == "__main__":
    unittest.main()
