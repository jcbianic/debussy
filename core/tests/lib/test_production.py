import unittest
from datetime import datetime, timedelta

import tests.support  # noqa: F401  (bin/lib on sys.path)
import production

T0 = datetime(2026, 10, 1, 8, tzinfo=production.PARIS)


def at(h: float) -> datetime:
    return T0 + timedelta(hours=h)


def verdict(h, *left):
    return {"_t": at(h), "kind": "drive.verdict",
            "left": [{"item": i, "waiting_on": w, "why": "x"} for i, w in left]}


def pr(h, kind, n):
    return {"_t": at(h), "kind": f"pr.{kind}", "pr": n}


def session(h, kind, role, sid, **kw):
    return {"_t": at(h), "kind": f"session.{kind}", "role": role, "id": sid, **kw}


def waits(s) -> dict:
    return {(w["item"], w["since"][11:16]): (w["waiting_on"], w["hours"], w["end"]) for w in s["longest"]}


class Stalls(unittest.TestCase):
    def test_same_cause_accumulates_and_resets_on_change_or_leaving(self):
        s = production.stalls([
            verdict(0, ("#10", "director"), ("1.3.12", "builder")),
            verdict(2, ("#10", "director"), ("1.3.12", "builder")),
            verdict(5, ("#10", "reviewer"), ("1.3.12", "builder")),   # #10 changes cause
            verdict(6, ("#10", "reviewer")),                          # 1.3.12 leaves
            verdict(8, ("#10", "reviewer"), ("1.3.12", "builder")),   # and comes back: a new wait
        ], at(0), at(10))
        self.assertEqual(waits(s), {
            ("#10", "08:00"): ("director", 5.0, "changed"),
            ("#10", "13:00"): ("reviewer", 5.0, None),
            ("1.3.12", "08:00"): ("builder", 6.0, "left"),
            ("1.3.12", "16:00"): ("builder", 2.0, None),
        })
        self.assertEqual(s["by_waiting_on"]["builder"]["hours"], 8.0)
        self.assertEqual(s["guildery_hours"], 13.0)
        self.assertEqual(s["left_now"], 2)

    def test_merged_pr_leaves_and_stays_out_while_still_listed(self):
        s = production.stalls([
            pr(-50, "opened", 10),
            verdict(0, ("#10", "director")),
            pr(3, "merged", 10),
            verdict(4, ("#10", "director")),   # a stale verdict still lists it
        ], at(0), at(10))
        self.assertEqual(waits(s), {("#10", "08:00"): ("director", 3.0, "merged")})
        self.assertEqual(s["longest"][0]["pr_state"], "merged")
        self.assertEqual(s["longest"][0]["hours_since_pr_event"], 7.0)
        self.assertEqual(s["left_now"], 0)

    def test_grouped_item_is_one_wait_per_pr(self):
        s = production.stalls([
            verdict(0, ("#2215 #2213 deps", "ci")),
            verdict(3, ("#2213", "ci"), ("#2215", "ci")),
        ], at(0), at(4))
        self.assertEqual(waits(s), {("#2215", "08:00"): ("ci", 4.0, None), ("#2213", "08:00"): ("ci", 4.0, None)})

    def test_window_clips_the_hours_but_not_the_length(self):
        s = production.stalls([verdict(0, ("#10", "governor")), verdict(30, ("#10", "governor"))], at(24), at(40))
        self.assertEqual(s["longest"][0]["hours"], 40.0)
        self.assertEqual(s["by_waiting_on"]["governor"], {"hours": 16.0, "episodes": 1, "over_24h": 1})
        self.assertEqual(s["verdicts"], 1)

    def test_improve_cards_stale_failed_or_unlanded(self):
        s = production.stalls([
            {"_t": at(-1), "kind": "land.ok", "slug": "improve-x"},        # bin/land in use
            session(0, "start", "improve-quick", "a"), session(1, "end", "improve-quick", "a", status="done"),
            {"_t": at(2), "kind": "land.ok", "slug": "improve-quick"},
            session(0, "start", "improve-failed", "b"), session(1, "end", "improve-failed", "b", status="failed"),
            session(0, "start", "improve-stuck", "c"), session(1, "end", "improve-stuck", "c", status="done"),
            session(19, "start", "improve-young", "d"),
        ], at(0), at(20))
        self.assertEqual({c["card"]: (c["status"], c["hours"], c["failed_or_lost"]) for c in s["improve_cards"]["cards"]},
                         {"stuck": ("done", 20.0, 0), "failed": ("failed", 20.0, 1)})


def sample(h, workers, wait, load, swap=0.0):
    return {"_t": at(h), "kind": "host.sample", "workers": workers, "cpu_wait_pct": wait,
            "load": load, "cores": 4, "swap_pct": swap}


class Host(unittest.TestCase):
    def test_tiers_saturated_and_idle_hours(self):
        s = production.host([
            sample(0, 0, 2.0, 0.4), sample(1, 0, 4.0, 0.8, 50.0),
            sample(2, 0, 3.0, 0.5),                                  # in a pause: not idle
            sample(3, 0, 1.0, 0.2),                                  # in an hour with a tick.hold: not idle
            sample(4, 5, 80.0, 14.0, 90.0),                          # cpu wait over 30: saturated
            sample(5, 6, 20.0, 13.0),                                # load 3.25 per core over 3: saturated
            sample(6, 5, 25.0, 8.0),                                 # neither
            {"_t": at(7), "kind": "host.sample", "workers": 2, "load": 1.0},   # no cores, no wait: measures left out
        ], [(at(1.5), at(2.5))], {at(3)}, 3.0)
        self.assertEqual(s["samples"], 8)
        self.assertEqual(s["by_workers"]["0"], {"n": 4, "cpu_wait_pct": {"median": 3.0, "p90": 4.0},
                                                "load_per_core": {"median": 0.12, "p90": 0.2},
                                                "swap_pct": {"median": 0.0, "p90": 50.0}})
        self.assertEqual(s["by_workers"]["5+"]["n"], 3)
        self.assertEqual(s["by_workers"]["5+"]["cpu_wait_pct"], {"median": 25.0, "p90": 80.0})
        self.assertEqual(s["by_workers"]["1-2"], {"n": 1, "cpu_wait_pct": None, "load_per_core": None, "swap_pct": None})
        self.assertNotIn("3-4", s["by_workers"])
        self.assertEqual((s["saturated"]["hours"], s["saturated"]["by_workers"]), (2, {"5+": 2}))
        self.assertEqual([x["at"][11:16] for x in s["saturated"]["worst"]], ["12:00", "13:00"])
        self.assertEqual(s["idle"], {"hours": 2, "by_day": {"2026-10-01": 2}})



if __name__ == "__main__":
    unittest.main()
