"""`debussy account …` through typer, on a played Claude Code (`world.claude`): each verb parses, calls `Accounts`, prints; refusals
become exit codes."""

import json

from typer.testing import CliRunner

from debussy.session import RateWindowView, Start, Tell
from debussy_cli import app as debussy
from debussy_cli import wiring

run = CliRunner()
MARIE = {"loggedIn": True, "authMethod": "claude.ai", "email": "marie@example.org", "subscriptionType": "pro"}


def account(world, monkeypatch, *args, tty=True, said="", env=None):
    monkeypatch.setattr(wiring, "debussy", lambda: world.debussy)
    monkeypatch.setattr(wiring, "interactive", lambda: tty)
    monkeypatch.delenv("DEBUSSY_SESSION_ID", raising=False)
    for k, v in (env or {}).items():
        monkeypatch.setenv(k, v)
    return run.invoke(debussy.app, ["account", *args], input=said)


def test_show_says_who_is_logged_in_and_its_json(world, monkeypatch):
    r = account(world, monkeypatch, "show")
    assert r.exit_code == 0 and r.output.splitlines() == [
        "logged in jean.dupont@example.org",
        "organization Atelier Dupont",
        "plan max",
        "method claude.ai (firstParty)",
    ]
    j = json.loads(account(world, monkeypatch, "show", "--json").output)
    assert j["logged_in"] is True and j["plan"] == "max" and j["login"] is None


def test_show_logged_out_and_a_login_under_way(world, monkeypatch):
    world.claude(account={"loggedIn": False, "authMethod": "none", "loginExpiresAt": "2026-12-01"})
    world.accounts.login()
    r = account(world, monkeypatch, "show")
    assert r.output.splitlines() == [
        "logged out",
        "method none",
        "login under way https://claude.example/oauth/authorize?state=x",
    ]


def test_show_is_1_when_claude_does_not_answer(world, monkeypatch):
    world.claude(broken=True)
    r = account(world, monkeypatch, "show")
    assert r.exit_code == 1 and "CLAUDE" in r.output


def test_login_prints_the_address_then_takes_the_code(world, monkeypatch):
    world.claude(account={"loggedIn": False}, next={**MARIE, "loginExpiresAt": "2027-01-01T00:00:00Z"})
    r = account(world, monkeypatch, "login", said="bon\n")
    assert r.exit_code == 0, r.output
    assert "https://claude.example/oauth/authorize?state=x" in r.output
    assert r.output.rstrip().endswith(
        "logged in marie@example.org\norganization -\nplan pro\nmethod claude.ai (-)\nexpires 2027-01-01T00:00:00Z"
    )


def test_login_with_a_refused_code_is_2(world, monkeypatch):
    r = account(world, monkeypatch, "login", said="mauvais\n")
    assert r.exit_code == 2 and "CODE" in r.output


def test_login_without_a_terminal_is_2_and_starts_nothing(world, monkeypatch):
    r = account(world, monkeypatch, "login", tty=False)
    assert r.exit_code == 2 and "NO_TERMINAL" in r.output and world.accounts.show().login is None


def test_login_from_a_session_is_3(world, monkeypatch):
    sid = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).session
    r = account(world, monkeypatch, "login", env={"DEBUSSY_SESSION_ID": sid})
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output


def test_logout_and_its_refusal_while_a_session_runs(world, monkeypatch):
    world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=".")))
    r = account(world, monkeypatch, "logout")
    assert r.exit_code == 3 and "RUNNING" in r.output
    world.sessions.stop("alpha")
    r = account(world, monkeypatch, "logout")
    assert r.exit_code == 0 and r.output.splitlines() == ["logged out", "method none"]


WEEK = {"status": "allowed_warning", "rateLimitType": "seven_day", "utilization": 0.76, "resetsAt": 1794236400}


def test_quota_has_the_probe_read_it_when_never_read(world, monkeypatch):
    world.claude(quota=WEEK)
    r = account(world, monkeypatch, "quota")
    assert r.exit_code == 0 and r.output.splitlines()[0] == "seven_day 76% warn (allowed_warning) resets 2026-11-09T15:00:00Z"
    assert r.output.splitlines()[1:3] == ["level warn", "read 2026-11-08T10:00:02Z by the probe"]
    assert json.loads(account(world, monkeypatch, "quota", "--json").output)["reading"]["source"] == "probe"


def test_quota_from_a_run_never_read_and_a_failed_probe(world, monkeypatch):
    world.claude(probe_fails=True)
    r = account(world, monkeypatch, "quota")
    assert r.output.splitlines()[0].startswith("quota - (never read") and "probe failed" in r.output
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(run, RateWindowView(kind="five_hour", used=0.5, resets_at="2026-11-08T09:00:00Z", status="allowed"))
    world.sessions.sweep()
    r = account(world, monkeypatch, "quota", "--fresh")
    assert "five_hour 50% neutral (allowed) resets 2026-11-08T09:00:00Z (reset since)" in r.output and "by the session alpha" in r.output


def test_quota_history_prints_each_window_s_points(world, monkeypatch):
    assert account(world, monkeypatch, "quota-history").output == "24h: no reading kept yet\n"
    run = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).run
    world.agent.rate_limits(run, RateWindowView(kind="five_hour", used=0.5, resets_at="2026-11-08T12:00:00Z", status="allowed"))
    world.debussy.sweep()
    r = account(world, monkeypatch, "quota-history", "--period", "7d")
    lines = r.output.splitlines()
    assert r.exit_code == 0 and lines[0].startswith("7d: a point per 30 min at most, since 2026-11-08T10:")
    assert lines[1] == "five_hour" and lines[2].startswith("  2026-11-08T10:") and lines[2].endswith(" 50%")
    assert json.loads(account(world, monkeypatch, "quota-history", "--json").output)["series"][0]["kind"] == "five_hour"
    assert account(world, monkeypatch, "quota-history", "--period", "1y").exit_code == 2


def test_expect_an_account_then_warned_when_another_is_logged_in(world, monkeypatch):
    r = account(world, monkeypatch, "expect", "--email", "jean.dupont@example.org")
    assert r.exit_code == 0 and r.output.splitlines()[-1] == "expected jean.dupont@example.org"
    world.claude(account=MARIE)
    r = account(world, monkeypatch, "show")
    assert r.output.splitlines()[-1].startswith("expected jean.dupont@example.org, but Claude Code was seen logged in to marie@example.org")
    assert "but Claude Code was seen logged in to marie@example.org" in account(world, monkeypatch, "quota").output
    r = account(world, monkeypatch, "expect", "--none")
    assert r.exit_code == 0 and "expected" not in r.output


def test_expect_needs_one_option_and_an_email(world, monkeypatch):
    for args in ([], ["--email", "a@b.c", "--none"]):
        r = account(world, monkeypatch, "expect", *args)
        assert r.exit_code == 2 and "EXPECT" in r.output
    r = account(world, monkeypatch, "expect", "--email", "jean")
    assert r.exit_code == 2 and "EMAIL" in r.output


def test_expect_from_a_session_is_3(world, monkeypatch):
    sid = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).session
    r = account(world, monkeypatch, "expect", "--none", env={"DEBUSSY_SESSION_ID": sid})
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output
