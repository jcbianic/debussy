"""Ledger: the event log, journals, cost of sessions, the quota and its pace, the board's stats."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))
sys.path.insert(0, str(ROOT / "bin/lib"))

from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import PARIS, StateStore  # noqa: E402
from guildery.service.ledger import Ledger  # noqa: E402
import usage_split  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)   # Tue 13:00 in Paris
CONF = 'WEEKLY_HARD_PCT="95"\nFIVE_HOUR_HOLD_PCT="90"\nFIVE_HOUR_FRUGAL_PCT="40"\n'


def iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.git = None
        self.build()

    def build(self, conf: str = CONF, now: datetime = NOW):
        (self.home / "guildery.conf").write_text(conf)
        self.now = now
        self.store = StateStore(self.home, clock=lambda: self.now)
        self.ledger = Ledger(self.store, Settings.load(self.home, {}, now=now.timestamp()), home=self.home,
                             git=self.git, clock=lambda: self.now)

    def put(self, path: str, doc):
        self.store.write(path, doc)


class Events(Case):
    def test_record_then_read_back(self):
        self.ledger.record("pr.opened", pr=7)
        e = self.ledger.events()
        self.assertEqual([(x["kind"], x["pr"]) for x in e], [("pr.opened", 7)])
        self.assertTrue(e[0]["ts"].startswith("2026-11-03T13:00:00"))

    def test_days_kinds_limit_and_order(self):
        for hours, kind in ((-30, "a"), (-2, "b"), (0, "a"), (1, "c")):
            self.store.log(kind, when=NOW + timedelta(hours=hours))
        self.assertEqual([e["kind"] for e in self.ledger.events()], ["b", "a", "c"])   # today's file only, oldest first
        self.assertEqual([e["kind"] for e in self.ledger.events(days=2)], ["a", "b", "a", "c"])
        self.assertEqual([e["kind"] for e in self.ledger.events(days=2, kinds=["a"])], ["a", "a"])
        self.assertEqual([e["kind"] for e in self.ledger.events(days=2, limit=2)], ["a", "c"])
        self.assertEqual([e["kind"] for e in self.ledger.events("2026-11-02")], ["a"])

    def test_a_broken_line_and_a_missing_day_are_skipped(self):
        self.store.log("ok")
        day = self.home / "memory/log/events/2026-11-03.jsonl"
        day.write_text("not json\n" + day.read_text() + "[1]\n")
        self.assertEqual([e["kind"] for e in self.ledger.events()], ["ok"])
        self.assertEqual(self.ledger.events("2020-01-01"), [])


class Journal(Case):
    def test_the_three_journals(self):
        self.put("memory/journal/2026-11-03.md", "governor\n")
        self.put("memory/log/daily/2026-11-03.md", "daily\n")
        self.assertEqual(self.ledger.journal(), "governor\n")
        self.assertEqual(self.ledger.journal("2026-11-03", "daily"), "daily\n")
        self.assertEqual(self.ledger.journal("2026-11-03", "weekly"), "")
        self.assertEqual(self.ledger.journal("2026-11-02"), "")
        with self.assertRaises(ValueError):
            self.ledger.journal(kind="other")


def session(sid, role, started, ended, cost, **more):
    return {"id": sid, "role": role, "status": "done", "started_at": iso(started), "ended_at": iso(ended),
            "cost_usd": cost, **more}


class Cost(Case):
    def test_by_model_release_purpose_role_day(self):
        h = lambda n: NOW - timedelta(hours=n)   # noqa: E731
        sessions = [
            session("a", "build-1", h(3), h(2), 1.0, model="claude-opus-4", release="1.4.0", effort="high"),
            session("b", "build-2", h(2), h(1), 2.0, model_id="claude-opus-4-7", model="sonnet", release="1.4.0"),
            session("c", "governor", h(5), h(4.5), 0.5, model="sonnet"),
            session("d", "build-3", h(30), h(29), 9.0, model="haiku", release="1.3.0"),          # yesterday
            session("e", "build-9", h(24 * 40), h(24 * 40 - 1), 99.0, model="opus"),            # out of the window
            {"id": "f", "role": "build-4", "status": "running", "started_at": iso(h(1)), "cost_usd": 5},
            session("g", "improve-x", h(1), h(0.5), None, model="mystery"),
        ]
        for s in sessions:
            self.put(f"runtime/sessions/{s['id']}.json", s)
        (self.home / "runtime/sessions/broken.json").write_text("{")
        r = self.ledger.cost(days=3)
        self.assertEqual((r.days, r.since), (3, "2026-11-01"))
        self.assertEqual((r.total.n, r.total.cost_usd, r.total.cost_mean_usd), (5, 12.5, 3.12))
        self.assertEqual([(x.key, x.n, x.cost_usd) for x in r.by_model],
                         [("haiku", 1, 9.0), ("opus", 2, 3.0), ("sonnet", 1, 0.5), ("autre", 1, 0.0)])
        self.assertEqual([(x.key, x.cost_usd) for x in r.by_release], [("1.3.0", 9.0), ("1.4.0", 3.0)])
        self.assertEqual([x.key for x in r.by_purpose], ["release", "auto-guidage", "auto-amélioration"])
        self.assertEqual([x.key for x in r.by_role], ["build", "governor", "improve"])
        self.assertEqual([x.key for x in r.by_effort], ["high", "défaut omp"])
        self.assertEqual([(x.key, x.n) for x in r.by_day], [("2026-11-01", 0), ("2026-11-02", 1), ("2026-11-03", 4)])
        self.assertEqual(r.by_day[0].cost_mean_usd, None)
        self.assertEqual(r.by_day[2].dur_median_s, 2700)

    def test_a_record_rewritten_is_read_again(self):
        self.put("runtime/sessions/a.json", session("a", "build-1", NOW - timedelta(hours=2), NOW - timedelta(hours=1), 1.0))
        self.assertEqual(self.ledger.cost(1).total.cost_usd, 1.0)
        self.put("runtime/sessions/a.json", session("a", "build-1", NOW - timedelta(hours=2), NOW - timedelta(hours=1), 4.0))
        self.assertEqual(self.ledger.cost(1).total.cost_usd, 4.0)
        (self.home / "runtime/sessions/a.json").unlink()
        self.assertEqual(self.ledger.cost(1).total.n, 0)

    def test_purpose_rules_agree_with_usage_split(self):
        for i, (role, thread, want) in enumerate(usage_split.TABLE):
            self.put(f"runtime/sessions/{i}.json", session(str(i), role, NOW - timedelta(hours=2), NOW - timedelta(hours=1), 1.0, thread=thread))
        r = self.ledger.cost(1)
        expected = {}
        for _, _, want in usage_split.TABLE:
            expected[want] = expected.get(want, 0) + 1
        self.assertEqual({x.key: x.n for x in r.by_purpose}, expected)


def usage(week=40.0, five=10.0, fetched_ago_min=3, week_resets_in_h=100.0, five_resets_in_h=2.0, **extra):
    return {"fetched_at": (NOW - timedelta(minutes=fetched_ago_min)).timestamp(),
            "five_hour": {"utilization": five, "resets_at": iso(NOW + timedelta(hours=five_resets_in_h))},
            "seven_day": {"utilization": week, "resets_at": iso(NOW + timedelta(hours=week_resets_in_h)), **extra}}


class Quota(Case):
    def test_windows_and_an_on_pace_week(self):
        self.put("runtime/usage.json", usage(week=40.0, five=12.55))
        q = self.ledger.quota()
        self.assertEqual((q.week.percent, q.five_hour.percent), (40.0, 12.6))
        self.assertEqual(q.week.resets_at, NOW + timedelta(hours=100))
        self.assertEqual(q.fetched_at, NOW - timedelta(minutes=3))
        self.assertFalse(q.week_stale or q.five_hour_stale or q.locked)
        # 68 h elapsed -> (68 + 24) / 168 = 54.8 % of the week available
        self.assertEqual((q.pace.verdict, q.pace.allowance, q.pace.rc), ("ok", 54.8, 0))

    def test_pace_verdicts(self):
        cases = [(dict(week=60.0), "ahead"), (dict(five=95.0), "hold"), (dict(week=96.0), "hard"),
                 (dict(fetched_ago_min=61), "unknown"), (dict(week_resets_in_h=-1), "unknown")]
        for kw, want in cases:
            with self.subTest(**kw):
                self.put("runtime/usage.json", usage(**kw))
                self.assertEqual(self.ledger.quota().pace.verdict, want)

    def test_no_cache_is_unknown(self):
        q = self.ledger.quota()
        self.assertEqual((q.week, q.five_hour, q.fetched_at, q.pace.verdict), (None, None, None, "unknown"))

    def test_a_reset_window_is_stale_not_shown(self):
        self.put("runtime/usage.json", usage(five=96.0, five_resets_in_h=-0.5))
        q = self.ledger.quota()
        self.assertEqual((q.five_hour, q.five_hour_stale, q.week.percent, q.week_stale), (None, True, 40.0, False))

    def test_a_window_with_no_reset_date_has_not_started(self):
        d = usage()
        d["five_hour"] = {"utilization": 0.0, "resets_at": None}
        self.put("runtime/usage.json", d)
        q = self.ledger.quota()
        self.assertEqual((q.five_hour, q.five_hour_stale), (None, False))

    def test_locked_reason_takes_the_window_reset(self):
        self.put("runtime/usage.json", usage(week=100.0, locked_reason="  weekly limit  "))
        q = self.ledger.quota()
        self.assertEqual((q.locked.message, q.locked.resets_at), ("weekly limit", NOW + timedelta(hours=100)))

    def test_thresholds_and_budget_come_from_the_conf(self):
        self.put("runtime/usage.json", usage(week=60.0))
        self.build(CONF + 'WEEKLY_HARD_PCT="55"\n')
        self.put("runtime/usage.json", usage(week=60.0))
        self.assertEqual(self.ledger.quota().pace.verdict, "hard")
        # "use the week": no pace, hard stop at 99
        until = iso(NOW + timedelta(hours=5))
        self.put("operating/budget.json", {"week": {"mode": "burn", "until": until}})
        self.build(CONF.replace('"95"', '"50"') + 'DRIVE_EVERY_MIN=30 POOL_MAX=3 IMPROVE_MAX=1 AUTO_MAX=1\n'
                   f'BUDGET_FILE="{self.home}/operating/budget.json"\nBUDGET_EAGER=""\n')
        self.put("runtime/usage.json", usage(week=60.0))
        self.assertEqual(self.ledger.quota().pace.verdict, "ok")

    def test_pace_until_shortens_the_week(self):
        self.put("runtime/usage.json", usage(week=25.0, week_resets_in_h=160))   # 8 h in: 19.0 % available
        self.assertEqual(self.ledger.quota().pace.verdict, "ahead")
        self.build(CONF + f'PACE_UNTIL="{iso(NOW + timedelta(hours=10))}"\n')   # paced over 18 h: all of it available
        self.put("runtime/usage.json", usage(week=25.0, week_resets_in_h=160))
        q = self.ledger.quota().pace
        self.assertEqual((q.verdict, q.pace_h, q.allowance), ("ok", 18.0, 100.0))


class Stats(Case):
    def cards(self):
        d = lambda days: iso(NOW - timedelta(days=days))   # noqa: E731
        return [
            {"id": "a", "stage": "delivered", "done_at": d(2), "framed_at": d(4), "reply": {"answer": "go", "at": d(3)}},
            {"id": "b", "stage": "delivered", "done_at": d(1)},
            {"id": "old", "stage": "delivered", "done_at": d(40)},
            {"id": "c", "stage": "closed", "done_at": d(1), "reply": {"answer": "close", "at": d(1)}},
            {"id": "exp", "stage": "closed", "done_at": d(1), "reply": {}},
        ]

    def test_delivered_rejected_waiting_and_target(self):
        s = self.ledger.stats(self.cards(), {"a": 60_000, "b": None, "old": 5}, {})
        self.assertEqual((s.delivered, s.delivered_mean_ms, s.delivered_median_ms), (2, 60_000, 60_000))
        self.assertEqual((s.rejected, s.reverted, s.target_ms, s.window_days), (1, 0, 120 * 60_000, 30))
        self.assertEqual(s.waiting_verdict_ms, 24 * 3600_000 * 1 + 0)   # a: framed 4 d ago, answered 3 d ago; c: no framed_at
        self.assertEqual((s.unpublished, s.shipped), (None, ("a", "b")))   # no git

    def test_nothing_measured_stays_absent(self):
        s = self.ledger.stats([], {}, {})
        self.assertEqual((s.delivered, s.delivered_mean_ms, s.waiting_verdict_ms), (0, None, None))

    def test_target_from_the_instance_file_or_the_default(self):
        for v, want in ((45, 45), (0, 120), (1.5, 120), ("30", 120), (True, 120), (10**9, 120)):
            with self.subTest(v=v):
                self.put("core/etc/improvement-themes.json", {"delivery_target_min": v})
                self.assertEqual(self.ledger.stats([], {}, {}).target_ms, want * 60_000)
        (self.home / "core/etc/improvement-themes.json").write_text("nope")
        self.assertEqual(self.ledger.stats([], {}, {}).target_ms, 120 * 60_000)

    def test_reverts_count_in_the_window_only(self):
        revert = {"kind": "land.refused", "reason": "inactive", "detail": "console down, reverted by abc"}
        lands = {"improve-a": [{**revert, "ts": iso(NOW - timedelta(days=1))}, {**revert, "ts": iso(NOW - timedelta(days=45))},
                               {"kind": "land.refused", "reason": "inactive", "detail": "other", "ts": iso(NOW)}]}
        self.assertEqual(self.ledger.stats([], {}, lands).reverted, 1)

    def test_unpublished_asks_git_for_commits_not_on_origin(self):
        class FakeGit:
            def __init__(self, out): self.out, self.asked = out, []

            def read(self, *args):
                self.asked.append(args)
                if isinstance(self.out, Exception):
                    raise self.out
                return self.out
        lands = {"improve-a": [{"kind": "land.ok", "commits": ["c1"]}], "improve-b": [{"kind": "land.ok", "commits": ["c2"]}],
                 "improve-x": [{"kind": "land.refused", "commits": ["c1"]}]}
        self.git = FakeGit("c1\nc9\n")
        self.build()
        s = self.ledger.stats(self.cards(), {}, lands)
        self.assertEqual(s.unpublished, 1)
        self.assertEqual(self.git.asked, [("rev-list", "main", "^origin/main")])
        from guildery.repository.git import GitError
        self.git = FakeGit(GitError("no origin/main"))
        self.build()
        self.assertIsNone(self.ledger.stats(self.cards(), {}, lands).unpublished)
