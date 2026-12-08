"""The login of an MCP server (`debussy.account`, ADR 0098, card 352 T4): `Accounts.connect` declares the server `mcp.toml` defines
to Claude Code (`claude mcp add`, in a folder of its own), then starts `claude mcp login`, whose address the person signs in at.
Claude Code is played by fake-claude-auth.py, which imitates the lines the ADR copied (`world.claude`)."""

import json
import subprocess
from pathlib import Path

import pytest

from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings

NOTION = 'url = "https://mcp.notion.com/mcp"\nenv = ["NOTION_TOKEN"]\nheaders = { Authorization = "Bearer ${NOTION_TOKEN}" }\n'
LOCAL = 'command = "notes-server"\n'
REDIRECT = "http://localhost:3118/callback?code=abc&state=x"


def defined(world, toml):
    (world.folder.parent / "mcp.toml").write_text(toml)
    (world.folder.parent / ".env.local").write_text("NOTION_TOKEN=tok-1\n")


def calls(world):
    return world.claude_said().get("mcp_calls", [])


@pytest.mark.proves("352:C6")
def test_connect_declares_the_server_as_mcp_toml_defines_it_then_gives_the_address_to_sign_in_at(world):
    defined(world, f"[notion]\n{NOTION}")
    login = world.accounts.connect("notion")
    assert login.url == "https://mcp.example/authorize?state=x" and login.wants == "redirect"
    (_, removed), (add_cwd, add), (login_cwd, login_argv) = calls(world)  # a former one of that name goes first
    assert removed == ["mcp", "remove", "notion", "--scope", "local"]
    assert add == [
        "mcp",
        "add",
        "--scope",
        "local",
        "--transport",
        "http",
        "notion",
        "https://mcp.notion.com/mcp",
        "--header",
        "Authorization: Bearer tok-1",
    ]
    assert login_argv == ["mcp", "login", "notion", "--no-browser"] and login_cwd == add_cwd


@pytest.mark.proves("352:C6")
def test_the_redirect_url_pasted_back_ends_the_login(world):
    defined(world, f"[notion]\n{NOTION}")
    world.accounts.connect("notion")
    assert world.accounts.code(REDIRECT, mcp="notion").logged_in
    assert world.accounts.show().login is None


def test_a_redirect_the_cli_refuses_is_invalid_and_ends_the_login(world):
    defined(world, f"[notion]\n{NOTION}")
    world.accounts.connect("notion")
    with pytest.raises(DomainError) as e:
        world.accounts.code("n'importe quoi", mcp="notion")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "CODE")
    with pytest.raises(DomainError) as e:
        world.accounts.code(REDIRECT, mcp="notion")
    assert e.value.code == "NO_LOGIN"


def test_a_login_cancelled_is_stopped_and_forgotten(world):
    defined(world, f"[notion]\n{NOTION}")
    world.accounts.connect("notion")
    world.accounts.cancel("notion")
    with pytest.raises(DomainError) as e:
        world.accounts.code(REDIRECT, mcp="notion")
    assert e.value.code == "NO_LOGIN"
    world.accounts.cancel("notion")  # none under way: nothing to do
    with pytest.raises(DomainError) as e:
        world.accounts.cancel("notion", Caller("session", "s1"))
    assert e.value.kind is Kind.REFUSED


def test_connecting_again_replaces_the_declaration(world):
    defined(world, f"[notion]\n{NOTION}")
    world.accounts.connect("notion")
    world.accounts.connect("notion")
    servers = world.claude_said()["scopes"]
    assert [list(s) for s in servers.values()] == [["notion"]]


@pytest.mark.proves("352:C6")
def test_the_server_is_declared_in_a_folder_no_agent_works_in_and_never_in_the_user_scope(world):
    """What the fake proves is what is asked of Claude Code: the local scope, from `<runtime>/mcp-login`. That Claude Code then shows the
    server to no other folder is measured with the real one (ADR 0098, M2c), not played here."""
    defined(world, f"[notion]\n{NOTION}")
    world.accounts.connect("notion")
    _, (here, add), _ = calls(world)
    assert add[add.index("--scope") + 1] == "local"
    login = Path(here)
    runtime = login.parent
    assert login.name == "mcp-login" and not login.is_relative_to(world.folder.parent / "agents")
    # where an agent works: a card's bench, a clone, a copy; none is the login folder nor under it, and the login folder is under none
    for worksite in (Settings(home=None, runtime=runtime).benches, runtime / "clones", runtime / "copies"):
        assert login != worksite and login not in worksite.parents and worksite not in login.parents


@pytest.mark.proves("352:C6")
def test_a_server_that_starts_a_command_has_no_login(world):
    defined(world, f"[notes]\n{LOCAL}")
    with pytest.raises(DomainError) as e:
        world.accounts.connect("notes")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "LOCAL_SERVER") and calls(world) == []


@pytest.mark.parametrize("name", ["nope", "claude.ai Gmail"])  # a connector of the account is no server of mcp.toml: no login
def test_a_name_mcp_toml_does_not_define_is_not_found(world, name):
    with pytest.raises(DomainError) as e:
        world.accounts.connect(name)
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "NO_SERVER") and calls(world) == []


def test_a_session_may_not_connect(world):
    defined(world, f"[notion]\n{NOTION}")
    with pytest.raises(DomainError) as e:
        world.accounts.connect("notion", Caller("session", "s1"))
    assert e.value.kind is Kind.REFUSED and calls(world) == []


def test_no_header_value_is_in_what_the_login_says(world):
    defined(world, f"[notion]\n{NOTION}")
    assert "tok-1" not in world.accounts.connect("notion").model_dump_json()
    assert json.dumps(world.accounts.show().model_dump()).count("tok-1") == 0


def test_a_claude_that_refuses_the_declaration_leaks_no_header_value(world):
    defined(world, f"[notion]\n{NOTION}")
    world.claude(add_fails=True)
    with pytest.raises(DomainError) as e:
        world.accounts.connect("notion")
    assert e.value.code == "CLAUDE" and "tok-1" not in e.value.why


def test_a_claude_that_times_out_declaring_the_server_leaks_no_header_value(world, monkeypatch):
    """The value is on the command line of `mcp add`, which a `TimeoutExpired` repeats in its text."""
    defined(world, f"[notion]\n{NOTION}")
    run = subprocess.run

    def hang(cmd, *args, **kwargs):
        if "add" in cmd:
            raise subprocess.TimeoutExpired(cmd, 30)
        return run(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", hang)
    with pytest.raises(DomainError) as e:
        world.accounts.connect("notion")
    assert e.value.code == "CLAUDE" and "tok-1" not in e.value.why and "Bearer" not in e.value.why


def test_a_cancel_while_the_server_is_declared_starts_no_login(world, monkeypatch):
    defined(world, f"[notion]\n{NOTION}")
    run = subprocess.run

    def cancel_on_add(cmd, *args, **kwargs):
        if "add" in cmd:
            world.accounts.cancel("notion")
        return run(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", cancel_on_add)
    with pytest.raises(DomainError) as e:
        world.accounts.connect("notion")
    assert e.value.code == "CANCELLED" and world.accounts.show().login is None
    assert not any("login" in argv for _, argv in calls(world))
