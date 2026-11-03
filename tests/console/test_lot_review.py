"""bin/console's review of an auto lot (proposal 2026-10-30-d1): a lot rebased
without a change of content keeps its audit valid. bin/release-review writes
<lot>.auto {head, same_as} when it skips the round; review_view then says
`unchanged` (the read head's 8 first characters) instead of `stale`, and the
Livraison's review line « contenu inchangé depuis <sha8> ». Anything else (no
`same_as`, another head, another read head) stays « la branche a bougé »."""
import json
import unittest

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")
RS = CONSOLE.RS
V = "auto-2026-10-26"
SEEN, HEAD, OTHER = "995d3278" + "a" * 32, "dd054722" + "b" * 32, "ca0a2221" + "c" * 32


@ice
class LotReview(unittest.TestCase):
    def setUp(self):
        tmp_home(self)
        RS.REVIEWS.mkdir(parents=True, exist_ok=True)
        (RS.REVIEWS / f"{V}.json").write_text(json.dumps(
            {"round": 3, "verdict": "ready", "findings": [], "reviewed": {"mode": "auto", "head": SEEN}}))

    def view(self, auto: dict | None) -> dict:
        if auto is not None:
            (RS.REVIEWS / f"{V}.auto").write_text(json.dumps(auto | {"at": "2026-10-30T00:31:00+0100"}) + "\n")
        return CONSOLE.review_view({"version": V, "kind": "auto", "head": HEAD, "prs": [], "issues": []}, [])

    def review_line(self, R: dict) -> str:
        checks = []
        CONSOLE.review_check(lambda cid, level, label, *a, **k: checks.append(label), V, R, set())
        return checks[0]

    def test_a_skipped_round_keeps_the_review_valid(self):
        R = self.view({"head": HEAD, "same_as": SEEN})
        self.assertEqual((R["stale"], R["unchanged"]), (False, SEEN[:8]))
        self.assertEqual(self.review_line(R), f"Revue sans bloquant (contenu inchangé depuis {SEEN[:8]})")

    def test_anything_else_is_a_moved_lot(self):
        for why, auto in {"no .auto": None, "no same_as": {"head": HEAD},
                          "another head": {"head": OTHER, "same_as": SEEN},
                          "another read head": {"head": HEAD, "same_as": OTHER}}.items():
            with self.subTest(why):
                (RS.REVIEWS / f"{V}.auto").unlink(missing_ok=True)
                R = self.view(auto)
                self.assertEqual((R["stale"], R["unchanged"]), (True, ""))
                self.assertEqual(self.review_line(R), "Revue sans bloquant (la branche a bougé depuis)")


if __name__ == "__main__":
    unittest.main()
