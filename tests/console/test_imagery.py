"""bin/console imagery (proposal 2026-10-06-d19): a slot serves the instance's
CONSOLE_IMAGERY/<slot>.png when Réglages › Apparence wrote one, else the engine's
bridge/console/<slot>.png; only the closed list of slots and real PNGs are written."""
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 32


@ice
class Imagery(unittest.TestCase):
    def setUp(self):
        home = tmp_home(self)
        self.engine, self.instance = home / "bridge/console", home / "operating/imagery"
        (self.engine / "departments").mkdir(parents=True)
        (self.engine / "logo.png").write_bytes(PNG + b"engine-logo")
        (self.engine / "departments/qa.png").write_bytes(PNG + b"engine-qa")
        for name, value in (("IMAGERY", self.instance), ("CONSOLE_DIR", self.engine),
                            ("roster", lambda: [{"id": "governor", "name": "Maestro"}, {"id": "qa", "name": "QA"}])):
            p = mock.patch.object(CONSOLE, name, value)
            p.start()
            self.addCleanup(p.stop)

    def served(self, slot):
        return CONSOLE.image(slot).read_bytes()

    def custom(self, slot):
        return next(m["custom"] for m in CONSOLE.imagery_view()["imagery"] if m["slot"] == slot)

    def test_engine_then_instance_then_engine_again(self):
        self.assertEqual(self.served("departments/qa"), PNG + b"engine-qa")
        self.assertFalse(self.custom("departments/qa"))
        rev = CONSOLE.imagery_view()["imagery_rev"]
        CONSOLE.imagery_save("departments/qa", PNG + b"mine")
        self.assertEqual(self.served("departments/qa"), PNG + b"mine")
        self.assertEqual(self.served("logo"), PNG + b"engine-logo")   # the other slots keep the engine's
        self.assertTrue(self.custom("departments/qa"))
        self.assertNotEqual(CONSOLE.imagery_view()["imagery_rev"], rev)
        CONSOLE.imagery_reset("departments/qa")
        self.assertEqual(self.served("departments/qa"), PNG + b"engine-qa")
        self.assertFalse(self.custom("departments/qa"))
        self.assertEqual((self.engine / "departments/qa.png").read_bytes(), PNG + b"engine-qa")

    def test_slots_are_the_logo_director_and_roster(self):
        self.assertEqual(list(CONSOLE.imagery_slots()),
                         ["logo", "departments/director", "departments/governor", "departments/qa"])

    def test_refused_slots_and_contents_write_nothing(self):
        for slot in ("../logo", "departments/../../x", "departments/design", "logo.png", "/etc/x", "", None, 3):
            with self.subTest(slot=slot), self.assertRaises(ValueError):
                CONSOLE.imagery_save(slot, PNG)
            with self.subTest(reset=slot), self.assertRaises(ValueError):
                CONSOLE.imagery_reset(slot)
        for data in (b"GIF89a" + b"\0" * 32, b"\xff\xd8\xff" + b"\0" * 32, b"", b"<svg/>",
                     PNG + b"\0" * CONSOLE.IMAGERY_MAX_BYTES):
            with self.subTest(data=data[:8]), self.assertRaises(ValueError):
                CONSOLE.imagery_save("logo", data)
        self.assertFalse(self.instance.exists())


if __name__ == "__main__":
    unittest.main()
