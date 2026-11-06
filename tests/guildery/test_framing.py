"""guildery.domain.framing: the framing rules (moved from bin/lib/framing_check.py) and card_faults, the orchestrated card's document."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import framing as F  # noqa: E402

CARD = "2026-11-04-d1"
THEMES = {"console", "process"}


def question(**over):
    q = {"id": "portee", "text": "Quelle portée ?", "options": [{"id": "a", "label": "Étroite"}, {"id": "b", "label": "Large"}],
         "recommendation": {"option": "a", "why": "plus sûr"}}
    return q | over


def proposal(**over):
    p = {"id": CARD, "kind": "ux", "title": "Show the journal", "problem": "p" * 300, "evidence": ["e" * 220, "f" * 220],
         "change": "c" * 400, "files": ["console2/app/pages/index.vue"], "expected_effect": "x" * 200, "size": "S", "risk": "r" * 250,
         "theme": "console", "scope": "instance", "proof": {"types": ["smoke"], "screens": []}}
    for k, v in over.items():
        if v is None:
            p.pop(k)
        else:
            p[k] = v
    return p


def doc(*props):
    return {"framed_at": "2026-11-04", "source": "director", "proposals": list(props or [proposal()])}


class CardFaults(unittest.TestCase):
    def faults(self, d=None, card=CARD):
        return F.card_faults(doc() if d is None else d, card, THEMES)

    def test_conform_card_is_valid(self):
        self.assertEqual(self.faults(), [])
        self.assertEqual(self.faults(doc(proposal(proof=None, scope="module:verify", questions=[question()]))), [])

    def test_exactly_one_proposal_with_the_card_id(self):
        self.assertEqual(self.faults(doc(proposal(), proposal())), ["proposals: exactly one proposal"])
        self.assertEqual(self.faults({"proposals": []}), ["proposals: exactly one proposal"])
        self.assertEqual(self.faults([]), ["proposals: exactly one proposal"])
        self.assertEqual(self.faults(doc(proposal(id="2026-11-04-d2"))), [f"id: not {CARD}"])

    def test_theme_must_be_known(self):
        self.assertEqual(self.faults(doc(proposal(theme="nope"))), ["theme: not a known theme"])
        self.assertEqual(self.faults(doc(proposal(theme=None))), ["theme: not a known theme"])

    def test_files_on_ice_refused_console2_allowed(self):
        self.assertEqual(len(self.faults(doc(proposal(files=["bin/console"])))), 1)
        self.assertEqual(len(self.faults(doc(proposal(files=["bridge/console/app.js"])))), 1)
        self.assertEqual(self.faults(doc(proposal(files=["bin/console2", "console2/app/pages/index.vue"]))), [])
        self.assertTrue(F.on_ice("bin/console") and F.on_ice("bridge/console/x") and not F.on_ice("bin/console2"))
        self.assertIn("files: a non-empty list of paths", self.faults(doc(proposal(files=[]))))
        self.assertIn("files: a non-empty list of paths", self.faults(doc(proposal(files=[3]))))

    def test_kind_size_scope_title(self):
        self.assertEqual(self.faults(doc(proposal(kind="bug"))), ["kind: one of process|ux"])
        self.assertEqual(self.faults(doc(proposal(size="XL"))), ["size: one of S|M|L"])
        self.assertEqual(self.faults(doc(proposal(scope="everywhere"))), ["scope: instance, core or module:<id>"])
        self.assertEqual(self.faults(doc(proposal(scope="module:"))), ["scope: instance, core or module:<id>"])
        self.assertEqual(self.faults(doc(proposal(title="t" * 81))), ["title: 81 > 80"])
        self.assertEqual(self.faults(doc(proposal(title=" "))), ["title: missing"])

    def test_proof_shape(self):
        for bad in ({"types": "smoke", "screens": []}, {"types": []}, "smoke", {"types": [1], "screens": []}):
            self.assertEqual(self.faults(doc(proposal(proof=bad))), ["proof: {types: [str], screens: [str]}"])

    def test_design_is_an_optional_boolean(self):
        for ok in (True, False):
            self.assertEqual(self.faults(doc(proposal(design=ok))), [])
        self.assertEqual(self.faults(doc(proposal())), [])
        for bad in ("oui", 1, 0):
            self.assertEqual(self.faults(doc(proposal(design=bad))), ["design: a boolean"])

    def test_minimal_is_an_optional_boolean(self):
        for ok in (True, False):
            self.assertEqual(self.faults(doc(proposal(minimal=ok))), [])
        self.assertEqual(self.faults(doc(proposal())), [])
        for bad in ("oui", 1, 0):
            self.assertEqual(self.faults(doc(proposal(minimal=bad))), ["minimal: a boolean"])

    def test_questions_and_text_limits_follow(self):
        qs = [question(), question(id="b"), question(id="c"), question(id="d")]
        self.assertEqual(self.faults(doc(proposal(questions=qs))), F.question_faults(qs))
        one = [question(options=[{"id": "a", "label": "x"}])]
        self.assertEqual(self.faults(doc(proposal(questions=one))), F.question_faults(one))
        self.assertEqual(self.faults(doc(proposal(problem="p" * 301))), ["problem: 301 > 300"])


class ProductCardFaults(unittest.TestCase):
    """A card armed for a context (a product) needs no theme nor scope; its proofs are the context's, not the Guildery's."""
    PRODUCT = {"tests-verts", "planche"}

    def faults(self, p, **kw):
        return F.card_faults(doc(p), CARD, THEMES, **({"context": "inklyne", "proof_ids": self.PRODUCT} | kw))

    def test_no_theme_nor_scope_needed_with_a_context(self):
        p = proposal(theme=None, scope=None, proof={"types": ["tests-verts"], "screens": []})
        self.assertEqual(self.faults(p), [])
        self.assertEqual(F.card_faults(doc(p), CARD, THEMES), ["theme: not a known theme", "scope: instance, core or module:<id>"])

    def test_a_proof_type_must_be_the_contexts(self):
        p = proposal(theme=None, scope=None, proof={"types": ["tests-verts", "smoke"], "screens": []})
        self.assertEqual(self.faults(p), ["proof.types: smoke is not a proof of this context"])
        self.assertEqual(self.faults(p, proof_ids={"tests-verts", "smoke"}), [])

    def test_the_other_rules_stay(self):
        self.assertEqual(self.faults(proposal(theme=None, scope=None, size="XL", files=["bin/console"])),
                         ["files[1]: bin/console is on ice (console v1)", "size: one of S|M|L",
                          "proof.types: smoke is not a proof of this context"])


class MovedRules(unittest.TestCase):
    """The rules are what bin/lib/framing_check.py had (its own tests, tests/lib/test_framing_check.py, run unchanged)."""

    def test_faults_limits(self):
        self.assertEqual(F.faults(proposal()), [])
        self.assertEqual(F.faults(proposal(problem="p" * 301, risk=None)), ["problem: 301 > 300", "risk: missing"])
        self.assertEqual(F.faults(proposal(evidence=["a"])), ["evidence: 1 lines, 2 to 4"])
        self.assertEqual(F.faults(proposal(evidence="a")), ["evidence: missing"])

    def test_question_faults(self):
        self.assertEqual(F.question_faults([question()]), [])
        self.assertEqual(F.question_faults([]), ["questions: a list of 1 to 3 objects"])
        self.assertEqual(F.question_faults([question(id="A")]), ["questions[1].id: missing or not [a-z0-9][a-z0-9_-]{0,31}"])
        self.assertEqual(F.question_faults([question(options=[{"id": "a", "label": "x"}])]),
                         ["questions[1].options: a list of 2 to 4 objects", "questions[1].recommendation.option: not one of the options"])
        self.assertEqual(F.question_faults([question(), question()]), ["questions[2].id: portee twice"])
        self.assertEqual(F.question_faults([question(recommendation={"option": "z", "why": "w"})]),
                         ["questions[1].recommendation.option: not one of the options"])


if __name__ == "__main__":
    unittest.main()
