import json
import shutil
import subprocess
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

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


class ShapeGate(unittest.TestCase):
    """Shape after the cadrage: a release whose scope was first validated after
    SHAPE_GATE_SINCE is built only once each open issue of its milestone has a
    GRID verdict, a BLOCKED one settled by the grill."""
    V = "1.5.0"

    def setUp(self):
        self.home = tmp_home(self)
        p = mock.patch.dict(RS._MEMO, clear=True)
        p.start()
        self.addCleanup(p.stop)
        self.after = (RS.SHAPE_GATE_SINCE + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.before = (RS.SHAPE_GATE_SINCE - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def validate(self, at, version=V):
        stamp = at.replace("-", "").replace(":", "")[:15]
        (self.home / f"bridge/inbox/processed/{stamp}-director.md").write_text(
            f"---\nfrom: director\nat: {at}\nscope: {version}\nanswer: agree\n---\n\nCadrage validé.\n")

    def shape(self, name, text):
        d = self.home / "bridge/meetings/2026-10-08"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"shape-{name}.md").write_text(text)

    def gate(self, issues, doc=None, ans=None):
        doc = doc or {"version": self.V, "questions": []}
        with mock.patch.object(RS, "open_issues", return_value=issues) as gh:
            g = RS.grill_gate(doc, ans or {})
        return g, gh

    def test_issue_without_verdict_closes(self):
        self.validate(self.after)
        self.shape("a", "## #10\nGRID #10: PASS\n")
        g, _ = self.gate([10, 11])
        self.assertFalse(g["open"])
        self.assertEqual((g["unshaped"], g["reason"]), ([11], "sans shape : #11"))

    def test_pass_opens(self):
        self.validate(self.after)
        self.shape("a", "**`GRID #10: PASS`**\n- `GRID #11: PASS` (debounce)\n")
        g, _ = self.gate([10, 11])
        self.assertEqual((g["open"], g["reason"]), (True, ""))

    def test_blocked_settled_by_an_applied_grill_answer_opens(self):
        self.validate(self.after)
        self.shape("a", "GRID #10: PASS\nGRID #11: BLOCKED (where Esc lands)\n")
        doc = {"version": self.V, "questions": [q("q1", "low") | {"question": "Où va le curseur (#11) ?"},
                                                q("q2", "low") | {"refs": [12]}]}
        for answer, handled, blocked in (("A", True, []), ("A", False, [11]), ("later", True, [11])):
            with self.subTest(answer=answer, handled=handled):
                g, _ = self.gate([10, 11], doc, {"q1": a(answer, handled)})
                self.assertEqual((g["open"], g["blocked"]), (not blocked, blocked))

    def test_blocked_without_a_grill_question_closes(self):
        self.validate(self.after)
        self.shape("a", "GRID #10: PASS\nGRID #11: BLOCKED (placement)\n")
        doc = {"version": self.V, "questions": [q("q1", "low") | {"question": "Et #110 ?", "refs": [111]}]}
        g, _ = self.gate([10, 11], doc, {"q1": a("A")})
        self.assertFalse(g["open"])
        self.assertEqual((g["blocked"], g["reason"]), ([11], "bloquées hors grill : #11"))

    def test_shape_naming_the_issue_without_its_grid_line_does_not_count(self):
        self.validate(self.after)
        self.shape("old", "## Draft 1 (#11)\n\n**GRID: PASS**\n\nGRID #10: PASS\n"
                          "Unlike 1.3.12, where GRID #11: PASS was given, this is reopened.\n")
        g, _ = self.gate([10, 11])
        self.assertEqual((g["open"], g["unshaped"]), (False, [11]))

    def test_latest_shape_wins(self):
        self.validate(self.after)
        self.shape("a", "GRID #11: BLOCKED (placement)\n")
        later = self.home / "bridge/meetings/2026-10-09"
        later.mkdir(parents=True)
        (later / "shape-b.md").write_text("GRID #11: PASS\n")
        self.assertTrue(self.gate([11])[0]["open"])

    def test_release_validated_before_the_gate_is_not_concerned(self):
        self.validate(self.before)
        self.validate(self.after)   # a re-validation after the landing doesn't move it
        g, gh = self.gate([10, 11])
        self.assertEqual((g["open"], g["reason"]), (True, ""))
        gh.assert_not_called()
        self.assertFalse(RS.shape_gate(self.V, issues=[10])["applies"])

    def test_unvalidated_release_and_others_validations_are_not_concerned(self):
        self.validate(self.after, version="1.6.0")
        g, gh = self.gate([10])
        self.assertTrue(g["open"])
        gh.assert_not_called()

    def test_unreadable_milestone_closes(self):
        self.validate(self.after)
        g, _ = self.gate(None)
        self.assertEqual((g["open"], g["reason"]), (False, "issues ouvertes du milestone illisibles (GitHub)"))

    def test_grill_and_shape_reasons_together(self):
        self.validate(self.after)
        g, _ = self.gate([11], {"version": self.V, "questions": [q("q1")]})
        self.assertEqual(g["reason"], "questions à enjeu fort sans réponse tranchée : q1 ; sans shape : #11")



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

    def test_visual_request_is_no_answer(self):
        # « Montre-moi » (bin/console /api/grill/visual, bin/grill scan): the card stays open, the gate closed.
        show = {"grill": "1.4.0", "question": "q6", "visual": "request", "to": "design", "handled": True}
        msgs = [{"grill": "1.4.0", "question": "q5", "answer": "A", "at": "t1", "handled": True},
                show | {"question": "q5"}, show]
        ans = RS.answers(msgs, "grill", "1.4.0", "question")
        self.assertEqual(ans, {"q5": {"answer": "A", "at": "t1", "handled": True}})
        self.assertEqual(RS.grill_gate({"questions": [q("q5"), q("q6")]}, ans)["unanswered"], ["q6"])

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
    def test_version_a_release_or_an_auto_lot(self):
        for name in ("1.3.11", "auto-2026-10-05", "auto-2026-10-05-2"):
            with self.subTest(name=name):
                self.assertTrue(RS.VERSION.fullmatch(name))
        for name in ("--help", "-x", "1.3", "v1.3.10", "topic-foo", "a/b"):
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
