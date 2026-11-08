"""domain/presence.py: the Director's presence from console beats (SUP-4), through its interface only.

beat() folds one beat into runtime/presence.json and says which span a gap (or a hidden page) closed;
director_active() answers whether the Director was active long enough at/after an instant (SUP-5's rule)."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import presence  # noqa: E402

T0 = datetime(2026, 11, 5, 9, 0, tzinfo=timezone.utc)


def at(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


def beats(*minutes, gap_s=presence.GAP_S, route="board-kind", state=None):
    """Active beats at these minutes after T0: the last state and the spans they closed."""
    closed = []
    for m in minutes:
        state, span = presence.beat(state, at(m), active=True, route=route, device="192.168.1.9", gap_s=gap_s)
        if span:
            closed.append(span)
    return state, closed


class BeatTest(unittest.TestCase):
    def test_first_beat_opens_a_span_and_closes_none(self):
        state, closed = beats(0)
        self.assertEqual(closed, [])
        self.assertEqual(state, {"span_start": "2026-11-05T09:00:00Z", "last_active_at": "2026-11-05T09:00:00Z",
                                 "last_seen_at": "2026-11-05T09:00:00Z", "route": "board-kind", "device": "192.168.1.9"})

    def test_beats_closer_than_the_gap_extend_one_span(self):
        state, closed = beats(0, 1, 2, 3, 7.5)
        self.assertEqual(closed, [])
        self.assertEqual((state["span_start"], state["last_active_at"]), ("2026-11-05T09:00:00Z", "2026-11-05T09:07:30Z"))

    def test_a_gap_longer_than_the_threshold_closes_exactly_one_span(self):
        state, closed = beats(0, 1, 2, 30, 31)
        self.assertEqual(closed, [{"start": "2026-11-05T09:00:00Z", "end": "2026-11-05T09:02:00Z", "minutes": 2.0, "device": "192.168.1.9"}])
        self.assertEqual(state["span_start"], "2026-11-05T09:30:00Z")

    def test_the_threshold_is_a_parameter(self):
        self.assertEqual(beats(0, 3, gap_s=120)[1][0]["end"], "2026-11-05T09:00:00Z")
        self.assertEqual(beats(0, 3, gap_s=600)[1], [])

    def test_an_inactive_beat_closes_the_live_span_once(self):
        state, _ = beats(0, 1)
        state, span = presence.beat(state, at(1.5), active=False, route="board-kind", device="d")
        self.assertEqual(span, {"start": "2026-11-05T09:00:00Z", "end": "2026-11-05T09:01:00Z", "minutes": 1.0, "device": "192.168.1.9"})
        self.assertIsNone(state["span_start"])
        self.assertEqual((state["last_active_at"], state["last_seen_at"]), ("2026-11-05T09:01:00Z", "2026-11-05T09:01:30Z"))
        state, span = presence.beat(state, at(2), active=False, route="index", device="d")
        self.assertIsNone(span)
        # back after the hidden page: a new span, and the one already closed is not closed twice, however long the gap
        state, closed = beats(40, state=state)
        self.assertEqual((closed, state["span_start"]), ([], "2026-11-05T09:40:00Z"))

    def test_an_unreadable_previous_state_starts_afresh(self):
        for prev in (None, {}, {"span_start": "nope", "last_active_at": 3}, "garbage"):
            state, span = presence.beat(prev, at(0), active=True, route="index", device="")
            self.assertIsNone(span)
            self.assertEqual(state["span_start"], "2026-11-05T09:00:00Z")


class ActiveTest(unittest.TestCase):
    def test_active_now_is_a_recent_active_beat(self):
        state, _ = beats(0)
        self.assertTrue(presence.active_now(at(2), state))
        self.assertFalse(presence.active_now(at(4), state))
        self.assertFalse(presence.active_now(at(0), None))
        state, _ = presence.beat(state, at(0.5), active=False, route="index", device="")
        self.assertFalse(presence.active_now(at(1), state))

    def test_two_minutes_of_the_live_span_after_the_question(self):
        state, _ = beats(10, 11, 12)
        self.assertTrue(presence.director_active(at(13), state, since=at(5)))
        self.assertTrue(presence.director_active(at(13), state, since=at(10)))
        self.assertFalse(presence.director_active(at(13), state, since=at(11)))   # one minute after the question
        self.assertFalse(presence.director_active(at(13), state, since=at(20)))   # nothing after it

    def test_an_absent_director_is_never_active(self):
        self.assertFalse(presence.director_active(at(60), None, since=at(0)))
        self.assertFalse(presence.director_active(at(60), {}, since=at(0)))

    def test_closed_spans_count_only_their_part_after_since(self):
        spans = [{"start": "2026-11-05T09:00:00Z", "end": "2026-11-05T09:10:00Z"},
                 {"start": "2026-11-05T09:20:00Z", "end": "2026-11-05T09:21:00Z"}]
        self.assertTrue(presence.director_active(at(60), None, since=at(7), spans=spans))
        self.assertFalse(presence.director_active(at(60), None, since=at(9.5), spans=spans))  # 30 s + 1 min, separate
        self.assertTrue(presence.director_active(at(60), None, since=at(8.5), spans=spans))  # 1.5 min + 1 min
        self.assertTrue(presence.director_active(at(60), None, since=at(9.5), spans=spans, min_active_s=90))

    def test_overlapping_sources_are_not_counted_twice(self):
        state, _ = beats(10, 11)
        spans = [{"start": "2026-11-05T09:10:00Z", "end": "2026-11-05T09:11:00Z"}]
        self.assertFalse(presence.director_active(at(12), state, since=at(0), spans=spans))

    def test_time_after_now_does_not_count_and_bad_spans_are_skipped(self):
        spans = [{"start": "2026-11-05T09:00:00Z", "end": "2026-11-05T10:00:00Z"}, {"start": "x"}, {}, "nope",
                 {"start": "2026-11-05T09:30:00Z", "end": "2026-11-05T09:20:00Z"}]
        self.assertFalse(presence.director_active(at(1), None, since=at(0), spans=spans))
        self.assertTrue(presence.director_active(at(3), None, since=at(0), spans=spans))

    def test_spans_of_reads_the_event_log_lines(self):
        events = [{"kind": "pace"}, {"kind": "presence.span", "start": "2026-11-05T09:00:00Z", "end": "2026-11-05T09:05:00Z", "minutes": 5.0}]
        self.assertEqual(presence.spans_of(events), [{"start": "2026-11-05T09:00:00Z", "end": "2026-11-05T09:05:00Z"}])


if __name__ == "__main__":
    unittest.main()
