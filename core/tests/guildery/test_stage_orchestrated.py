"""guildery.domain.stage: the stage branch of an orchestrated card (its Go from the journal); any other card is archived."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import stage as S  # noqa: E402
from guildery.domain.stage import Stage as St, Verdict as V  # noqa: E402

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
            ("landed", GO | {"landed": True}, St.DELIVERED),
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

    def test_a_mother_card_builds_while_a_child_is_open_and_validates_once_they_are_all_done(self):
        ask = {"awaiting": "director", "validating": True}
        for name, kw, want in [
            ("a child open, no Go", {"children": 2, "children_done": 1}, St.BUILDING),
            ("a child open, asking", {"children": 2, "children_done": 1} | ask, St.BUILDING),
            ("all done, asking, no Go", {"children": 2, "children_done": 2} | ask, St.VALIDATE),
            ("all done, ask answered", {"children": 2, "children_done": 2, "framed": True}, St.FRAMED),
            ("closed", {"children": 2, "children_done": 1, "answer": "close"}, St.CLOSED),
            ("landed", {"children": 2, "children_done": 2, "landed": True}, St.DELIVERED),
        ]:
            with self.subTest(name):
                self.assertEqual(S.stage_of(facts(**kw)), want)

    def test_a_mother_card_takes_close_while_building_and_a_go_validates_it_even_for_a_ux_kind(self):
        building = {"children": 2, "children_done": 1, "awaiting": "director", "validating": True}
        self.assertEqual(S.allowed_verdicts(facts(**building)), {V.CLOSE})
        done = {"children": 2, "children_done": 2, "awaiting": "director", "validating": True, "kind": "ux"}
        self.assertEqual(S.next(facts(**done), V.GO), St.GO_SENT)
        self.assertEqual(S.v1_answer(facts(**done), V.GO), "validate")

    def test_context_card_keeps_the_pr_override(self):
        pr = S.PrFacts("2026-11-04-d1", "merged", NOW)
        self.assertEqual(S.stage_of(facts(context="tempo", prs=(pr,), **GO, orchestrator=ALIVE)), St.DELIVERED)
        self.assertEqual(S.stage_of(facts(context="tempo", answer="close", prs=(pr,))), St.CLOSED)

    def test_archived_is_the_default(self):
        self.assertEqual(S.CardFacts(id="x", now=NOW).mode, "archived")
        self.assertEqual(S.stage_of(S.CardFacts(id="x", now=NOW, framed=True, ready=True, awaiting="director", orchestrator=ALIVE)), St.CLOSED)

    def test_the_pr_override_is_for_journal_cards_only(self):   # an archived context card reads its PR as merged or not
        open_pr = S.PrFacts("2026-11-04-d1", "open", NOW)
        self.assertEqual(S.stage_of(facts(context="tempo", framed=True, prs=(open_pr,))), St.DELIVERING)
        self.assertEqual(S.stage_of(facts(context="tempo", framed=True, mode="archived", prs=(open_pr,))), St.CLOSED)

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

    def test_paused_refuses_go_with_the_reason(self):
        r = S.next(facts(framed=True, paused=True), V.GO)
        self.assertIsInstance(r, S.Refused)
        self.assertIn("NO_IMPROVE", r.reason)
        self.assertNotIn(V.GO, self.allowed(framed=True, paused=True))
        self.assertIn(V.CLOSE, self.allowed(framed=True, paused=True))


if __name__ == "__main__":
    unittest.main()
