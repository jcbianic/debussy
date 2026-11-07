"""core/etc/proofs.json (proposal 2026-10-06-d2): the proofs catalogue, an
issue's `preuve:` line read against it, the hints that stand in for a missing
line (an open PR's demo_due), and a PR's proof from its issues'. The rules live
in guildery.service._gh_releases (and the catalogue's shape in _gh_sync); the read
that applies them is tests/guildery/test_gh_sync.py. A card's deposited proofs
(the board's improve proof) are core/console2/gateway/tests/test_proofs.py."""
import json
import sys
import unittest

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.service._gh_releases import Releases, _issue_reason, _proof_media, _proof_of, _proof_suggest  # noqa: E402
from guildery.service._gh_sync import _proofs_check  # noqa: E402

CAT = {k: v for k, v in _proofs_check(json.loads((ROOT / "core/etc/proofs.json").read_text())).items() if k != "_doc"}


class TrackedFile(unittest.TestCase):
    def test_valid(self):
        _proofs_check(json.loads((ROOT / "core/etc/proofs.json").read_text()))

    def test_absent_or_invalid_is_refused(self):
        t = {"id": "t", "label": "T", "for": ["inklyne"], "when": "w", "how": "h", "axes": False, "required": False}
        base = {"version": 1, "axes": {"thème": ["clair", "sombre"]}, "defaults": {"thème": "clair"}, "types": [t]}
        self.assertEqual(_proofs_check(base), base)
        bad = [None, [], {**base, "version": 2}, {**base, "defaults": {"thème": "rouge"}},
               {**base, "axes": {"thèmes": ["clair"]}, "defaults": {"thèmes": "clair"}},   # a plural axis can't be read back
               {**base, "axes": {"thème": ["clair sombre"]}, "defaults": {"thème": "clair sombre"}},
               {**base, "types": [t, t]}, {**base, "types": [{**t, "id": "T x"}]}]
        for doc in bad:
            with self.subTest(doc=doc), self.assertRaises(ValueError):
                _proofs_check(doc)


class Line(unittest.TestCase):
    def proof(self, body):
        return _proof_of(body, CAT)

    def test_ids_and_contexts(self):
        p = self.proof("Trace…\n- **preuve** : planche, tests-verts · thèmes sombre, clair · appareil mobile\n")
        self.assertEqual(p["types"], ["planche", "tests-verts"])
        self.assertEqual(p["axes"], {"thème": ["clair", "sombre"], "appareil": ["mobile"]})
        self.assertEqual(self.proof("Preuve: aucune")["types"], ["aucune"])

    def test_no_line_is_none(self):
        for body in (None, "", "preuves: planche", "la preuve: planche"):
            with self.subTest(body=body):
                self.assertIsNone(self.proof(body))

    def test_unknown_or_malformed_is_unreadable(self):
        for line in ("preuve: vidéo avant-après", "preuve:", "preuve: planche,", "preuve: planche, planche",
                     "preuve: planche · couleurs rouge", "preuve: planche · thèmes", "preuve: planche · thèmes violet",
                     "preuve: planche · thème clair · thèmes sombre", "preuve: planche · thèmes clair, clair"):
            with self.subTest(line=line):
                self.assertEqual(self.proof(line), {"line": line, "bad": True})


class Suggest(unittest.TestCase):
    """The hints of the catalogue keep the former demo_due's rule: a title not of
    type test/chore/refactor/docs/ci/build, and a front app file."""
    def due(self, title, *files):
        return _proof_media({"types": _proof_suggest(title, list(files), CAT)}, CAT)

    def test_media_hint_on_the_front_app(self):
        self.assertTrue(self.due("fix(editor): x", "frontend/app/pages/a.vue"))
        self.assertTrue(self.due("Sans type", "backend/x.py", "frontend/app/a.ts"))
        for title in ("test(editor): x", "chore: x", "refactor!: x", "docs(a): x", "ci: x", "build: x"):
            with self.subTest(title=title):
                self.assertFalse(self.due(title, "frontend/app/pages/a.vue"))
        for f in ("frontend/tests/a.ts", "frontend/app/e2e/a.ts", "frontend/app/a.spec.ts", "frontend/vite.config.ts",
                  "frontend/README.md", "backend/app/x.py"):
            with self.subTest(f=f):
                self.assertFalse(self.due("feat: x", f))

    def test_unreadable_criteria_are_skipped(self):
        self.assertEqual(_proof_suggest("feat: x", None, CAT), ["planche"])   # an issue: its title only
        self.assertEqual(_proof_suggest("chore: x", None, CAT), [])
        self.assertEqual(_proof_suggest("chore: x", ["backend/app/migrations/versions/1.py"], CAT), ["migration-aller-retour"])


class Owner:
    """What Releases.attach_proofs reads of its GhSync: the catalogue."""
    _cat = CAT


class Inherit(unittest.TestCase):
    def test_a_pr_takes_its_issues_proof_over_the_hints(self):
        rel = {"issues": [{"number": 1, "title": "fix: a", "body": "preuve: aucune"},
                          {"number": 2, "title": "fix: b", "body": "preuve: planche · thèmes sombre"},
                          {"number": 3, "title": "fix: c", "body": "preuve: nope"},
                          {"number": 4, "title": "feat: d", "body": ""}],
               "prs": [{"number": 10, "state": "OPEN", "issues": [1], "demo_due": True},
                       {"number": 11, "state": "OPEN", "issues": [1, 2], "demo_due": False},
                       {"number": 12, "state": "OPEN", "issues": [3], "demo_due": True},
                       {"number": 13, "state": "OPEN", "issues": [4], "demo_due": True}]}
        Releases(Owner()).attach_proofs(rel)
        self.assertTrue(all("body" not in i for i in rel["issues"]))
        self.assertEqual(rel["issues"][3]["proof_suggest"], ["planche"])
        pr = {p["number"]: p for p in rel["prs"]}
        self.assertFalse(pr[10]["demo_due"])
        self.assertTrue(pr[11]["demo_due"])
        self.assertEqual((pr[11]["proof"]["types"], pr[11]["proof"]["axes"]), (["aucune", "planche"], {"thème": ["sombre"]}))
        self.assertTrue(pr[12]["proof"]["bad"] and pr[12]["demo_due"])   # unreadable: the hints still decide
        self.assertNotIn("proof", pr[13])


class Reason(unittest.TestCase):
    """An issue's reason (proposal 2026-10-08-d6): the « Pourquoi ? » of its PR's drawer."""
    def test_why_grill_and_problem_from_the_body(self):
        body = ("Review finding f1.\n\nGrill 2026-10-02 (Director): option A.\n\n## Problem\n\nThe layer\nis off.\n\nMore.\n"
                "## Acceptance\n- x\n\n- **trace**: kind: bugfix — why: review f1 blocker.\n")
        self.assertEqual(_issue_reason(body, [{"body": "why: ignored, the body has one"}]),
                         ["trace: kind: bugfix — why: review f1 blocker.", "Grill 2026-10-02 (Director): option A.",
                          "The layer is off."])
        self.assertEqual(_issue_reason("trace: kind: bugfix\nwhy: w\n"), ["why: w"])   # a trace without why: is not it

    def test_comments_only_without_anything_in_the_body(self):
        comments = [{"body": "why: first"}, {"body": "Done.\ntrace: kind: enabler — why: last"}, {"body": "ok"}]
        self.assertEqual(_issue_reason("Just do it.", comments), ["trace: kind: enabler — why: last"])
        self.assertEqual(_issue_reason("Just do it.", [{"body": "the why of it"}]), [])

    def test_bounded_in_lines_and_characters(self):
        grills = "".join(f"Grill {k} (Director) : g{k}\n" for k in range(6))
        self.assertEqual(len(_issue_reason("why: w\n" + grills)), 4)
        r = _issue_reason("why: " + "a" * 500 + "\n## Problem\n" + "b" * 500)
        self.assertEqual(sum(map(len, r)), 600)
        self.assertTrue(r[1].endswith("…"))

    def test_attached_body_and_comments_dropped(self):
        rel = {"issues": [{"number": 1, "title": "fix: a", "body": "why: w", "comments": []},
                          {"number": 2, "title": "fix: b", "body": "", "comments": [{"body": "nothing"}]}], "prs": []}
        Releases(Owner()).attach_proofs(rel)
        self.assertEqual(rel["issues"][0]["reason"], ["why: w"])
        self.assertNotIn("reason", rel["issues"][1])
        self.assertTrue(all("body" not in i and "comments" not in i for i in rel["issues"]))


if __name__ == "__main__":
    unittest.main()
