"""guildery.domain.verdict: the Guildery review's verdict and the Director's approve."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import verdict as V  # noqa: E402


def c(body, at="2026-11-01T10:00:00Z"):
    return {"body": body, "createdAt": at}


class Headings(unittest.TestCase):
    def test_review_heading_table(self):
        for body, want in [
            ("Guildery review", True), ("## Guildery review (reconduite)\nx", True), ("  # guildery REVIEW", True),
            ("#Guildery review", True), ("x\nGuildery review", False),
            ("a Guildery review", False), ("", False), (None, False),
        ]:
            with self.subTest(body=body):
                self.assertEqual(V.is_review(body), want)

    def test_guildery_post_is_a_review_or_the_marker(self):
        self.assertTrue(V.is_guildery_post("Guildery review\n"))
        self.assertTrue(V.is_guildery_post("hello <!-- guildery -->"))
        self.assertFalse(V.is_guildery_post("looks good to me"))


class ReadVerdict(unittest.TestCase):
    def test_state_table(self):
        for body, state, label in [
            ("Guildery review\nverdict: ready for Director", "ready", "ready"),
            ("Guildery review\n**Verdict** — Ready for Director", "ready", "ready"),
            ("Guildery review\nverdict: needs fixes", "needs fixes", "needs fixes"),
            ("Guildery review\nverdict: blocked by base — release/1.2.3 @ abc1234, attend #9", "blocked by base", "blocked by base"),
            ("Guildery review\nverdict: needs fixes\nverdict: ready for director", "needs fixes", "needs fixes"),
            ("Guildery review\nverdict: blocked by base\nverdict: ready for director", "blocked by base", "blocked by base"),
            ("Guildery review\nnothing decisive", "unclear", "ready"),
        ]:
            with self.subTest(body=body):
                v = V.read_verdict([c(body)])
                self.assertEqual((v.state, v.label, v.posted), (state, label, True))

    def test_no_review(self):
        for comments in ([], None, [c("lgtm")]):
            v = V.read_verdict(comments)
            self.assertEqual((v.state, v.posted, v.at_epoch), ("none", False, 0.0))

    def test_latest_review_counts(self):
        v = V.read_verdict([c("Guildery review\nverdict: needs fixes", "2026-11-01T10:00:00Z"), c("ok"),
                            c("Guildery review\nverdict: ready for Director", "2026-11-01T12:00:00Z")])
        self.assertEqual((v.state, v.at), ("ready", "2026-11-01T12:00:00Z"))
        self.assertEqual(v.at_epoch, 1793534400.0)

    def test_blocker_lines(self):
        body = "Guildery review\nverdict: ready for Director\n0 blockers\nnot a blocker\nno blocker here\nBlocker: x\nblockers: 2"
        self.assertEqual(V.read_verdict([c(body)]).blockers, 2)

    def test_unreadable_date_is_as_old_as_can_be(self):
        self.assertEqual(V.read_verdict([c("Guildery review", "soon")]).at_epoch, 0.0)


def say(verdict, at, body=""):
    return {"verdict": verdict, "at": at, "body": body}


class MayMerge(unittest.TestCase):
    def test_table(self):
        T = 1_800_000_000.0
        for said, ok in [
            ([], False),
            ([say("changes", T)], False),
            ([say("approve", T)], True),
            ([say("approve", T), say("hold", T + 5)], False),
            ([say("approve", T), say("changes", T + 5)], False),
            ([say("hold", T), say("approve", T + 5)], True),
            ([say("approve", T), say("question", T + 5)], True),
            ([say("approve", T, "ok\nNote : check the copy")], False),     # an approve with a note: the governor's
            ([say("approve", T, "Note : x"), say("approve", T + 5)], True),  # the latest approve counts
            ([say("approve", T, "Notes : plural is no note")], True),
            ([say("approve", T, "a Note : mid-line is no note")], True),
        ]:
            with self.subTest(said=said):
                self.assertEqual(V.may_merge(said), ok)

    def test_notes_may_be_ignored(self):
        self.assertTrue(V.may_merge([say("approve", 1.0, "Note : x")], notes_block=False))

    def test_refusal_texts(self):
        self.assertEqual(V.merge_refusals([], pr=7), ["no approve from the Director on #7 (console verdict)"])
        [why] = V.merge_refusals([say("approve", 1_800_000_000.0), say("hold", 1_800_000_060.0)])
        self.assertIn("his hold of 2027-01-15T08:01:00Z is newer than the approve of 2027-01-15T08:00:00Z", why)
        [why] = V.merge_refusals([say("approve", 1_800_000_000.0, "Note : x")])
        self.assertIn("carries a note", why)


if __name__ == "__main__":
    unittest.main()
