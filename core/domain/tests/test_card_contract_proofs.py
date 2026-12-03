"""The proofs that fill a card's contract grid (card 309, ADR 0072): what the measure's report, the captures and the review say about
each criterion the framing promises. Through `Cards`, on an in-memory ledger."""

import pytest

from debussy.card import NewCard
from debussy.card import journal as j
from debussy.card import measure as ms
from debussy.journal import Journal
from debussy.kernel.caller import Caller

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Cadrage"
contract = "Critères d'acceptation"

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "done"
end = "success"
"""

HANDLER = Caller("session", "id-0001")
FRAMED = "## Critères d'acceptation\n\n- [C1: test] un\n- [C2: capture] deux\n- [C3: capture, structure] trois\n"


@pytest.fixture
def framed(world, tmp_path):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self", type="work"))
    f = tmp_path / "cadrage.md"
    f.write_text(FRAMED)
    world.cards.deposit("1", "framing", [f], HANDLER)
    return world


def measured(world, report, suite="full", commit="abcdef0123"):
    zeros = dict.fromkeys(ms.KINDS, 0)
    m = ms.Measure(commit=commit, dirty=False, base="main", files=(), lines=zeros, added=zeros, removed=zeros, report=report, suite=suite)
    with world.ledger.lock, world.ledger.transaction():
        Journal(world.ledger).write(j.measured(1, "2026-12-02T10:00:00Z", HANDLER, m, "framing"))


def cell(world, row, proof="test"):
    return next(c for c in world.cards.get("1").contract.rows[row].cells if c.proof == proof)


@pytest.mark.proves("309:C1")
def test_a_declared_test_that_passed_verifies_its_test_box_with_its_name_and_the_commit(framed):
    assert cell(framed, 0).state == "promised"  # nothing measured yet
    measured(framed, {"proof:1:C1:pytest:t.test_a": 1, "proof:1:C1:e2e:x.mjs": 1, "coverage.total": 90})
    c = cell(framed, 0)
    assert (c.state, c.tests) == ("verified", ["e2e:x.mjs", "pytest:t.test_a"])  # the report is kept sorted
    assert framed.cards.get("1").contract.commit == "abcdef0"


@pytest.mark.proves("309:C1")
def test_a_test_declared_for_another_card_does_not_count(framed):
    measured(framed, {"proof:2:C1:pytest:t.test_b": 1})  # a name of card 2 in card 1's measure
    assert cell(framed, 0).state == "promised"


@pytest.mark.proves("309:C1")
def test_a_proof_whose_suite_was_not_run_reads_not_measured_fast_track(framed):
    measured(framed, {"proof:1:C1:e2e:x.mjs": 0}, suite="fast")
    c = cell(framed, 0)
    assert (c.state, c.why, c.tests) == ("unmeasured", "fast", [])


@pytest.mark.proves("309:C1")
def test_a_test_that_ran_wins_over_one_that_did_not(framed):
    measured(framed, {"proof:1:C1:pytest:t.test_a": 1, "proof:1:C1:e2e:x.mjs": 0}, suite="fast")
    c = cell(framed, 0)
    assert (c.state, c.tests) == ("verified", ["pytest:t.test_a"])


@pytest.mark.proves("309:C1")
def test_a_test_naming_an_unknown_criterion_is_ignored(framed):
    measured(framed, {"proof:1:C9:pytest:t.test_a": 1})
    assert all(c.state == "promised" for r in framed.cards.get("1").contract.rows for c in r.cells)


@pytest.mark.proves("309:C1")
def test_a_test_declaring_a_criterion_that_promised_no_test_draws_its_own_box(framed):
    measured(framed, {"proof:1:C2:pytest:t.test_a": 1})
    assert [c.proof for c in framed.cards.get("1").contract.rows[1].cells] == ["test", "capture"]
    assert cell(framed, 1).state == "verified" and cell(framed, 1, "capture").state == "promised"
