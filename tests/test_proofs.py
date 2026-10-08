"""operating/proofs.json (proposal 2026-10-06-d2): the proofs catalogue, an
issue's `preuve:` line read against it, the hints that stand in for a missing
line (bin/console demo_due), and a PR's proof from its issues'."""
import json
import unittest
from unittest import mock

from tests.support import ROOT, load_script, tmp_home

CONSOLE = load_script("console")
CAT = CONSOLE.PROOFS_BUILTIN


class TrackedFile(unittest.TestCase):
    def test_valid(self):
        CONSOLE.proofs_check(json.loads((ROOT / "operating/proofs.json").read_text()))


class Loader(unittest.TestCase):
    def setUp(self):
        self.file = tmp_home(self) / "operating/proofs.json"

    def load(self, content):
        if content is not None:
            self.file.write_text(content if isinstance(content, str) else json.dumps(content))
        with mock.patch("sys.stderr"):
            return CONSOLE.load_proofs(self.file)

    def test_a_valid_file_is_used_without_its_doc(self):
        doc = {"_doc": "x", "version": 1, "axes": {"thème": ["clair"]}, "defaults": {"thème": "clair"},
               "types": [{"id": "t", "label": "T", "for": ["inklyne"], "when": "w", "how": "h", "axes": False, "required": True}]}
        self.assertEqual(self.load(doc), {k: v for k, v in doc.items() if k != "_doc"})

    def test_absent_or_invalid_gives_the_builtin(self):
        t = {"id": "t", "label": "T", "for": ["inklyne"], "when": "w", "how": "h", "axes": False, "required": False}
        base = {"version": 1, "axes": {"thème": ["clair", "sombre"]}, "defaults": {"thème": "clair"}, "types": [t]}
        bad = [None, "", "{", "[]", {**base, "version": 2}, {**base, "defaults": {"thème": "rouge"}},
               {**base, "axes": {"thèmes": ["clair"]}, "defaults": {"thèmes": "clair"}},   # a plural axis can't be read back
               {**base, "axes": {"thème": ["clair sombre"]}, "defaults": {"thème": "clair sombre"}},
               {**base, "types": [t, t]}, {**base, "types": [{**t, "id": "T x"}]}, {**base, "types": [{**t, "for": ["prod"]}]},
               {**base, "types": [{**t, "when": ""}]}, {**base, "types": [{**t, "axes": "oui"}]},
               {**base, "types": [{**t, "suggest": {"files": ["a/"]}}]}, {**base, "types": [{**t, "suggest": {"not_paths": ["("]}}]}]
        for content in bad:
            with self.subTest(content=content):
                self.assertIs(self.load(content), CAT)


class Line(unittest.TestCase):
    def proof(self, body):
        return CONSOLE.proof_of(body, CAT)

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
    """The hints of the starting catalogue keep the former demo_due's rule: a
    title not of type test/chore/refactor/docs/ci/build, and a front app file."""
    def due(self, title, *files):
        return CONSOLE.demo_due({"title": title, "files": [{"path": f} for f in files]})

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
        self.assertEqual(CONSOLE.proof_suggest("feat: x", None, cat=CAT), ["planche"])   # an issue: its title only
        self.assertEqual(CONSOLE.proof_suggest("chore: x", None, cat=CAT), [])
        self.assertEqual(CONSOLE.proof_suggest("chore: x", ["backend/app/migrations/versions/1.py"], cat=CAT),
                         ["migration-aller-retour"])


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
        with mock.patch.object(CONSOLE, "PROOFS", CAT):
            CONSOLE.attach_proofs(rel)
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
        self.assertEqual(CONSOLE.issue_reason(body, [{"body": "why: ignored, the body has one"}]),
                         ["trace: kind: bugfix — why: review f1 blocker.", "Grill 2026-10-02 (Director): option A.",
                          "The layer is off."])
        self.assertEqual(CONSOLE.issue_reason("trace: kind: bugfix\nwhy: w\n"), ["why: w"])   # a trace without why: is not it

    def test_comments_only_without_anything_in_the_body(self):
        comments = [{"body": "why: first"}, {"body": "Done.\ntrace: kind: enabler — why: last"}, {"body": "ok"}]
        self.assertEqual(CONSOLE.issue_reason("Just do it.", comments), ["trace: kind: enabler — why: last"])
        self.assertEqual(CONSOLE.issue_reason("Just do it.", [{"body": "the why of it"}]), [])

    def test_bounded_in_lines_and_characters(self):
        grills = "".join(f"Grill {k} (Director) : g{k}\n" for k in range(6))
        self.assertEqual(len(CONSOLE.issue_reason("why: w\n" + grills)), 4)
        r = CONSOLE.issue_reason("why: " + "a" * 500 + "\n## Problem\n" + "b" * 500)
        self.assertEqual(sum(map(len, r)), 600)
        self.assertTrue(r[1].endswith("…"))

    def test_attached_body_and_comments_dropped(self):
        rel = {"issues": [{"number": 1, "title": "fix: a", "body": "why: w", "comments": []},
                          {"number": 2, "title": "fix: b", "body": "", "comments": [{"body": "nothing"}]}], "prs": []}
        CONSOLE.attach_proofs(rel)
        self.assertEqual(rel["issues"][0]["reason"], ["why: w"])
        self.assertNotIn("reason", rel["issues"][1])
        self.assertTrue(all("body" not in i and "comments" not in i for i in rel["issues"]))



class Card(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        for g, rel in (("HOME", "."), ("LOG", "memory/log")):
            p = mock.patch.object(CONSOLE, g, self.home / rel)
            p.start()
            self.addCleanup(p.stop)

    def test_delivered_files_and_landing_checks(self):
        review = self.home / "bridge/review"
        review.mkdir(parents=True)
        for name in ("improve-2026-10-06-d2.md", "improve-2026-10-06-d2-board.png", "improve-2026-10-06-d20.md",
                     "improve-2026-10-06-d20-x.png", "improve-2026-10-06-d2-src.txt"):
            (review / name).write_text("x")
        (self.home / "memory/log/events/2026-10-06.jsonl").write_text(
            '{"ts":"t1","kind":"land.ok","slug":"improve-2026-10-06-d2","commits":["a"],"checks":["tests: 1"]}\n'
            '{"ts":"t2","kind":"land.ok","slug":"improve-2026-10-06-d2","commits":["b"],"checks":["tests: 2"]}\n')
        out = CONSOLE.improve_proof("2026-10-06-d2", {"types": ["smoke"], "screens": ["self"]}, CONSOLE.last_land_ok())
        self.assertEqual(out["proof"], {"types": ["smoke"], "screens": ["self"]})
        self.assertEqual([f["name"] for f in out["proof_files"]], ["improve-2026-10-06-d2.md", "improve-2026-10-06-d2-board.png"])
        self.assertEqual((out["land"]["commits"], out["land"]["checks"]), (["b"], ["tests: 2"]))
        self.assertNotIn("proof", CONSOLE.improve_proof("2026-10-06-d2", {"types": []}, {}))


if __name__ == "__main__":
    unittest.main()
