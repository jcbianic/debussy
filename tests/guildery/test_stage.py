"""guildery.domain.stage: the console card's state machine, one table per rule."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import stage as S  # noqa: E402
from guildery.domain.stage import Stage as St, Verdict as V  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, tzinfo=timezone.utc)


def t(hours=0):
    return NOW + timedelta(hours=hours)


def facts(**kw):
    return S.CardFacts(**({"id": "2026-11-02-d1", "now": NOW} | kw))


def run(status, start=-3, end=-2):
    return S.RunFacts(status, t(start), None if end is None else t(end))


READY = S.UxFacts(proof=True, patch="abc", pairs=1)
TEMPO = (S.Step("framing", "Cadrage"), S.Step("awaiting-verdict", "Attente du verdict"), S.Step("building", "Construction"),
         S.Step("review", "Review"), S.Step("landing", "PR vers staging"), S.Step("delivered", "Livré sur staging"),
         S.Step("rejected", "Rejeté"))


class StageOf(unittest.TestCase):
    def test_table(self):
        pr = lambda head, state, h=-1: S.PrFacts(head, state, t(h))  # noqa: E731
        for name, kw, want in [
            ("idea not framed", {}, St.DROPPED),
            ("framed", {"framed": True}, St.FRAMED),
            ("framed, later", {"framed": True, "answer": "later", "answer_at": t(-1)}, St.FRAMED),
            ("framed, reframe asked", {"framed": True, "answer": "reframe", "answer_at": t(-1)}, St.FRAMED),
            ("go, no session", {"framed": True, "answer": "go", "answer_at": t(-1)}, St.GO_SENT),
            ("queued", {"framed": True, "queued": True}, St.GO_SENT),
            ("running", {"framed": True, "answer": "go", "answer_at": t(-4), "run": run("running", -3, None)}, St.BUILDING),
            ("failed", {"framed": True, "run": run("failed")}, St.GO_SENT),
            ("lost", {"framed": True, "run": run("lost")}, St.GO_SENT),
            ("done, not landed", {"framed": True, "run": run("done")}, St.GO_SENT),
            ("done, landed", {"framed": True, "run": run("done"), "landed": True}, St.LANDED),
            ("new go since the run", {"framed": True, "answer": "go", "answer_at": t(-1), "run": run("done"), "landed": True}, St.GO_SENT),
            ("closed", {"framed": True, "answer": "close", "answer_at": t(-1)}, St.CLOSED),
            ("closed beats a running session", {"answer": "close", "run": run("running", -3, None)}, St.CLOSED),
            ("retro expired", {"framed": True, "source": "retro", "framed_week_end": t(-24 * 8)}, St.CLOSED),
            ("production expired after later", {"framed": True, "source": "production", "answer": "later", "framed_week_end": t(-24 * 8)}, St.CLOSED),
            ("retro not expired", {"framed": True, "source": "retro", "framed_week_end": t(-24 * 6)}, St.FRAMED),
            ("director's idea never expires", {"framed": True, "source": "director", "framed_week_end": t(-24 * 80)}, St.FRAMED),
            ("expired but a reframe was asked", {"framed": True, "source": "retro", "answer": "reframe", "framed_week_end": t(-24 * 8)}, St.FRAMED),
            # ux_gate
            ("ux done, pair to look at", {"framed": True, "kind": "ux", "run": run("done"), "ux": READY}, St.VALIDATE),
            ("ux done, no proof", {"framed": True, "kind": "ux", "run": run("done"), "ux": S.UxFacts(patch="abc", pairs=1)}, St.GO_SENT),
            ("ux done, not in main", {"framed": True, "kind": "ux", "run": run("done"), "ux": S.UxFacts(proof=True, pairs=1)}, St.GO_SENT),
            ("ux validated", {"framed": True, "kind": "ux", "run": run("done"), "ux": S.UxFacts(True, "abc", "abc", 1)}, St.GO_SENT),
            ("ux validated, branch changed since (a rebase never asks again)", {"framed": True, "kind": "ux", "run": run("done"), "ux": S.UxFacts(True, "def", "abc", 1)}, St.GO_SENT),
            ("ux refused after the run", {"framed": True, "kind": "ux", "run": run("done"), "ux": READY, "answer": "refuse", "answer_at": t(-1)}, St.GO_SENT),
            ("ux refused before the run ended", {"framed": True, "kind": "ux", "run": run("done"), "ux": READY, "answer": "refuse", "answer_at": t(-2.5)}, St.VALIDATE),
            ("ux landed", {"framed": True, "kind": "ux", "run": run("done"), "ux": READY, "landed": True}, St.LANDED),
            ("non-ux done is never validate", {"framed": True, "kind": "process", "run": run("done"), "ux": READY}, St.GO_SENT),
            # production context, PR gives the stage
            ("context, no PR yet", {"context": "tempo", "framed": True}, St.FRAMED),
            ("context, build done, no PR", {"context": "tempo", "framed": True, "run": run("done"), "landed": True}, St.GO_SENT),
            ("context, open PR <id>", {"context": "tempo", "framed": True, "prs": (pr("2026-11-02-d1", "open"),)}, St.LANDING),
            ("context, open PR <id>-slug", {"context": "tempo", "framed": True, "prs": (pr("2026-11-02-d1-fix-x", "open"),)}, St.LANDING),
            ("context, merged PR", {"context": "tempo", "framed": True, "prs": (pr("2026-11-02-d1", "merged"),)}, St.LANDED),
            ("context, closed PR", {"context": "tempo", "framed": True, "prs": (pr("2026-11-02-d1", "closed"),)}, St.REJECTED),
            ("context, latest PR wins", {"context": "tempo", "framed": True, "prs": (pr("2026-11-02-d1", "closed", -5), pr("2026-11-02-d1-v2", "open", -1))}, St.LANDING),
            ("context, other branch ignored", {"context": "tempo", "framed": True, "prs": (pr("2026-11-02-d10", "open"), pr("x-2026-11-02-d1", "open"))}, St.FRAMED),
            ("context, PR over a running session", {"context": "tempo", "framed": True, "run": run("running", -3, None), "prs": (pr("2026-11-02-d1", "open"),)}, St.LANDING),
            ("context, closed card keeps closed", {"context": "tempo", "framed": True, "answer": "close", "prs": (pr("2026-11-02-d1", "open"),)}, St.CLOSED),
            ("self card ignores PRs", {"framed": True, "prs": (pr("2026-11-02-d1", "open"),)}, St.FRAMED),
        ]:
            with self.subTest(name):
                self.assertEqual(S.stage_of(facts(**kw)), want)


class StepOf(unittest.TestCase):
    def test_self_workflow(self):
        for stage, want in [(St.DROPPED, "framing"), (St.FRAMED, "awaiting-verdict"), (St.VALIDATE, "validation"),
                            (St.GO_SENT, "go-sent"), (St.BUILDING, "building"), (St.LANDED, "delivered"), (St.CLOSED, "closed")]:
            with self.subTest(stage):
                self.assertEqual(S.step_of(stage).id, want)

    def test_tempo_workflow(self):
        for stage, want in [(St.DROPPED, "framing"), (St.FRAMED, "awaiting-verdict"), (St.VALIDATE, "awaiting-verdict"),
                            (St.GO_SENT, "building"), (St.BUILDING, "building"), (St.LANDING, "landing"),
                            (St.LANDED, "delivered"), (St.CLOSED, "rejected"), (St.REJECTED, "rejected")]:
            with self.subTest(stage):
                self.assertEqual(S.step_of(stage, TEMPO).id, want)
        self.assertEqual(S.step_of(St.LANDING, TEMPO).label, "PR vers staging")

    def test_landing_falls_back_to_review(self):
        wf = tuple(s for s in TEMPO if s.id != "landing")
        self.assertEqual(S.step_of(St.LANDING, wf).id, "review")

    def test_a_workflow_without_the_step_raises(self):
        with self.assertRaises(ValueError):
            S.step_of(St.LANDING)   # self has no landing step

    def test_every_stage_has_a_step_in_self_or_tempo(self):
        for stage in St:
            with self.subTest(stage):
                try:
                    S.step_of(stage)
                except ValueError:
                    S.step_of(stage, TEMPO)


class Verdicts(unittest.TestCase):
    CASES = {   # stage -> (facts, {verdict: stage after or a refusal's kind})
        St.DROPPED: ({}, {V.GO: "refused", V.LATER: "refused", V.REFRAME: "refused", V.CLOSE: St.CLOSED}),
        St.FRAMED: ({"framed": True}, {V.GO: St.GO_SENT, V.LATER: St.FRAMED, V.REFRAME: St.FRAMED, V.CLOSE: St.CLOSED}),
        St.VALIDATE: ({"framed": True, "kind": "ux", "run": run("done"), "ux": READY},
                      {V.GO: St.GO_SENT, V.LATER: St.VALIDATE, V.REFRAME: St.GO_SENT, V.CLOSE: St.CLOSED}),
        St.GO_SENT: ({"framed": True, "answer": "go", "answer_at": t(-1)}, {V.GO: "refused", V.LATER: "refused", V.REFRAME: "refused", V.CLOSE: St.CLOSED}),
        St.BUILDING: ({"framed": True, "run": run("running", -1, None)}, {V.GO: "refused", V.LATER: "refused", V.REFRAME: "refused", V.CLOSE: St.CLOSED}),
        St.LANDING: ({"context": "tempo", "framed": True, "prs": (S.PrFacts("2026-11-02-d1-x", "open", t(-1)),)},
                     {V.GO: "refused", V.LATER: "refused", V.REFRAME: "refused", V.CLOSE: St.CLOSED}),
        St.LANDED: ({"framed": True, "run": run("done"), "landed": True}, {v: "refused" for v in V}),
        St.CLOSED: ({"answer": "close"}, {v: "refused" for v in V}),
        St.REJECTED: ({"context": "tempo", "prs": (S.PrFacts("2026-11-02-d1", "closed", t(-1)),)}, {v: "refused" for v in V}),
    }

    def test_every_stage_every_verdict(self):
        self.assertEqual(set(self.CASES), set(St))
        for stage, (kw, table) in self.CASES.items():
            f = facts(**kw)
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
        for stage, (kw, table) in self.CASES.items():
            with self.subTest(stage.value):
                self.assertEqual(S.allowed_verdicts(facts(**kw)), {v for v, w in table.items() if w != "refused"})

    def test_landing_refuses_go_reframe_later_keeps_close(self):
        f = facts(**self.CASES[St.LANDING][0])
        self.assertEqual(S.allowed_verdicts(f), {V.CLOSE})
        self.assertIn("déjà tranchée", S.next(f, V.GO).reason)

    def test_a_go_on_validate_is_the_validation_and_adjust_the_refusal(self):
        f = facts(**self.CASES[St.VALIDATE][0])
        self.assertEqual(S.v1_answer(f, V.GO), "validate")
        self.assertEqual(S.v1_answer(f, V.REFRAME), "refuse")
        self.assertEqual(S.v1_answer(f, V.CLOSE), "close")
        self.assertEqual(S.v1_answer(f, V.LATER), "later")

    def test_a_go_elsewhere_is_a_go(self):
        f = facts(framed=True)
        for v in V:
            self.assertEqual(S.v1_answer(f, v), v.value)

    def test_notes(self):
        framed, validate = facts(framed=True), facts(**self.CASES[St.VALIDATE][0])
        for f in (framed, validate):
            for note in ("", "  "):
                got = S.next(f, V.REFRAME, note)
                self.assertIsInstance(got, S.Refused)
                self.assertEqual(got.kind, "invalid")
        self.assertEqual(S.next(framed, V.GO), St.GO_SENT)   # a Go, a close and a later need none
        self.assertEqual(S.next(framed, V.CLOSE), St.CLOSED)
        self.assertEqual(S.next(framed, V.LATER), St.FRAMED)

    def test_validation_needs_a_pair_and_a_branch(self):
        base = {"framed": True, "kind": "ux", "run": run("done")}
        self.assertEqual(S.next(facts(**base, ux=S.UxFacts(proof=True, patch="abc")), V.GO).kind, "invalid")   # no pair
        # a pair with no branch is no VALIDATE card at all (go-sent: the governor checks)
        self.assertEqual(S.stage_of(facts(**base, ux=S.UxFacts(proof=True, pairs=1))), St.GO_SENT)

    def test_paused_improvement_refuses_go_and_reframe_keeps_later_and_close(self):
        for kw in ({"framed": True}, self.CASES[St.VALIDATE][0]):
            f = facts(**kw, paused=True)
            self.assertEqual(S.allowed_verdicts(f), {V.LATER, V.CLOSE})

    def test_refusals_say_why(self):
        self.assertIn("cadrée", S.next(facts(), V.GO).reason)
        self.assertIn("livrée ou fermée", S.next(facts(answer="close"), V.GO).reason)


if __name__ == "__main__":
    unittest.main()
