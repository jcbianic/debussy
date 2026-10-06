import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.support import tmp_home
import release_steps as RS


class Frontmatter(unittest.TestCase):
    def test_no_block_or_unterminated(self):
        self.assertEqual(RS.frontmatter("hello"), ({}, "hello"))
        text = "---\nfrom: director\nbody without a closing line"
        self.assertEqual(RS.frontmatter(text), ({}, text))

    def test_fields(self):
        text = "---\nfrom: director # who\nthread: \"grill-1.3.11\"\nanswer: 'B'\nnot a field\n---\n\nBody\n"
        self.assertEqual(RS.frontmatter(text),
                         ({"from": "director", "thread": "grill-1.3.11", "answer": "B"}, "Body"))


def q(qid, stakes="high"):
    return {"id": qid, "stakes": stakes}


def a(answer, handled=True):
    return {"answer": answer, "at": "", "handled": handled}


class GrillGate(unittest.TestCase):
    def test_waived(self):
        g = RS.grill_gate(None, {}, waived="built before the gate")
        self.assertEqual((g["open"], g["waived"]), (True, "built before the gate"))

    def test_no_grill(self):
        self.assertEqual(RS.grill_gate(None, {}),
                         {"open": False, "reason": "pas encore de grill", "unanswered": [], "pending": []})

    def test_high_stakes_need_a_settled_handled_answer(self):
        doc = {"questions": [q("q1"), q("q2"), q("q3"), q("q4"), q("q5"), q("q6", "low"), "junk", {"stakes": "high"}]}
        ans = {"q1": a("A"), "q2": a("later"), "q3": a("dig"), "q5": a("B", handled=False)}
        g = RS.grill_gate(doc, ans)
        self.assertFalse(g["open"])
        self.assertEqual((g["unanswered"], g["pending"]), (["q2", "q3", "q4"], ["q5"]))
        self.assertIn("q2, q3, q4", g["reason"])
        self.assertIn("q5", g["reason"])

    def test_all_settled(self):
        g = RS.grill_gate({"questions": [q("q1"), q("q2", "low")]}, {"q1": a("agree")})
        self.assertEqual((g["open"], g["reason"]), (True, ""))


class GrillAnswer(unittest.TestCase):
    Q = {"id": "q1", "theme": "scope", "question": "Ship?", "approach": "Ship now",
         "recommendation": {"key": "A", "text": "Do A"}, "owner": "tech",
         "options": [{"key": "A", "label": "Ship now"}, {"key": "B", "label": "Wait"}]}

    def setUp(self):
        self.home = tmp_home(self)
        (self.home / "departments/roster.json").write_text(json.dumps(
            {"departments": [{"id": "product"}, {"id": "tech"}, {"id": "governor"}]}))

    def answer(self, choice, note="", **q):
        return RS.grill_answer("1.3.11", self.Q | q, choice, note)

    def test_option(self):
        meta, body = self.answer("A")
        self.assertEqual(meta, {"to": "product", "grill": "1.3.11", "question": "q1", "answer": "A", "release": "1.3.11"})
        self.assertIn("**A** — Ship now", body)
        self.assertIn("Recommandation A : Do A", body)
        self.assertIn("Applique-la au plan de la release", body)
        self.assertIn("Porteur de la question : tech.", body)

    def test_agree_and_later_go_to_product(self):
        for choice, head in (("agree", "**D'accord**"), ("later", "**Plus tard**")):
            with self.subTest(choice=choice):
                meta, body = self.answer(choice)
                self.assertEqual(meta["to"], "product")
                self.assertIn(head, body)

    def test_other_needs_a_note(self):
        with self.assertRaises(ValueError):
            self.answer("other")
        _, body = self.answer("other", note="do C")
        self.assertIn("**Autrement**", body)
        self.assertIn("Note : do C", body)

    def test_signed(self):
        _, body = RS.grill_answer("1.3.11", self.Q, "agree", "because", signed="Réponse autonome (juge Opus)")
        self.assertIn("Réponse autonome (juge Opus) : because", body)

    def test_dig_goes_to_the_owner(self):
        meta, body = self.answer("dig")
        self.assertEqual(meta["to"], "tech")
        self.assertIn("**À creuser.**", body)

    def test_owner_governor_or_unknown_is_product(self):
        for owner in ("governor", "nobody", ""):
            with self.subTest(owner=owner):
                meta, body = self.answer("dig", owner=owner)
                self.assertEqual(meta["to"], "product")
                self.assertNotIn("Porteur", body)

    def test_no_roster_is_product(self):
        (self.home / "departments/roster.json").unlink()
        self.assertEqual(self.answer("dig")[0]["to"], "product")

    def test_unknown_choice(self):
        for choice in ("Z", "C", ""):
            with self.subTest(choice=choice), self.assertRaises(ValueError):
                self.answer(choice)


class Messages(unittest.TestCase):
    def test_answers_latest_wins(self):
        msgs = [{"grill": "1.3.11", "question": "q1", "answer": "later", "at": "t1"},
                {"grill": "1.3.11", "question": "q1", "answer": "A", "at": "t2", "handled": True},
                {"grill": "1.3.12", "question": "q1", "answer": "B"},
                {"grill": "1.3.11", "answer": "x"}]
        self.assertEqual(RS.answers(msgs, "grill", "1.3.11", "question"),
                         {"q1": {"answer": "A", "at": "t2", "handled": True}})

    def test_conversation(self):
        msgs = [{"thread": "grill-1.3.11", "who": "director", "to": "product", "at": "t1", "body": "hello", "file": "f1"},
                {"thread": "grill-1.3.11-20261003-001010", "who": "guildery", "from": "product", "to": "tech",
                 "body": "reply", "file": "f2"},
                {"thread": "grill-1.3.110", "who": "director", "body": "other release", "file": "f3"},
                {"thread": "grill-1x3x11", "who": "director", "body": "dots are literal", "file": "f4"},
                {"thread": "grill-1.3.11-extra", "who": "director", "body": "not a stamp", "file": "f5"}]
        self.assertEqual(RS.conversation(msgs, "grill-1.3.11"),
                         "[Director, t1]\nhello\n\n[product → tech, f2]\nreply\n")


class LinkedIssues(unittest.TestCase):
    def test_sources(self):
        p = {"number": 2041, "closingIssuesReferences": [{"number": 1948}],
             "body": "Closes #1952, fixes #2041 and refs #7. Mentions #99 alone.", "headRefName": "2004-fix-thing"}
        self.assertEqual(RS.linked_issues(p), [7, 1948, 1952, 2004])

    def test_short_branch_prefix_ignored(self):
        self.assertEqual(RS.linked_issues({"headRefName": "12-x"}), [])


class Names(unittest.TestCase):
    def test_version_never_a_topic(self):
        self.assertTrue(RS.VERSION.fullmatch("1.3.11"))
        for name in ("topic-foo", "a/b", "x" * 41):
            with self.subTest(name=name):
                self.assertIsNone(RS.VERSION.fullmatch(name))

    def test_topic(self):
        self.assertTrue(RS.TOPIC.fullmatch("topic-foo-2"))
        for name in ("topic-Foo", "topic-foo-", "topic-", "1.3.11"):
            with self.subTest(name=name):
                self.assertIsNone(RS.TOPIC.fullmatch(name))


class StepWorktree(unittest.TestCase):
    """worktree(): a release's key takes release/<x.y.z>, an auto lot's key
    auto-<lot> takes auto/<lot> (bin/tick's sync of an auto lot, bin/straighten)."""

    def git(self, *args, cwd):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "init.defaultBranch=main",
                               *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    def setUp(self):
        root = Path(tempfile.mkdtemp(prefix="guildery-test-"))
        self.addCleanup(shutil.rmtree, root, True)
        self.git("init", "-q", "--bare", "origin.git", cwd=root)
        self.checkout = root / "inklyne"
        self.git("clone", "-q", str(root / "origin.git"), str(self.checkout), cwd=root)
        self.heads = {}
        self.git("commit", "-q", "--allow-empty", "-m", "main", cwd=self.checkout)
        self.git("push", "-q", "origin", "HEAD:refs/heads/main", cwd=self.checkout)
        for br in ("release/1.3.13", "auto/2026-10-05", "auto/2026-10-05-2"):
            self.git("commit", "-q", "--allow-empty", "-m", br, cwd=self.checkout)
            self.git("push", "-q", "origin", f"HEAD:refs/heads/{br}", cwd=self.checkout)
            self.heads[br] = self.git("rev-parse", "HEAD", cwd=self.checkout)

    def test_key_picks_its_branch(self):
        for key, br in (("1.3.13", "release/1.3.13"), ("auto-2026-10-05", "auto/2026-10-05"),
                        ("auto-2026-10-05-2", "auto/2026-10-05-2")):
            with self.subTest(key=key):
                self.assertEqual(RS.branch(key), br)
                wt, head = RS.worktree(str(self.checkout), key, f"straighten-{key}")
                self.assertEqual(head, self.heads[br])
                self.assertEqual(self.git("rev-parse", "HEAD", cwd=wt), self.heads[br])

    def test_lot_worktree_moves_to_the_rebased_head(self):
        key = "auto-2026-10-05"
        RS.worktree(str(self.checkout), key, f"sync-{key}")
        self.git("commit", "-q", "--allow-empty", "-m", "rebased", cwd=self.checkout)
        new = self.git("rev-parse", "HEAD", cwd=self.checkout)
        self.git("push", "-q", "-f", "origin", "HEAD:refs/heads/auto/2026-10-05", cwd=self.checkout)
        wt, head = RS.worktree(str(self.checkout), key, f"sync-{key}")
        self.assertEqual((head, self.git("rev-parse", "HEAD", cwd=wt)), (new, new))
