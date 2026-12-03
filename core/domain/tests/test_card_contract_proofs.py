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

[[types.artifacts]]
id = "screens"
label = "Les écrans"
form = "captures"
axes = { x = ["y", "z"] }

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


# ----------------------------------------------------------------------------------------------------------------- the Capture box (C2)

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 8


def capture(world, tmp_path, *shots, commit="aaaaaaa"):
    """One captures deposit at `commit`: each shot is (key, expect, side, config)."""
    body = f'commit = "{commit}"\n'
    names = []
    for i, (key, expect, side, *config) in enumerate(shots):
        name = f"{key}{i}.png"
        (tmp_path / name).write_bytes(PNG)
        names.append(tmp_path / name)
        body += f'\n[[shots]]\nfile = "{name}"\nkey = "{key}"\ndescription = "Écran {key}"\nside = "{side}"\nexpect = "{expect}"\n'
        body += f'config = "{config[0] if config else "x=y"}"\n'  # the type declares the axis x: a capture is in a config of it
    manifest = tmp_path / f"m{commit}{len(shots)}.toml"
    manifest.write_text(body)
    world.cards.deposit("1", "screens", [manifest, *names], HANDLER)


@pytest.mark.proves("309:C2")
def test_a_capture_whose_expect_cites_cn_makes_its_box_to_see_and_says_where(framed, tmp_path):
    capture(framed, tmp_path, ("home", "C2 : l'accueil tient", "after"))
    c = cell(framed, 1, "capture")
    assert c.state == "to_see"
    [s] = c.shots
    assert (s.type, s.version, s.key, s.config, s.label) == ("screens", 1, "home", "x=y", "Écran home")
    assert cell(framed, 2, "capture").state == "promised"  # C3 is cited by none


@pytest.mark.proves("309:C2")
def test_a_capture_is_never_verified(framed, tmp_path):
    capture(framed, tmp_path, ("home", "C2", "after"), ("home", "C2", "before"))
    measured(framed, {"proof:1:C2:pytest:t.test_a": 1})
    assert cell(framed, 1, "capture").state == "to_see"
    assert {c.state for r in framed.cards.get("1").contract.rows for c in r.cells if c.proof == "capture"} <= {"promised", "to_see"}


@pytest.mark.proves("309:C2")
@pytest.mark.parametrize(
    ("expect", "counts"),
    [
        ("1:C2 tient", True),
        ("voir C2.", True),
        ("2:C2 tient", False),
        ("C20", False),
        ("ABC2", False),
        ("C2x", False),
        ("", False),
        ("abc1:C2", False),
        ("v1:C2", False),
        ("x:C2", False),
        ("(C2)", True),
        ("1:C2:", True),
    ],
)
def test_an_expect_cites_a_criterion_of_this_card_as_a_whole_word_only(framed, tmp_path, expect, counts):
    capture(framed, tmp_path, ("home", expect, "after"))
    assert (cell(framed, 1, "capture").state == "to_see") is counts


@pytest.mark.proves("309:C2")
def test_only_the_last_version_and_a_key_with_an_after_capture_count(framed, tmp_path):
    capture(framed, tmp_path, ("home", "C2", "after"), commit="aaaaaaa")
    capture(framed, tmp_path, ("home", "rien", "after"), commit="bbbbbbb")  # the last version cites nothing
    assert cell(framed, 1, "capture").state == "promised"
    capture(framed, tmp_path, ("home", "C2", "before"), commit="ccccccc")  # a before alone proves nothing
    assert cell(framed, 1, "capture").state == "promised"
    capture(framed, tmp_path, ("home", "C2", "after", "x=z"), commit="ccccccc")
    assert [(s.version, s.config) for s in cell(framed, 1, "capture").shots] == [(3, "x=z")]
