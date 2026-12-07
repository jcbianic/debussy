"""The login of an MCP server (`debussy.account`, ADR 0098, card 352 T4): `Accounts.connect` declares the server `mcp.toml` defines
to Claude Code (`claude mcp add`, in a folder of its own), then starts `claude mcp login`, whose address the person signs in at.
Claude Code is played by fake-claude-auth.py, which imitates the lines the ADR copied (`world.claude`)."""

import json
from pathlib import Path

import pytest

from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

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


def test_connecting_again_replaces_the_declaration(world):
    defined(world, f"[notion]\n{NOTION}")
    world.accounts.connect("notion")
    world.accounts.connect("notion")
    servers = world.claude_said()["scopes"]
    assert [list(s) for s in servers.values()] == [["notion"]]


@pytest.mark.proves("352:C6")
def test_the_server_is_declared_in_a_folder_no_agent_works_in_and_never_in_the_user_scope(world):
    defined(world, f"[notion]\n{NOTION}")
    world.accounts.connect("notion")
    _, (here, add), _ = calls(world)
    assert add[add.index("--scope") + 1] == "local"
    assert Path(here).name == "mcp-login" and not Path(here).is_relative_to(world.folder.parent / "agents")
    # Claude Code keeps a local server by folder: an agent without a key, working elsewhere, does not see it
    claude = world.accounts._providers["claude"].claude
    elsewhere = world.folder.parent / "work"
    elsewhere.mkdir()
    assert claude._run("mcp", "list", cwd=elsewhere).out.strip() == ""
    assert claude._run("mcp", "list", cwd=Path(here)).out.strip() == "notion"


@pytest.mark.proves("352:C6")
def test_a_claude_ai_connector_gives_an_address_and_no_prompt(world):
    login = world.accounts.connect("claude.ai Gmail")
    assert login.url.startswith("https://claude.ai/api/organizations/") and login.wants == "none"
    assert [a[1][1] for a in calls(world)] == ["login"]  # nothing declared: the account already has it
    assert world.accounts.code("", mcp="claude.ai Gmail")


@pytest.mark.proves("352:C6")
def test_a_server_that_starts_a_command_has_no_login(world):
    defined(world, f"[notes]\n{LOCAL}")
    with pytest.raises(DomainError) as e:
        world.accounts.connect("notes")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "LOCAL_SERVER") and calls(world) == []


def test_an_unknown_server_is_not_found(world):
    with pytest.raises(DomainError) as e:
        world.accounts.connect("nope")
    assert e.value.kind is Kind.NOT_FOUND


def test_a_session_may_not_connect(world):
    defined(world, f"[notion]\n{NOTION}")
    with pytest.raises(DomainError) as e:
        world.accounts.connect("notion", Caller("session", "s1"))
    assert e.value.kind is Kind.REFUSED and calls(world) == []


def test_no_header_value_is_in_what_the_login_says(world):
    defined(world, f"[notion]\n{NOTION}")
    assert "tok-1" not in world.accounts.connect("notion").model_dump_json()
    assert json.dumps(world.accounts.show().model_dump()).count("tok-1") == 0
