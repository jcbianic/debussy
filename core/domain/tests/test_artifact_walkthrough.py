"""The walkthrough (card 457, T1; preamble: card 458, T1): a markdown file read as a preamble and steps (`walkthrough`), each with its why, its point of attention, the anchors that
designate lines of the diff and the contexts it quotes; refused `WALKTHROUGH` with its line when ill written; kept with the deposit and
read back, shown by `ArtifactView`. Through `walkthrough` and the module's `Artifacts`."""

from dataclasses import replace
from pathlib import Path

import pytest

from debussy.artifact import Artifacts, ArtifactType
from debussy.artifact.model import STEPS_MAX, WALKTHROUGH_MAX, Anchor, Context, Deposit, Step, content, held, walkthrough
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError, Kind
from debussy.schema import open_ledger

TOUR = ArtifactType("walkthrough", "La visite", walkthrough=True)
AT = "2026-12-11T10:00:00Z"

FULL = """# La visite

Un préambule, gardé.

## Passer `gh` en async

Pourquoi : on ne tient plus le verrou.

```python
x = 1  # un code ordinaire reste dans le pourquoi
```

> [!WARNING]
> Un arbitrage assumé.

```diff core/gh.py:40-43
```

```diff core/old.py:7 old
```

```python core/gh.py:10-12
def run():
    pass
```

## Deuxième étape

Rien d'autre.

```diff core/gh.py:50
```
"""


@pytest.mark.proves("457:C1")
def test_a_walkthrough_is_read_as_steps_in_the_order_of_the_file():
    assert walkthrough(FULL)[1] == (
        Step(
            "Passer `gh` en async",
            5,
            "Pourquoi : on ne tient plus le verrou.\n\n```python\nx = 1  # un code ordinaire reste dans le pourquoi\n```",
            "Un arbitrage assumé.",
            (Anchor("core/gh.py", "new", 40, 43), Anchor("core/old.py", "old", 7, 7)),
            (Context("python", "core/gh.py", 10, 12, "def run():\n    pass"),),
        ),
        Step("Deuxième étape", 27, "Rien d'autre.", "", (Anchor("core/gh.py", "new", 50, 50),), ()),
    )


@pytest.mark.parametrize(
    ("text", "line"),
    [
        ("# Rien\n", 0),
        ("## Une\n\n```diff a.py:1\n```\n", 1),
        ("## Une\n\nPourquoi.\n\n```diff a.py:1\nune ligne\n```\n", 5),
        ("## Une\n\nPourquoi.\n\n```diff a.py:5-2\n```\n", 5),
        ("## Une\n\nPourquoi.\n\n```diff a.py:0\n```\n", 5),
        ("## Une\n\nPourquoi.\n\n```diff mon fichier.py:1\n```\n", 5),
        ("## Une\n\nPourquoi.\n\n```python a.py:1-3\n```\n", 5),
        ("## Une\n\nPourquoi.\n\n> [!WARNING]\n> a\n\n> [!WARNING]\n> b\n", 8),
        ("## Une\n\nPourquoi.\n\n```python\nnon fermé\n", 5),
        ("## Une\n\nPourquoi.\n\n```diff a.py:1 :\n```\n", 5),
        ("## Une\n\nPourquoi.\n\n```diff a.py:1 old :\n```\n", 5),
        ("## " + "x" * 10 + "\n" + "y" * WALKTHROUGH_MAX, 0),
        ("".join(f"## E{i}\n\nPourquoi.\n\n```diff a.py:1\n```\n\n" for i in range(STEPS_MAX + 1)), 0),
    ],
)
@pytest.mark.proves("457:C1")
def test_a_walkthrough_ill_written_is_refused_with_its_line(text, line):
    with pytest.raises(DomainError) as e:
        walkthrough(text)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "WALKTHROUGH")
    assert line == 0 or f"ligne {line}" in e.value.why


WALKTHROUGH_520 = """# La visite de la carte 520

Un premier paragraphe.

Un deuxième.

Un troisième.

---

## A. La prose

Elle cite les fichiers en puces.

### 1. Le corps

- `site/src/body-1.html:34`
"""


@pytest.mark.proves("525:C1")
@pytest.mark.parametrize(
    ("text", "line", "title"),
    [
        (WALKTHROUGH_520, 11, "A. La prose"),
        ("## Une\n\nPourquoi.\n\n```diff a.py:1\n```\n\n## Deux\n\nPourquoi.\n", 8, "Deux"),
    ],
)
def test_a_step_that_designates_no_line_is_refused_with_its_line_and_its_title(text, line, title):
    with pytest.raises(DomainError) as e:
        walkthrough(text)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "WALKTHROUGH")
    assert f"ligne {line}" in e.value.why and f"« {title} »" in e.value.why


@pytest.mark.proves("525:C2")
def test_a_walkthrough_whose_every_step_is_anchored_is_accepted():
    assert all(s.anchors for s in walkthrough(FULL)[1])


@pytest.mark.proves("525:C4")
def test_a_deposit_from_before_is_read_back_with_its_step_unanchored():
    d = replace(Deposit("walkthrough", "v.md"), steps=(Step("Vue", 3, "Pourquoi."),))
    assert held("walkthrough", "v.md", "", "", False, content(d), "", "").steps == d.steps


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


@pytest.mark.proves("457:C1")
def test_the_steps_of_a_deposit_are_kept_and_read_back(artifacts):
    deposit(artifacts, TOUR, "visite.md", FULL)
    assert artifacts[0].of("ticket:1")[1].deposit.steps == walkthrough(FULL)[1]


def test_a_type_not_marked_reads_no_step(artifacts):
    deposit(artifacts, ArtifactType("notes", "Notes"), "n.md", FULL)
    assert artifacts[0].of("ticket:1")[1].deposit.steps == ()


def test_a_walkthrough_is_one_markdown_file(artifacts):
    store, _ledger, root = artifacts
    (root / "a.md").write_text(FULL)
    (root / "b.md").write_text(FULL)
    (root / "c.txt").write_text(FULL)
    for files in ([root / "a.md", root / "b.md"], [root / "c.txt"]):
        with pytest.raises(DomainError) as e, store.prepare("ticket:1", TOUR, files):
            pass
        assert (e.value.kind, e.value.code) == (Kind.INVALID, "WALKTHROUGH")
    assert store.of("ticket:1") == {}


def test_the_view_shows_the_steps_without_the_print_of_an_anchor(artifacts):
    from debussy.artifact import ArtifactView

    a = deposit(artifacts, TOUR, "visite.md", FULL)[0]
    v = ArtifactView.of(a, "La visite", {}, {}, [])
    assert [s.title for s in v.steps] == ["Passer `gh` en async", "Deuxième étape"]
    first = v.steps[0]
    assert first.why.startswith("Pourquoi") and first.attention == "Un arbitrage assumé."
    assert [(x.path, x.side, x.line, x.end) for x in first.anchors] == [("core/gh.py", "new", 40, 43), ("core/old.py", "old", 7, 7)]
    assert "text" not in first.anchors[0].model_dump()
    assert (first.contexts[0].lang, first.contexts[0].body) == ("python", "def run():\n    pass")


STEP = "## Une\n\nPourquoi.\n\n```diff a.py:1\n```\n"


@pytest.mark.proves("458:C1")
@pytest.mark.parametrize(
    ("text", "preamble"),
    [
        ("Ce que dit la visite.\n\n" + STEP, "Ce que dit la visite."),
        ("# Titre du fichier\n\nRésumé.\n\n" + STEP, "Résumé."),
        ("Avant.\n\n```python\n## pas une étape\n```\n\nAprès.\n\n" + STEP, "Avant.\n\n```python\n## pas une étape\n```\n\nAprès."),
        ("### Un sous-titre\n\nTexte.\n\n" + STEP, "### Un sous-titre\n\nTexte."),
        ("# Titre seul\n\n" + STEP, ""),
        ("\n\n# Titre après des blancs\n\nRésumé.\n\n" + STEP, "Résumé."),
        (STEP, ""),
    ],
)
def test_the_preamble_is_what_comes_before_the_first_step_a_first_title_apart(text, preamble):
    assert walkthrough(text)[0] == preamble


def test_the_preamble_is_kept_and_read_back(artifacts):
    deposit(artifacts, TOUR, "visite.md", FULL)
    assert artifacts[0].of("ticket:1")[1].deposit.preamble == "Un préambule, gardé."
    d = artifacts[0].of("ticket:1")[1].deposit
    assert held("walkthrough", "v.md", "", "", False, content(d), "", "").preamble == d.preamble
    assert "preamble" not in content(replace(d, preamble=""))


def test_a_line_from_before_the_preamble_is_read_with_none():
    assert held("walkthrough", "v.md", "", "", False, "{}", "", "").preamble == ""


def test_the_view_shows_the_preamble(artifacts):
    from debussy.artifact import ArtifactView

    a = deposit(artifacts, TOUR, "visite.md", FULL)[0]
    assert ArtifactView.of(a, "La visite", {}, {}, []).preamble == "Un préambule, gardé."


def test_a_step_print_is_its_content_without_its_place_and_changes_with_its_text():
    a, b = walkthrough(FULL)[1]
    moved = replace(a, line=a.line + 40)
    assert a.print == moved.print and a.print != b.print
    assert a.print != replace(a, why=a.why + " !").print
    assert a.print != replace(a, anchors=a.anchors[:1]).print
    assert len(a.print) == 16


def test_a_step_print_is_pinned():
    """The print of a validated step is kept in a card's journal: if this changes, every validation falls."""
    assert walkthrough(FULL)[1][0].print == "25eb42c8924c2319"


LEGENDED = "## Une\n\nPourquoi.\n\n```diff a.py:3-5 : Le verrou saute ici.\n```\n\n```diff b.py:7 old : Et là, l'ancien appel.\n```\n\n```diff c.py:1\n```\n"


@pytest.mark.proves("527:C6")
def test_an_anchor_carries_its_legend_and_the_view_shows_it(artifacts):
    from debussy.artifact import ArtifactView

    step = walkthrough(LEGENDED)[1][0]
    assert [(a.path, a.side, a.line, a.end, a.legend) for a in step.anchors] == [
        ("a.py", "new", 3, 5, "Le verrou saute ici."),
        ("b.py", "old", 7, 7, "Et là, l'ancien appel."),
        ("c.py", "new", 1, 1, ""),
    ]
    a = deposit(artifacts, TOUR, "visite.md", LEGENDED)[0]
    v = ArtifactView.of(a, "La visite", {}, {}, [])
    assert [x.legend for x in v.steps[0].anchors] == ["Le verrou saute ici.", "Et là, l'ancien appel.", ""]
    d = artifacts[0].of("ticket:1")[1].deposit
    assert held("walkthrough", "v.md", "", "", False, content(d), "", "").steps == d.steps


@pytest.mark.proves("527:C6")
def test_a_deposit_from_before_reads_back_identical_without_legend():
    d = replace(Deposit("walkthrough", "v.md"), steps=walkthrough(FULL)[1])
    before = content(d)
    assert "legend" not in before
    back = held("walkthrough", "v.md", "", "", False, before, "", "")
    assert back.steps == d.steps and all(a.legend == "" for t in back.steps for a in t.anchors)
    assert content(back) == before


def test_a_legend_enters_the_print():
    plain = walkthrough(STEP)[1][0]
    legended = walkthrough(STEP.replace("a.py:1", "a.py:1 : Dit.", 1))[1][0]
    assert plain.print != legended.print
    assert legended.print != replace(legended, anchors=(replace(legended.anchors[0], legend="Autre."),)).print
