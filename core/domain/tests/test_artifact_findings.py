"""The findings of a review (card 309, D5): a bullet or a heading that opens with `[Rn]` or `[Rn: C3, C5]` is read at the deposit of the
type its board marks, refused when an `Rn` stands twice, and kept with the deposit. Through `findings` and the module's `Artifacts`."""

from pathlib import Path

import pytest

from debussy.artifact import Artifacts, ArtifactType
from debussy.artifact.model import Finding, findings
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.schema import open_ledger

REVIEW = ArtifactType("review", "La revue", findings=True)
AT = "2026-12-03T10:00:00Z"


@pytest.mark.proves("309:C3")
def test_a_finding_is_a_bullet_or_heading_opening_with_rn():
    text = "# Revue\n\n- [R1: C3] trou\n* [R2: C3, C5] deux\n## [R3] sans critère\n- [R4: C1,C2]   serré\n"
    assert findings(text) == (
        Finding("R1", 3, ("C3",), "trou"),
        Finding("R2", 4, ("C3", "C5"), "deux"),
        Finding("R3", 5, (), "sans critère"),
        Finding("R4", 6, ("C1", "C2"), "serré"),
    )


@pytest.mark.proves("309:C3")
def test_the_same_rn_twice_refuses_the_deposit_with_both_lines():
    with pytest.raises(DomainError) as e:
        findings("- [R1: C1] a\n- [R2] b\n## [R1: C2] c\n")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "FINDING")
    assert "R1" in e.value.why and "lignes 1 et 3" in e.value.why


@pytest.mark.parametrize(
    "text",
    [
        "```\n- [R1: C1] dans un bloc\n```\n",
        "~~~\n## [R1] dans un bloc\n~~~\n",
        "On a vu [R1] au milieu d'une phrase\n",
        "- on cite [R1] dans une puce\n",
        "[R1] hors d'une puce\n",
        "- [R1: Z9] critère mal écrit\n",
        "- [P1] une proposition\n",
    ],
)
def test_what_is_not_a_bullet_or_heading_that_opens_with_a_marker_is_no_finding(text):
    assert findings(text) == ()


@pytest.fixture
def artifacts(tmp_path):
    ledger = open_ledger(":memory:")
    return Artifacts(ledger, media=tmp_path / "media"), ledger, tmp_path


def deposit(artifacts, type, name, text):
    store, ledger, root = artifacts
    f: Path = root / name
    f.write_text(text)
    with store.prepare("ticket:1", type, [f]) as ready, ledger.lock, ledger.transaction():
        return [store.add("ticket:1", 1 + i, AT, DIRECTOR, n, d) for i, (n, d) in enumerate(ready)]


@pytest.mark.proves("309:C3")
def test_the_type_a_board_marks_keeps_its_findings_when_read_back(artifacts):
    deposit(artifacts, REVIEW, "revue.md", "- [R1: C3] a\n## [R2] b\n")
    held = artifacts[0].of("ticket:1")[1]
    assert held.deposit.findings == (Finding("R1", 1, ("C3",), "a"), Finding("R2", 2, (), "b"))


@pytest.mark.proves("309:C3")
def test_a_type_not_marked_reads_no_finding(artifacts):
    deposit(artifacts, ArtifactType("notes", "Notes"), "n.md", "- [R1: C3] a\n")
    assert artifacts[0].of("ticket:1")[1].deposit.findings == ()


@pytest.mark.proves("309:C3")
def test_a_deposit_that_repeats_a_finding_is_refused_and_keeps_nothing(artifacts):
    with pytest.raises(DomainError) as e:
        deposit(artifacts, REVIEW, "revue.md", "- [R1] a\n- [R1] b\n")
    assert e.value.code == "FINDING"
    assert artifacts[0].of("ticket:1") == {}


@pytest.mark.proves("309:C3")
def test_an_rn_repeated_from_one_file_to_another_of_a_deposit_is_refused_and_keeps_nothing(artifacts):
    store, _ledger, root = artifacts
    (root / "a.md").write_text("- [R1: C1] a\n")
    (root / "b.md").write_text("- [R2] b\n- [R1: C2] c\n")
    with pytest.raises(DomainError) as e, store.prepare("ticket:1", REVIEW, [root / "a.md", root / "b.md"]):
        pass
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "FINDING")
    assert "R1" in e.value.why and "a.md" in e.value.why and "b.md" in e.value.why
    assert store.of("ticket:1") == {}
