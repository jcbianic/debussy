"""text: the shapes of text every brick shares and no brick owns. A **title** says in a few words, on one line, what a thing is for
(a session, a card): one rule, one message for each mistake. A title a brick composes around a name it does not bound (a board's,
the instance's) is `clipped_title`, never refused. A conversation's **opening title** is born of the Director's own words: the first
non-empty line of what they say in opening it, `opening_title`; empty when they said none, so that its brick composes one. A **duration** is seconds as a person reads them, `duration`."""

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
    """A title composed by Debussy (`Steward du board <name>`): its whitespace folded to one line, cut to `at` (`TITLE_MAX`) with an ellipsis.
    The head of a long text is folded alone when it is enough: a page clips the whole reports of hundreds of sessions."""
    head = " ".join(text[: 2 * at].split())
    text = head if len(head) > at else " ".join(text.split())
    return text if len(text) <= at else text[: at - 1] + "…"


def opening_title(text: str, at: int = TITLE_MAX) -> str:
    """The title a thing is born with: the first non-empty line of what the Director says, folded and cut like `clipped_title` (to `at`);
    empty for a blank text (the caller then composes its own or refuses)."""
    line = next((x for x in text.splitlines() if x.strip()), "")
    return clipped_title(line, at)


def duration(s: int) -> str:
    """Seconds in words: `45s`, `12m`, `1h05`, `2d03h`."""
    if s < 60:
        return f"{s}s"
    m = s // 60
    if m < 60:
        return f"{m}m"
    return f"{m // 60}h{m % 60:02d}" if m < 1440 else f"{m // 1440}d{m % 1440 // 60:02d}h"
