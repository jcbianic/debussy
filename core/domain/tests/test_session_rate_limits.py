"""What the runs saw of the account's rate limits: read from Claude Code's stream (`rate_limit_event`), kept on the run by the pass,
the last reading served by `Sessions.rate_limits()`. Session keeps the fact and never acts on it."""

import json

from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS
from debussy.session import RateWindowView, Start, Tell, rate_windows_of
from debussy.session.model import RateWindow
from debussy.session.stream import parse_stream

WEEK = RateWindowView(kind="seven_day", used=0.76, resets_at="2026-11-12T12:00:00Z", status="allowed_warning")
FIVE = RateWindowView(kind="five_hour", used=0.2, resets_at="2026-11-08T15:00:00Z", status="allowed")


def event(info):
    return json.dumps({"type": "rate_limit_event", "rate_limit_info": info})


def test_the_stream_s_last_rate_limit_event_gives_its_windows():
    first = event({"status": "allowed", "rateLimitType": "five_hour", "utilization": 0.1, "resetsAt": 1794236400})
    last = event(
        {
            "status": "allowed_warning",
            "rateLimitType": "seven_day",
            "utilization": 0.76,
            "resetsAt": 1794236400,
            "unifiedWindows": {
                "seven_day": {"utilization": 0.76, "resetsAt": 1794236400, "status": "allowed_warning"},
                "five_hour": {"utilization": 0.2, "status": "allowed"},
                "seven_day_opus": {"status": "allowed"},  # no share used: left out
            },
        }
    )
    summary, _, _ = parse_stream([first, "not json", last, json.dumps({"type": "result", "total_cost_usd": 0.1})])
    assert summary.rate_limits == (
        RateWindow("five_hour", 0.2, "", "allowed"),
        RateWindow("seven_day", 0.76, "2026-11-09T15:00:00Z", "allowed_warning"),
    )
    assert summary.cost == 0.1


def test_an_event_without_windows_gives_the_one_it_is_about():
    one = event({"status": "rejected", "rateLimitType": "five_hour", "utilization": 1, "resetsAt": 1794236400})
    assert [w.kind for w in rate_windows_of([one])] == ["five_hour"] and rate_windows_of([one])[0].status == "rejected"
    assert rate_windows_of([event("x"), event({"status": "allowed"}), json.dumps({"type": "rate_limit_event"})]) == []


def test_the_pass_keeps_on_the_run_what_it_saw_and_when(world):
    assert world.sessions.rate_limits() is None
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(run, FIVE, WEEK)
    world.sessions.sweep()
    seen = world.sessions.rate_limits()
    assert seen is not None and seen.session_name == "alpha" and seen.run == run
    assert [(w.kind, w.used, w.status) for w in seen.windows] == [("five_hour", 0.2, "allowed"), ("seven_day", 0.76, "allowed_warning")]
    at = seen.seen_at
    world.sessions.sweep()  # the same reading: not read again
    assert world.sessions.rate_limits().seen_at == at
    world.agent.finish(run, result="fait")
    world.sessions.sweep()
    assert world.sessions.rate_limits().seen_at == at


def test_the_last_reading_wins_whatever_session_saw_it(world):
    a = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    b = world.sessions.tell(Tell(name="beta", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(a, WEEK)
    world.sessions.sweep()
    world.agent.rate_limits(b, RateWindowView(kind="seven_day", used=0.8, resets_at=WEEK.resets_at, status="allowed_warning"))
    world.sessions.sweep()
    seen = world.sessions.rate_limits()
    assert seen is not None and seen.session_name == "beta" and seen.windows[0].used == 0.8


def test_a_run_that_saw_nothing_keeps_nothing(world):
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.finish(run, result="fait")
    world.sessions.sweep()
    assert world.sessions.rate_limits() is None


def test_migration_9_adds_the_reading_to_the_runs_already_there(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[:8], migrate=True)
    old.db.execute(
        "INSERT INTO sessions (id, name, started_at, owner_kind, requester_kind, status) VALUES ('id-a', 'alpha', 't', 'director', 'director', 'done')"
    )
    old.db.execute("INSERT INTO runs (id, session_id, n, status, started_at, by_kind) VALUES ('r1', 'id-a', 1, 'done', 't', 'director')")
    old.db.close()
    new = Ledger(path, MIGRATIONS, migrate=True)
    assert tuple(new.db.execute("SELECT rate_limits, rate_limits_at FROM runs").fetchone()) == ("", None)
