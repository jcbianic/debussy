"""text: the shapes of text every brick shares and no brick owns. A **title** says in a few words, on one line, what a thing is for
(a session, a card): one rule, one message for each mistake."""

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
