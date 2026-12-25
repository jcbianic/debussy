"""`Boards.versions`: the versions of a board's file and who wrote each (card 677), read from the instance's repository."""

import pytest

from conftest import BOARD, git
from debussy.agent import AssignmentTell, Birth
from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.signature import signed


def publish(repo):
    def stays(version):
        raise AssertionError(f"the pin moved to {version}")

    return repo.world.keeper(repo.settings).publish(DIRECTOR, stays)


def gesture(repo, path, caller, said):
    file = repo.drafting.root / path
    file.write_text(file.read_text() + "# again\n")
    repo.drafting.record([path], said, caller)


def committed(repo, message):
    """A commit of the board `x` made in the root by hand, its message as given."""
    file = repo.root / "boards" / "x.toml"
    file.write_text(file.read_text() + "# again\n")
    git(repo.root, "add", "boards/x.toml"), git(repo.root, "commit", "-qm", message)


def card_agent(repo):
    """The session of an agent that works for a card of board `x`: who it is for the signature, and the card."""
    n = repo.world.cards.create(NewCard(title="Panier", board="x")).id
    repo.world.assignments.tell(AssignmentTell(name="hand", text="bonjour", birth=Birth(role="reviewer", owner=f"card:{n}")))
    session = repo.world.assignments.get("hand").assignment.current
    assert session is not None
    return Caller("session", session.id), n


def authors(version):
    return [(a.author_name, a.place, a.place_name) for a in version.authors]


@pytest.mark.proves("677:C3")
def test_each_version_says_who_wrote_it_and_for_an_agent_of_a_card_which_card(drafted_repo):
    r = drafted_repo
    agent, n = card_agent(r)
    gesture(r, "boards/x.toml", DIRECTOR, "board edit x")
    publish(r)
    gesture(r, "boards/x.toml", agent, "board edit x\n\nBecause it was wrong.")
    publish(r)
    found = r.world.boards.versions("x")
    last, first, born = found.versions
    assert found.absent == "" and authors(first) == [("director", "", "")]
    [who] = last.authors
    assert authors(last) == [(who.persona.name, f"card:{n}", "Panier")] and who.author == agent.ref
    assert (last.subject, last.body) == ("board edit Un", "Because it was wrong.")
    assert (born.created, born.authors, born.added, born.removed) == (True, [], 7, 0)
    assert (last.created, last.added, last.removed, last.lines[-1]) == (False, 1, 0, "+# again")
    assert last.commit == git(r.root, "log", "-1", "--format=%h").strip() and last.at.endswith("Z")


@pytest.mark.proves("677:C4")
def test_two_authors_on_two_boards_published_together_each_show_their_own(drafted_repo):
    r = drafted_repo
    r.world.registry.adopt(["y"], "board")
    agent, _ = card_agent(r)
    gesture(r, "boards/x.toml", DIRECTOR, "board edit x")
    (r.drafting.root / "boards" / "y.toml").write_text(BOARD.format(name="Deux"))
    r.drafting.record(["boards/y.toml"], "board edit y", agent)
    publish(r)
    r.world.boards.sync()
    assert [a.author for a in r.world.boards.versions("x").versions[0].authors] == ["director"]
    assert [a.author for a in r.world.boards.versions("y").versions[0].authors] == [agent.ref]


@pytest.mark.proves("677:C5")
def test_two_authors_on_one_board_published_together_are_one_version_with_both(drafted_repo):
    r = drafted_repo
    agent, _ = card_agent(r)
    for who in (DIRECTOR, agent, DIRECTOR):
        gesture(r, "boards/x.toml", who, "board edit x")
    publish(r)
    last, born = r.world.boards.versions("x").versions
    assert [a.author for a in last.authors] == ["director", agent.ref] and born.created


@pytest.mark.proves("677:C6")
def test_an_unsigned_version_has_no_author_and_an_unknown_one_no_name(drafted_repo):
    r = drafted_repo
    committed(r, "by hand")
    committed(r, signed("board edit x", Caller("session", "ghost"), ["boards/x.toml"]))
    committed(r, signed("board edit x", director("alice"), ["boards/x.toml"]))
    named, ghost, by_hand, _ = r.world.boards.versions("x").versions
    assert by_hand.authors == [] and "t@t" not in by_hand.model_dump_json()
    assert [(a.author, a.author_name, a.persona) for a in ghost.authors] == [("ghost", "", None)]
    assert [(a.author, a.author_name) for a in named.authors] == [("director:alice", "alice")]


@pytest.mark.proves("677:C8")
def test_an_instance_that_is_no_repository_or_never_committed_the_file_says_why(world):
    world.add_board("p", "todo")
    assert world.boards.versions("p").absent == "no_repository"
    git(world.folder.parent, "init", "-q", "-b", "main")
    assert world.boards.versions("p").model_dump() == {"absent": "never_committed", "versions": []}


def test_a_board_whose_definition_no_longer_reads_keeps_its_history(drafted_repo):
    r = drafted_repo
    r.world.outdate("x", BOARD.format(name="Un") + "[unknown]\nkey = 1\n")
    assert r.world.boards.get("x").board.problem
    assert [v.created for v in r.world.boards.versions("x").versions] == [True]


def test_the_versions_of_an_unknown_board_are_refused(drafted_repo):
    with pytest.raises(Exception, match="UNKNOWN"):
        drafted_repo.world.boards.versions("nope")
