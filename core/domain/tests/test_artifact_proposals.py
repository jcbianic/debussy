"""The proposals of a markdown file (ADR 0113): a bullet that opens with `[Pn]` is read at the deposit, refused when a `Pn` stands
twice, and kept with the deposit so that it reads back as it was deposited. Through `proposals` and the module's `Artifacts`."""

from pathlib import Path

import pytest

from debussy.artifact import Artifacts, ArtifactType
from debussy.artifact.model import Proposal, proposals
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.schema import open_ledger

NOTES = ArtifactType("notes", "Les notes")
AT = "2026-11-14T10:00:00Z"


def test_a_bullet_that_opens_with_a_marker_is_a_proposal_with_its_line():
    text = "# Cadrage\n\n- [P3] pas de courriel\n* [P12] une seule liste\n"
    assert proposals(text) == (Proposal("P3", 3, "pas de courriel"), Proposal("P12", 4, "une seule liste"))


@pytest.mark.parametrize(
    "text",
    [
        "- [ ] à faire\n",
        "On a dit [P3] au milieu d'une phrase\n",
        "- on cite [P3] dans une puce\n",
        "```\n- [P1] dans un bloc\n```\n",
        "~~~\n- [P1] dans un bloc\n~~~\n",
        "[P1] hors d'une puce\n",
    ],
)
def test_what_is_not_a_bullet_that_opens_with_a_marker_is_no_proposal(text):
    assert proposals(text) == ()


def test_a_proposal_after_a_fenced_block_is_read_again():
    assert proposals("```\n- [P1] non\n```\n- [P2] oui\n") == (Proposal("P2", 4, "oui"),)


def test_a_marker_that_stands_twice_is_refused_with_both_lines():
    with pytest.raises(DomainError) as e:
        proposals("- [P1] a\n- [P2] b\n- [P1] c\n")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "PROPOSAL")
    assert "P1" in e.value.why and "1" in e.value.why and "3" in e.value.why


@pytest.fixture
def artifacts(tmp_path):
    ledger = open_ledger(":memory:")
    return Artifacts(ledger, media=tmp_path / "media"), ledger, tmp_path


def deposit(artifacts, name, text):
    store, ledger, root = artifacts
    f: Path = root / name
    f.write_bytes(text if isinstance(text, bytes) else text.encode())
    with store.prepare("ticket:1", NOTES, [f]) as ready:
        with ledger.lock, ledger.transaction():
            return [store.add("ticket:1", 1 + i, AT, DIRECTOR, n, d) for i, (n, d) in enumerate(ready)]


def test_a_markdown_deposit_keeps_its_proposals_when_read_back(artifacts):
    deposit(artifacts, "cadrage.md", "- [P1] a\n- [P2] b\n")
    held = artifacts[0].of("ticket:1")[1]
    assert held.deposit.proposals == (Proposal("P1", 1, "a"), Proposal("P2", 2, "b"))


def test_a_deposit_that_repeats_a_marker_is_refused_and_keeps_nothing(artifacts):
    with pytest.raises(DomainError) as e:
        deposit(artifacts, "cadrage.md", "- [P1] a\n- [P1] b\n")
    assert e.value.code == "PROPOSAL"
    assert artifacts[0].of("ticket:1") == {}


@pytest.mark.parametrize("name,text", [("notes.txt", "- [P1] a\n"), ("image.md", b"\xff\xfe- [P1] a\n")])
def test_a_file_that_is_not_readable_markdown_has_no_proposal(artifacts, name, text):
    deposit(artifacts, name, text)
    assert artifacts[0].of("ticket:1")[1].deposit.proposals == ()
