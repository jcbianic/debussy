"""signature: who made a gesture, written in the commit it leaves. One line a file, `Debussy-By: <kind>[:<ref>] <path>`: each line stands
alone, so a squash that mixes gestures still says whose each file is. Declared, never proved (ADR 0018)."""

from __future__ import annotations

from collections.abc import Sequence

from debussy.kernel.caller import Caller

TRAILER = "Debussy-By:"


def signed(said: str, caller: Caller, paths: Sequence[str]) -> str:
    """The commit message `said`, then the signature of `caller` on each of `paths`."""
    who = f"{caller.kind}:{caller.ref}" if caller.ref else caller.kind  # not `key`, which gives a session without its kind
    return f"{said}\n\n" + "\n".join(f"{TRAILER} {who} {path}" for path in paths)
