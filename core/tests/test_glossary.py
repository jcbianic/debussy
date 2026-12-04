"""The glossary stays a glossary: each word is said in 2 sentences and 300 characters at most, and how it works goes in the ADR the
entry cites (card 348). The rule is written once, in the header of `docs/GLOSSARY.md`; no entry is exempt."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

GLOSSARY = Path(__file__).resolve().parents[2] / "docs" / "GLOSSARY.md"

MAX_SENTENCES = 2
MAX_CHARACTERS = 300

ENTRY_HEAD = re.compile(r"^\*\*([^*]+)\*\*.*:$")
INLINE_AVOID = re.compile(r"\s*_Avoid_:.*$")
# The `French:` clause is cut up to its first end of sentence, wherever it stands: what it says of the word is not measured.
FRENCH_CLAUSE = re.compile(r"French:.*?(?:[.!?](?=\s|$)|$)")
CODE = re.compile(r"`[^`]*`")
SENTENCE_END = re.compile(r"[.!?](?=\s|$)")


def glossary_entries(text: str) -> list[tuple[int, str, str]]:
    """Every entry as (line of its head, its word, its definition): the body without its `_Avoid_` and `French:` parts."""
    lines = text.splitlines()
    entries: list[tuple[int, str, str]] = []
    for number, line in enumerate(lines):
        head = ENTRY_HEAD.match(line)
        if head is None or (number > 0 and lines[number - 1].strip()):
            continue
        body: list[str] = []
        for following in lines[number + 1 :]:
            if not following.strip():
                break
            if not following.startswith("_Avoid_"):
                body.append(INLINE_AVOID.sub("", following).strip())
        definition = FRENCH_CLAUSE.sub("", " ".join(body)).strip()
        entries.append((number + 1, head.group(1), definition))
    return entries


def sentence_count(definition: str) -> int:
    return len([piece for piece in SENTENCE_END.split(CODE.sub("code", definition)) if piece.strip()])


def overlong_entries(text: str) -> list[str]:
    """One message per entry over `MAX_SENTENCES` sentences or `MAX_CHARACTERS` characters; empty when all fit."""
    found: list[str] = []
    for line, term, definition in glossary_entries(text):
        sentences, characters = sentence_count(definition), len(definition)
        if sentences > MAX_SENTENCES or characters > MAX_CHARACTERS:
            found.append(message(line, term, sentences, characters))
    return found


def message(line: int, term: str, sentences: int, characters: int) -> str:
    return (
        f"docs/GLOSSARY.md:{line} **{term}**: {sentences} sentences, {characters} characters; an entry says its word in "
        f"{MAX_SENTENCES} sentences and {MAX_CHARACTERS} characters at most (its _Avoid_ line and French clause aside): "
        "how it works goes in the ADR it cites."
    )


def entry(definition: str) -> str:
    return f"**Word**:\n{definition}\n_Avoid_: Term\n"


@pytest.mark.proves("348:C2")
def test_every_glossary_entry_is_short() -> None:
    text = GLOSSARY.read_text(encoding="utf-8")
    read = glossary_entries(text)
    assert len(read) == text.count("_Avoid_:"), "the guard reads as many entries as the glossary has _Avoid_ lines"
    assert overlong_entries(text) == []


@pytest.mark.proves("348:C1")
def test_the_glossary_guard_bites() -> None:
    def fails(definition: str) -> bool:
        return overlong_entries(entry(definition)) != []

    assert not fails("One. Two.")
    assert fails("One. Two. Three.")
    assert not fails("Kept in `<runtime>/.cards/<n>/` and `Owed.stale`. Two.")
    assert not fails("Version 1.2 holds. Two.")
    assert fails("Version 1.2. Holds. Three.")
    assert not fails("(*running*, *done*…) here. Two.")
    assert fails("Why? Because! Done.")
    assert not fails("One.\nTwo.")
    assert fails("One.\nTwo.\nThree.")
    assert not fails("One. Two")
    assert fails("One. Two. Three")
    assert not fails("One. (Two, said apart.) French: *x*.")
    assert fails("One. (Two, said apart.) Three. Four. French: *x*.")
    assert not fails("One. French: *a*,\n*b*. Two.")
    assert fails("One. French: *a*,\n*b*. Two. Three.")
    assert not fails("One. French: *x*. _Avoid_: A. B. C.")
    assert overlong_entries("**Word**:\nOne.\n_Avoid_: A. B. C. D.\n") == []
    assert not fails("x" * 300)
    assert fails("x" * 301)
    assert overlong_entries("A paragraph.\nWith no bold head.\n\nOne. Two. Three. Four.\n") == []
    assert glossary_entries("A paragraph.\n\n**Word**:\nOne.\n_Avoid_: A\n")[0][:2] == (3, "Word")

    long_entry = "# Debussy\n\n**Marker** (*repère*):\n" + "Word. " * 3 + "x" * 290 + "\n_Avoid_: Flag\n"
    assert overlong_entries(long_entry) == [message(3, "Marker", 4, len("Word. " * 3 + "x" * 290))]


def test_the_glossary_header_states_the_rule() -> None:
    header = GLOSSARY.read_text().split("## Language")[0]
    assert f"{MAX_SENTENCES} sentences and {MAX_CHARACTERS} characters at most" in header
    assert "core/tests/test_glossary.py" in header
