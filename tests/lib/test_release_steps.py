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

    def test_no_needs_no_note_and_goes_to_product(self):
        meta, body = self.answer("no")
        self.assertEqual((meta["to"], meta["answer"]), ("product", "no"))
        self.assertIn("**Non** : on ne fait pas ce que la question propose", body)
        self.assertIn("Retire-le du plan de la release", body)
        self.assertNotIn("Applique-la", body)
        self.assertIn("Porteur de la question : tech.", body)
        self.assertIn("Note : déjà sortie", self.answer("no", note="déjà sortie")[1])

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


class CloseNext(unittest.TestCase):
    """close_next (improve-2026-10-08-d18): the Livraison's first condition not
    held, in the order a) PRs onto the release, b) the notes, c) the review,
    d) main and the PR to main, e) the final make ci on the head."""
    V, HEAD = "1.3.14", "a" * 40

    def facts(self, **kw):
        f = {"head": self.HEAD, "prs_onto": [], "notes": {"missing": [], "last": "n" * 40, "after": []},
             "notes_left": [], "notes_request": None, "notes_work": [],
             "review": {"findings": []}, "blockers": [], "behind_main": False,
             "to_main": {"number": 2400, "isDraft": False, "mergeable": "MERGEABLE"},
             "results": [], "pending": []}
        return f | kw

    def next(self, **kw):
        return RS.close_next(self.V, self.facts(**kw))

    def run_(self, status, sha=None, **kw):
        return {"id": f"1-release-{self.V}-{(sha or self.HEAD)[:8]}", "sha": sha or self.HEAD, "status": status} | kw

    def test_all_held_asks_the_make_ci(self):
        n = self.next()
        self.assertEqual((n["step"], n["action"], n["key"]), ("e", "ci", "ci"))

    def test_a_pr_open_onto_the_release_waits(self):
        n = self.next(prs_onto=[2410])
        self.assertEqual((n["step"], n["action"]), ("a", None))
        self.assertIn("#2410", n["why"])
        self.assertEqual(self.next(prs_onto=None)["step"], "a")   # gh failed: no gesture on a guess

    def test_b_notes_absent_or_late_are_asked(self):
        late = [{"sha": "c" * 40, "pr": 2369, "subject": "fix(x): y (#2369)"}, {"sha": "d" * 40, "pr": None, "subject": "z"}]
        n = self.next(notes={"missing": ["v1.3.14.en.md"], "last": "", "after": []})
        self.assertEqual((n["step"], n["action"], n["key"]), ("b", "notes", "notes"))
        self.assertEqual(n["what"], "notes absentes (v1.3.14.en.md)")
        n = self.next(notes={"missing": [], "last": "n" * 40, "after": late}, notes_left=late)
        self.assertEqual((n["action"], n["what"]), ("notes", "changements non couverts #2369, dddddddd"))

    def test_b_commits_he_said_covered_hold_nothing(self):
        late = [{"sha": "c" * 40, "pr": 2369, "subject": "s"}]
        n = self.next(notes={"missing": [], "last": "n" * 40, "after": late}, notes_left=[])
        self.assertEqual(n["action"], "ci")

    def test_b_a_request_on_this_head_or_open_notes_work_waits(self):
        late = {"notes": {"missing": ["v1.3.14.md"], "last": "n" * 40, "after": []}}
        asked = {"at": "2026-10-08T10:00:00Z", "last": "n" * 40, "head": self.HEAD}
        self.assertEqual(self.next(**late, notes_request=asked)["action"], None)
        # Asked on another head, or before the notes' last edit: asked again.
        for req in (asked | {"head": "b" * 40}, asked | {"last": "o" * 40}, {"at": "x", "last": "n" * 40}):
            with self.subTest(req=req):
                self.assertEqual(self.next(**late, notes_request=req)["action"], "notes")
        n = self.next(**late, notes_work=[2262])
        self.assertEqual((n["step"], n["action"]), ("b", None))
        self.assertIn("#2262", n["why"])
        self.assertEqual(self.next(**late, notes_work=None)["action"], None)   # gh failed
        self.assertEqual(self.next(notes={"error": "git ls-tree: bad object"})["step"], "b")

    def test_c_review_absent_or_blocker_not_accepted_waits(self):
        self.assertEqual(self.next(review=None)["step"], "c")
        n = self.next(blockers=["f13"])
        self.assertEqual((n["step"], n["action"]), ("c", None))
        self.assertIn("f13", n["why"])

    def test_d_behind_main_draft_or_conflict_waits(self):
        tm = self.facts()["to_main"]
        for kw in ({"behind_main": True}, {"behind_main": None}, {"to_main": None},
                   {"to_main": tm | {"isDraft": True}}, {"to_main": tm | {"mergeable": "CONFLICTING"}}):
            with self.subTest(kw=kw):
                n = self.next(**kw)
                self.assertEqual((n["step"], n["action"]), ("d", None))
        self.assertEqual(self.next(to_main=tm | {"mergeable": "UNKNOWN"})["action"], "ci")   # GitHub still computing

    def test_e_a_run_queued_running_or_answered_on_the_head_holds(self):
        self.assertEqual(self.next(pending=[{"id": "q", "release": self.V, "sha": "b" * 40}])["action"], None)
        n = self.next(results=[self.run_("red")])   # red is the governor's round, never relaunched here
        self.assertEqual((n["action"], n["step"]), (None, "e"))
        # The queue's green pushes the metrics row: its commit is the new head, answered.
        n = self.next(results=[self.run_("green", sha="p" * 40, ledger_commit=self.HEAD)])
        self.assertEqual((n["step"], n["action"]), ("done", None))
        # A run of an older head says nothing of this one.
        self.assertEqual(self.next(results=[self.run_("green", sha="b" * 40)])["action"], "ci")

    def test_e_an_answer_that_is_no_test_result_is_relaunched_once(self):
        # error, a worker's refusal (a PR opened then closed while it waited), stale, a green
        # whose ledger row wasn't pushed: nothing moves the head, so one relaunch, then hold.
        for status, kw in (("error", {}), ("refused", {}), ("stale", {}), ("green", {"ledger_commit": None})):
            with self.subTest(status=status):
                n = self.next(results=[self.run_(status, **kw)])
                self.assertEqual((n["action"], n["key"]), ("ci", "ci-retry"))
                n = self.next(results=[self.run_(status, **kw), self.run_(status, **kw)])
                self.assertEqual((n["step"], n["action"]), ("e", None))
                self.assertIn("2 runs", n["why"])

    def test_order_first_condition_not_held_wins(self):
        late = {"notes": {"missing": ["v1.3.14.md"], "last": "", "after": []}}
        everything = dict(prs_onto=[1], **late, blockers=["f1"], behind_main=True)
        self.assertEqual(self.next(**everything)["step"], "a")
        self.assertEqual(self.next(**everything | {"prs_onto": []})["step"], "b")
        self.assertEqual(self.next(blockers=["f1"], behind_main=True)["step"], "c")
        self.assertEqual(self.next(behind_main=True, pending=[{"id": "q"}])["step"], "d")


class Stacked(unittest.TestCase):
    """stacked (improve-2026-10-25-d4, bin/console's stacked_prs before it): a
    branch's open PRs, then those whose base is the head of a PR already in,
    each with the PR it stacks on."""
    BR = "release/1.5.0"

    @staticmethod
    def pr(n, base, head):
        return {"number": n, "baseRefName": base, "headRefName": head}

    def read(self, prs):
        return [(p["number"], on) for p, on in RS.stacked(self.BR, prs)]

    def test_a_pr_onto_the_branch(self):
        self.assertEqual(self.read([self.pr(2478, self.BR, "2478-a")]), [(2478, None)])

    def test_a_pr_on_the_head_of_another_two_levels_up(self):
        # 1.5.0, 25/10: #2534 → #2492 → #2488 → #2481 → #2478 → release/1.5.0, listed in any order
        prs = [self.pr(2492, "2481-b", "2492-c"), self.pr(2481, "2478-a", "2481-b"), self.pr(2478, self.BR, "2478-a")]
        self.assertEqual(self.read(prs), [(2478, None), (2481, 2478), (2492, 2481)])

    def test_an_unknown_base_is_out(self):
        prs = [self.pr(2478, self.BR, "2478-a"), self.pr(2600, "feat-x", "2600-y"), self.pr(2601, "2600-y", "2601-z"),
               self.pr(2700, "main", "2700-w")]
        self.assertEqual(self.read(prs), [(2478, None)])


class ReleasePrs(unittest.TestCase):
    """release_prs (improve-2026-10-25-d1): a release's PRs read by its branch,
    not in a window of the latest created PRs, with release-moves.json's moves.
    gh is simulated: `pr list` sorts by creation and cuts at --limit, as
    GitHub does; `pr view N` answers one PR."""
    BR, OTHER = "release/1.4.6", "release/1.4.5"

    def setUp(self):
        def pr(n, base, created, state="MERGED"):
            return {"number": n, "title": f"t{n}", "baseRefName": base, "state": state, "createdAt": created}
        self.prs = {p["number"]: p for p in [pr(1967, self.BR, "2026-09-28"), pr(2673, self.OTHER, "2026-10-18"),
                                             pr(2700, self.BR, "2026-10-19"), pr(2701, self.BR, "2026-10-19", "OPEN")]}
        for n in range(3000, 3250):   # 250 PRs created since, elsewhere: #1967 is long out of the latest 200
            self.prs[n] = pr(n, "main", "2026-10-24")
        self.fail, self.views = set(), []

    def gh(self, *args):
        a = list(args)
        if a[:2] == ["pr", "view"]:
            n = int(a[2])
            self.views.append(n)
            if n in self.fail:
                raise RuntimeError("gh pr view: HTTP 502")
            return dict(self.prs[n])
        state = a[a.index("--state") + 1]
        base = a[a.index("--base") + 1] if "--base" in a else None
        got = [p for p in self.prs.values() if (base is None or p["baseRefName"] == base)
               and (state == "all" or p["state"] == state.upper())]
        got.sort(key=lambda p: p["createdAt"], reverse=True)
        return [dict(p) for p in got[:int(a[a.index("--limit") + 1])]]

    def read(self, moves, br=BR, state="merged", **kw):
        return [p["number"] for p in RS.release_prs(self.gh, "o/r", br, state, "number,title", moves, **kw)]

    def test_a_pr_created_long_before_its_merge_is_seen(self):
        self.assertEqual(self.read({}), [2700, 1967])
        self.assertEqual(self.read({}, state="all"), [2701, 2700, 1967])

    def test_a_pr_moved_under_the_branch_is_read_by_number_once(self):
        moves = {"2673": self.BR, "1967": self.BR}   # #1967's base is the branch already: not read again
        self.assertEqual(self.read(moves), [2700, 2673, 1967])
        self.assertEqual(self.views, [2673])
        self.assertEqual(self.read(moves, br=self.OTHER), [])   # filed under 1.4.6, not under its base

    def test_a_pr_of_the_branch_moved_elsewhere_is_not_in_it(self):
        self.assertEqual(self.read({"1967": "release/1.5.0"}), [2700])

    def test_only_a_merged_pr_is_taken_from_the_moves(self):
        self.prs[2673]["state"] = "CLOSED"
        self.assertEqual(self.read({"2673": self.BR}), [2700, 1967])

    def test_a_failed_read_of_a_moved_pr_keeps_its_last_row_or_misses_it(self):
        moves, kept = {"2673": self.BR}, {}
        self.fail.add(2673)
        self.assertEqual(self.read(moves, kept=kept), [2700, 1967])   # no row yet: missing, nothing raised
        self.fail.clear()
        self.assertEqual(self.read(moves, kept=kept, keep_s=3600), [2700, 2673, 1967])
        self.assertEqual(self.read(moves, kept=kept, keep_s=3600), [2700, 2673, 1967])
        self.assertEqual(self.views, [2673, 2673])   # kept an hour: not read again
        self.fail.add(2673)
        self.assertEqual(self.read(moves, kept=kept, keep_s=0), [2700, 2673, 1967])   # stale, unreadable: the last row
        self.assertEqual(self.views, [2673, 2673, 2673])
