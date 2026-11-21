"""text: the shapes of text every brick shares and no brick owns. A **title** says in a few words, on one line, what a thing is for
(a session, a card): one rule, one message for each mistake. A title a brick composes around a name it does not bound (a board's,
the instance's) is `clipped_title`, never refused. A conversation's **opening title** is born of the Director's own words: the first
non-empty line of what they say in opening it, `opening_title`; empty when they said none, so that its brick composes one."""

from __future__ import annotations

from debussy.kernel.errors import invalid

TITLE_MAX = 120


def checked_title(text: str, *, required: bool = False) -> str:
    """A title, trimmed, or refused: one line, `TITLE_MAX` characters at most, and not empty when `required`."""
    text = text.strip()
    if len(text) > TITLE_MAX or "\n" in text or "\r" in text:
        raise invalid("TITLE", f"titre invalide : une ligne, {TITLE_MAX} caractères au plus")
    if required and not text:
        raise invalid("TITLE", "titre invalide : il ne peut pas être vide")
    return text


def checked_text(text: str) -> str:
    """A text to tell, as it is, or refused when it is blank (empty or whitespace): every verb that tells owns this rule through here."""
    if not text.strip():
        raise invalid("TEXT", "un message vide : donnez un texte")
    return text


def clipped_title(text: str, at: int = TITLE_MAX) -> str:
    """A title composed by Debussy (`Steward du board <name>`): its whitespace folded to one line, cut to `at` (`TITLE_MAX`) with an ellipsis."""
    text = " ".join(text.split())
    return text if len(text) <= at else text[: at - 1] + "…"


def opening_title(text: str, at: int = TITLE_MAX) -> str:
    """The title a thing is born with: the first non-empty line of what the Director says, folded and cut like `clipped_title` (to `at`);
    empty for a blank text (the caller then composes its own or refuses)."""
    line = next((x for x in text.splitlines() if x.strip()), "")
    return clipped_title(line, at)
