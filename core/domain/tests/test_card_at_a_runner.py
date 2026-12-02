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
    [steward] = act.assignments.owned(f"board:{id}").assignments
    assert act.sessions.get(steward.current.id).session.runner == ""  # the board's steward goes by no card: it stays at the Hub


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
