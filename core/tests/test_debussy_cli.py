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
    monkeypatch.setenv("DEBUSSY_SESSION_ID", a.session)
    invoke(world, monkeypatch, "tell", "beta", "salut", "--create")
    assert world.sessions.get("beta").messages[0].sender == "alpha"


def test_tell_with_a_thread_and_list_shows_id_owner_and_thread(world, monkeypatch):
    assert invoke(world, monkeypatch, "tell", "alpha", "x", "--create", "--thread", "fil-1").exit_code == 0
    out = invoke(world, monkeypatch, "list").output
    sid = world.sessions.get("alpha").session.id
    assert sid[:8] in out and "director" in out and "fil-1" in out and "1/4 en cours" in out
    assert json.loads(invoke(world, monkeypatch, "list", "--thread", "fil-1", "--json").output)["sessions"][0]["thread"] == "fil-1"
    assert json.loads(invoke(world, monkeypatch, "list", "--thread", "autre", "--json").output)["sessions"] == []


def test_list_status_and_all(world, monkeypatch):
    t = world.sessions.tell(__import__("debussy.service.session_ops", fromlist=["x"]).Tell(name="a", text="x", start={}))
    world.agent.finish(t.run)
    world.sessions.sweep()
    invoke(world, monkeypatch, "stop", "a")
    assert json.loads(invoke(world, monkeypatch, "list", "--json").output)["sessions"] == []
    assert len(json.loads(invoke(world, monkeypatch, "list", "--all", "--json").output)["sessions"]) == 1
    assert invoke(world, monkeypatch, "list", "--status", "sleeping").exit_code == 2


def test_show_prints_owner_thread_runs_and_messages(world, monkeypatch):
    invoke(world, monkeypatch, "tell", "alpha", "salut", "--create", "--thread", "fil-1")
    out = invoke(world, monkeypatch, "show", "alpha").output
    assert "owner director  thread fil-1" in out and "run 1 starting" in out and "[director] salut (delivered)" in out


def test_show_steps(world, monkeypatch):
    t = world.sessions.tell(__import__("debussy.service.session_ops", fromlist=["x"]).Tell(name="a", text="x", start={}))
    world.agent.say(t.run, "je travaille")
    assert json.loads(invoke(world, monkeypatch, "show", "a", "--steps", "3", "--json").output)["steps"][0]["text"] == "je travaille"


def test_sweep_command(world, monkeypatch):
    t = world.sessions.tell(__import__("debussy.service.session_ops", fromlist=["x"]).Tell(name="a", text="x", start={}))
    world.agent.finish(t.run)
    assert invoke(world, monkeypatch, "sweep").output.strip() == "settled 1, delivered 0"


def test_queued_and_held_outcomes_exit_0(world, monkeypatch):
    invoke(world, monkeypatch, "tell", "a", "x", "--create")
    r = invoke(world, monkeypatch, "tell", "a", "y")
    assert r.exit_code == 0 and r.output.startswith("queued a")


def test_stop_reports_the_killed_run(world, monkeypatch):
    invoke(world, monkeypatch, "tell", "a", "x", "--create")
    assert "stopped a (run " in invoke(world, monkeypatch, "stop", "a", "--reason", "fin").output


def test_an_unknown_session_id_in_the_environment_falls_back_to_the_director(world):
    assert debussy.caller_of(world.sessions, {"GUILDERY_SESSION_ID": "x"}).kind == "director"
    assert debussy.caller_of(world.sessions, {"DEBUSSY_SESSION_ID": "ghost"}).kind == "director"
    assert debussy.caller_of(world.sessions, {}).sender == "director"


def test_the_root_lists_the_session_group():
    r = run.invoke(debussy.app, ["--help"])
    assert r.exit_code == 0 and "session" in r.output
    h = run.invoke(debussy.app, ["session", "--help"])
    assert all(v in h.output for v in ("tell", "show", "list", "stop", "sweep"))


def test_an_error_prints_its_code_and_reason(world, monkeypatch):
    r = invoke(world, monkeypatch, "show", "ghost")
    assert r.exit_code == 1 and r.output.startswith("NOT_FOUND:")
