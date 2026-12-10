"""A board names its GitHub project and a status per state (card 444): data the core reads and checks, never applies. Pure grammar."""

import pytest

from debussy.board import grammar
from debussy.kernel.errors import DomainError

HEAD = '[board]\nname = "Deux"\n{board}[[states]]\nid = "todo"\n[[states]]\nid = "doing"\n{status}'


def board(project: str = "", status: str = "") -> str:
    return HEAD.format(board=f"project = {project}\n" if project else "", status=f"project_status = {status}\n" if status else "")


@pytest.mark.proves("444:C1")
def test_a_board_names_its_project_and_a_status_per_state():
    x = grammar.parse(board('"acme/3"', '"In progress"'))
    assert x.project == "acme/3"
    assert dict(x.statuses) == {"doing": "In progress"}  # a state without the key is not there


@pytest.mark.proves("444:C2")
@pytest.mark.parametrize("project", ['"acme"', '"acme/"', '"acme/x"', '"acme/0"', '"acme/03"', '"acme/3/4"', "3"])
def test_a_project_is_owner_slash_number(project):
    with pytest.raises(DomainError) as e:
        grammar.parse(board(project))
    assert "board.project" in e.value.why


@pytest.mark.parametrize("project", ['"acme/3"', '"Acme-Org/12"'])
def test_a_well_formed_project_is_admitted(project):
    assert grammar.parse(board(project)).project == project.strip('"')


@pytest.mark.proves("444:C2")
@pytest.mark.parametrize("status", ['"""In\nprogress"""', '""'])
def test_a_status_holds_on_one_line(status):
    with pytest.raises(DomainError) as e:
        grammar.parse(board('"acme/3"', status))
    assert "states[1].project_status" in e.value.why


@pytest.mark.proves("444:C2")
def test_a_status_without_a_project_is_refused_naming_the_state():
    with pytest.raises(DomainError) as e:
        grammar.parse(board(status='"Done"'))
    assert "states[1].project_status" in e.value.why and "[board] project" in e.value.why


@pytest.mark.proves("444:C3")
def test_a_board_without_the_keys_reads_as_before():
    x = grammar.parse(board())
    assert x.project == "" and dict(x.statuses) == {}


def test_a_project_without_any_status_is_admitted():
    x = grammar.parse(board('"acme/3"'))
    assert x.project == "acme/3" and dict(x.statuses) == {}
