"""The local MCP servers of a Kit, in Claude Code's words: a config file in the runtime, passed strict; the tools a restricted
agent gains; the values of the variables read from the instance's `.env.local` at each launch, written in that file alone."""

import json
import stat
import sys
import time
from pathlib import Path

import pytest

from debussy.kernel.settings import Settings
from debussy.kernel.work import Work
from debussy.session import Kit, McpServer
from debussy.session.claude import ClaudeLocal
from debussy.session.places import PlaceKey
from debussy.session.runner import Launch
from debussy.session.vibe import VibeLocal

SECRET = "ghp_the-secret-value"


def claude(tmp_path: Path, **kw) -> ClaudeLocal:
    (tmp_path / "instance").mkdir(exist_ok=True)
    return ClaudeLocal(
        tmp_path / "rt" / "logs",
        work=Work.of(Settings(home=None, runtime=tmp_path / "rt")),
        claude_dir=tmp_path / "claude-dir",
        env_local=tmp_path / "instance" / ".env.local",
        **kw,
    )


GITHUB = McpServer(command="npx", args=("-y", "@mcp/github"), env=("GITHUB_TOKEN",))


def config_of(words: list[str]) -> Path:
    return Path(words[words.index("--mcp-config") + 1])


def test_a_kit_without_mcp_translates_byte_for_byte(tmp_path):
    kit = Kit(agent="lead", instructions="Tu mènes.", tools=("Read",), denied=("WebFetch",))
    assert claude(tmp_path).translate(kit) == [
        "--agents",
        json.dumps(
            {"lead": {"description": "L'agent lead de Debussy", "prompt": "", "tools": ["Read"], "disallowedTools": ["WebFetch"]}},
            ensure_ascii=False,
        ),
        "--agent",
        "lead",
        "--append-system-prompt",
        "Tu mènes.",
    ]
    assert not (tmp_path / "rt" / "mcp").exists()


def test_a_kit_with_mcp_writes_a_0600_config_and_passes_it_strict(tmp_path):
    (tmp_path / "instance").mkdir()
    (tmp_path / "instance" / ".env.local").write_text(f"GITHUB_TOKEN={SECRET}\n")
    words = claude(tmp_path).translate(Kit(agent="lead", mcp={"github": GITHUB}))
    path = config_of(words)
    assert "--strict-mcp-config" in words
    assert path.parent == tmp_path / "rt" / "mcp" and path.suffix == ".json"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600 and stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert json.loads(path.read_text()) == {
        "mcpServers": {"github": {"command": "npx", "args": ["-y", "@mcp/github"], "env": {"GITHUB_TOKEN": SECRET}}}
    }
    assert claude(tmp_path).translate(Kit(agent="lead", mcp={"github": GITHUB})) == words  # named by its content: the same file


def test_an_empty_mcp_is_strict_with_no_server(tmp_path):
    words = claude(tmp_path).translate(Kit(agent="lead", mcp={}))
    assert json.loads(config_of(words).read_text()) == {"mcpServers": {}}
    assert "--strict-mcp-config" in words


def test_each_launch_gets_the_config_of_its_own_values(tmp_path):
    env = tmp_path / "instance" / ".env.local"
    env.parent.mkdir()
    env.write_text("GITHUB_TOKEN=one\n")
    runner = claude(tmp_path)
    first = config_of(runner.translate(Kit(mcp={"github": GITHUB})))
    env.write_text("GITHUB_TOKEN=two\n")
    second = config_of(runner.translate(Kit(mcp={"github": GITHUB})))
    assert first != second
    assert json.loads(first.read_text())["mcpServers"]["github"]["env"] == {"GITHUB_TOKEN": "one"}
    assert json.loads(second.read_text())["mcpServers"]["github"]["env"] == {"GITHUB_TOKEN": "two"}


def test_a_missing_variable_leaves_the_server_without_it(tmp_path):
    words = claude(tmp_path).translate(Kit(mcp={"github": GITHUB}))  # no .env.local at all
    assert json.loads(config_of(words).read_text())["mcpServers"]["github"] == {"command": "npx", "args": ["-y", "@mcp/github"]}


def test_restricted_tools_gain_the_servers_given_never_widened(tmp_path):
    runner = claude(tmp_path)
    two = {"github": GITHUB, "notes": McpServer(command="notes")}

    def tools(kit: Kit) -> list[str] | None:
        words = runner.translate(kit)
        return json.loads(words[words.index("--agents") + 1])["lead"].get("tools") if "--agents" in words else None

    assert tools(Kit(agent="lead", tools=("Read",), mcp=two)) == ["Read", "mcp__github", "mcp__notes"]
    # a server whose tool the agent already named one by one is not widened to the whole server
    assert tools(Kit(agent="lead", tools=("Read", "mcp__github__get_issue"), mcp=two)) == [
        "Read",
        "mcp__github__get_issue",
        "mcp__notes",
    ]
    assert tools(Kit(agent="lead", tools=("Read",), mcp={})) == ["Read"]
    assert tools(Kit(agent="lead", mcp=two)) is None  # no restriction written: none added


def test_a_secret_value_reaches_neither_the_ledger_nor_the_run_environment(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)  # the machine's own, which a run inherits, is not the instance's secret
    (tmp_path / "instance").mkdir()
    (tmp_path / "instance" / ".env.local").write_text(f"GITHUB_TOKEN={SECRET}\n")
    kit = Kit(agent="lead", mcp={"github": GITHUB})
    assert SECRET not in kit.model_dump_json()
    seen = tmp_path / "seen.json"
    stub = tmp_path / "claude"
    stub.write_text(f"#!{sys.executable}\nimport json, os, sys\nopen({str(seen)!r}, 'w').write(json.dumps([sys.argv, dict(os.environ)]))\n")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    runner = claude(tmp_path, claude=str(stub))
    runner.launch(
        Launch(session="s-1", run="r-1", told=(("go", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="sonnet", kit=kit)
    )
    for _ in range(100):
        if seen.is_file() and seen.read_text():
            break
        time.sleep(0.05)
    argv, env = json.loads(seen.read_text())
    assert SECRET not in json.dumps(argv) and SECRET not in json.dumps(env) and "GITHUB_TOKEN" not in env
    assert SECRET in config_of(argv).read_text()


def test_vibe_ignores_mcp(tmp_path):
    home = tmp_path / "vibe-home"
    home.mkdir()
    (home / ".env").write_text("MISTRAL_API_KEY=sk-x\n")
    vibe = VibeLocal(tmp_path / "logs", work=Work.of(Settings(home=None, runtime=tmp_path / "data")), vibe_dir=home)

    def words(mcp):
        launch = Launch(
            session="s-1",
            run="r-1",
            told=(("go", ()),),
            cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")),
            model="sonnet",
            harness="vibe",
            kit=Kit(agent="lead", mcp=mcp),
        )
        return vibe.translate(launch)

    assert words({"github": GITHUB}) == words(None) == words({})


NOTION = McpServer(
    url="https://mcp.notion.com/mcp", headers={"Authorization": "Bearer ${NOTION_TOKEN}", "X-Team": "${TEAM}"}, env=("NOTION_TOKEN", "TEAM")
)


@pytest.mark.proves("352:C5")
def test_a_url_server_is_given_its_type_url_and_headers_filled_from_env_local(tmp_path):
    (tmp_path / "instance").mkdir()
    (tmp_path / "instance" / ".env.local").write_text("NOTION_TOKEN=tok-1\nTEAM=blue\n")
    path = config_of(claude(tmp_path).translate(Kit(agent="lead", mcp={"notion": NOTION})))
    assert json.loads(path.read_text()) == {
        "mcpServers": {
            "notion": {
                "type": "http",
                "url": "https://mcp.notion.com/mcp",
                "headers": {"Authorization": "Bearer tok-1", "X-Team": "blue"},
            }
        }
    }
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.proves("352:C5")
def test_a_header_whose_variable_is_missing_is_left_out_like_a_variable_of_a_command_server(tmp_path):
    (tmp_path / "instance").mkdir()
    (tmp_path / "instance" / ".env.local").write_text("NOTION_TOKEN=tok-1\n")
    entry = json.loads(config_of(claude(tmp_path).translate(Kit(mcp={"notion": NOTION}))).read_text())["mcpServers"]["notion"]
    assert entry["headers"] == {"Authorization": "Bearer tok-1"}
    bare = McpServer(url="https://x.example/sse", transport="sse")
    assert bare.config({}) == {"type": "sse", "url": "https://x.example/sse"}
    assert McpServer(command="npx").kind == "local" and bare.kind == "remote"
