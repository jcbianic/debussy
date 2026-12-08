"""A card's handler is born at its Director's runner (ADR 0106, card 300, 300-4.3): Card reads only `Runners.of`, opens the card's
folder there before the handler runs, and the other agents of a board stay at the Hub."""

import json

import pytest

from conftest import World
from debussy.board import NewBoard
from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR, director
from debussy.kernel.clock import now, shifted
from debussy.kernel.errors import DomainError
from debussy.session import Attachment

BOARD = """
[board]
name = "Act"

[[types]]
id = "idea"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"

[[repositories]]
id = "app"
repository = "acme/app"
default = true
"""
ALICE = director("alice")


@pytest.fixture
def act(tmp_path):
    world = World(folder=tmp_path / "boards", remote=True)  # the sessions at a runner write their orders
    world.define("act", BOARD)
    yield world
    world.close()


@pytest.fixture
def runner(act):
    return act.runners.join("alice", "laptop").id


def handler_runner(w, card):
    return w.sessions.get(w.cards.get(str(card)).handler.name).session.runner


def orders(w, runner, kind=""):
    return [o for o in w.runners.pending(runner, 0) if o.kind.startswith(kind)]


def test_a_card_s_handler_is_born_at_its_director_s_runner_and_its_stewards_at_the_hub(act, runner):
    id = act.boards.create(NewBoard(name="Act", brief="x")).board  # born with its Board Steward
    act.written(id, BOARD)
    card = act.cards.create(NewCard(title="Une carte", board=id), ALICE).id
    assert handler_runner(act, card) == runner
    (opened,) = orders(act, runner, "site.")
    assert (opened.kind, opened.ref, json.loads(opened.body)["repositories"]) == ("site.open", str(card), ["app"])
    [steward] = act.assignments.owned_by([f"board:{id}"])[f"board:{id}"].assignments
    assert act.sessions.get(steward.current.id).session.runner == ""  # the board's steward goes by no card: it stays at the Hub


@pytest.mark.proves("424:C1")
def test_a_card_born_in_a_given_director_s_name_has_its_handler_at_his_runner_never_at_its_creator_s(act, runner):
    boris_runner = act.runners.join("boris", "desk").id
    card = act.cards.create(NewCard(title="Pour Boris", board="act", director="boris"), ALICE).id
    assert act.cards.get(str(card)).card.director == "boris"
    assert handler_runner(act, card) == boris_runner
    assert orders(act, runner) == []  # alice's own runner is asked for nothing


def test_a_shared_card_s_handler_is_born_at_the_hub(act, runner):
    card = act.cards.create(NewCard(title="Partagée", board="act"), DIRECTOR).id
    assert handler_runner(act, card) == "" and orders(act, runner) == []


def test_a_director_with_no_runner_has_the_handler_born_at_the_hub(act, runner):
    card = act.cards.create(NewCard(title="De Bob", board="act"), director("bob")).id
    assert handler_runner(act, card) == "" and orders(act, runner) == []


def test_a_handler_for_a_silent_runner_waits_at_absent_and_the_card_says_why(act, runner):
    act.at = shifted(now(), 86400)
    card = act.cards.create(NewCard(title="Une carte", board="act"), ALICE).id
    assert act.cards.get(str(card)).handler is None  # in line: nothing is born, nothing runs at the Hub
    with pytest.raises(DomainError) as refused:
        act.cards.tell(str(card), "Vas-y")
    assert refused.value.code == "ABSENT" and "silencieux depuis" in refused.value.why
    assert orders(act, runner) == [] and act.agent.launches == []


def test_a_card_s_folder_at_a_runner_is_opened_before_its_handler_runs(act, runner):
    card = act.cards.create(NewCard(title="Une carte", board="act"), ALICE).id
    (opened,) = orders(act, runner, "site.")
    (launched,) = orders(act, runner, "run.")
    assert opened.id < launched.id and launched.kind == "run.launch"
    assert json.loads(launched.body)["cwd"] == f"runtime:sites/{card}"


BARE = BOARD.split("[[repositories]]")[0]


def test_a_card_of_a_board_with_no_repository_is_born_at_its_director_s_runner_never_at_the_hub(tmp_path):
    world = World(folder=tmp_path / "boards", remote=True, product="")  # no Product: a board that names no repository has none
    try:
        world.define("bare", BARE)
        runner = world.runners.join("alice", "laptop").id
        card = world.cards.create(NewCard(title="Sans dépôt", board="bare"), ALICE).id
        assert handler_runner(world, card) == runner
        (opened,) = orders(world, runner, "site.")
        assert (opened.kind, opened.ref, json.loads(opened.body)["repositories"]) == ("site.open", str(card), [])
        assert orders(world, runner, "run.")[0].id > opened.id
    finally:
        world.close()


def first_said(w, card):
    return w.sessions.get(w.cards.get(str(card)).handler.name).messages[0].body


def test_a_handler_at_a_runner_is_told_no_path_of_the_hub(act, runner):
    act.remote("acme/app")
    act.clone("act")  # the board's clone is present at the Hub: its path is the Hub's own
    card = act.cards.create(NewCard(title="Une carte", board="act", files=[Attachment(name="n.txt", data=b"notes")]), ALICE).id
    said = first_said(act, card)
    hub = [str(act.folder.parent), str(act.folder)]
    assert not any(p in said for p in hub), said
    assert "Ses dossiers de travail" in said and "../../clones/app" in said


def test_a_card_s_files_reach_its_handler_at_a_runner_as_files(act, runner):
    card = act.cards.create(NewCard(title="Une carte", board="act", files=[Attachment(name="n.txt", data=b"notes")]), ALICE).id
    first = act.sessions.get(act.cards.get(str(card)).handler.name).messages[0]
    assert [f.label for f in first.files] == ["n.txt"]  # sent as a file the run keeps, under the name it had
    assert str(act.media) not in first.body and "../../" in first.body


def test_a_handler_at_the_hub_is_told_what_it_was_told_before(act, runner):
    card = act.cards.create(NewCard(title="Partagée", board="act", files=[Attachment(name="n.txt", data=b"notes")]), DIRECTOR).id
    said = first_said(act, card)
    assert f"- {act.media / str(card)}" in said and "../../" not in said  # the paths where the Hub keeps the files, as before
