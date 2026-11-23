"""The Mistral Vibe account, the second port of the account brick (ADR 0020 D12, ADR 0090 D9): Vibe has no command of its own for it, so
it is the key in `<vibe_dir>/.env` (shown by its last four characters), written by the login, taken out by the logout, tried by the
smallest `vibe -p`. Vibe is played by fake-vibe-account.py (`world.vibe`); no real key is ever used."""

import hashlib
import json
import socket
import stat

import pytest

from debussy.account import wire
from debussy.account.provider import Provider
from debussy.account.vibe import CONSOLE_URL, Vibe
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings
from debussy.session import Start, Tell

KEY = "sk-good-1234abcd"
BAD = "sk-bad-9999wxyz"


def kind(e: pytest.ExceptionInfo[DomainError]) -> tuple[Kind, str]:
    return e.value.kind, e.value.code


def env_of(world) -> str:
    return str((world.vibe_dir / ".env").read_text())


def logged_in(world, key: str = KEY, other: str = "OTHER=1\n"):
    world.accounts.login(harness="vibe")
    (world.vibe_dir).mkdir(parents=True, exist_ok=True)
    (world.vibe_dir / ".env").write_text(other)
    return world.accounts.code(key, harness="vibe")


# ---------------------------------------------------------------------------------------------------------------------- the port


def test_the_claude_adapter_satisfies_the_port(world):
    assert all(isinstance(p, Provider) for p in world.accounts._providers.values())


def test_a_harness_without_an_account_is_invalid(world):
    for act in (lambda: world.accounts.show("gpt"), lambda: world.accounts.check("gpt")):
        with pytest.raises(DomainError) as e:
            act()
        assert kind(e) == (Kind.INVALID, "HARNESS")


def cached(world, key: str, plan_type: str, *, stored_at: int = 1) -> None:
    """The entry Vibe keeps of /whoami under the hashed key (`<vibe_dir>/whoami_cache.json`, format 3)."""
    entry = {"format": 3, "stored_at_timestamp": stored_at, "payload": {"plan_type": plan_type, "plan_name": "X"}}
    world.vibe_dir.mkdir(parents=True, exist_ok=True)
    (world.vibe_dir / "whoami_cache.json").write_text(json.dumps({hashlib.sha256(key.encode()).hexdigest()[:32]: entry}))


def keyed(world, key: str = KEY) -> None:
    world.vibe_dir.mkdir(parents=True, exist_ok=True)
    (world.vibe_dir / ".env").write_text(f"MISTRAL_API_KEY={key}\n")


def test_the_plan_is_read_from_vibe_s_cache_under_the_current_key_whatever_its_age(world):
    _ = world.accounts
    keyed(world)
    assert world.accounts.show("vibe").plan == ""  # Vibe has not run: unknown
    for plan_type in ("chat", "api", "mistral_code"):
        cached(world, KEY, plan_type)  # stored_at 1: years old, and it counts all the same
        assert world.accounts.show("vibe").plan == plan_type


def test_a_cache_of_another_key_or_a_broken_one_says_no_plan(world):
    _ = world.accounts
    keyed(world)
    cached(world, BAD, "chat")
    assert world.accounts.show("vibe").plan == ""
    for text in (
        "not json",
        "[]",
        json.dumps({"x": 1}),
        json.dumps({hashlib.sha256(KEY.encode()).hexdigest()[:32]: {"payload": {"plan_type": 3}}}),
    ):
        (world.vibe_dir / "whoami_cache.json").write_text(text)
        assert world.accounts.show("vibe").plan == ""


def test_a_logged_out_account_has_no_plan_even_with_a_cache(world):
    _ = world.accounts
    cached(world, KEY, "chat")
    assert world.accounts.show("vibe").plan == ""


def test_reading_the_plan_calls_no_network(world, monkeypatch):
    _ = world.accounts
    keyed(world)
    cached(world, KEY, "api")

    def refuse(*a, **k):
        raise AssertionError("the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    assert world.accounts.show("vibe").plan == "api"


# ---------------------------------------------------------------------------------------------------------------------- the state


def test_without_a_key_it_is_logged_out_and_says_nothing_of_who(world):
    a = world.accounts.show("vibe")
    assert (a.harness, a.logged_in, a.hint, a.email, a.plan, a.expires_at) == ("vibe", False, "", "", "", "")


def test_the_key_present_is_the_state_with_its_last_four_characters(world):
    _ = world.accounts
    world.vibe_dir.mkdir(parents=True)
    (world.vibe_dir / ".env").write_text(f"OTHER=1\nMISTRAL_API_KEY={KEY}\n")
    a = world.accounts.show("vibe")
    assert (a.logged_in, a.method, a.hint, a.source, a.email, a.plan) == (True, "api_key", "abcd", ".env", "", "")
    assert not hasattr(world.accounts.show(), "hint")  # Claude Code's account keeps its shape


def test_a_quoted_key_or_an_export_is_read_as_vibe_reads_it(world):
    _ = world.accounts
    world.vibe_dir.mkdir(parents=True)
    (world.vibe_dir / ".env").write_text(f'MISTRAL_API_KEY="{KEY}"\n')
    assert world.accounts.show("vibe").hint == "abcd"


def test_an_empty_key_is_no_key(world):
    _ = world.accounts
    world.vibe_dir.mkdir(parents=True)
    (world.vibe_dir / ".env").write_text("MISTRAL_API_KEY=\n")
    assert not world.accounts.show("vibe").logged_in


# ---------------------------------------------------------------------------------------------------------------------- the login


def test_the_login_shows_the_console_s_address_and_waits_for_a_key(world):
    login = world.accounts.login(harness="vibe")
    assert login.url == CONSOLE_URL == "https://console.mistral.ai/api-keys" and login.wants == "key"
    assert world.accounts.show("vibe").login == login and world.accounts.show().login is None
    assert world.accounts.login().wants == "code"  # Claude's login is its own, under way at the same time


def test_the_full_way_in_and_out_keeps_the_other_lines(world):
    assert not world.accounts.show("vibe").logged_in
    a = logged_in(world)
    assert (a.logged_in, a.hint, a.login) == (True, "abcd", None)
    env = world.vibe_dir / ".env"
    assert stat.S_IMODE(env.stat().st_mode) == 0o600
    assert "OTHER=1" in env_of(world) and f"MISTRAL_API_KEY={KEY}" in env_of(world)
    assert not list(world.vibe_dir.glob(".env.*"))  # the atomic write left nothing behind
    checked = world.accounts.check("vibe")
    assert checked.ok and checked.why == "" and checked.at and checked.account.hint == "abcd"
    out = world.accounts.logout(harness="vibe")
    assert not out.logged_in and env_of(world) == "OTHER=1\n"


def test_a_key_written_where_there_was_none_makes_the_folder_and_the_file(world):
    _ = world.accounts
    assert not world.vibe_dir.exists()
    world.accounts.login(harness="vibe")
    assert world.accounts.code(f"  {KEY} \n", harness="vibe").logged_in
    assert env_of(world) == f"MISTRAL_API_KEY={KEY}\n"


def test_a_key_that_replaces_another_replaces_its_line_only(world):
    logged_in(world, other=f"A=1\nMISTRAL_API_KEY={BAD}\nB=2\n")
    assert env_of(world) == f"A=1\nMISTRAL_API_KEY={KEY}\nB=2\n"


def test_a_refused_key_is_taken_out_and_the_other_lines_stay(world):
    with pytest.raises(DomainError) as e:
        logged_in(world, BAD)
    assert kind(e) == (Kind.INVALID, "KEY_REFUSED")
    assert env_of(world) == "OTHER=1\n" and not world.accounts.show("vibe").logged_in
    assert world.accounts.show("vibe").login is None  # the login is over: start another


def test_a_refused_key_that_replaced_another_leaves_none(world):
    logged_in(world)
    world.accounts.login(harness="vibe")
    with pytest.raises(DomainError) as e:
        world.accounts.code(BAD, harness="vibe")
    assert kind(e) == (Kind.INVALID, "KEY_REFUSED") and "MISTRAL_API_KEY" not in env_of(world)


def test_an_empty_key_waits_for_one(world):
    world.accounts.login(harness="vibe")
    with pytest.raises(DomainError) as e:
        world.accounts.code("  ", harness="vibe")
    assert kind(e) == (Kind.INVALID, "EMPTY") and world.accounts.show("vibe").login is not None


def test_a_key_that_cannot_be_a_line_of_a_file_is_invalid_without_being_written(world):
    world.accounts.login(harness="vibe")
    with pytest.raises(DomainError) as e:
        world.accounts.code("a\nB=2", harness="vibe")
    assert kind(e) == (Kind.INVALID, "KEY") and not (world.vibe_dir / ".env").exists()


def test_without_a_login_under_way_a_key_has_no_place(world):
    with pytest.raises(DomainError) as e:
        world.accounts.code(KEY, harness="vibe")
    assert kind(e) == (Kind.NOT_FOUND, "NO_LOGIN")


def test_no_vibe_at_all_is_not_found_and_the_key_is_taken_out(world, tmp_path):
    accounts = wire(
        world.ledger, Settings(home=None, runtime=tmp_path / "bare", env={"DEBUSSY_VIBE": str(tmp_path / "nowhere")}), world.sessions
    )
    accounts.login(harness="vibe")
    with pytest.raises(DomainError) as e:
        accounts.code(KEY, harness="vibe")
    assert kind(e) == (Kind.NOT_FOUND, "VIBE") and not accounts.show("vibe").logged_in


def test_a_vibe_too_slow_is_not_found(world, tmp_path):
    _ = world.accounts
    world.vibe(slow=True)
    world.vibe_dir.mkdir(parents=True)
    (world.vibe_dir / ".env").write_text(f"MISTRAL_API_KEY={KEY}\n")
    with pytest.raises(DomainError) as e:
        Vibe(str(world.vibe_exe), world.vibe_dir, timeout=0.3).probe(tmp_path)
    assert kind(e) == (Kind.NOT_FOUND, "VIBE")


# ---------------------------------------------------------------------------------------------------------------------- the check


def test_the_check_runs_the_smallest_vibe_in_an_empty_folder_without_the_shell_s_key(world, monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "sk-shell-0000")
    logged_in(world)
    world.accounts.check("vibe")
    last = world.vibe_said()["calls"][-1]
    assert last["shell_key"] is False and last["key"] is True
    args = last["args"]
    assert args[:2] == ["-p", "ping"] and "--max-turns" in args and args[args.index("--enabled-tools") + 1] == "none"
    assert "--output-dir" in last["args"]


def test_a_check_of_a_logged_out_account_does_not_run_vibe(world):
    c = world.accounts.check("vibe")
    assert not c.ok and "clé" in c.why and not c.account.logged_in
    assert "calls" not in world.vibe_said()


def test_a_key_that_stopped_working_fails_the_check_and_stays_until_a_person_logs_out(world):
    logged_in(world)
    world.vibe(good=[])
    c = world.accounts.check("vibe")
    assert not c.ok and "Invalid API key" in c.why and c.account.logged_in and "MISTRAL_API_KEY" in env_of(world)


def test_the_check_of_claude_is_its_probe_and_keeps_nothing(world):
    c = world.accounts.check("claude")
    assert c.ok and c.account.logged_in
    assert world.accounts.quota().reading is None  # the quota is not fed by a check


# ---------------------------------------------------------------------------------------------------------------------- the key stays hidden


def test_the_key_is_in_no_view_no_trace_and_no_error(world, caplog):
    world.vibe(echo_key=True)
    seen: list[str] = []
    caplog.set_level("DEBUG")
    login = world.accounts.login(harness="vibe")
    seen.append(login.model_dump_json())
    with pytest.raises(DomainError) as e:  # Vibe repeats the bad key in its error
        world.accounts.code(BAD, harness="vibe")
    seen += [str(e.value), e.value.why, repr(e.value)]
    logged_in(world)
    world.vibe(good=[KEY, BAD])
    seen += [world.accounts.show("vibe").model_dump_json(), world.accounts.check("vibe").model_dump_json()]
    world.vibe(good=[])
    checked = world.accounts.check("vibe")  # the key refused, repeated by Vibe
    seen += [checked.model_dump_json(), checked.why]
    seen += [caplog.text, json.dumps(world.sessions.list().model_dump(mode="json"))]
    for text in seen:
        assert KEY not in text and BAD not in text and KEY[:-4] not in text and BAD[:-4] not in text


def test_the_key_never_reaches_the_ledger(world):
    logged_in(world)
    world.accounts.check("vibe")
    db = world.ledger
    dump = "\n".join(db.iterdump()) if hasattr(db, "iterdump") else ""
    assert KEY not in dump


# ---------------------------------------------------------------------------------------------------------------------- who may, and when


def test_a_session_neither_logs_in_nor_out_of_mistral(world):
    session = Caller("session", "id-0001")
    for act in (
        lambda: world.accounts.login(caller=session, harness="vibe"),
        lambda: world.accounts.code(KEY, session, harness="vibe"),
        lambda: world.accounts.logout(session, harness="vibe"),
    ):
        with pytest.raises(DomainError) as e:
            act()
        assert kind(e) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert "Mistral" in e.value.why


def run(world, harness: str, name: str = "alpha"):
    world.sessions.tell(Tell(name=name, text="au travail", start=Start(cwd=".", harness=harness)))


def test_no_mistral_logout_while_a_vibe_session_runs_but_a_claude_one_does_not_block_it(world):
    logged_in(world)
    run(world, "claude")
    assert not world.accounts.logout(harness="vibe").logged_in
    logged_in(world)
    run(world, "vibe", "beta")
    with pytest.raises(DomainError) as e:
        world.accounts.logout(harness="vibe")
    assert kind(e) == (Kind.REFUSED, "RUNNING") and "MISTRAL_API_KEY" in env_of(world)


def test_no_claude_logout_while_a_claude_session_runs_but_a_vibe_one_does_not_block_it(world):
    run(world, "vibe")
    assert not world.accounts.logout().logged_in
    world.claude(account={"loggedIn": True, "authMethod": "claude.ai"})
    run(world, "claude", "beta")
    with pytest.raises(DomainError) as e:
        world.accounts.logout()
    assert kind(e) == (Kind.REFUSED, "RUNNING")


# ---------------------------------------------------------------------------------------------------------------------- `vibe --setup`


def test_setup_gives_the_terminal_to_vibe_under_the_instance_s_folder_and_no_key_of_the_shell(world, monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "sk-shell-0000zzzz")
    monkeypatch.setenv("VIBE_ACTIVE_MODEL", "other")
    world.vibe(setup_key=KEY)
    a = world.accounts.setup(harness="vibe")
    call = world.vibe_said()["calls"][-1]
    assert call["args"] == ["--setup"] and call["shell_key"] is False
    assert call["vibe_env"] == {"VIBE_HOME": str(world.vibe_dir), "VIBE_TEST_DISABLE_KEYRING": "1"}
    assert (a.logged_in, a.hint, a.source) == (True, "abcd", ".env")


def test_setup_puts_the_file_back_in_mode_0600(world):
    world.vibe(setup_key=KEY)
    world.accounts.setup(harness="vibe")
    assert stat.S_IMODE((world.vibe_dir / ".env").stat().st_mode) == 0o600


def test_setup_without_a_key_in_the_file_is_invalid_and_keeps_nothing_elsewhere(world):
    world.vibe(setup_code=0)
    with pytest.raises(DomainError) as e:
        world.accounts.setup(harness="vibe")
    assert kind(e) == (Kind.INVALID, "NO_KEY") and "MISTRAL_API_KEY" in e.value.why
    assert not world.accounts.show("vibe").logged_in and not (world.vibe_dir / ".env").exists()


def test_setup_that_vibe_ends_in_failure_is_invalid_even_with_a_key(world):
    world.vibe(setup_key=KEY, setup_code=1)
    with pytest.raises(DomainError) as e:
        world.accounts.setup(harness="vibe")
    assert kind(e) == (Kind.INVALID, "NO_KEY")


def test_setup_is_vibe_s_alone_and_the_director_s(world):
    with pytest.raises(DomainError) as e:
        world.accounts.setup(harness="claude")
    assert kind(e) == (Kind.INVALID, "SETUP")
    sid = world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd="."))).session
    with pytest.raises(DomainError) as e:
        world.accounts.setup(Caller("session", sid), "vibe")
    assert kind(e) == (Kind.REFUSED, "DIRECTOR_ONLY")


def test_setup_leaves_the_provider_port_alone(world):
    from debussy.account.provider import Setup

    assert isinstance(world.accounts._providers["vibe"], Setup) and not isinstance(world.accounts._providers["claude"], Setup)
