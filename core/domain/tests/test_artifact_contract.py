"""The contract a framing promises (ADR 0072, amendment of card 308): in the section a board names, each top-level bullet is a
criterion `- [Cn: proofs] text`, read at the deposit, refused `CONTRACT` with its line when it is ill formed, and kept with the
deposit. Through `criteria` and the module's `Artifacts`."""

from pathlib import Path

import pytest

from debussy.artifact import Artifacts, ArtifactType
from debussy.artifact.model import Criterion, criteria
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.schema import open_ledger

SECTION = "Critères d'acceptation"
FRAMING = ArtifactType("framing", "Cadrage", contract=SECTION)
PLAIN = ArtifactType("notes", "Les notes")
AT = "2026-11-14T10:00:00Z"


def refused(text: str) -> DomainError:
    with pytest.raises(DomainError) as e:
        criteria(text, SECTION)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "CONTRACT")
    return e.value


def test_each_top_level_bullet_of_the_section_is_a_criterion_in_file_order():
    text = "# Cadrage\n\nblabla\n\n## Critères d'acceptation\n\n- [C5: test, capture] premier\n* [C2: structure] second\n\n## Suite\n"
    assert criteria(text, SECTION) == (
        Criterion("C5", 7, ("test", "capture"), "premier"),
        Criterion("C2", 8, ("structure",), "second"),
    )


@pytest.mark.parametrize(
    ("text", "line", "words"),
    [
        ("## Critères d'acceptation\n- pas de repère\n", 2, "- [Cn: preuves] intitulé"),
        ("## Critères d'acceptation\n- [C1: test]\n", 2, "- [Cn: preuves] intitulé"),
        ("## Critères d'acceptation\n- [C1: test]   \n", 2, "- [Cn: preuves] intitulé"),
        ("## Critères d'acceptation\n- [C1] sans preuve\n", 2, "- [Cn: preuves] intitulé"),
        ("## Critères d'acceptation\n- [Cx: test] n non numérique\n", 2, "- [Cn: preuves] intitulé"),
        ("## Critères d'acceptation\n- [C1: ] vide\n", 2, "C1 promet"),
        ("## Critères d'acceptation\n- [C1: test] a\n- [C2: test] b\n- [C1: capture] c\n", 3, "C1 est posé deux fois, aux lignes 2 et 4"),
        ("## Critères d'acceptation\n\n- [C2: revue] contestée\n", 3, "« revue », qui ne se promet pas"),
        ("## Critères d'acceptation\n- [C2: unit] inconnue\n", 2, "« unit », qui ne se promet pas"),
        ("## Critères d'acceptation\n- [C2: test, test] répétée\n", 2, "« test », qui ne se promet pas"),
        ("# Cadrage\n\ntexte\n", 0, "la section « Critères d'acceptation » est absente"),
        ("## Critères d'acceptation\n\ntexte sans puce\n", 0, "la section « Critères d'acceptation » est absente"),
        ("## Critères d'acceptation\n", 0, "la section « Critères d'acceptation » est absente"),
    ],
)
def test_a_contract_is_refused_with_its_line(text, line, words):
    why = refused(text).why
    assert words in why
    if line and "posé deux fois" not in words:
        assert f"ligne {line}" in why


def test_a_bullet_in_a_fence_an_indented_bullet_or_another_section_is_no_criterion():
    text = (
        "- [C9: test] avant la section\n"
        "## Critères d'acceptation\n"
        "- [C1: test] seul\n"
        "  - [C2: test] indentée\n"
        "```\n- [C3: test] dans un bloc\n```\n"
        "~~~\n- mal formée\n~~~\n"
        "suite du critère\n"
        "### Détail\n"
        "- [C4: test] dans une sous-section\n"
        "## Autre\n"
        "- [C5: test] ailleurs\n"
    )
    assert [c.id for c in criteria(text, SECTION)] == ["C1", "C4"]


def test_a_heading_in_a_fence_does_not_open_the_section_and_a_shallower_one_closes_it():
    text = "```\n## Critères d'acceptation\n- [C1: test] non\n```\n# Haut\n## Critères d'acceptation\n- [C2: test] oui\n# Fin\n- [C3: test] non\n"
    assert [c.id for c in criteria(text, SECTION)] == ["C2"]


def test_the_proofs_are_kept_in_canonical_order():
    got = criteria("## Critères d'acceptation\n- [C1: structure, test, capture] x\n", SECTION)
    assert got[0].proofs == ("test", "capture", "structure")


@pytest.fixture
def artifacts(tmp_path):
    ledger = open_ledger(":memory:")
    return Artifacts(ledger, media=tmp_path / "media"), ledger, tmp_path


def deposit(artifacts, type, names_texts):
    store, ledger, root = artifacts
    files = []
    for name, text in names_texts:
        f: Path = root / name
        f.write_text(text)
        files.append(f)
    with store.prepare("ticket:1", type, files) as ready, ledger.lock, ledger.transaction():
        return [store.add("ticket:1", 1 + i, AT, DIRECTOR, n, d) for i, (n, d) in enumerate(ready)]


GOOD = "## Critères d'acceptation\n- [C1: test, capture] a\n- [C2: structure] b\n"


def test_a_type_with_a_contract_takes_one_markdown_file(artifacts):
    for files in ([("a.md", GOOD), ("b.md", GOOD)], [("a.txt", GOOD)]):
        with pytest.raises(DomainError) as e:
            deposit(artifacts, FRAMING, files)
        assert (e.value.kind, e.value.code) == (Kind.INVALID, "CONTRACT")
    assert artifacts[0].of("ticket:1") == {}


def test_a_deposit_that_breaks_its_contract_is_refused_and_keeps_nothing(artifacts):
    with pytest.raises(DomainError) as e:
        deposit(artifacts, FRAMING, [("a.md", "## Critères d'acceptation\n- oups\n")])
    assert e.value.code == "CONTRACT"
    assert artifacts[0].of("ticket:1") == {}


def test_the_criteria_read_back_as_deposited(artifacts):
    deposit(artifacts, FRAMING, [("a.md", GOOD)])
    held = artifacts[0].of("ticket:1")[1]
    assert held.deposit.criteria == (Criterion("C1", 2, ("test", "capture"), "a"), Criterion("C2", 3, ("structure",), "b"))


def test_a_type_without_a_contract_reads_no_criteria(artifacts):
    deposit(artifacts, PLAIN, [("a.md", GOOD), ("b.md", "- pas un critère\n")])
    assert artifacts[0].of("ticket:1")[1].deposit.criteria == ()
