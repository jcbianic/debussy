"""guildery.domain.pr_merge, pr_size and testrun: the merge refusals, the size box and the heavy-command rule, as facts in and
text out: no fake, no file, no process."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import pr_merge as M, pr_size as S, testrun as T  # noqa: E402

SHA = "0123456789abcdef0123456789abcdef01234567"
REVIEW = {"createdAt": "2026-11-03T11:00:00Z", "body": "## Guildery review\nVerdict: ready for Director\n0 blockers"}


def auto_view(**kw):
    return {"baseRefName": "auto/2026-11-03", "state": "OPEN", "isDraft": False, "headRefOid": SHA, "changedFiles": 1,
            "commits": [{"committedDate": "2026-11-03T10:00:00Z"}], "comments": [REVIEW], **kw}


def auto(view=None, files=None, **kw):
    args = dict(entries=["backend/tests/"], scope="AUTO_PATHS", max_files=15, max_total_loc=400, ci_green=True)
    if files is None:
        files = [{"filename": "backend/tests/a.py", "additions": 2}]
    return M.auto_refusals(9, view or auto_view(), files, **{**args, **kw})


def release(view=None, said=None, sec=None, ci=True):
    view = view or {"baseRefName": "release/1.3.14", "state": "OPEN", "isDraft": False, "mergeable": "MERGEABLE", "headRefOid": SHA}
    return M.release_refusals(9, view, [{"verdict": "approve", "at": 100.0, "body": ""}] if said is None else said, sec or [], ci)


class AutoRefusals(unittest.TestCase):
    def test_a_pr_that_breaks_nothing_has_no_refusal(self):
        self.assertEqual(auto(), [])

    def test_each_rule_names_itself(self):
        for name, kw, text in [
            ("base", {"view": auto_view(baseRefName="release/1.0.0")}, "is not auto/<YYYY-MM-DD>"),
            ("closed", {"view": auto_view(state="MERGED")}, "PR is merged"),
            ("draft", {"view": auto_view(isDraft=True)}, "PR is a draft"),
            ("incomplete", {"view": auto_view(changedFiles=3)}, "diff incomplete (1 of 3 files read)"),
            ("outside", {"files": [{"filename": "backend/app/x.py", "additions": 1}]}, "1 file(s) outside AUTO_PATHS: backend/app/x.py"),
            ("protected", {"files": [{"filename": "backend/tests/auth_x.py", "additions": 1}]}, "protected path (L5)"),
            ("lines", {"files": [{"filename": "backend/tests/a.py", "additions": 401}]}, "401 added lines > 400"),
            ("ci", {"ci_green": False}, "no green ci-fast on 01234567 (bin/verify request 9)"),
            ("no review", {"view": auto_view(comments=[])}, "no Guildery review"),
            ("old review", {"view": auto_view(commits=[{"committedDate": "2026-11-03T12:00:00Z"}])}, "older than the last commit"),
            ("verdict", {"view": auto_view(comments=[{**REVIEW, "body": "Guildery review\nverdict: needs fixes"}])}, "is not « ready for Director »"),
            ("blockers", {"view": auto_view(comments=[{**REVIEW, "body": REVIEW["body"] + "\nblocker: x"}])}, "names 1 blocker line(s)"),
        ]:
            with self.subTest(name):
                self.assertTrue(any(text in w for w in auto(**kw)), auto(**kw))

    def test_an_empty_diff_and_too_many_files_are_each_listed(self):
        self.assertIn("empty diff", auto(files=[], view=auto_view(changedFiles=0)))
        many = [{"filename": f"backend/tests/{i}.py", "additions": 1} for i in range(16)]
        self.assertIn("16 files > 15", auto(files=many, view=auto_view(changedFiles=16)))

    def test_a_renamed_file_counts_by_both_its_names(self):
        why = auto(files=[{"filename": "backend/tests/a.py", "previous_filename": "frontend/a.py", "additions": 1}])
        self.assertTrue(any("outside" in w and "frontend/a.py" in w for w in why), why)

    def test_a_missing_head_is_no_green_ci_whatever_the_flag(self):
        why = auto(view=auto_view(headRefOid=""))
        self.assertIn("no green ci-fast on ? (bin/verify request 9)", why)


class ReleaseRefusals(unittest.TestCase):
    def test_a_pr_that_breaks_nothing_has_no_refusal(self):
        self.assertEqual(release(), [])

    def test_the_pr_rules_come_before_the_directors_verdicts(self):
        why = release(view={"baseRefName": "main", "state": "CLOSED", "isDraft": True, "mergeable": "CONFLICTING", "headRefOid": ""},
                      said=[], ci=False)
        self.assertEqual(len(why), 6, why)
        self.assertIn("is not release/<x.y.z>", why[0])
        self.assertIn("no approve from the Director on #9", why[-1])

    def test_an_open_security_blocker_names_its_sha_and_head(self):
        why = release(sec=[{"verdict": "blocker", "sha": "deadbeef", "at": 1.0}])
        self.assertEqual(len(why), 1)
        self.assertIn("@deadbeef", why[0])
        self.assertIn("tête 01234567", why[0])

    def test_a_later_security_ok_lifts_the_blocker(self):
        self.assertEqual(release(sec=[{"verdict": "blocker", "sha": "a", "at": 1.0}, {"verdict": "ok", "sha": "a", "at": 2.0}]), [])


class Helpers(unittest.TestCase):
    def test_under_takes_exact_files_and_prefixes(self):
        self.assertTrue(M.under("a/b.py", ["a/"]))
        self.assertTrue(M.under("a/b.py", ["a/b.py"]))
        self.assertFalse(M.under("a/b.pyc", ["a/b.py"]))
        self.assertFalse(M.under("ab/c", ["a/"]))

    def test_the_scope_drops_protected_and_non_string_entries(self):
        self.assertEqual(M.objective_scope({"paths": ["docs/", "auth/x.py", "", 3, "src/"]}), ["docs/", "src/"])
        self.assertEqual(M.objective_scope({"paths": "docs/"}), [])
        self.assertEqual(M.objective_scope({}), [])

    def test_linked_issues_read_the_body_the_branch_and_the_references(self):
        p = {"number": 9, "headRefName": "1234-fix", "body": "Closes #12, refs #13 and fixes #9", "closingIssuesReferences": [{"number": 5}]}
        self.assertEqual(M.linked_issues(p), [5, 12, 13, 1234])

    def test_author_is_not_auth(self):
        self.assertIsNone(M.PROTECTED.search("docs/author.md"))
        self.assertTrue(M.PROTECTED.search("backend/app/Auth/x.py"))


MEASURE = {"rows": {"backend": [10, 2], "frontend": [0, 0], "mcp": [0, 0], "app_other": [3, 0], "tests": [5, 5], "docs": [0, 0],
                    "tooling": [1, 0]}, "app": [10, 2], "total": [19, 7], "files": 4}


class Box(unittest.TestCase):
    CAPS = dict(max_app_loc=200, max_total_loc=400, max_files=15)

    def test_under_the_caps_it_is_a_note_with_only_the_rows_that_moved(self):
        b = S.box(MEASURE, **self.CAPS)
        self.assertIn("> [!NOTE]", b)
        self.assertIn("App code: +10 / −2 lines", b)
        self.assertIn("(cap 200)", b)
        self.assertIn("> | App code — backend | 10 | 2 |", b)
        self.assertNotIn("Docs", b)
        self.assertNotIn("Over the review cap", b)

    def test_each_cap_over_is_named(self):
        b = S.box({**MEASURE, "app": [201, 0], "total": [401, 0], "files": 16}, **self.CAPS)
        self.assertIn("> [!WARNING]", b)
        self.assertIn("(app code +201 > 200, total +401 > 400, 16 files > 15)", b)

    def test_a_cap_is_not_exceeded_by_equalling_it(self):
        self.assertIn("> [!NOTE]", S.box({**MEASURE, "app": [200, 0], "total": [400, 0], "files": 15}, **self.CAPS))


class Upsert(unittest.TestCase):
    BLOCK = "<!-- guildery:size -->\nbox\n<!-- /guildery:size -->"

    def test_the_box_goes_under_the_tldr_and_is_replaced_not_added(self):
        once = S.upsert("intro\n\nTL;DR : ok.\n\nDetails.", self.BLOCK)
        self.assertEqual(once, f"TL;DR : ok.\n\n{self.BLOCK}\n\nintro\n\nDetails.\n")
        self.assertEqual(S.upsert(once, self.BLOCK), once)

    def test_without_a_tldr_it_comes_first(self):
        self.assertEqual(S.upsert("plain", self.BLOCK), f"{self.BLOCK}\n\nplain")

    def test_changed_numbers_read_the_hunks(self):
        removed, added = S.changed_numbers("diff\n@@ -3,2 +3 @@ x\n@@ -10 +9,3 @@\n")
        self.assertEqual((removed, added), ({3, 4, 10}, {3, 9, 10, 11}))
        self.assertEqual(S.changed_numbers(""), (set(), set()))


class Heavy(unittest.TestCase):
    def test_the_table(self):
        for argv, want in [
            (["pytest", "tests/a.py"], True), (["python3", "-m", "pytest"], True), (["uv", "run", "pytest", "-q"], True),
            (["bash", "-c", "cd backend && pytest -x"], True), (["bash", "-c", "pytester"], False),
            (["npx", "vitest", "run"], True), (["yarn", "test"], True), (["yarn", "test:coverage"], True),
            (["npx", "vitest", "run", "src/a.spec.ts"], False), (["yarn", "test", "Foo.test.js"], False),
            (["npx", "vitest", "run", "--coverage"], True), (["bash", "-c", "vitest run && echo src/a.ts"], True),
            (["ruff", "check", "."], False), (["make", "lint"], False), ([], False),
        ]:
            with self.subTest(argv=argv):
                self.assertEqual(T.heavy(argv), want)

    def test_an_unbalanced_quote_is_split_on_spaces(self):
        self.assertTrue(T.heavy(["bash", "-c", "echo 'x; pytest"]))


if __name__ == "__main__":
    unittest.main()
