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


class NextSteps(unittest.TestCase):
    def test_table(self):
        D = M.DEFAULT_STEPS
        for cfg, want in [
            ({"release_steps": ["grill", "sync"]}, ("grill", "sync")),
            ({"release_steps": []}, ()),
            ({}, D), (None, D), ([], D), ("x", D),
            ({"release_steps": "grill"}, D), ({"release_steps": ["grill", 3]}, D),
        ]:
            with self.subTest(cfg=cfg):
                self.assertEqual(M.next_steps(cfg), want)

    def test_the_shipped_pipeline_file(self):
        cfg = json.loads((ROOT / "core/etc/pipeline.json").read_text())
        self.assertEqual(M.next_steps(cfg), M.DEFAULT_STEPS)


MERGED = {"merged_main": {"merged": True}}


class GateState(unittest.TestCase):
    def test_gates_followed(self):
        for cfg, want in [
            ({"gates": ["merged", "live"]}, ("merged", "live")), ({"gates": ["merged"]}, ("merged",)),
            ({}, M.GATES_ALL), (None, M.GATES_ALL),
            ({"gates": ["live", "merged"]}, M.GATES_ALL),    # `merged` first
            ({"gates": ["merged", "merged"]}, M.GATES_ALL),  # each once
            ({"gates": ["merged", "deployed"]}, M.GATES_ALL),  # known ids only
            ({"gates": []}, M.GATES_ALL), ({"gates": "merged"}, M.GATES_ALL),
        ]:
            with self.subTest(cfg=cfg):
                self.assertEqual(M.gate_state(cfg, MERGED).gates, want)

    def test_open_gates(self):
        for rec, want in [
            ({}, ()),                                               # not merged into main
            ({"merged_main": {"merged": False}}, ()),
            ({**MERGED, "kind": "auto"}, ()), ({**MERGED, "kind": "deps"}, ()),   # a lot has no gates
            (MERGED, M.GATES_ALL),                                  # no `gates` yet: all open
            ({**MERGED, "gates": {"merged": 1, "packages": 1}}, ("published", "live")),
            ({**MERGED, "gates": {k: 1 for k in M.GATES_ALL}}, ()),
            ({**MERGED, "gates": {"merged": 1, "packages": 1, "published": 1}, "gates_backfilled": True}, ()),
            ({**MERGED, "gates": {"merged": 1}, "gates_backfilled": True}, ("packages", "published")),
        ]:
            with self.subTest(rec=rec):
                s = M.gate_state({}, rec)
                self.assertEqual((s.open, s.pending), (want, bool(want)))

    def test_only_followed_gates_count(self):
        s = M.gate_state({"gates": ["merged", "packages"]}, {**MERGED, "gates": {"merged": 1}})
        self.assertEqual(s.open, ("packages",))


class Order(unittest.TestCase):
    def test_numbers_then_lots_by_digits_then_provisional(self):
        names = ["patch-bb", "1.10.0", "1.2.3", "mineure-aa", "2.0.0", "1.2.10"]
        self.assertEqual(M.order(names), ["1.2.3", "1.2.10", "1.10.0", "2.0.0", "mineure-aa", "patch-bb"])

    def test_provisional_by_launch_date_then_name(self):
        got = M.order([("patch-bb", "2026-10-02"), ("mineure-aa", "2026-10-03"), ("1.0.0", ""), ("majeure-cc", "2026-10-02")])
        self.assertEqual(got, ["1.0.0", "majeure-cc", "patch-bb", "mineure-aa"])

    def test_lots_sort_like_the_consoles_version_key(self):
        self.assertEqual(M.order(["1.0.0", "auto-2026-10-26", "0.9.0"]), ["0.9.0", "auto-2026-10-26", "1.0.0"])   # as bin/console version_key: `auto` reads as 0


if __name__ == "__main__":
    unittest.main()
