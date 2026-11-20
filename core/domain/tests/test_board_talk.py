"""The Director's conversation with a recruit of a board (card 42, ADR 0077): `Boards.talk`, an assignment of the recruit owned by the
board, named `talk-<board>-<agent>`, working where the board's cards do, read-only (declared), told who it speaks to and where the board
is, never the data of a card nor the brief of its post. A relief is not a conversation: the board's counts and its pass ignore it."""

import json

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

TEAM = (
    '[board]\nname = "Deux"\ndescription = "Le board des tests."\nrecruits = ["dev"]\n'
    '[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'
    '[[types]]\nid = "carte"\nhandler = { agents = "lead", brief = """BRIEF-DU-POSTE""" }\n'
)


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.fixture
def board(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "dev.toml").write_text('instructions = "Tu codes."\nallowed_tools = ["Read", "Write", "Bash"]\n[persona]\nname = "Vivaldi"\n')
    (folder / "lead.toml").write_text('instructions = "Tu mènes."\n')
    (folder / "other.toml").write_text('instructions = "Tu es ailleurs."\n')
    world.define("b", TEAM)
    return world


def launched(world):
    args = world.agent.launches[-1][0].args
    return json.loads(args[args.index("--agents") + 1])["dev"]


def test_only_the_director_talks_and_only_to_a_recruit(board):
    assert refusal(lambda: board.boards.talk("b", "dev", "x", Caller("session", "s1"))) == ("refused", "DIRECTOR")
    assert refusal(lambda: board.boards.talk("b", "other", "x", DIRECTOR)) == ("refused", "NOT_RECRUIT")
    assert refusal(lambda: board.boards.talk("nope", "dev", "x", DIRECTOR)) == ("not_found", "UNKNOWN")
    assert board.boards.talk("b", "lead", "x", DIRECTOR).outcome == "started"  # a holder is a recruit as well


def test_a_conversation_belongs_to_the_board_works_where_its_cards_do_and_is_titled_by_both(board):
    board.boards.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    [talk] = board.assignments.owned("board:b").assignments
    assert (talk.name, talk.role, talk.owner, talk.cwd, talk.title) == (
        "talk-b-dev",
        "dev",
        "board:b",
        board.boards.workdir("b"),
        "Vivaldi · Deux",
    )
    assert board.agent.launches[-1][0].cwd == board.boards.workdir("b")
    board.boards.talk("b", "dev", "Encore", DIRECTOR)
    board.boards.talk("b", "dev", "Autre sujet", DIRECTOR, new=True)
    assert [c.name for c in board.boards.talks("b", "dev").conversations] == ["talk-b-dev.2", "talk-b-dev"]


def test_the_agent_is_read_only_for_the_conversation_alone(board):
    board.assignments.tell(AssignmentTell(name="dev-card", text="go", birth=Birth(role="dev", owner="card:1")), DIRECTOR)
    assert launched(board)["tools"] == ["Read", "Write", "Bash"]  # its work on a card: whole
    board.boards.talk("b", "dev", "Écris un fichier", DIRECTOR)
    defined = launched(board)
    assert defined["tools"] == ["Read", "Bash(read *)"] and defined["disallowedTools"] == ["Write", "Edit", "NotebookEdit", "Agent"]
    assert len({v.fingerprint for v in board.assignments.agent("dev").versions}) == 1  # the same agent, the same version


def test_the_conversations_listed_are_this_agents_at_this_board_and_the_read_only_is_declared(board):
    board.boards.talk("b", "dev", "un", DIRECTOR)
    board.boards.talk("b", "lead", "deux", DIRECTOR)
    listed = board.boards.talks("b", "dev")
    assert [c.name for c in listed.conversations] == ["talk-b-dev"] and listed.read_only == "declared"
    assert board.boards.talks("b", "other").conversations == []


def test_the_brief_says_whom_it_speaks_to_the_board_and_where_it_is_and_copies_no_card_nor_post_brief(board):
    board.boards.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    [talk] = board.assignments.owned("board:b").assignments
    assert talk.current is not None
    first = board.sessions.get(talk.current.id).messages[0].body
    for said in ("Directeur", "« Deux » (`b`)", "Le board des tests.", "debussy board show --id b", board.boards.workdir("b")):
        assert said in first
    assert "BRIEF-DU-POSTE" not in first and "Tu mènes" not in first


def test_a_conversation_is_no_relief_it_changes_neither_the_counts_nor_the_pass(board):
    steward = board.boards.tell("b", "Bonjour.")
    before = [(r.agent, r.reliefs, r.working) for r in board.boards.recruits("b")]
    board.boards.talk("b", "dev", "Bonjour", DIRECTOR)
    assert [(r.agent, r.reliefs, r.working) for r in board.boards.recruits("b")] == before
    assert board.boards.sync().relieved == []
    detail = board.boards.get("b")
    assert [c.name for c in detail.conversations] == ["steward-b"]  # the steward's: nothing of the talk
    assert {s.id for s in detail.sessions} == {steward.session}


def test_a_conversation_does_not_collide_with_the_directors_own_with_the_agent(board):
    board.assignments.converse("dev", "ici", DIRECTOR)
    board.boards.talk("b", "dev", "là", DIRECTOR)
    assert [c.name for c in board.assignments.agent("dev").conversations] == ["talk-dev"]
    assert [c.name for c in board.assignments.owned("board:b").assignments] == ["talk-b-dev"]


def test_a_conversation_is_found_by_its_thread_not_by_its_name(board):
    board.boards.talk("b", "dev", "un", DIRECTOR)
    [talk] = board.assignments.owned("board:b").assignments
    assert talk.thread == "talk"
    board.ledger.db.execute("UPDATE assignments SET name = 'renamed' WHERE name = 'talk-b-dev'")  # the name is an address, read by no one
    assert [c.name for c in board.boards.talks("b", "dev").conversations] == ["renamed"]
    board.boards.talk("b", "dev", "deux", DIRECTOR)
    assert [c.name for c in board.boards.talks("b", "dev").conversations] == ["renamed"]  # the same one, still the live one
