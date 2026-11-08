"""An auto lot's PR to main closes the issues of its merged PRs (proposal
2026-10-08-d26): GitHub closes an issue only at a merge into main, so the
Livraison of a lot (guildery.service._release_ship._lot_ship_view, on the lot
GhSync reads: its merged PRs' rows and its PR to main) says merge_pr_closes
« bad » while an open issue a PR merged into the lot works on is missing from
the Closes of its PR to main, and gates his merge on it."""
import sys
import unittest
from datetime import datetime, timezone

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.service._gh_releases import Releases  # noqa: E402
from guildery.service._release_ship import _lot_ship_view  # noqa: E402

HEAD = "5" * 40
LOT = "2026-10-12"
NOW = datetime(2026, 10, 12, 12, 0, tzinfo=timezone.utc)


def merged(number: int, head: str, body: str = "") -> dict:
    """A PR merged into auto/<LOT> as `gh pr list --state merged` gives it."""
    return {"number": number, "title": f"PR {number}", "baseRefName": f"auto/{LOT}", "headRefName": head, "headRefOid": "a" * 40,
            "mergeCommit": {"oid": "b" * 40}, "url": f"https://github.com/o/r/pull/{number}", "additions": 10, "deletions": 2,
            "mergedAt": "2026-10-08T10:00:00Z", "closingIssuesReferences": [], "body": body, "milestone": None, "labels": []}


def to_main(closes: list[int]) -> dict:
    """The lot's open PR to main as the open PRs' read gives it."""
    return {"number": 2300, "title": f"auto/{LOT}", "isDraft": False, "mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN",
            "baseRefName": "main", "headRefName": f"auto/{LOT}", "headRefOid": HEAD, "url": "https://github.com/o/r/pull/2300",
            "updatedAt": "2026-10-08T12:00:00Z", "createdAt": "2026-10-08T11:00:00Z", "body": "- #2081\n- #2083\n- #2085",
            "labels": [{"name": "auto"}], "closingIssuesReferences": [{"number": n} for n in closes]}


class LotClosesItsIssues(unittest.TestCase):
    # #2080 (branch 2080-…) and #2082 (Closes in the body) are open, #2084 already closed;
    # #2090 is a run's issue without a merged PR: none of them the lot's to close.
    MERGED = [merged(2081, "2080-flake-x"), merged(2083, "auto-cov", "Closes #2082"), merged(2085, "2084-fix")]
    ISSUES = {2080: "OPEN", 2082: "OPEN", 2084: "CLOSED", 2090: "OPEN"}

    def ship(self, tm: dict | None) -> dict:
        rel = {"branch": f"auto/{LOT}", "version": f"auto-{LOT}", "kind": "auto", "date": LOT, "head": HEAD, "closed": True,
               "prs": [Releases.merged_row(p) for p in self.MERGED], "vs_main": {"ahead": 3, "behind": 0},
               "issues": [{"number": n, "state": st} for n, st in self.ISSUES.items()],
               "ci_runs": [{"sha": HEAD, "status": "green", "finished_at": "2026-10-12T10:00:00Z"}],
               **Releases.main_prs(tm, None)}
        review = {"label": "revue", "doc": {"verdict": "ship", "findings": []}}
        return _lot_ship_view(rel, review, set(), NOW)

    def closes_line(self, closes: list[int]) -> tuple[dict, bool]:
        ship = self.ship(to_main(closes))
        return next((c for c in ship["checks"] if c["id"] == "merge_pr_closes"), None), ship["ready"]

    def test_a_merged_prs_open_issue_missing_from_the_closes_is_bad(self):
        line, ready = self.closes_line([2080])
        self.assertEqual((line["level"], line["nums"]), ("bad", [2082]))
        self.assertEqual(line["label"], "1 issue ne se fermera pas au merge : la PR vers main ne la clôt pas (Closes #N)")
        self.assertFalse(ready)

    def test_every_merged_prs_open_issue_closed_is_ok(self):
        line, ready = self.closes_line([2080, 2082])
        self.assertEqual((line["level"], line["nums"]), ("ok", []))
        self.assertEqual(line["label"], "Le merge fermera les 2 issues des PRs du lot")
        self.assertTrue(ready)

    def test_no_pr_to_main_yet_no_line(self):
        self.assertNotIn("merge_pr_closes", {c["id"] for c in self.ship(None)["checks"]})


if __name__ == "__main__":
    unittest.main()
