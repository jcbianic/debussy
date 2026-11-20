"""text: the shapes of text every brick shares and no brick owns. A **title** says in a few words, on one line, what a thing is for
(a session, a card): one rule, one message for each mistake. A title a brick composes around a name it does not bound (a board's,
the instance's) is `clipped_title`, never refused."""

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


def clipped_title(text: str) -> str:
    """A title composed by Debussy (`Steward du board <name>`): its whitespace folded to one line, cut to `TITLE_MAX` with an ellipsis."""
    text = " ".join(text.split())
    return text if len(text) <= TITLE_MAX else text[: TITLE_MAX - 1] + "…"
