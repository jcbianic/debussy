"""A board's pull request groups (card 442, T4): a group of the board that reads open pull requests by their labels, kept by the ledger
with the issue groups, and told apart from them everywhere an issue group is read. Through `Boards`, on an in-memory ledger."""

import pytest

from debussy.board import GroupIssues
from debussy.kernel.errors import DomainError

BOARD = """
[board]
name = "Produit"

[[types]]
id = "idea"
handler = "card-handler"

[[states]]
id = "framing"
"""


@pytest.fixture
def board(world):
    world.define("p", BOARD)
    return world


@pytest.mark.proves("442:C7")
def test_a_pull_group_is_set_by_its_labels_and_reads_open_pull_requests(board):
    got = board.boards.issue_groups.set("p", GroupIssues(id="remises", label="Remises", kind="pulls", labels=["remise:backend", "equipe"]))
    (g,) = got.groups
    assert (g.kind, g.labels, g.state, g.assignee, g.milestone, g.status) == ("pulls", ["remise:backend", "equipe"], "open", "", "", "")
    assert g.criteria == "PR ouvertes avec remise:backend, equipe"


@pytest.mark.proves("473:C7")
def test_a_pull_group_without_labels_is_set_and_says_it_reads_every_open_pull_request(board):
    got = board.boards.issue_groups.set("p", GroupIssues(id="ouvertes", label="Ouvertes", kind="pulls"))
    (g,) = got.groups
    assert (g.kind, g.labels, g.state) == ("pulls", [], "open")
    assert g.criteria == "toutes les PR ouvertes (100 au plus)"


def test_an_issue_group_is_read_by_its_labels_too_and_says_them_in_its_criteria(board):
    got = board.boards.issue_groups.set("p", GroupIssues(id="framed", assignee="", labels=[" framed ", "api", "framed", ""]))
    (g,) = got.groups
    assert (g.kind, g.labels) == ("issues", ["framed", "api"])
    assert g.criteria == "ouvertes · labels framed, api"


@pytest.mark.proves("442:C7")
@pytest.mark.parametrize(
    "bad",
    [
        {"milestone": "v5"},
        {"status": "Todo"},
        {"state": "closed"},
        {"state": "all"},
    ],
)
def test_a_pull_group_refuses_a_milestone_a_status_or_a_state_other_than_open(board, bad):
    with pytest.raises(DomainError) as e:
        board.boards.issue_groups.set("p", GroupIssues(id="remises", kind="pulls", **{"labels": ["a"], **bad}))
    assert e.value.kind.name == "INVALID"
    assert board.boards.get("p").board.pulls == []


@pytest.mark.proves("442:C7")
def test_an_issue_group_set_before_is_left_as_it_was(board):
    board.boards.issue_groups.set("p", GroupIssues(id="backlog", assignee="octocat", milestone="v5"))
    board.boards._store._db.execute("UPDATE board_issue_groups SET kind='issues', labels=''")  # the row as the migration left it
    (g,) = board.boards.get("p").board.issues
    assert (g.id, g.kind, g.labels, g.assignee, g.milestone) == ("backlog", "issues", [], "octocat", "v5")


def test_issue_arming_defaults_to_the_first_issue_group_even_after_a_pull_group(board):
    board.boards.issue_groups.set("p", GroupIssues(id="remises", kind="pulls", labels=["remise"]))
    board.boards.issue_groups.set("p", GroupIssues(id="backlog"))
    assert board.boards.issue_groups.source("p").group.id == "backlog"
    assert board.boards.issue_groups.source("p", kind="pulls").group.id == "remises"


def test_a_group_of_the_other_kind_is_invalid(board):
    board.boards.issue_groups.set("p", GroupIssues(id="remises", kind="pulls", labels=["remise"]))
    with pytest.raises(DomainError) as e:
        board.boards.issue_groups.source("p", "remises")
    assert (e.value.kind.name, e.value.code) == ("INVALID", "GROUP")


def test_the_board_view_lists_issue_groups_and_pull_groups_apart(board):
    board.boards.issue_groups.set("p", GroupIssues(id="backlog"))
    board.boards.issue_groups.set("p", GroupIssues(id="remises", kind="pulls", labels=["remise"]))
    view = board.boards.get("p").board
    assert ([g.id for g in view.issues], [g.id for g in view.pulls]) == (["backlog"], ["remises"])
    assert view.issues[0].assignee == "@me" and view.pulls[0].assignee == ""


def test_a_group_set_again_as_the_other_kind_is_refused_and_left_as_it_was(board):
    board.boards.issue_groups.set("p", GroupIssues(id="remises", kind="pulls", labels=["remise"]))
    with pytest.raises(DomainError) as e:
        board.boards.issue_groups.set("p", GroupIssues(id="remises"))
    assert (e.value.kind.name, e.value.code) == ("INVALID", "GROUP")
    (g,) = board.boards.get("p").board.pulls
    assert g.labels == ["remise"] and board.boards.get("p").board.issues == []
