"""`debussy account …` through typer, on a played Claude Code (`world.claude`): each verb parses, calls `Accounts`, prints; refusals
become exit codes."""

import json

from typer.testing import CliRunner

from debussy.session import Start, Tell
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
        "login under way https://claude.example/oauth/authorize?console=0&state=x",
    ]


def test_show_is_1_when_claude_does_not_answer(world, monkeypatch):
    world.claude(broken=True)
    r = account(world, monkeypatch, "show")
    assert r.exit_code == 1 and "CLAUDE" in r.output


def test_login_prints_the_address_then_takes_the_code(world, monkeypatch):
    world.claude(account={"loggedIn": False}, next={**MARIE, "loginExpiresAt": "2027-01-01T00:00:00Z"})
    r = account(world, monkeypatch, "login", "--console", said="bon\n")
    assert r.exit_code == 0, r.output
    assert "https://claude.example/oauth/authorize?console=1&state=x" in r.output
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
