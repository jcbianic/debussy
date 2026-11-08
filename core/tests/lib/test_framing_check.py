"""framing_check (proposal 2026-10-31-d8): a card holds Debussy's lengths —
problem ≤ 300, 2 to 4 evidence lines ≤ 220, change ≤ 400, effect ≤ 200,
risk ≤ 250 characters; exit 1 names the faulty fields."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import support
import framing_check as F

SCRIPT = support.LIB / "framing_check.py"


def card(id="2026-10-31-d1", **over):
    """A proposal right at every limit, `over` replacing (None: dropping) fields."""
    p = {"id": id, "title": "t", "problem": "p" * 300, "evidence": ["e" * 220] * 4,
         "change": "c" * 400, "expected_effect": "x" * 200, "risk": "r" * 250}
    for k, v in over.items():
        if v is None:
            p.pop(k)
        else:
            p[k] = v
    return p


class FramingCheck(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def run_on(self, data):
        path = self.dir / "card.json"
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True, text=True)
        return r.returncode, r.stdout.splitlines(), r.stderr

    def test_at_every_limit_passes(self):
        self.assertEqual(self.run_on({"proposals": [card()]})[:2], (0, []))

    def test_one_over_each_limit_is_named(self):
        p = card(problem="p" * 301, change="c" * 401, expected_effect="x" * 201, risk="r" * 251,
                 evidence=["e" * 220, "e" * 221])
        code, out, _ = self.run_on({"proposals": [p]})
        self.assertEqual(code, 1)
        self.assertEqual(out, ["2026-10-31-d1 problem: 301 > 300",
                               "2026-10-31-d1 evidence[2]: 221 > 220",
                               "2026-10-31-d1 change: 401 > 400",
                               "2026-10-31-d1 expected_effect: 201 > 200",
                               "2026-10-31-d1 risk: 251 > 250"])

    def test_evidence_count_two_to_four(self):
        for n, ok in ((1, False), (2, True), (4, True), (5, False)):
            with self.subTest(n=n):
                self.assertEqual(F.faults(card(evidence=["e"] * n)),
                                 [] if ok else [f"evidence: {n} lines, 2 to 4"])

    def test_characters_not_bytes(self):
        # 300 accented characters are 600 bytes in UTF-8: still within.
        self.assertEqual(F.faults(card(problem="é" * 300)), [])

    def test_missing_or_empty_field_is_faulty(self):
        self.assertEqual(F.faults(card(risk=None, change="  ", evidence=None)),
                         ["evidence: missing", "change: missing", "risk: missing"])
        self.assertEqual(F.faults(card(evidence=["ok", ""])), ["evidence[2]: missing"])

    def test_every_proposal_of_a_weekly_file(self):
        code, out, _ = self.run_on({"week_ending": "2026-10-29", "proposals": [
            card("2026-10-29-1"), card("2026-10-29-2", risk="r" * 260)]})
        self.assertEqual((code, out), (1, ["2026-10-29-2 risk: 260 > 250"]))

    def test_empty_week_passes(self):
        self.assertEqual(self.run_on({"week_ending": "2026-10-29", "proposals": []})[:2], (0, []))

    def test_unreadable_or_not_proposals_is_2(self):
        for data in ("{not json", json.dumps({"id": "x"}), json.dumps([1])):
            with self.subTest(data=data):
                code, out, err = self.run_on(data)
                self.assertEqual((code, out), (2, []))
                self.assertIn("card.json", err)


if __name__ == "__main__":
    unittest.main()
