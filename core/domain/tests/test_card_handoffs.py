"""The handoff of a card (`Cards.deposits.handoffs`): the number of the last version of its handoff type that a green decision closed, and a
version read back by its number (`Cards.deposits.deposited(..., version=N)`), so a brief can cite what was handed over and not what came after."""

from pathlib import Path

import pytest

from conftest import seen_of
from debussy.card import Change, Decide, NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

EXAMPLES = Path(__file__).resolve().parents[3] / "docs" / "examples"
HANDLER = Caller("session", "id-0001")


@pytest.fixture
def design(world):
    world.define("design", (EXAMPLES / "handoff-design.toml").read_text())
    world.cards.create(NewCard(title="Maquette paiement", board="design"))
    world.cards.set("1", Change.to_state("design"))  # where the verdict of the handoff is asked
    return world


def put(w, tmp_path, body, type="remise"):
    path = tmp_path / f"{type}.md"
    path.write_text(body)
    w.cards.deposits.deposit("1", type, [path], HANDLER)


def decide(w, option):
    w.cards.write("1", Decide(seen=seen_of(w.cards, "1"), decision="remise", option=option, note="n"), DIRECTOR)


@pytest.mark.proves("424:C3")
def test_the_handoff_is_the_last_version_a_green_decision_closed(design, tmp_path):
    put(design, tmp_path, "v1")
    decide(design, "redo")
    put(design, tmp_path, "v2")
    decide(design, "ok")
    put(design, tmp_path, "v3, still waiting")
    [h] = design.cards.deposits.handoffs([1])
    assert (h.card, h.type, h.label, h.version) == (1, "remise", "La remise", 2)


def test_a_handoff_not_yet_decided_green_is_version_zero(design, tmp_path):
    put(design, tmp_path, "v1")
    decide(design, "redo")
    assert design.cards.deposits.handoffs([1])[0].version == 0


def test_a_card_whose_type_declares_no_handoff_is_absent(world):
    world.define("plain", '[board]\nname = "P"\n\n[[types]]\nid = "work"\nhandler = "h"\n\n[[states]]\nid = "framing"\n')
    world.cards.create(NewCard(title="x", board="plain"))
    assert world.cards.deposits.handoffs([1, 99]) == []


def test_an_earlier_version_is_read_after_a_later_one_is_deposited(design, tmp_path):
    put(design, tmp_path, "v1")
    decide(design, "ok")
    put(design, tmp_path, "v2")
    assert design.cards.deposits.deposited("1", "remise", version=1).files[0].text == "v1"
    assert design.cards.deposits.deposited("1", "remise").files[0].text == "v2"
    with pytest.raises(DomainError) as e:
        design.cards.deposits.deposited("1", "remise", version=9)
    assert e.value.kind == Kind.NOT_FOUND


def test_a_negative_version_is_invalid_not_counted_from_the_end(design, tmp_path):
    put(design, tmp_path, "v1")
    with pytest.raises(DomainError) as e:
        design.cards.deposits.deposited("1", "remise", version=-1)
    assert e.value.kind == Kind.INVALID
