"""signature: who made a gesture, written in the commit it leaves. One line a file, `Debussy-By: <kind>[:<ref>] <path>`: each line stands
alone, so a squash that mixes gestures still says whose each file is. Declared, never proved (ADR 0018)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import get_args

from debussy.kernel.caller import Caller, CallerKind

TRAILER = "Debussy-By:"
# `\s+`: a squash may wrap a line between the key and the path
LINE = re.compile(rf"^{TRAILER}\s+(\S+)\s+(\S+)[ \t]*$", re.MULTILINE)
# what GitHub adds to a squash's message, which says nothing of the change
ADDED = re.compile(r"^(?:co-authored-by:.*|-{9})$", re.MULTILINE | re.IGNORECASE)


@dataclass(frozen=True)
class Revision:
    """One commit of a file as the repository keeps it: its short id, when (seconds since the epoch), its message whole, whether it creates
    the file, and its diff of that file alone, from its first `@@`."""

    commit: str
    at: int
    message: str
    created: bool
    lines: list[str]


def signed(said: str, caller: Caller, paths: Sequence[str]) -> str:
    """The commit message `said`, then the signature of `caller` on each of `paths`."""
    who = f"{caller.kind}:{caller.ref}" if caller.ref else caller.kind  # not `key`, which gives a session without its kind
    return f"{said}\n\n" + "\n".join(f"{TRAILER} {who} {path}" for path in paths)


def signers(message: str, path: str) -> list[Caller]:
    """Who signed `path` in `message`, each once, in the order of the gestures."""
    found = []
    for who, signed_path in LINE.findall(message):
        kind, _, ref = who.partition(":")
        if signed_path == path and kind in get_args(CallerKind.__value__):
            found.append(Caller(kind, ref))
    return list(dict.fromkeys(found))


def unsigned(message: str) -> str:
    """`message` as a person reads it: without its signatures and what GitHub added."""
    return re.sub(r"\n{3,}", "\n\n", ADDED.sub("", LINE.sub("", message))).strip()
