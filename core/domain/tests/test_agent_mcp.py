"""The MCP servers an agent names (`mcp = [...]`) and the instance defines (`mcp.toml`, at its root): what a launch gives.
Through `Assignments`, the ledger's world and a FakeAgent."""

import pytest

from debussy.agent import Assignments, AssignmentTell, Birth
from debussy.kernel.errors import DomainError
from debussy.session import McpServer

LEAD = Birth(role="lead", owner="ticket:7", cwd="/w", brief="Tu mènes le ticket 7.")
GITHUB = 'command = "npx"\nargs = ["-y", "@mcp/github"]\nenv = ["GITHUB_TOKEN"]\n'
NOTES = 'command = "notes-server"\n'


def write(world, toml, mcp=None):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    (root / "agents" / "lead.toml").write_text(toml)
    if mcp is not None:
        (root / "mcp.toml").write_text(mcp)


def assignments(world):
    a = Assignments(world.ledger, world.sessions, ids=world.registry, agents=world.folder.parent / "agents")
    world.terms_of = a.terms
    return a


def launched(world, a):
    """The kit of the assignment's next launch."""
    return a.terms("assignment:1", "lead").kit


def born(world, toml, mcp=None):
    write(world, toml, mcp)
    a = assignments(world)
    a.tell(AssignmentTell(name="lead-7", text="Commence.", birth=LEAD))
    return a


def test_an_agent_without_mcp_launches_as_before(world):
    a = born(world, 'instructions = "Tu mènes."\nallowed_tools = ["Read"]\n', mcp="[github]\n" + GITHUB)
    assert launched(world, a).mcp is None
    assert a.agent("lead").versions[0].fingerprint == "fcaa62838e9f"  # the version it had before there was a key `mcp`


def test_mcp_gives_the_servers_mcp_toml_defines(world):
    a = born(world, 'mcp = ["github"]\n', mcp=f"[github]\n{GITHUB}\n[notes]\n{NOTES}")
    assert launched(world, a).mcp == {"github": McpServer(command="npx", args=("-y", "@mcp/github"), env=("GITHUB_TOKEN",))}


def test_mcp_empty_is_strict(world):
    a = born(world, "mcp = []\n", mcp=f"[github]\n{GITHUB}")
    assert launched(world, a).mcp == {}


def test_a_server_not_defined_is_left_out(world):
    a = born(world, 'mcp = ["github", "ghost"]\n', mcp=f"[github]\n{GITHUB}")
    assert list(launched(world, a).mcp or ()) == ["github"]
    b = born_without_file(world)
    assert launched(world, b).mcp == {}


def born_without_file(world):
    (world.folder.parent / "mcp.toml").unlink()
    return assignments(world)


def test_a_server_added_to_mcp_toml_is_given_at_the_next_launch(world):
    a = born(world, 'mcp = ["github", "notes"]\n', mcp=f"[github]\n{GITHUB}")
    assert list(launched(world, a).mcp or ()) == ["github"]
    (world.folder.parent / "mcp.toml").write_text(f"[github]\n{GITHUB}\n[notes]\n{NOTES}")
    assert list(launched(world, a).mcp or ()) == ["github", "notes"]


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ('[github]\ncommand = "npx"\nenv = { GITHUB_TOKEN = "ghp_secret" }\n', "env"),  # a value written in the repository
        ('[github]\ncommand = "npx"\nenv = ["DEBUSSY_HOME"]\n', "DEBUSSY_HOME"),  # a variable of the instance's context (ADR 0075)
        ('[github]\ncommand = "npx"\nenv = ["token"]\n', "env"),  # not a name of a variable
        ('[github]\ncommand = "npx"\ncwd = "/"\n', "cwd"),  # an unknown key
        ('[github]\nurl = "https://example.com/mcp"\ncommand = "npx"\n', "command ou par url"),  # two kinds
        ('[github]\nurl = "https://example.com/mcp"\nargs = []\n', "args"),  # a key of the other kind
        ('[github]\nurl = "https://example.com/mcp"\nheaders = { Authorization = "Bearer ghp_secret" }\n', "en dur"),  # clear
        ('[github]\nurl = "https://example.com/mcp"\nheaders = { Authorization = "Bearer ${TOKEN}" }\n', "absente de env"),
        ('[github]\nurl = "https://example.com/mcp"\nenv = ["T"]\nheaders = { "" = "${T}" }\n', "nom"),  # no header name
        ('[github]\nurl = "https://example.com/mcp"\nenv = ["T"]\nheaders = { "A: b" = "${T}" }\n', "nom"),  # a `:` in the name
        ('[github]\nurl = "http://example.com/mcp"\n', "localhost"),  # http beyond localhost
        ('[github]\nurl = "https://example.com/mcp"\ntransport = "ws"\n', "transport"),  # an unknown transport
        ("[github]\n", "command : un texte"),  # nothing to start
        ('[Bad_Name]\ncommand = "npx"\n', "Bad_Name"),  # a name the grammar refuses
        ("[github\n", "Expected"),  # not TOML
    ],
)
@pytest.mark.proves("352:C5")
def test_mcp_toml_with_values_or_context_variables_defines_nothing_and_says_why(world, text, why):
    # the whole file is unreadable: the notes server, well written, is no more defined than github
    a = born(world, 'mcp = ["github", "notes"]\n', mcp=text + f"\n[notes]\n{NOTES}" if text.startswith("[github]") else text)
    assert launched(world, a).mcp == {}  # strict still: closed rather than open
    assert why in a.agent("lead").agent.mcp_problem


def test_an_agent_that_reads_fine_has_no_problem_and_shows_its_servers(world):
    a = born(world, 'mcp = ["github"]\n', mcp=f"[github]\n{GITHUB}")
    view = a.agent("lead").agent
    assert view.mcp == ["github"] and view.mcp_problem == ""
    assert born(world, 'model = "opus"\n').agent("lead").agent.mcp is None


def test_mcp_makes_a_version(world):
    born(world, 'mcp = []\nallowed_tools = ["Read"]\n')
    write(world, 'allowed_tools = ["Read"]\n')
    versions = born_again(world).agent("lead").versions
    assert len(versions) == 2 and versions[0].fingerprint != versions[1].fingerprint


def born_again(world):
    a = assignments(world)
    a.tell(AssignmentTell(name="lead-8", text="Commence.", birth=Birth(role="lead", owner="ticket:8", cwd="/w")))
    return a


@pytest.mark.parametrize("bad", ['"Github"', '"git_hub"', '"1st"', '"a b"', '"x' + "y" * 40 + '"', "3", '""'])
def test_a_server_name_that_breaks_the_grammar_is_refused(world, bad):
    write(world, f"mcp = [{bad}]\n")
    with pytest.raises(DomainError) as e:
        assignments(world).tell(AssignmentTell(name="lead-7", text="go", birth=LEAD))
    assert e.value.code == "BAD_AGENT" and ".mcp" in e.value.why


REMOTE = 'url = "https://mcp.example.com/mcp"\nenv = ["TOKEN"]\nheaders = { Authorization = "Bearer ${TOKEN}" }\n'


@pytest.mark.proves("352:C5")
def test_a_url_table_is_a_remote_server_an_agent_can_name(world):
    a = born(world, 'mcp = ["notion", "local"]\n', mcp=f'[notion]\n{REMOTE}\n[local]\n{NOTES}\n[loop]\nurl = "http://localhost:8080/mcp"\n')
    mcp = launched(world, a).mcp or {}
    assert mcp["notion"].kind == "remote" and mcp["notion"].url == "https://mcp.example.com/mcp"
    assert mcp["notion"].transport == "http" and mcp["notion"].headers == {"Authorization": "Bearer ${TOKEN}"}
    assert mcp["local"].kind == "local" and a.agent("lead").agent.mcp_problem == ""
