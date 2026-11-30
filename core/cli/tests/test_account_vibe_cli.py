"""`debussy account … --harness vibe` through typer, on a played Mistral Vibe (`world.vibe`): the key is asked for without being shown, and
is in no output; the same verbs, the same exit codes."""

import hashlib
import json
import stat

from debussy.session import Start, Tell

KEY = "sk-good-1234abcd"


def test_show_says_a_key_is_there_by_its_last_four_characters_and_nothing_of_who(world, cli):
    assert cli("account", "show", "--harness", "vibe").output.splitlines() == ["logged out"]
    _ = world.accounts
    world.vibe_dir.mkdir(parents=True)
    (world.vibe_dir / ".env").write_text(f"MISTRAL_API_KEY={KEY}\n")
    r = cli("account", "show", "--harness", "vibe")
    assert (
        r.output.splitlines() == ["logged in with a key ending in abcd (.env)", "plan unknown until Vibe has run"] and KEY not in r.output
    )
    j = json.loads(cli("account", "show", "--harness", "vibe", "--json").output)
    assert j["harness"] == "vibe" and j["hint"] == "abcd" and KEY not in json.dumps(j)


def test_show_says_the_plan_vibe_cached_for_the_key_in_words(world, cli):
    _ = world.accounts
    world.vibe_dir.mkdir(parents=True)
    (world.vibe_dir / ".env").write_text(f"MISTRAL_API_KEY={KEY}\n")
    digest = hashlib.sha256(KEY.encode()).hexdigest()[:32]
    for plan_type, said in (("chat", "plan subscription"), ("api", "plan API"), ("mistral_code", "plan mistral_code")):
        (world.vibe_dir / "whoami_cache.json").write_text(json.dumps({digest: {"payload": {"plan_type": plan_type}}}))
        assert cli("account", "show", "--harness", "vibe").output.splitlines()[-1] == said
    assert json.loads(cli("account", "show", "--harness", "vibe", "--json").output)["plan"] == "mistral_code"


def test_login_shows_the_console_s_address_and_takes_the_key_without_showing_it(world, cli):
    r = cli("account", "login", "--harness", "vibe", "--key", input=f"{KEY}\n", tty=True)
    assert r.exit_code == 0, r.output
    assert "https://console.mistral.ai/api-keys" in r.output and KEY not in r.output
    assert "logged in with a key ending in abcd (.env)" in r.output
    assert f"MISTRAL_API_KEY={KEY}" in (world.vibe_dir / ".env").read_text()


def test_login_with_a_refused_key_is_2_and_keeps_nothing(world, cli):
    world.vibe(echo_key=True)
    r = cli("account", "login", "--harness", "vibe", "--key", input="sk-bad-9999wxyz\n", tty=True)
    assert r.exit_code == 2 and "KEY_REFUSED" in r.output and "9999wxyz" not in r.output and "sk-bad" not in r.output
    assert not cli("account", "show", "--harness", "vibe", "--json").output.count('"logged_in": true')


def test_login_without_a_terminal_is_2_and_starts_nothing(world, cli):
    r = cli("account", "login", "--harness", "vibe", tty=False)
    assert r.exit_code == 2 and "NO_TERMINAL" in r.output and world.accounts.show("vibe").login is None


def test_login_from_a_session_is_3(world, cli):
    sid = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).session
    r = cli("account", "login", "--harness", "vibe", env={"DEBUSSY_SESSION_ID": sid}, tty=True)
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output and "Mistral" in r.output


def test_check_is_0_when_it_answers_and_1_when_it_does_not(world, cli):
    r = cli("account", "check", "--harness", "vibe")
    assert r.exit_code == 1 and "aucune clé" in r.output
    cli("account", "login", "--harness", "vibe", "--key", input=f"{KEY}\n", tty=True)
    r = cli("account", "check", "--harness", "vibe")
    assert r.exit_code == 0 and r.output.splitlines()[-1] == "ok" and KEY not in r.output
    assert json.loads(cli("account", "check", "--harness", "vibe", "--json").output)["ok"] is True
    world.vibe(good=[])
    r = cli("account", "check", "--harness", "vibe")
    assert r.exit_code == 1 and "Invalid API key" in r.output and KEY not in r.output


def test_check_of_claude_is_its_default(cli):
    r = cli("account", "check")
    assert r.exit_code == 0 and r.output.splitlines()[-1] == "ok"


def test_logout_takes_the_key_out_and_is_refused_while_a_vibe_session_runs(world, cli):
    cli("account", "login", "--harness", "vibe", "--key", input=f"{KEY}\n", tty=True)
    world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=".", harness="vibe")))
    r = cli("account", "logout", "--harness", "vibe")
    assert r.exit_code == 3 and "RUNNING" in r.output
    world.sessions.stop("alpha")
    r = cli("account", "logout", "--harness", "vibe")
    assert r.exit_code == 0 and r.output.splitlines()[0] == "logged out"
    assert "not revoked at its provider" in r.output


def test_an_unknown_harness_is_2(cli):
    r = cli("account", "show", "--harness", "gpt")
    assert r.exit_code == 2 and "HARNESS" in r.output


def test_login_hands_the_terminal_to_vibe_setup_and_says_the_key_it_left(world, cli):
    world.vibe(setup_key=KEY)
    r = cli("account", "login", "--harness", "vibe", tty=True)
    assert r.exit_code == 0, r.output
    assert "logged in with a key ending in abcd (.env)" in r.output and KEY not in r.output
    assert world.vibe_said()["calls"][-1]["args"] == ["--setup"]
    assert stat.S_IMODE((world.vibe_dir / ".env").stat().st_mode) == 0o600


def test_login_where_vibe_leaves_no_key_is_2_with_a_clear_message(world, cli):
    r = cli("account", "login", "--harness", "vibe", tty=True)
    assert r.exit_code == 2 and "NO_KEY" in r.output and "MISTRAL_API_KEY" in r.output
    assert not (world.vibe_dir / ".env").exists()


def test_login_setup_from_a_session_is_3(world, cli):
    sid = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).session
    r = cli("account", "login", "--harness", "vibe", env={"DEBUSSY_SESSION_ID": sid}, tty=True)
    assert r.exit_code == 3 and "DIRECTOR_ONLY" in r.output
    assert "calls" not in world.vibe_said()


def test_key_is_vibe_s_alone(world, cli):
    r = cli("account", "login", "--key", input="x\n", tty=True)
    assert r.exit_code == 2 and "KEY" in r.output
