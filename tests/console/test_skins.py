"""bin/console skins (proposals 2026-10-06-d15, 2026-10-07-d8): the engine's
bridge/console/skin-<id>.css and the instance's $INSTANCE_DIR/operating/skins/skin-<id>.css,
listed in Réglages › Apparence and served by GET /skin-<id>.css; the instance's
replaces the engine's of the same id; an id outside [a-z0-9][a-z0-9-]* is neither."""
import json
import os
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")


def skin(name, bg, accent):
    return f"/* Skin: {name} — {name.lower()} */\n:root{{--bg:{bg};--accent:{accent}}}\n"


@ice
class Skins(unittest.TestCase):
    def setUp(self):
        home = tmp_home(self)
        self.engine, self.instance = home / "bridge/console", home / "instance/operating/skins"
        self.engine.mkdir(parents=True)
        self.instance.mkdir(parents=True)
        (self.engine / "skin-atelier.css").write_text(skin("Atelier", "#f5efe3", "#6236c9"))
        (self.engine / "skin-signal.css").write_text(skin("Signal", "#f2f3f5", "#1434d6"))
        self.choice = home / "operating/skin.json"
        for name, value in (("SKIN_DIRS", (self.engine, self.instance)), ("CONSOLE_DIR", self.engine),
                            ("SKIN", self.choice)):
            p = mock.patch.object(CONSOLE, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(CONSOLE.C, {"CONSOLE_SKIN": "atelier"})
        p.start()
        self.addCleanup(p.stop)

    def listed(self):
        return {s["id"]: s for s in CONSOLE.skins()}

    def choose(self, sid):
        self.choice.write_text(json.dumps({"skin": sid}))
        return CONSOLE.skin_current()

    def test_instance_skin_is_listed_served_and_chosen(self):
        rev = CONSOLE.console_rev()
        f = self.instance / "skin-brand.css"
        f.write_text(skin("Brand", "#f5f0e8", "#496c97"))
        self.assertEqual(sorted(self.listed()), ["atelier", "brand", "signal"])
        self.assertEqual({k: self.listed()["brand"][k] for k in ("name", "description", "bg", "accent")},
                         {"name": "Brand", "description": "brand", "bg": "#f5f0e8", "accent": "#496c97"})
        self.assertEqual(CONSOLE.skin_file("brand"), f)
        self.assertEqual(self.choose("brand"), "brand")
        rev2 = CONSOLE.console_rev()
        self.assertNotEqual(rev2, rev)   # the open pages offer a reload
        f.write_text(skin("Brand", "#f5f0e8", "#345378"))
        os.utime(f, ns=(1, 1))
        self.assertNotEqual(CONSOLE.console_rev(), rev2)

    def test_instance_wins_over_engine_at_same_id(self):
        mine = self.instance / "skin-atelier.css"
        mine.write_text(skin("Maison", "#ffffff", "#123456"))
        self.assertEqual(sorted(self.listed()), ["atelier", "signal"])
        self.assertEqual(self.listed()["atelier"]["name"], "Maison")
        self.assertEqual(CONSOLE.skin_file("atelier"), mine)
        self.assertEqual(CONSOLE.skin_file("signal"), self.engine / "skin-signal.css")
        mine.unlink()   # gone: the engine's again
        self.assertEqual(self.listed()["atelier"]["name"], "Atelier")
        self.assertEqual(CONSOLE.skin_file("atelier"), self.engine / "skin-atelier.css")

    def test_oklch_colours_fill_the_swatches(self):
        (self.instance / "skin-brand.css").write_text(skin("Brand", "oklch(0.960 0.015 80)", "oklch(0.523 0.079 254)"))
        self.assertEqual({k: self.listed()["brand"][k] for k in ("bg", "accent")},
                         {"bg": "oklch(0.960 0.015 80)", "accent": "oklch(0.523 0.079 254)"})

    def test_id_outside_the_pattern_is_neither_listed_nor_served(self):
        for sid in ("Brand", "_brand", "br_and", "br.and", "-brand"):
            (self.instance / f"skin-{sid}.css").write_text(skin("Bad", "#000000", "#ffffff"))
        (self.instance / "skin-dir.css").mkdir()
        self.assertEqual(sorted(self.listed()), ["atelier", "signal"])
        for sid in ("Brand", "_brand", "br_and", "br.and", "-brand", "dir", "missing", "", "../bridge/console/skin-atelier"):
            with self.subTest(sid=sid):
                self.assertIsNone(CONSOLE.skin_file(sid))
        self.assertEqual(self.choose("Brand"), "atelier")


if __name__ == "__main__":
    unittest.main()
