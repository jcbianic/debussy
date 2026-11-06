"""guildery.domain.stage: the stage branch of an orchestrated card (its Go from the journal), classic cards unchanged."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import stage as S  # noqa: E402
from guildery.domain.stage import Stage as St, Verdict as V  # noqa: E402
from tests.guildery import test_stage  # noqa: E402

NOW = datetime(2026, 11, 4, 12, 0, tzinfo=timezone.utc)
ALIVE = S.RunFacts("running", NOW - timedelta(hours=1))
DEAD = S.RunFacts("failed", NOW - timedelta(hours=2), NOW - timedelta(hours=1))


def facts(**kw):
    return S.CardFacts(**({"id": "2026-11-04-d1", "now": NOW, "mode": "orchestrated"} | kw))


GO = {"framed": True, "answer": "go", "answer_at": NOW - timedelta(hours=3)}


class OrchestratedStage(unittest.TestCase):
    def test_table(self):
        for name, kw, want in [
            ("close", {"framed": True, "answer": "close"}, St.CLOSED),
            ("close beats a live orchestrator", {"answer": "close", "orchestrator": ALIVE}, St.CLOSED),
            ("landed", GO | {"landed": True}, St.LANDED),
            ("not framed, orchestrator framing", {"orchestrator": ALIVE}, St.DROPPED),
            ("not framed, question asked", {"orchestrator": ALIVE, "awaiting": "director"}, St.DROPPED),
            ("not framed, orchestrator dead", {"orchestrator": DEAD}, St.DROPPED),
            ("not framed, no orchestrator", {}, St.DROPPED),
            ("framed, awaiting", {"framed": True, "awaiting": "director", "orchestrator": ALIVE}, St.FRAMED),
            ("framed, reframe", {"framed": True, "answer": "reframe"}, St.FRAMED),
            ("framed, later", {"framed": True, "answer": "later"}, St.FRAMED),
            ("go, ready", GO | {"ready": True, "orchestrator": ALIVE}, St.GO_SENT),
            ("go, ready, dead", GO | {"ready": True, "orchestrator": DEAD}, St.GO_SENT),
            ("go, validating", GO | {"awaiting": "director", "validating": True, "orchestrator": ALIVE}, St.VALIDATE),
            ("go, validating but answered", GO | {"awaiting": "", "validating": True, "orchestrator": ALIVE}, St.BUILDING),
            ("go, alive", GO | {"orchestrator": ALIVE}, St.BUILDING),
            ("go, alive, question", GO | {"awaiting": "director", "orchestrator": ALIVE}, St.BUILDING),
            ("go, dead", GO | {"orchestrator": DEAD}, St.GO_SENT),
            ("go, no orchestrator", GO, St.GO_SENT),
        ]:
            with self.subTest(name):
                self.assertEqual(S.stage_of(facts(**kw)), want)

    def test_context_card_keeps_the_pr_override(self):
        pr = S.PrFacts("2026-11-04-d1", "merged", NOW)
        self.assertEqual(S.stage_of(facts(context="tempo", prs=(pr,), **GO, orchestrator=ALIVE)), St.LANDED)
        self.assertEqual(S.stage_of(facts(context="tempo", answer="close", prs=(pr,))), St.CLOSED)

    def test_classic_unchanged(self):
        """test_stage's own table, run with mode='classic' explicit and every orchestrated fact set: same stages."""
        noise = {"mode": "classic", "awaiting": "director", "validating": True, "ready": True, "orchestrator": ALIVE}
        with mock.patch.object(test_stage, "facts", lambda **kw: S.CardFacts(**({"id": "2026-11-02-d1", "now": test_stage.NOW} | kw | noise))):
            test_stage.StageOf("test_table").test_table()

    def test_classic_is_the_default(self):
        self.assertEqual(S.CardFacts(id="x", now=NOW).mode, "classic")
        self.assertEqual(S.stage_of(S.CardFacts(id="x", now=NOW, framed=True, ready=True, awaiting="director", orchestrator=ALIVE)), St.FRAMED)

    def test_step_never_raises_for_a_self_card(self):
        for kw in ({}, {"orchestrator": ALIVE}, {"framed": True}, {"framed": True, "answer": "close"}, GO, GO | {"landed": True},
                   GO | {"ready": True}, GO | {"orchestrator": ALIVE}, GO | {"awaiting": "director", "validating": True}):
            with self.subTest(kw):
                S.step_of(S.stage_of(facts(**kw)))


class OrchestratedVerdicts(unittest.TestCase):
    def allowed(self, **kw):
        return S.allowed_verdicts(facts(**kw))

    def test_by_stage(self):
        self.assertEqual(self.allowed(), {V.CLOSE})                                  # DROPPED
        self.assertEqual(self.allowed(framed=True), set(V))                          # FRAMED
        self.assertEqual(self.allowed(**GO, orchestrator=ALIVE), {V.CLOSE})          # BUILDING
        self.assertEqual(self.allowed(**GO, ready=True), {V.CLOSE})                  # GO_SENT
        self.assertEqual(self.allowed(**GO | {"landed": True}), set())

    def test_validate_process_takes_a_go_without_pair(self):
        kw = GO | {"awaiting": "director", "validating": True, "kind": "process"}
        self.assertEqual(S.next(facts(**kw), V.GO), St.GO_SENT)
        self.assertIsInstance(S.next(facts(**kw | {"kind": "ux"}), V.GO), S.Refused)

    def test_validate_ux_needs_a_pair_and_a_patch(self):
        kw = GO | {"awaiting": "director", "validating": True, "kind": "ux"}
        self.assertEqual(S.next(facts(**kw), V.GO).kind, "invalid")
        self.assertIsInstance(S.next(facts(**kw, ux=S.UxFacts(proof=True, pairs=1)), V.GO), S.Refused)
        self.assertEqual(S.next(facts(**kw, ux=S.UxFacts(proof=True, patch="abc", pairs=1)), V.GO), St.GO_SENT)

    def test_classic_validate_unchanged(self):
        ux = S.UxFacts(proof=True, patch="abc", pairs=1)
        classic = S.CardFacts(id="x", now=NOW, framed=True, kind="process", run=S.RunFacts("done", NOW - timedelta(hours=2), NOW - timedelta(hours=1)),
                              ux=S.UxFacts(proof=True, patch="abc", pairs=0))
        self.assertEqual(S.stage_of(classic), St.GO_SENT)   # process: never validate
        ux_card = S.CardFacts(id="x", now=NOW, framed=True, kind="ux", run=classic.run, ux=S.UxFacts(proof=True, patch="abc", pairs=0))
        self.assertIsInstance(S.next(ux_card, V.GO), S.Refused)
        self.assertEqual(S.stage_of(S.CardFacts(id="x", now=NOW, framed=True, kind="ux", run=classic.run, ux=ux)), St.VALIDATE)

    def test_paused_refuses_go_with_the_reason(self):
        r = S.next(facts(framed=True, paused=True), V.GO)
        self.assertIsInstance(r, S.Refused)
        self.assertIn("NO_IMPROVE", r.reason)
        self.assertNotIn(V.GO, self.allowed(framed=True, paused=True))
        self.assertIn(V.CLOSE, self.allowed(framed=True, paused=True))


class Mother(unittest.TestCase):
    """A card with children (a « méta » card) is run by its children: no Go of its own, it closes on the Director's validation."""

    def test_stages(self):
        for name, kw, want in [
            ("children, not framed, no Go", {"children": 2}, St.BUILDING),
            ("children, orchestrator dead", {"children": 2, "orchestrator": DEAD}, St.BUILDING),
            ("children, all done, not asked yet", {"children": 2, "children_done": 2}, St.BUILDING),
            ("children, validating", {"children": 2, "children_done": 2, "awaiting": "director", "validating": True}, St.VALIDATE),
            ("children, validating but answered", {"children": 2, "children_done": 2, "validating": True}, St.BUILDING),
            ("children, delivered", {"children": 2, "children_done": 2, "delivered": True}, St.LANDED),
            ("children, closed", {"children": 2, "answer": "close"}, St.CLOSED),
            ("closed beats delivered", {"children": 2, "delivered": True, "answer": "close"}, St.CLOSED),
        ]:
            with self.subTest(name):
                self.assertEqual(S.stage_of(facts(**kw)), want)

    def test_a_classic_card_ignores_the_children_facts(self):
        self.assertEqual(S.stage_of(S.CardFacts(id="x", now=NOW, children=2, delivered=True)), St.DROPPED)

    def test_the_building_mother_takes_a_close_only_and_says_why_a_go_is_refused(self):
        f = facts(children=2, children_done=1)
        self.assertEqual(S.allowed_verdicts(f), {V.CLOSE})
        for v in (V.GO, V.LATER, V.REFRAME):
            with self.subTest(v):
                r = S.next(f, v, "x")
                self.assertIsInstance(r, S.Refused)
                self.assertEqual(r.reason, "carte méta : chaque fille attend son Go")
        self.assertEqual(S.next(f, V.CLOSE), St.CLOSED)

    def test_the_validating_mother_takes_a_go_as_a_validation_and_a_close(self):
        f = facts(children=2, children_done=2, awaiting="director", validating=True)
        self.assertEqual(S.allowed_verdicts(f), {V.GO, V.LATER, V.CLOSE})
        self.assertEqual(S.next(f, V.GO), St.GO_SENT)
        self.assertEqual(S.v1_answer(f, V.GO), "validate")
        self.assertIsInstance(S.next(f, V.REFRAME, "non"), S.Refused)

    def test_a_delivered_or_closed_mother_takes_nothing(self):
        self.assertEqual(S.allowed_verdicts(facts(children=2, children_done=2, delivered=True)), set())
        self.assertEqual(S.allowed_verdicts(facts(children=2, answer="close")), set())

    def test_step_never_raises(self):
        for kw in ({"children": 2}, {"children": 2, "delivered": True}, {"children": 2, "awaiting": "director", "validating": True}):
            S.step_of(S.stage_of(facts(**kw)))


if __name__ == "__main__":
    unittest.main()
