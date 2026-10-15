"""An auto lot's PR to main closes the issues of its merged PRs (proposal
2026-10-08-d26): GitHub closes an issue only at a merge into main, so the
Livraison of a lot (bin/console fetch_lots, then release_view's lot_ship_view)
says merge_pr_closes « bad » while an open issue a PR merged into the lot works
on is missing from the Closes of its PR to main, and gates his merge on it. gh
is faked: nothing reaches GitHub; the repo is the test's own (o/r), not the
instance's INKLYNE_REPO (empty in an instance without a product)."""
import unittest
from unittest import mock

from tests.support import load_script, tmp_home

CONSOLE = load_script("console")
HEAD = "5" * 40
LOT = "2026-10-12"


def merged(number: int, head: str, body: str = "") -> dict:
    """A PR merged into auto/<LOT> as `gh pr list --state merged` gives it."""
    return {"number": number, "title": f"PR {number}", "baseRefName": f"auto/{LOT}", "headRefName": head, "headRefOid": "a" * 40,
            "mergeCommit": {"oid": "b" * 40}, "url": f"https://github.com/o/r/pull/{number}", "additions": 10, "deletions": 2,
            "mergedAt": "2026-10-08T10:00:00Z", "closingIssuesReferences": [], "body": body, "milestone": None, "labels": []}


def to_main(closes: list[int]) -> dict:
    """The lot's open PR to main as open_release_prs gives it."""
    return {"number": 2300, "title": f"auto/{LOT}", "isDraft": False, "mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN",
            "baseRefName": "main", "headRefName": f"auto/{LOT}", "headRefOid": HEAD, "url": "https://github.com/o/r/pull/2300",
            "updatedAt": "2026-10-08T12:00:00Z", "createdAt": "2026-10-08T11:00:00Z", "body": "- #2081\n- #2083\n- #2085",
            "labels": [{"name": "auto"}], "closingIssuesReferences": [{"number": n} for n in closes]}


class LotClosesItsIssues(unittest.TestCase):
    # #2080 (branch 2080-…) and #2082 (Closes in the body) are open, #2084 already closed;
    # #2090 is a run's issue without a merged PR: none of them the lot's to close.
    MERGED = [merged(2081, "2080-flake-x"), merged(2083, "auto-cov", "Closes #2082"), merged(2085, "2084-fix")]
    ISSUES = {2080: "OPEN", 2082: "OPEN", 2084: "CLOSED", 2090: "OPEN"}

    def setUp(self):
        self.home = tmp_home(self)
        self.asked = set()
        for name, val in (("gh", self.gh), ("sessions", lambda: []), ("routine_runs", self.runs), ("REPO", "o/r")):
            p = mock.patch.object(CONSOLE, name, val)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(CONSOLE.RS, "ARCHIVES", self.home / "bridge/archives")
        p.start()
        self.addCleanup(p.stop)

    def runs(self):
        return [{"date": "2026-10-08T09:00:00+02:00", "routine": "flake", "issue": 2080, "pr": 2081, "session": ""},
                {"date": "2026-10-08T09:30:00+02:00", "routine": "coverage", "issue": 2090, "pr": None, "session": ""}]

    def gh(self, *args, timeout=60):
        if args[:2] == ("api", f"repos/{CONSOLE.REPO}/git/matching-refs/heads/auto/"):
            return [{"ref": f"refs/heads/auto/{LOT}", "object": {"sha": HEAD}}]
        if args[0] == "api" and "/compare/main..." in args[1]:
            return {"ahead_by": 3, "behind_by": 0, "status": "ahead"}
        if args[:2] == ("pr", "list") and "merged" in args:
            return self.MERGED
        if args[:2] == ("api", "graphql"):
            self.asked |= {n for n in self.ISSUES if f"n{n}:" in args[-1]}
            return {"data": {"repository": {f"n{n}": {"number": n, "title": f"issue {n}", "state": st, "url": f"u/{n}", "body": "",
                                                      "labels": {"nodes": []}, "comments": {"nodes": []}}
                                            for n, st in self.ISSUES.items() if f"n{n}:" in args[-1]}}}
        raise AssertionError(f"unexpected gh {args}")

    def closes_line(self, closes: list[int]) -> tuple[dict, bool]:
        [lot] = CONSOLE.fetch_lots([to_main(closes)], {})
        ship = CONSOLE.release_view(lot, [], [])["ship"]
        return next((c for c in ship["checks"] if c["id"] == "merge_pr_closes"), None), ship["ready"]

    def test_a_merged_prs_open_issue_missing_from_the_closes_is_bad(self):
        line, ready = self.closes_line([2080])
        self.assertEqual(self.asked, set(self.ISSUES))
        self.assertEqual((line["level"], line["nums"]), ("bad", [2082]))
        self.assertEqual(line["label"], "1 issue ne se fermera pas au merge : la PR vers main ne la clôt pas (Closes #N)")
        self.assertFalse(ready)

    def test_every_merged_prs_open_issue_closed_is_ok(self):
        line, _ = self.closes_line([2080, 2082])
        self.assertEqual((line["level"], line["nums"]), ("ok", []))
        self.assertEqual(line["label"], "Le merge fermera les 2 issues des PRs du lot")

    def test_no_pr_to_main_yet_no_line(self):
        [lot] = CONSOLE.fetch_lots([], {})
        ship = CONSOLE.release_view(lot, [], [])["ship"]
        self.assertNotIn("merge_pr_closes", {c["id"] for c in ship["checks"]})


if __name__ == "__main__":
    unittest.main()
