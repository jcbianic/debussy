"""The Claude Code account the sessions run under (`debussy.account`): read from `claude auth status`, logged in by `claude auth login` and
the code its page gives, logged out by `claude auth logout`. Claude Code is played by fake-claude-auth.py (`world.claude`)."""

import time

import pytest

from conftest import LOGGED_IN
from debussy.account import Account, Expected, wire
from debussy.account.claude import Answer, Claude, parse
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings
from debussy.session import Start, Tell

SOMEONE_ELSE = {"loggedIn": True, "authMethod": "claude.ai", "email": "marie@example.org", "orgName": "Marie", "subscriptionType": "pro"}


def kind(e: pytest.ExceptionInfo[DomainError]) -> tuple[Kind, str]:
    return e.value.kind, e.value.code


# ---------------------------------------------------------------------------------------------------------------------- the account


def test_the_account_keeps_who_how_and_on_which_plan_and_nothing_else(world):
    a = world.accounts.show()
    assert a.model_copy(update={"expected": Expected()}) == Account(
        logged_in=True,
        method="claude.ai",
        provider="firstParty",
        email="jean.dupont@example.org",
        organization="Atelier Dupont",
        plan="max",
    )
    assert "0000-secret" not in a.model_dump_json() and ".claude" not in a.model_dump_json()


def test_logged_out_is_an_answer_though_claude_exits_1(world):
    world.claude(account={"loggedIn": False, "authMethod": "none"})
    a = world.accounts.show()
    assert not a.logged_in and a.email == "" and a.method == "none"


def test_a_claude_that_does_not_answer_is_not_found_without_what_it_printed(world):
    world.claude(broken=True)
    with pytest.raises(DomainError) as e:
        world.accounts.show()
    assert kind(e) == (Kind.NOT_FOUND, "CLAUDE") and "something went wrong" not in str(e.value)


def test_no_claude_at_all_is_not_found(world, tmp_path):
    accounts = wire(world.ledger, Settings(home=None, runtime=tmp_path, env={"DEBUSSY_CLAUDE": str(tmp_path / "nowhere")}), world.sessions)
    with pytest.raises(DomainError) as e:
        accounts.show()
    assert kind(e) == (Kind.NOT_FOUND, "CLAUDE")
    with pytest.raises(DomainError) as e:
        accounts.login()
    assert kind(e) == (Kind.NOT_FOUND, "CLAUDE")


def test_parse_keeps_texts_only_and_bounds_them():
    a = parse(0, '{"loggedIn": "yes", "email": 12, "orgName": "  ' + "x" * 300 + '  ", "loginExpiresAt": "2026-12-01T00:00:00Z"}')
    assert not a.logged_in and a.email == "" and len(a.organization) == 200 and a.expires_at == "2026-12-01T00:00:00Z"
    for out in ("", "[]", '{"email": "a@b.c"}'):
        with pytest.raises(DomainError):
            parse(1, out)


# ---------------------------------------------------------------------------------------------------------------------- the login


def test_a_login_gives_the_address_then_the_code_logs_in(world):
    world.claude(account={"loggedIn": False}, next=SOMEONE_ELSE)
    login = world.accounts.login()
    assert login.url == "https://claude.example/oauth/authorize?state=x" and login.started_at
    assert world.accounts.show().login == login  # under way: the console finds it again after a reload
    a = world.accounts.code("  bon \n")
    assert a.logged_in and a.email == "marie@example.org" and a.plan == "pro" and a.login is None


def test_a_refused_code_ends_the_login(world):
    world.accounts.login()
    with pytest.raises(DomainError) as e:
        world.accounts.code("mauvais")
    assert kind(e) == (Kind.INVALID, "CODE") and "Invalid code" in e.value.why
    assert world.accounts.show().login is None
    with pytest.raises(DomainError) as e:
        world.accounts.code("bon")
    assert kind(e) == (Kind.NOT_FOUND, "NO_LOGIN")


def test_an_empty_code_waits_for_one_while_the_login_is_under_way(world):
    world.accounts.login()
    with pytest.raises(DomainError) as e:
        world.accounts.code(" ")
    assert kind(e) == (Kind.INVALID, "EMPTY") and world.accounts.show().login is not None


def test_a_login_ended_on_its_own_needs_no_code(world):
    world.claude(account={"loggedIn": False}, next=SOMEONE_ELSE, by_itself=True)
    world.accounts.login()
    refusals: list[str] = []
    for _ in range(100):  # the process ends on its own a moment later; until then, a code is asked
        try:
            a = world.accounts.code("")
            break
        except DomainError as e:
            refusals.append(e.code)
            time.sleep(0.02)
    assert a.email == "marie@example.org" and a.login is None and set(refusals) <= {"EMPTY"}


def test_a_login_ended_on_its_own_is_forgotten_by_the_next_read(world):
    world.claude(next=SOMEONE_ELSE, by_itself=True)
    world.accounts.login()
    for _ in range(100):
        if (a := world.accounts.show()).login is None:
            break
        time.sleep(0.02)
    assert a.login is None and a.email == "marie@example.org"


def test_a_new_login_replaces_the_one_under_way(world):
    first = world.accounts.login()
    second = world.accounts.login()
    assert world.accounts.show().login == second != first
    assert world.accounts.code("bon").logged_in


def test_a_login_without_an_address_is_not_found(world):
    world.claude(no_url=True)
    with pytest.raises(DomainError) as e:
        world.accounts.login()
    assert kind(e) == (Kind.NOT_FOUND, "CLAUDE") and "network unreachable" in e.value.why


def test_a_code_with_no_login_under_way_is_not_found(world):
    with pytest.raises(DomainError) as e:
        world.accounts.code("bon")
    assert kind(e) == (Kind.NOT_FOUND, "NO_LOGIN")


# ---------------------------------------------------------------------------------------------------------------------- the logout


def test_logout_logs_claude_out_and_drops_a_login_under_way(world):
    world.accounts.login()
    a = world.accounts.logout()
    assert not a.logged_in and a.login is None and world.claude_said()["account"]["loggedIn"] is False


def test_no_logout_while_a_session_runs(world):
    world.sessions.tell(Tell(name="alpha", text="au travail", start=Start(cwd=".")))
    with pytest.raises(DomainError) as e:
        world.accounts.logout()
    assert kind(e) == (Kind.REFUSED, "RUNNING") and world.claude_said()["account"] == LOGGED_IN


def test_a_failed_logout_is_not_found(world):
    world.claude(logout_fails=True)
    with pytest.raises(DomainError) as e:
        world.accounts.logout()
    assert kind(e) == (Kind.NOT_FOUND, "CLAUDE") and "could not log out" in e.value.why


def test_a_session_neither_logs_in_nor_out(world):
    session = Caller("session", "id-0001")
    for act in (
        lambda: world.accounts.login(caller=session),
        lambda: world.accounts.code("bon", session),
        lambda: world.accounts.logout(session),
    ):
        with pytest.raises(DomainError) as e:
            act()
        assert kind(e) == (Kind.REFUSED, "DIRECTOR_ONLY")


# ---------------------------------------------------------------------------------------------------------------------- claude itself


def test_a_claude_too_slow_is_not_found(tmp_path):
    slow = tmp_path / "claude"
    slow.write_text("#!/bin/sh\nsleep 5\n")
    slow.chmod(0o755)
    with pytest.raises(DomainError) as e:
        Claude(str(slow), timeout=0.2).status()
    assert kind(e) == (Kind.NOT_FOUND, "CLAUDE")
    with pytest.raises(DomainError) as e:
        Claude(str(slow), timeout=0.2).login()
    assert kind(e) == (Kind.NOT_FOUND, "CLAUDE")


@pytest.mark.slow  # waits the whole `timeout` on a login that never ends
def test_a_login_that_never_ends_after_its_code_is_stopped(tmp_path):
    stuck = tmp_path / "claude"
    # The address comes at once, then it never ends: `timeout` is both the time it has to give its address (a loaded machine takes its time
    # to start a shell: 0.3 s was not enough) and the time `answer` waits for it to end, which it never does.
    stuck.write_text("#!/bin/sh\necho 'visit: https://claude.example/x'\nexec sleep 60\n")
    stuck.chmod(0o755)
    prompt = Claude(str(stuck), timeout=5).login()
    said = prompt.answer("bon")
    assert said.code != 0 and prompt.ended() is not None


def test_an_answer_says_its_last_line():
    assert Answer(1, "a\nb\n", "").last == "b" and Answer(1, "out", "err\n").last == "err" and Answer(3, "").last == "code 3"


def test_every_command_and_the_probe_run_under_the_instance_s_claude_folder(tmp_path):
    echo = tmp_path / "claude"
    echo.write_text(
        '#!/bin/sh\necho "$CLAUDE_CONFIG_DIR $*"\n[ "$1" = auth ] && [ "$2" = login ] && echo https://claude.example/x && sleep 0.2\nexit 0\n'
    )
    echo.chmod(0o755)
    folder = tmp_path / "inst" / ".claude-instance"
    claude = Claude(str(echo), config_dir=folder)
    assert claude.status().out.startswith(f"{folder} auth status")
    assert claude.logout().out.startswith(f"{folder} auth logout")
    assert claude.probe(tmp_path).out.startswith(f"{folder} -p")
    prompt = claude.login()
    assert prompt.url == "https://claude.example/x" and folder.is_dir()
    prompt.cancel()
    assert list(folder.iterdir()) == []  # Debussy puts nothing of its own in it: no CLAUDE.md, commands or skills
