"""The Director's conversation with a recruit of a board (card 42, ADR 0079): `Boards.talk`, an assignment of the recruit owned by the
board, named `talk-<board>-<agent>`, working where the board's cards do, read-only (declared), told who it speaks to and where the board
is, never the data of a card nor the brief of its post. A relief is not a conversation: the board's counts and its pass ignore it."""

import pytest

from conftest import write_agent
from debussy.agent import AssignmentTell, Birth, Conversation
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
    write_agent(folder, "dev", 'instructions = "Tu codes."\nallowed_tools = ["Read", "Write", "Bash"]\n', persona='name = "Vivaldi"\n')
    (folder / "lead.toml").write_text('instructions = "Tu mènes."\n')
    (folder / "other.toml").write_text('instructions = "Tu es ailleurs."\n')
    world.define("b", TEAM)
    return world


def launched(world):
    return world.agent.launches[-1][0].kit


def test_only_the_director_talks_and_only_to_a_recruit(board):
    assert refusal(lambda: board.boards.talk("b", "dev", "x", Caller("session", "s1"))) == ("refused", "DIRECTOR")
    assert refusal(lambda: board.boards.talk("b", "other", "x", DIRECTOR)) == ("refused", "NOT_RECRUIT")
    assert refusal(lambda: board.boards.talk("nope", "dev", "x", DIRECTOR)) == ("not_found", "UNKNOWN")
    assert board.boards.talk("b", "lead", "x", DIRECTOR).outcome == "started"  # a holder is a recruit as well


def test_a_conversation_belongs_to_the_board_works_in_the_board_s_folder_and_is_titled_by_both(board):
    board.boards.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    [talk] = board.assignments.owned_by(["board:b"])["board:b"].assignments
    assert (talk.name, talk.role, talk.owner, talk.cwd, talk.title) == (
        "talk-b-dev",
        "dev",
        "board:b",
        str(board.folder.parent / "runtime" / "boards" / "b"),  # no clone: the board's folder, not where its cards work (ADR 0121, D-c)
        "Vivaldi · Deux",
    )
    assert board.agent.launches[-1][0].cwd == "runtime:boards/b"  # the agent's own words for a folder under the runtime
    board.boards.talk("b", "dev", "Encore", DIRECTOR)
    board.boards.talk("b", "dev", "Autre sujet", DIRECTOR, new=True)
    assert [c.name for c in board.boards.talks("b", "dev").conversations] == ["talk-b-dev.2", "talk-b-dev"]


def test_the_agent_is_read_only_for_the_conversation_alone(board):
    board.assignments.tell(AssignmentTell(name="dev-card", text="go", birth=Birth(role="dev", owner="card:1")), DIRECTOR)
    assert launched(board).tools == ("Read", "Write", "Bash")  # its work on a card: whole
    board.boards.talk("b", "dev", "Écris un fichier", DIRECTOR)
    kit = launched(board)
    assert kit.tools == ("Read", "Bash(read *)") and kit.denied == ("Write", "Edit", "NotebookEdit", "Agent")
    assert len({v.fingerprint for v in board.assignments.agent("dev").versions}) == 1  # the same agent, the same version


def test_the_conversations_listed_are_this_agents_at_this_board_and_the_read_only_is_declared(board):
    board.boards.talk("b", "dev", "un", DIRECTOR)
    board.boards.talk("b", "lead", "deux", DIRECTOR)
    listed = board.boards.talks("b", "dev")
    assert [c.name for c in listed.conversations] == ["talk-b-dev"] and listed.read_only == "declared"
    assert board.boards.talks("b", "other").conversations == []


def test_the_brief_says_whom_it_speaks_to_the_board_and_where_to_read_it_and_copies_no_card_nor_post_brief(board):
    board.boards.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    [talk] = board.assignments.owned_by(["board:b"])["board:b"].assignments
    assert talk.current is not None
    first = board.sessions.get(talk.current.id).messages[0].body
    for said in ("Directeur", "« Deux » (`b`)", "Le board des tests.", "debussy board show --id b"):
        assert said in first
    assert "BRIEF-DU-POSTE" not in first and "Tu mènes" not in first


def test_a_conversation_is_no_relief_it_changes_neither_the_counts_nor_the_pass(board):
    board.boards.tell("b", "Bonjour.")
    before = [(r.agent, r.reliefs, r.working) for r in board.boards.recruits("b")]
    board.boards.talk("b", "dev", "Bonjour", DIRECTOR)
    assert [(r.agent, r.reliefs, r.working) for r in board.boards.recruits("b")] == before
    assert board.boards.sync().relieved == []
    detail = board.boards.get("b")
    assert [c.name for c in detail.conversations] == ["steward-b"]  # the steward's: nothing of the talk


def test_a_conversation_does_not_collide_with_the_directors_own_with_the_agent(board):
    board.assignments.tell(Conversation(agent="dev", text="ici"), DIRECTOR)
    board.boards.talk("b", "dev", "là", DIRECTOR)
    assert [c.name for c in board.assignments.agent("dev").conversations if c.owner == "director"] == ["talk-dev"]
    assert [c.name for c in board.assignments.owned_by(["board:b"])["board:b"].assignments] == ["talk-b-dev"]


def test_a_recruit_awaits_the_director_while_a_conversation_of_the_board_has_the_last_word(board):
    def awaiting():
        return {r.agent: r.awaits for r in board.boards.recruits("b") if r.agent in ("dev", "lead")}

    said = board.boards.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    assert awaiting() == {"lead": False, "dev": False}  # it runs
    board.agent.finish(said.run, result="Presque fini.")
    board.sessions.sweep()
    assert awaiting() == {"lead": False, "dev": True}
    assert [r.working for r in board.boards.recruits("b") if r.agent == "dev"] == [False]  # a dot of its own, never the work's
    board.boards.talk("b", "dev", "Merci", DIRECTOR)
    assert awaiting()["dev"] is False  # the Director answered


def test_the_directors_other_conversation_with_the_agent_makes_no_recruit_await(board):
    said = board.assignments.tell(Conversation(agent="dev", text="ici"), DIRECTOR)
    board.agent.finish(said.run, result="Dites.")
    board.sessions.sweep()
    assert {r.awaits for r in board.boards.recruits("b")} == {False}


def test_the_agents_page_lists_all_its_conversations_each_with_its_place_and_converses_at_the_instance(board):
    board.assignments.tell(Conversation(agent="dev", text="ici"), DIRECTOR)
    board.boards.talk("b", "dev", "là", DIRECTOR)
    board.boards.talk("b", "lead", "pas lui", DIRECTOR)
    board.assignments.tell(Conversation(agent="lead", text="à part"), DIRECTOR)
    detail = board.assignments.agent("dev")
    assert sorted((c.name, c.owner) for c in detail.conversations) == [("talk-b-dev", "board:b"), ("talk-dev", "director")]
    assert detail.conversation is not None and detail.conversation.name == "talk-dev"  # « Converser » stays the ADR 0050's
    assert board.assignments.agent("lead").conversation.name == "talk-lead"
    assert detail.places == {
        "board:b": "Deux"
    }  # what the owner of a conversation is called, from the brick above that names it; the Director's is no place


def test_a_conversation_is_found_by_its_thread_not_by_its_name(board):
    board.boards.talk("b", "dev", "un", DIRECTOR)
    [talk] = board.assignments.owned_by(["board:b"])["board:b"].assignments
    assert talk.thread == "talk"
    board.ledger.db.execute("UPDATE assignments SET name = 'renamed' WHERE name = 'talk-b-dev'")  # the name is an address, read by no one
    assert [c.name for c in board.boards.talks("b", "dev").conversations] == ["renamed"]
    board.boards.talk("b", "dev", "deux", DIRECTOR)
    assert [c.name for c in board.boards.talks("b", "dev").conversations] == ["renamed"]  # the same one, still the live one


def test_a_stage_steward_tells_the_board_in_a_conversation_of_its_own_post_born_once_then_reused(board):
    board.boards.tell("b", "Bonjour", DIRECTOR)  # the Director's conversation with the steward
    lander = board.assignments.tell(
        AssignmentTell(name="landing-b", text="go", birth=Birth(role="lead", owner="board:b", thread="stage:landing")), DIRECTOR
    )
    me = Caller("session", lander.session)
    first = board.boards.tell("b", "Je cale.", me)
    assert first.name == "stage-b-landing" and first.session != lander.session
    assert board.boards.tell("b", "Encore.", me).name == "stage-b-landing"  # reused, not born again
    assert board.boards.tell("b", "Et le reste ?", DIRECTOR).name == "steward-b"  # the Director's stays where it was
    threads = {a.name: a.thread for a in board.assignments.owned_by(["board:b"])["board:b"].assignments}
    assert threads["stage-b-landing"] == "stage-talk:landing" and threads["steward-b"] == "steward"


@pytest.mark.proves("467:C4")
def test_a_talk_on_a_board_without_a_clone_is_born_in_the_board_s_folder(board):
    root = board.folder.parent
    board.boards.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    [talk] = board.assignments.owned_by(["board:b"])["board:b"].assignments
    folder = root / "runtime" / "boards" / "b"
    assert talk.cwd == str(folder) and folder.is_dir()  # made at its birth, never the instance's root
    assert talk.cwd != str(root)
    assert "Son dépôt est à" not in board.sessions.get(talk.current.id).messages[0].body  # no clone: no repository to point at


def test_a_talk_on_a_board_with_its_clone_is_born_in_the_clone(board):
    clone = board.folder.parent / "runtime" / "clones" / "b"
    clone.mkdir(parents=True)
    board.boards.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    [talk] = board.assignments.owned_by(["board:b"])["board:b"].assignments
    assert talk.cwd == str(clone)
    assert f"Son dépôt est à `{clone}`" in board.sessions.get(talk.current.id).messages[0].body


def test_a_talk_is_given_the_board_s_guidance(board):
    (board.folder.parent / "guides").mkdir()
    (board.folder.parent / "guides" / "b.md").write_text("# Guide du board b\n")
    board.define("b", TEAM.replace('name = "Deux"\n', 'name = "Deux"\nguide = "guides/b.md"\n'))
    board.boards.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    assert launched(board).instructions.endswith("# Guide du board b")
