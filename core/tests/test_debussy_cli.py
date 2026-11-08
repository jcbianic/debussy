import json

from typer.testing import CliRunner

from debussy.api.cli import debussy

run = CliRunner()


def invoke(world, monkeypatch, *args):
    monkeypatch.setattr(debussy, "_factory", lambda: world.sessions)
    return run.invoke(debussy.app, ["session", *args])


def test_tell_show_list_stop(world, monkeypatch):
    r = invoke(world, monkeypatch, "tell", "alpha", "salut", "--cwd", "/w")
    assert r.exit_code == 0 and r.output.startswith("started alpha")
    r = invoke(world, monkeypatch, "list", "--json")
    assert json.loads(r.output)["sessions"][0]["name"] == "alpha"
    assert "alpha" in invoke(world, monkeypatch, "show", "alpha").output
    assert invoke(world, monkeypatch, "stop", "alpha").exit_code == 0
    assert json.loads(invoke(world, monkeypatch, "list", "--json").output)["sessions"] == []


def test_exit_codes(world, monkeypatch):
    assert invoke(world, monkeypatch, "tell", "ghost", "x").exit_code == 1
    assert invoke(world, monkeypatch, "show", "ghost").exit_code == 1
    invoke(world, monkeypatch, "tell", "alpha", "x", "--cwd", "/w")
    assert invoke(world, monkeypatch, "tell", "alpha", "x", "--cwd", "/w").exit_code == 2
    world.paused = True
    assert invoke(world, monkeypatch, "tell", "alpha", "y").exit_code == 3


def test_caller_is_the_session_that_runs_it(world, monkeypatch):
    a = world.sessions.tell(__import__("debussy.service.session_ops", fromlist=["x"]).Tell(
        name="alpha", text="x", start={"cwd": "/w"}))
    monkeypatch.setenv("GUILDERY_SESSION_ID", a.session)
    invoke(world, monkeypatch, "tell", "beta", "salut", "--create")
    assert world.sessions.get("beta").messages[0].sender == "alpha"
