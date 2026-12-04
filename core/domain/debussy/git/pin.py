"""pin: the pin of an installed instance, committed and pushed in the instance's repository once Debussy runs on the new version
(ADR 0064 D4). Debussy's own commit, not an agent's (ADR 0063, D3): it adds the pin (`pyproject.toml`, and `uv.lock` unless git ignores
it), commits those alone, whatever else the tree holds, and pushes. It never merges, pulls nor rebases: a push the remote refuses (another
host pushed first) is a failure that is said, with the commit left in the clone.

    publish_pin(folder, version)   "pushed", "unchanged" (the pin was committed already: nothing is pushed), or "none" (`folder` is
                                   in no repository, which is its owner's choice); PIN_NOT_COMMITTED or PIN_NOT_PUSHED (refused)
                                   with why otherwise"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from debussy.git._process import Done, git, held
from debussy.kernel.errors import refused

TIMEOUT = 60.0  # a push is the network: twice the launcher's default
FILES = (
    "pyproject.toml",
    "uv.lock",
    "debussy.toml",
    "boards",
    "agents",
)  # the pin, the lock that follows it, and the files the ids' step moved
Published = Literal["pushed", "unchanged", "none"]


def _git(folder: Path, *args: str, code: str) -> Done:
    r = git(*args, folder=folder, timeout=TIMEOUT)
    if r.code == -1:  # git could not run, or did not answer: no verdict on the tree, so a refusal
        raise refused(code, r.err)
    return r


def publish_pin(folder: Path, version: str) -> Published:
    if _git(folder, "rev-parse", "--show-toplevel", code="PIN_NOT_COMMITTED").code != 0:
        return "none"
    files = [
        f for f in FILES if (folder / f).exists() and _git(folder, "check-ignore", "--quiet", "--", f, code="PIN_NOT_COMMITTED").code == 1
    ]
    if not files or not (r := _git(folder, "add", "--", *files, code="PIN_NOT_COMMITTED")).ok:
        raise refused(
            "PIN_NOT_COMMITTED",
            f"l'épingle n'a pas pu être commitée : {r.said or 'sans un mot'}"
            if files
            else "l'épingle n'a pas pu être commitée : aucun fichier à commiter",
        )
    if _git(folder, "diff", "--cached", "--quiet", "--", *files, code="PIN_NOT_COMMITTED").ok:
        return "unchanged"
    subject, body = (
        f"Pin Debussy {version}",
        "The runtime moved the pin when it updated (ADR 0064), and the ids of the boards and agents when they were emitted (ADR 0076).",
    )
    if not (r := _git(folder, "commit", "--quiet", "-m", subject, "-m", body, "--", *files, code="PIN_NOT_COMMITTED")).ok:
        raise refused("PIN_NOT_COMMITTED", f"l'épingle n'a pas pu être commitée : {r.said or 'sans un mot'}")
    with held(folder, TIMEOUT):  # a fetch of the same repository waits for the push (card 343)
        r = _git(folder, "push", "--quiet", code="PIN_NOT_PUSHED")
    if not r.ok:
        advanced = any(w in r.err for w in ("rejected", "fetch first", "non-fast-forward"))
        raise refused(
            "PIN_NOT_PUSHED",
            "le distant a avancé : l'épingle est commitée ici mais pas poussée, et rien n'est fusionné (un autre host a poussé ?)"
            if advanced
            else f"l'épingle est commitée ici mais pas poussée : {r.said or 'sans un mot'}",
        )
    return "pushed"
