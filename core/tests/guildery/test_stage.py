"""guildery.domain.stage: the console card's state machine, one table per rule."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import stage as S  # noqa: E402
from guildery.domain.stage import Stage as St, Verdict as V  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, tzinfo=timezone.utc)


def t(hours=0):
    return NOW + timedelta(hours=hours)


def facts(**kw):
    return S.CardFacts(**({"id": "2026-11-02-d1", "now": NOW} | kw))


READY = S.UxFacts(proof=True, patch="abc", pairs=1)
TEMPO = (S.Step("framing", "Cadrage"), S.Step("awaiting-verdict", "Attente du verdict"), S.Step("building", "Construction"),
         S.Step("review", "Review"), S.Step("delivering", "PR vers staging"), S.Step("delivered", "Livré sur staging"),
         S.Step("rejected", "Rejeté"))


class StageOf(unittest.TestCase):
    """The archived rule (the default mode): a card without a journal is shown read-only, never built."""

    def test_table(self):
        pr = lambda head, state, h=-1: S.PrFacts(head, state, t(h))  # noqa: E731
        for name, kw, want in [
            ("nothing", {}, St.CLOSED),
            ("idea not framed", {"answer": "go", "answer_at": t(-1)}, St.CLOSED),
            ("land.ok", {"framed": True, "landed": True}, St.DELIVERED),
            ("land.ok, closed since", {"framed": True, "landed": True, "answer": "close"}, St.CLOSED),
            ("close", {"framed": True, "answer": "close", "answer_at": t(-1)}, St.CLOSED),
            ("a Director card with a Go and no land.ok", {"framed": True, "source": "director", "answer": "go", "answer_at": t(-1)}, St.CLOSED),
            ("a Director card framed, never answered", {"framed": True, "source": "director", "framed_week_end": t(-24 * 80)}, St.CLOSED),
            ("ux with a pair to look at, no land.ok", {"framed": True, "kind": "ux", "ux": READY}, St.CLOSED),
            # a proposal of the retro, production or ux source, unanswered, inside RETRO_TTL, still waits for its verdict
            ("retro", {"framed": True, "source": "retro", "framed_week_end": t(-24 * 6)}, St.FRAMED),
            ("production", {"framed": True, "source": "production", "framed_week_end": t(-24 * 6)}, St.FRAMED),
            ("ux", {"framed": True, "source": "ux", "framed_week_end": t(-24 * 6)}, St.FRAMED),
            ("retro, no week end", {"framed": True, "source": "retro"}, St.FRAMED),
            ("retro expired", {"framed": True, "source": "retro", "framed_week_end": t(-24 * 8)}, St.CLOSED),
            ("retro answered later", {"framed": True, "source": "retro", "answer": "later", "framed_week_end": t(-24 * 1)}, St.CLOSED),
            ("retro, a reframe asked", {"framed": True, "source": "retro", "answer": "reframe", "framed_week_end": t(-24 * 1)}, St.CLOSED),
            ("retro, a Go", {"framed": True, "source": "retro", "answer": "go", "framed_week_end": t(-24 * 1)}, St.CLOSED),
            ("retro closed", {"framed": True, "source": "retro", "answer": "close", "framed_week_end": t(-24 * 1)}, St.CLOSED),
            ("retro, landed", {"framed": True, "source": "retro", "landed": True, "framed_week_end": t(-24 * 1)}, St.DELIVERED),
            # production context: its PR, merged or not
            ("context, merged PR", {"context": "tempo", "framed": True, "prs": (pr("2026-11-02-d1", "merged"),)}, St.DELIVERED),
            ("context, merged PR <id>-slug", {"context": "tempo", "framed": True, "prs": (pr("2026-11-02-d1-fix-x", "merged"),)}, St.DELIVERED),
            ("context, open PR", {"context": "tempo", "framed": True, "prs": (pr("2026-11-02-d1", "open"),)}, St.CLOSED),
            ("context, closed PR", {"context": "tempo", "framed": True, "prs": (pr("2026-11-02-d1", "closed"),)}, St.CLOSED),
            ("context, no PR", {"context": "tempo", "framed": True}, St.CLOSED),
            ("context, land.ok does not count", {"context": "tempo", "framed": True, "landed": True}, St.CLOSED),
            ("context, latest PR wins", {"context": "tempo", "framed": True, "prs": (pr("2026-11-02-d1", "merged", -5), pr("2026-11-02-d1-v2", "open", -1))}, St.CLOSED),
            ("context, other branch ignored", {"context": "tempo", "framed": True, "prs": (pr("2026-11-02-d10", "merged"), pr("x-2026-11-02-d1", "merged"))}, St.CLOSED),
            ("context, closed card with a merged PR", {"context": "tempo", "framed": True, "answer": "close", "prs": (pr("2026-11-02-d1", "merged"),)}, St.CLOSED),
            ("self card ignores PRs", {"framed": True, "prs": (pr("2026-11-02-d1", "merged"),)}, St.CLOSED),
        ]:
            with self.subTest(name):
                self.assertEqual(S.stage_of(facts(**kw)), want)

    def test_an_archived_card_never_takes_a_live_stage(self):
        live = {St.DROPPED, St.GO_SENT, St.BUILDING, St.VALIDATE, St.DELIVERING, St.REJECTED}
        for kw in ({}, {"framed": True}, {"framed": True, "answer": "go"}, {"framed": True, "kind": "ux", "ux": READY},
                   {"context": "tempo", "framed": True, "prs": (S.PrFacts("2026-11-02-d1", "open", t(-1)),)}):
            with self.subTest(kw):
                self.assertNotIn(S.stage_of(facts(**kw)), live)


class StepOf(unittest.TestCase):
    def test_self_workflow(self):
        for stage, want in [(St.DROPPED, "framing"), (St.FRAMED, "awaiting-verdict"), (St.VALIDATE, "validation"),
                            (St.GO_SENT, "go-sent"), (St.BUILDING, "building"), (St.DELIVERED, "delivered"), (St.CLOSED, "closed")]:
            with self.subTest(stage):
                self.assertEqual(S.step_of(stage).id, want)

    def test_tempo_workflow(self):
        for stage, want in [(St.DROPPED, "framing"), (St.FRAMED, "awaiting-verdict"), (St.VALIDATE, "awaiting-verdict"),
                            (St.GO_SENT, "building"), (St.BUILDING, "building"), (St.DELIVERING, "delivering"),
                            (St.DELIVERED, "delivered"), (St.CLOSED, "rejected"), (St.REJECTED, "rejected")]:
            with self.subTest(stage):
                self.assertEqual(S.step_of(stage, TEMPO).id, want)
        self.assertEqual(S.step_of(St.DELIVERING, TEMPO).label, "PR vers staging")

    def test_landing_falls_back_to_review(self):
        wf = tuple(s for s in TEMPO if s.id != "delivering")
        self.assertEqual(S.step_of(St.DELIVERING, wf).id, "review")

    def test_a_workflow_without_the_step_raises(self):
        with self.assertRaises(ValueError):
            S.step_of(St.DELIVERING)   # self has no landing step

    def test_every_stage_has_a_step_in_self_or_tempo(self):
        for stage in St:
            with self.subTest(stage):
                try:
                    S.step_of(stage)
                except ValueError:
                    S.step_of(stage, TEMPO)


def ofacts(**kw):
    """An orchestrated card: the live stages (a journal card) the verdict table below needs."""
    return facts(**({"mode": "orchestrated"} | kw))


ALIVE = S.RunFacts("running", t(-1))
GO = {"framed": True, "answer": "go", "answer_at": t(-1)}
VALIDATING = GO | {"kind": "ux", "awaiting": "director", "validating": True, "ux": READY}


class Verdicts(unittest.TestCase):
    CASES = {   # stage -> (facts, {verdict: stage after or a refusal})
        St.DROPPED: (ofacts(), {V.GO: "refused", V.LATER: "refused", V.REFRAME: "refused", V.CLOSE: St.CLOSED}),
        St.FRAMED: (ofacts(framed=True), {V.GO: St.GO_SENT, V.LATER: St.FRAMED, V.REFRAME: St.FRAMED, V.CLOSE: St.CLOSED}),
        St.VALIDATE: (ofacts(**VALIDATING), {V.GO: St.GO_SENT, V.LATER: St.VALIDATE, V.REFRAME: St.GO_SENT, V.CLOSE: St.CLOSED}),
        St.GO_SENT: (ofacts(**GO, ready=True), {V.GO: "refused", V.LATER: "refused", V.REFRAME: "refused", V.CLOSE: St.CLOSED}),
        St.BUILDING: (ofacts(**GO, orchestrator=ALIVE), {V.GO: "refused", V.LATER: "refused", V.REFRAME: "refused", V.CLOSE: St.CLOSED}),
        St.DELIVERING: (ofacts(context="tempo", framed=True, prs=(S.PrFacts("2026-11-02-d1-x", "open", t(-1)),)),
                     {V.GO: "refused", V.LATER: "refused", V.REFRAME: "refused", V.CLOSE: St.CLOSED}),
        St.DELIVERED: (facts(framed=True, landed=True), {v: "refused" for v in V}),
        St.CLOSED: (facts(answer="close"), {v: "refused" for v in V}),
        St.REJECTED: (ofacts(context="tempo", prs=(S.PrFacts("2026-11-02-d1", "closed", t(-1)),)), {v: "refused" for v in V}),
    }

    def test_every_stage_every_verdict(self):
        self.assertEqual(set(self.CASES), set(St))
        for stage, (f, table) in self.CASES.items():
            self.assertEqual(S.stage_of(f), stage)
            for verdict in V:
                with self.subTest(stage=stage.value, verdict=verdict.value):
                    got = S.next(f, verdict, "une note")
                    want = table[verdict]
                    if want == "refused":
                        self.assertIsInstance(got, S.Refused)
                    else:
                        self.assertEqual(got, want)

    def test_allowed_verdicts(self):
        for stage, (f, table) in self.CASES.items():
            with self.subTest(stage.value):
                self.assertEqual(S.allowed_verdicts(f), {v for v, w in table.items() if w != "refused"})

    def test_an_archived_proposal_takes_a_go_or_a_close_only(self):
        f = facts(framed=True, source="retro", framed_week_end=t(-24))
        self.assertEqual(S.stage_of(f), St.FRAMED)
        self.assertEqual(S.allowed_verdicts(f), {V.GO, V.CLOSE})
        self.assertEqual(S.next(f, V.GO), St.GO_SENT)
        self.assertEqual(S.next(f, V.CLOSE), St.CLOSED)
        for v in (V.LATER, V.REFRAME):
            self.assertIn("archivée", S.next(f, v, "une note").reason)

    def test_an_archived_card_with_no_verdict_to_take(self):
        for kw in ({}, {"framed": True, "answer": "go"}, {"framed": True, "source": "director", "framed_week_end": t(-24)}, {"framed": True, "landed": True}):
            with self.subTest(kw):
                self.assertEqual(S.allowed_verdicts(facts(**kw)) - {V.CLOSE}, set())
        self.assertEqual(S.allowed_verdicts(facts(framed=True, answer="go")), set())   # closed: nothing at all

    def test_landing_refuses_go_reframe_later_keeps_close(self):
        f = self.CASES[St.DELIVERING][0]
        self.assertEqual(S.allowed_verdicts(f), {V.CLOSE})
        self.assertIn("déjà tranchée", S.next(f, V.GO).reason)

    def test_a_go_on_validate_is_the_validation(self):
        f = self.CASES[St.VALIDATE][0]
        self.assertEqual(S.v1_answer(f, V.GO), "validate")
        self.assertEqual(S.v1_answer(f, V.REFRAME), "refuse")
        self.assertEqual(S.v1_answer(f, V.CLOSE), "close")
        self.assertEqual(S.v1_answer(f, V.LATER), "later")

    def test_a_go_elsewhere_is_a_go(self):
        f = ofacts(framed=True)
        for v in V:
            self.assertEqual(S.v1_answer(f, v), v.value)

    def test_notes(self):
        framed = ofacts(framed=True)
        for note in ("", "  "):
            got = S.next(framed, V.REFRAME, note)
            self.assertIsInstance(got, S.Refused)
            self.assertEqual(got.kind, "invalid")
        self.assertEqual(S.next(framed, V.GO), St.GO_SENT)   # a Go, a close and a later need none
        self.assertEqual(S.next(framed, V.CLOSE), St.CLOSED)
        self.assertEqual(S.next(framed, V.LATER), St.FRAMED)

    def test_paused_improvement_refuses_go_keeps_close(self):
        archived = facts(framed=True, source="retro", framed_week_end=t(-24), paused=True)
        self.assertEqual(S.allowed_verdicts(archived), {V.CLOSE})
        self.assertEqual(S.allowed_verdicts(ofacts(framed=True, paused=True)), {V.LATER, V.CLOSE})

    def test_refusals_say_why(self):
        self.assertIn("cadrée", S.next(ofacts(), V.GO).reason)
        self.assertIn("livrée ou fermée", S.next(facts(answer="close"), V.GO).reason)


if __name__ == "__main__":
    unittest.main()
