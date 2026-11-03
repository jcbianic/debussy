"""service/switches: the flag files read in one place (presence, motif, path override, refusal text)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import limits  # noqa: E402
from guildery.service.switches import Switches  # noqa: E402


class _Conf:
    def __init__(self, **kv):
        self._kv = kv

    def get(self, key, default=None):
        return self._kv.get(key, default)


class SwitchesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        (self.home / "operating").mkdir()
        (self.home / "runtime").mkdir()

    def put(self, rel, text=""):
        (self.home / rel).write_text(text)

    def test_nothing_held_by_default(self):
        sw = Switches(self.home)
        self.assertFalse(any(sw.on(f) for f in limits.FLAG_FILES))
        self.assertIsNone(sw.held("NO_IMPROVE"))
        self.assertEqual(sw.refusal("NO_IMPROVE"), "")
        self.assertEqual(sw.flags(), {})

    def test_motif_is_the_first_non_empty_line(self):
        self.put("operating/NO_IMPROVE", "\n  la pause du Directeur  \nsecond\n")
        sw = Switches(self.home)
        self.assertTrue(sw.on("NO_IMPROVE"))
        self.assertEqual(sw.held("NO_IMPROVE").motif, "la pause du Directeur")
        self.assertEqual(sw.refusal("NO_IMPROVE"), "auto-amélioration en pause (operating/NO_IMPROVE) : la pause du Directeur")
        self.assertEqual(sw.flags(), {"NO_IMPROVE": "la pause du Directeur"})

    def test_an_empty_flag_has_no_motif_suffix(self):
        self.put("operating/NO_IMPROVE")
        self.assertEqual(Switches(self.home).refusal("NO_IMPROVE"), "auto-amélioration en pause (operating/NO_IMPROVE)")

    def test_refusal_texts_of_the_other_flags(self):
        for flag, rel, text in (("PAUSE", "operating/PAUSE", "operating/PAUSE"),
                                ("NO_BUILD", "operating/NO_BUILD", "chantiers off (operating/NO_BUILD)"),
                                ("HARDSTOP", "runtime/quota.hardstop", "quota hard-stop (runtime/quota.hardstop)")):
            self.put(rel, "motif ignoré\n")
            self.assertEqual(Switches(self.home).refusal(flag), text)

    def test_since_is_the_mtime(self):
        self.put("operating/PAUSE", "x")
        os.utime(self.home / "operating/PAUSE", (1000, 1000))
        self.assertEqual(Switches(self.home).held("PAUSE").since, 1000)

    def test_conf_overrides_move_pause_and_hardstop_only(self):
        other = self.home / "elsewhere"
        other.write_text("hold\n")
        sw = Switches(self.home, _Conf(PAUSE_FILE=str(other), HARDSTOP_FILE=str(other)))
        self.assertEqual(sw.path("PAUSE"), other)
        self.assertTrue(sw.on("PAUSE") and sw.on("HARDSTOP"))
        self.put("operating/NO_BUILD")
        self.assertTrue(sw.on("NO_BUILD"))
        self.assertEqual(sw.path("NO_BUILD"), self.home / "operating/NO_BUILD")

    def test_runtime_places_the_hardstop(self):
        rt = self.home / "rt"
        rt.mkdir()
        (rt / "quota.hardstop").write_text("stop\n")
        sw = Switches(self.home, _Conf(), rt)
        self.assertEqual(sw.path("HARDSTOP"), rt / "quota.hardstop")
        self.assertTrue(sw.on("HARDSTOP"))

    def test_flags_feed_the_limits_rules(self):
        self.put("operating/NO_IMPROVE", "pause\n")
        snap = limits.Snapshot(now=0.0, flags=Switches(self.home).flags())
        v = limits.allow(limits.Action("improve"), snap)
        self.assertEqual(v.reason, Switches(self.home).refusal("NO_IMPROVE"))
        self.assertEqual(v.cause, "NO_IMPROVE")


if __name__ == "__main__":
    unittest.main()
