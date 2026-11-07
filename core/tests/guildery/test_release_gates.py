"""release_gates: the grill and shape gates' rule, through its interface (inputs injected, nothing read)."""
import sys
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))

from guildery.domain import release_gates as G  # noqa: E402

LATE = G.SHAPE_GATE_SINCE + timedelta(days=1)
EARLY = G.SHAPE_GATE_SINCE - timedelta(days=1)
OPEN_SHAPE = lambda: {"reason": "", "unshaped": [], "blocked": []}   # noqa: E731


def a(answer="A", handled=True):
    return {"answer": answer, "at": "", "handled": handled}


class ShapeGate(unittest.TestCase):
    def test_a_scope_validated_before_the_gate_or_never_is_not_concerned(self):
        for v in (EARLY, None, G.SHAPE_GATE_SINCE):
            self.assertEqual(G.shape_gate(v, [1], {}, None, {})["applies"], False)
        out = G.shape_gate(EARLY, [1], {}, None, {})
        self.assertEqual((out["open"], out["reason"], out["validated"]), (True, "", EARLY.isoformat()))

    def test_unreadable_issues_close_the_gate_with_its_message(self):
        out = G.shape_gate(LATE, None, {}, None, {})
        self.assertEqual((out["open"], out["reason"]), (False, "issues ouvertes du milestone illisibles (GitHub)"))

    def test_an_issue_without_a_verdict_is_unshaped_and_a_pass_opens(self):
        out = G.shape_gate(LATE, [1, 2], {1: "PASS"}, None, {})
        self.assertEqual((out["open"], out["reason"], out["unshaped"]), (False, "sans shape : #2", [2]))
        self.assertTrue(G.shape_gate(LATE, [1], {1: "PASS"}, None, {})["open"])

    def test_a_blocked_issue_stays_blocked_until_a_citing_question_is_settled_and_handled(self):
        doc = {"questions": [{"id": "q1", "refs": ["7"]}, {"id": "q2", "question": "et #8 ?"}, "junk", {"stakes": "high"}]}
        v = {7: "BLOCKED", 8: "BLOCKED", 9: "BLOCKED"}
        out = G.shape_gate(LATE, [7, 8, 9], v, doc, {"q1": a("A"), "q2": a("later")})
        self.assertEqual((out["blocked"], out["reason"]), ([8, 9], "bloquées hors grill : #8, #9"))
        out = G.shape_gate(LATE, [7, 8], {7: "BLOCKED", 8: "BLOCKED"}, doc, {"q1": a("A", handled=False), "q2": a("A")})
        self.assertEqual(out["blocked"], [7])

    def test_both_reasons_join_with_a_semicolon(self):
        out = G.shape_gate(LATE, [1, 2], {2: "BLOCKED"}, None, {})
        self.assertEqual(out["reason"], "sans shape : #1 ; bloquées hors grill : #2")

    def test_grid_verdicts_read_the_lines_the_latest_winning(self):
        v = G.grid_verdicts("GRID #1: PASS\n- `GRID #2: BLOCKED (why)`\nGRID #3 PASS\n> **GRID #4:** PASS\n")
        self.assertEqual(v, {1: "PASS", 2: "BLOCKED"})
        self.assertEqual(G.grid_verdicts("GRID #1: BLOCKED\n", v)[1], "BLOCKED")

    def test_cites_looks_at_refs_and_whole_numbers_in_the_text(self):
        self.assertTrue(G.cites({"refs": [5, "x"]}, 5))
        self.assertTrue(G.cites({"context": "voir #5."}, 5))
        self.assertFalse(G.cites({"question": "voir #55"}, 5))


class GrillGate(unittest.TestCase):
    def gate(self, doc, ans=None, waived="", shape=OPEN_SHAPE):
        return G.grill_gate(doc, ans or {}, waived, shape)

    def test_a_waiver_opens_without_asking_the_shape(self):
        def boom():
            raise AssertionError("not asked")
        self.assertEqual(self.gate(None, waived="r", shape=boom),
                         {"open": True, "reason": "", "waived": "r", "unanswered": [], "pending": []})

    def test_no_grill_is_closed(self):
        self.assertEqual(self.gate(None), {"open": False, "reason": "pas encore de grill", "unanswered": [], "pending": []})

    def test_high_stakes_questions_need_a_settling_answer_product_handled(self):
        doc = {"questions": [{"id": "q1", "stakes": "high"}, {"id": "q2", "stakes": "high"}, {"id": "q3", "stakes": "high"},
                             {"id": "q4", "stakes": "low"}, {"stakes": "high"}]}
        out = self.gate(doc, {"q2": a("dig"), "q3": a("A", handled=False)})
        self.assertEqual((out["unanswered"], out["pending"], out["open"]), (["q1", "q2"], ["q3"], False))
        self.assertEqual(out["reason"], "questions à enjeu fort sans réponse tranchée : q1, q2 ; réponse pas encore appliquée par Product : q3")
        self.assertTrue(self.gate(doc, {"q1": a(), "q2": a("no"), "q3": a()})["open"])

    def test_the_shape_gate_joins_the_reason(self):
        shape = lambda: {"reason": "sans shape : #1", "unshaped": [1], "blocked": []}   # noqa: E731
        out = self.gate({"questions": []}, shape=shape)
        self.assertEqual((out["open"], out["reason"], out["unshaped"], out["blocked"]), (False, "sans shape : #1", [1], []))
        out = self.gate({"questions": [{"id": "q", "stakes": "high"}]}, shape=shape)
        self.assertEqual(out["reason"], "questions à enjeu fort sans réponse tranchée : q ; sans shape : #1")


if __name__ == "__main__":
    unittest.main()
