"""model: the words of the module Ids (ADR 0076), pure. Nothing here touches a file, a process or the ledger.

An **id** is emitted by the system, never chosen: six characters of Crockford's base32 in lower case (no `i`, `l`, `o`, `u`), the first
a letter, so that it passes the grammars of words and is never read as a number (`k7m2qx`). It has no prefix of its kind. `draw` makes
one at random; whether it is free is the registry's to say."""

from __future__ import annotations

import re
import secrets
from collections.abc import Callable

SYMBOLS = "0123456789abcdefghjkmnpqrstvwxyz"  # Crockford's base32, lower case: 32 symbols
LETTERS = "abcdefghjkmnpqrstvwxyz"  # those of them that are not digits: 22
LENGTH = 6
FORMAT = re.compile(r"[a-hjkmnp-tv-z][0-9a-hjkmnp-tv-z]{5}")  # a letter, then five symbols
KIND = re.compile(r"[a-z]+")  # what an id is of: one word (`board`, `agent`), the caller's


def draw(below: Callable[[int], int] = secrets.randbelow) -> str:
    """An id at random, in the format; `below(n)`: a number from 0 to n - 1 (default: the system's)."""
    return LETTERS[below(len(LETTERS))] + "".join(SYMBOLS[below(len(SYMBOLS))] for _ in range(LENGTH - 1))


def is_issued(text: str) -> bool:
    """Whether `text` has the form of an id emitted: what a hand can imitate, so it never says the id was emitted."""
    return FORMAT.fullmatch(text) is not None
