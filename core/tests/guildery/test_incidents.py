"""domain/incidents.py: the incident.* events of the global log normalized to one shape (v2, the v1 stall restarts of
ProposalFlow and the gateway's incident.core), deduplicated on `episode`, and aggregated per cause and per step (SUP-2,
design § 6). Pure: the events are literals here."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain import incidents  # noqa: E402

# A real v1 line (ProposalFlow._incident, 2026-11-04).
V1 = {"ts": "2026-11-04T10:12:00+01:00", "kind": "incident.card", "card": "2026-11-03-d9", "step": "go-sent",
      "since": "2026-11-04T09:40:00+01:00", "wait_s": 1920, "by": "director", "unblocked": "card session resume asked",
      "message": "card-2026-11-03-d9"}
CORE = {"ts": "2026-11-04T09:14:03+01:00", "kind": "incident.core", "method": "GET", "path": "/api/host", "ms": 11204, "count": 3}


def v2(episode, cause="run-silent", card="d1", step="building", duration_s=600, outcome="cleared", remedies=(), ts="2026-11-05T12:00:00+01:00",
       board="self"):
    return {"ts": ts, "kind": "incident.card", "v": 2, "episode": episode, "board": board, "card": card, "cause": cause,
            "detail": "", "step": step, "since": "2026-11-05T11:00:00+01:00", "until": ts, "duration_s": duration_s,
            "detected_by": "tick", "remedies": list(remedies), "outcome": outcome}


class Normalize(unittest.TestCase):
    def test_a_v1_line_is_a_stall_restart_its_wait_the_duration_its_restart_the_remedy(self):
        i = incidents.normalize(V1)
        self.assertEqual((i.kind, i.cause, i.card, i.step, i.detected_by, i.duration_s, i.outcome, i.v),
                         ("incident.card", "stall-restart", "2026-11-03-d9", "go-sent", "director", 1920, None, 1))
        self.assertEqual(i.remedies, ({"by": "director", "act": "card session resume asked"},))
        self.assertEqual(i.since, datetime(2026, 11, 4, 8, 40, tzinfo=timezone.utc))

    def test_an_incident_core_is_core_slow_in_seconds(self):
        i = incidents.normalize(CORE)
        self.assertEqual((i.kind, i.cause, i.duration_s, i.detail), ("incident.core", "core-slow", 11.204, "GET /api/host"))

    def test_a_v2_line_keeps_its_fields(self):
        i = incidents.normalize(v2("d1:run-silent:20261105T100000", remedies=[{"at": "x", "by": "tick", "act": "resume", "run": "R2"}],
                                   outcome="moved"))
        self.assertEqual((i.v, i.episode, i.cause, i.outcome, i.duration_s, i.board), (2, "d1:run-silent:20261105T100000", "run-silent", "moved", 600, "self"))
        self.assertEqual(i.remedies[0]["act"], "resume")

    def test_an_unknown_cause_or_kind_is_none(self):
        self.assertIsNone(incidents.normalize(v2("e", cause="weather")))
        self.assertIsNone(incidents.normalize({**V1, "kind": "incident.moon"}))
        self.assertIsNone(incidents.normalize({"ts": "2026-11-05T12:00:00+01:00", "kind": "land.ok"}))
        self.assertIsNone(incidents.normalize("not a dict"))

    def test_the_taxonomy_is_fixed(self):
        self.assertEqual(incidents.KINDS, ("incident.card", "incident.board", "incident.core"))
        for c in ("run-silent", "run-crashed", "run-ended-early", "restarts-spent", "blocked", "budget-run", "budget-card", "held",
                  "land-stuck", "director-wait", "tm-reported", "supervisor-failed", "supervisor-capped", "custody-orphan", "core-slow", "stall-restart"):
            self.assertIn(c, incidents.CAUSES)
        self.assertNotIn("stopped", incidents.CAUSES)   # a deliberate stop is a gesture, not an incident

    def test_the_ticks_board_incidents_with_no_v_nor_board_are_this_boards(self):
        # The exact shapes _tick_supervise / _tick_boardmaster and Supervision log (no `v`, no `board`).
        failed = {"ts": "2026-11-05T10:00:00+01:00", "kind": "incident.board", "cause": "supervisor-failed",
                  "instance": "tm-self-1", "failures": 2, "run": "r", "status": "failed"}
        capped = {"ts": "2026-11-05T10:00:00+01:00", "kind": "incident.board", "cause": "supervisor-capped",
                  "family": "tm-self", "spent": 3, "cap": 2}
        f, c = incidents.normalize(failed), incidents.normalize(capped)
        self.assertEqual((f.kind, f.cause, f.v, f.board, f.detail), ("incident.board", "supervisor-failed", 2, "self", "tm-self-1"))
        self.assertEqual((c.cause, c.board, c.detail), ("supervisor-capped", "self", "tm-self"))
        a = incidents.aggregate([failed, capped], datetime(2026, 11, 5, tzinfo=timezone.utc), datetime(2026, 11, 6, tzinfo=timezone.utc),
                                board="self")
        self.assertEqual((a["n"], sorted(a["by_cause"])), (2, ["supervisor-capped", "supervisor-failed"]))

    def test_two_lines_of_one_episode_count_once(self):
        e = v2("d1:run-silent:20261105T100000")
        self.assertEqual(len(incidents.dedup([incidents.normalize(x) for x in (e, dict(e), V1)])), 2)


class Aggregate(unittest.TestCase):
    SINCE = datetime(2026, 11, 1, tzinfo=timezone.utc)
    UNTIL = datetime(2026, 11, 8, tzinfo=timezone.utc)

    def events(self):
        tick = [{"at": "x", "by": "tick", "act": "resume", "run": "R2"}]
        return [v2("a", card="d1", duration_s=60, outcome="cleared"),
                v2("b", card="d1", duration_s=1800, outcome="moved", remedies=tick),
                v2("c", card="d2", duration_s=300, outcome="cleared"),
                v2("d", card="d3", duration_s=120, outcome="superseded"),
                v2("e", card="d1", duration_s=600, outcome="moved", remedies=tick, step="validation"),
                v2("e", card="d1", duration_s=600, outcome="moved", remedies=tick, step="validation"),   # the replay of a crash
                v2("f", cause="held", card="d2", duration_s=3600, outcome="cleared", board="other"),
                v2("g", ts="2026-10-20T12:00:00+02:00"),   # before the window
                {"ts": "2026-11-05T12:00:00+01:00", "kind": "land.ok"}]

    def test_per_cause_count_percentiles_remedies_outcomes_and_top_cards(self):
        a = incidents.aggregate(self.events(), self.SINCE, self.UNTIL)
        self.assertEqual(a["n"], 6)
        rs = a["by_cause"]["run-silent"]
        self.assertEqual((rs["n"], rs["p50_s"], rs["p90_s"], rs["remedied_pct"]), (5, 300, 1800, 40))
        self.assertEqual(rs["outcomes"], {"cleared": 2, "moved": 2, "superseded": 1})
        self.assertEqual(rs["top_cards"], [["d1", 3], ["d2", 1], ["d3", 1]])
        self.assertEqual(a["by_cause"]["held"]["n"], 1)
        self.assertEqual({k: v["n"] for k, v in a["by_step"].items()}, {"building": 5, "validation": 1})

    def test_a_board_keeps_its_own(self):
        a = incidents.aggregate(self.events(), self.SINCE, self.UNTIL, board="other")
        self.assertEqual((a["n"], list(a["by_cause"])), (1, ["held"]))

    def test_nothing_is_zero_and_empty(self):
        self.assertEqual(incidents.aggregate([], self.SINCE, self.UNTIL), {"n": 0, "by_cause": {}, "by_step": {}})


if __name__ == "__main__":
    unittest.main()
