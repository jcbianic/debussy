"""The proofs that fill a card's contract grid (card 309, ADR 0072): what the measure's report, the captures and the review say about
each criterion the framing promises. Through `Cards`, on an in-memory ledger."""

import pytest

from conftest import seen_of
from debussy.card import Change, Decide, NewCard
from debussy.card import journal as j
from debussy.card import measure as ms
from debussy.journal import Journal
from debussy.kernel.caller import DIRECTOR, Caller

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
id = "review"
label = "Revue"
findings = true

[[types.artifacts]]
id = "notes"
label = "Notes"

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


@pytest.mark.proves("309:C5")
def test_the_promised_count_is_the_framing_s_not_the_boxes_drawn(framed):
    before = framed.cards.get("1").contract.promised
    measured(framed, {"proof:1:C2:pytest:t.test_a": 1})  # a test draws a box C2 never promised
    assert [c.proof for c in framed.cards.get("1").contract.rows[1].cells] == ["test", "capture"]
    assert framed.cards.get("1").contract.promised == before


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


# ------------------------------------------------------------------------------------------------------- the review contests (C3), claims colour nothing (C4)


def review(world, tmp_path, text, name="revue.md", type="review"):
    f = tmp_path / name
    f.write_text(text)
    world.cards.deposit("1", type, [f], HANDLER)


def contract(world):
    return world.cards.get("1").contract


@pytest.mark.proves("309:C3")
def test_a_finding_naming_cn_contests_its_row_even_when_its_test_is_verified(framed, tmp_path):
    measured(framed, {"proof:1:C1:pytest:t.test_a": 1})
    review(framed, tmp_path, "# Revue\n\n- [R1: C1] le tri oublie les égalités\n")
    row = contract(framed).rows[0]
    assert cell(framed, 0).state == "verified"  # the test box keeps its state
    [f] = row.findings
    assert (f.id, f.line, f.text, f.type, f.version) == ("R1", 3, "le tri oublie les égalités", "review", 1)
    assert f.artifact > 0 and contract(framed).off == []
    assert contract(framed).rows[1].findings == []


@pytest.mark.proves("309:C3")
def test_a_finding_naming_no_criterion_goes_off_contract(framed, tmp_path):
    review(framed, tmp_path, "- [R1] hors sujet\n- [R2: C9] critère inconnu\n- [R3: C9, C2] un seul est connu\n")
    ct = contract(framed)
    assert [f.id for f in ct.off] == ["R1", "R2"]
    assert [f.id for f in ct.rows[1].findings] == ["R3"]  # a known criterion among unknown ones contests that row
    assert ct.off[1].criteria == ["C9"]


@pytest.mark.proves("309:C3")
def test_only_the_last_deposit_of_the_review_counts(framed, tmp_path):
    review(framed, tmp_path, "- [R1: C1] a\n", name="un.md")
    review(framed, tmp_path, "- [R2: C2] b\n", name="deux.md")
    ct = contract(framed)
    assert [r.findings for r in ct.rows[:1]] == [[]] and [f.id for f in ct.rows[1].findings] == ["R2"]


@pytest.mark.proves("309:C3")
def test_a_review_deposited_in_several_files_is_read_in_every_file_of_the_deposit(framed, tmp_path):
    md, other = tmp_path / "review.md", tmp_path / "notes.txt"
    md.write_text("- [R1: C1] le tri oublie les égalités\n")
    other.write_text("une annexe")  # the last artifact of the deposit carries no finding
    framed.cards.deposit("1", "review", [md, other], HANDLER)
    assert [f.id for f in contract(framed).rows[0].findings] == ["R1"]
    second = tmp_path / "suite.md"
    second.write_text("- [R2: C2] la suite\n")
    framed.cards.deposit("1", "review", [second, other], HANDLER)  # a later deposit replaces the whole of the earlier one
    ct = contract(framed)
    assert ct.rows[0].findings == [] and [f.id for f in ct.rows[1].findings] == ["R2"]


@pytest.mark.proves("309:C4")
def test_an_agents_claim_changes_no_box(framed, tmp_path):
    before = contract(framed).model_dump()
    review(framed, tmp_path, "# Revue\n\n## Ce qui tient\n\n- C1 tenu\n- C2 vérifié par test_x\n", name="r.md")
    review(framed, tmp_path, "- C1 vérifié par test_x\n- C2 tenu\n", name="n.md", type="notes")
    measured(framed, {"pytest:t.test_c1_holds": 1, "e2e:C1.mjs": 1})  # a test that cites C1 in its name, and declares nothing
    after = contract(framed)
    assert [r.model_dump() for r in after.rows] == before["rows"]
    assert all(c.state == "promised" for r in after.rows for c in r.cells) and after.off == []
    assert all(r.findings == [] for r in after.rows)


# ------------------------------------------------------------------------------------------------- the relevé and the tally (C5)


def judge(world):
    """The card ends in success: it is at its validation, the relevé is taken."""
    world.cards.set("1", Change.to_state("done"), DIRECTOR)


def box(world, row, proof):
    return next((c for c in contract(world).rows[row].cells if c.proof == proof), None)


@pytest.mark.proves("309:C5")
def test_at_validation_an_empty_promised_box_reads_without_proof(framed):
    judge(framed)
    assert [(c.proof, c.state) for c in contract(framed).rows[0].cells] == [("test", "unproven")]
    assert [(c.proof, c.state) for c in contract(framed).rows[1].cells] == [("capture", "unproven")]
    assert contract(framed).judged is True


@pytest.mark.proves("309:C5")
def test_before_validation_it_still_reads_promised(framed):
    assert all(c.state == "promised" for r in contract(framed).rows for c in r.cells)
    assert [r.state for r in contract(framed).rows] == ["promised"] * 3
    assert contract(framed).judged is False


@pytest.mark.proves("309:C5")
def test_a_box_judged_by_a_proof_is_not_without_proof_at_validation(framed, tmp_path):
    measured(framed, {"proof:1:C1:pytest:t.test_a": 1, "proof:1:C2:e2e:x.mjs": 0}, suite="fast")
    capture(framed, tmp_path, ("home", "C3", "after"))
    judge(framed)
    assert cell(framed, 0).state == "verified"
    assert cell(framed, 1).state == "unmeasured"  # a test that exists but was not run is not a hole
    assert cell(framed, 2, "capture").state == "to_see"
    assert cell(framed, 1, "capture").state == "unproven"


@pytest.mark.proves("309:C5")
def test_the_row_takes_its_worst_box(framed, tmp_path):
    measured(framed, {"proof:1:C1:pytest:t.test_a": 1, "proof:1:C2:e2e:x.mjs": 0, "proof:1:C3:pytest:t.test_c": 1}, suite="fast")
    capture(framed, tmp_path, ("home", "C3", "after"))
    review(framed, tmp_path, "- [R1: C1] trou\n")
    # C1: verified test + contested; C2: unmeasured test + promised capture; C3: verified test, capture to see, structure promised
    assert [r.state for r in contract(framed).rows] == ["contested", "unmeasured", "promised"]
    judge(framed)
    assert [r.state for r in contract(framed).rows] == [
        "contested",
        "unproven",
        "promised",
    ]  # C2's capture is a hole; C3's structure box has no plan to judge it


@pytest.mark.proves("309:C5")
def test_the_row_of_verified_and_to_see_boxes_reads_to_see(framed, tmp_path):
    measured(framed, {"proof:1:C2:pytest:t.test_b": 1})
    capture(framed, tmp_path, ("home", "C2", "after"))
    assert contract(framed).rows[1].state == "to_see"  # a capture is never verified: a green test does not hide it


@pytest.mark.proves("309:C5")
def test_the_tally_counts_rows_and_off_contract_findings(framed, tmp_path):
    assert contract(framed).tally == {"promised": 3}
    measured(framed, {"proof:1:C1:pytest:t.test_a": 1, "proof:1:C2:pytest:t.test_b": 1})
    capture(framed, tmp_path, ("home", "C2", "after"))
    review(framed, tmp_path, "- [R1: C3] trou\n- [R2] hors sujet\n- [R3: C9] inconnu\n")
    judge(framed)
    assert contract(framed).tally == {"verified": 1, "to_see": 1, "contested": 1, "off": 2}


@pytest.mark.proves("309:C5")
def test_the_tally_counts_the_rows_without_proof_at_validation(framed):
    judge(framed)
    assert contract(framed).tally == {"unproven": 3}


LANDING = """
[board]
name = "Landing"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Cadrage"
contract = "Critères d'acceptation"

[[types.artifacts]]
id = "demo"
label = "Démo"

[[types.decisions]]
id = "validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }]

[[states]]
id = "framing"

[[states]]
id = "result"
from = ["framing"]
when = { decision = "validation" }

[[states]]
id = "done"
from = ["result"]
end = "success"
"""


@pytest.mark.proves("309:C5")
def test_a_contract_with_holes_refuses_no_transition(world, tmp_path):
    world.define("landing", LANDING)
    world.cards.create(NewCard(title="Le tri", board="landing", type="work"))
    f = tmp_path / "cadrage.md"
    f.write_text(FRAMED)
    world.cards.deposit("1", "framing", [f], HANDLER)
    demo = tmp_path / "demo.md"
    demo.write_text("# Démo\n")
    world.cards.deposit("1", "demo", [demo], HANDLER)
    assert {r.state for r in contract(world).rows} == {"unproven"}  # the validation awaits: every box is a hole
    world.cards.write("1", Decide(seen=seen_of(world.cards, "1"), decision="validation", option="ok"), DIRECTOR)
    world.cards.set("1", Change.to_state("result"), DIRECTOR)  # the green decision is taken, and the card passes to the result
    assert world.cards.get("1").card.state == "result"
